"""Leak detectors. Each returns a list of finding dicts.

A finding: check, severity, vendor, invoices, amount (recoverable or at-risk $), evidence.
Severity: "Recoverable" (money paid that should come back), "Review" (likely money,
needs a human look), "Control" (a process or fraud risk, no direct $ claim).
"""
from __future__ import annotations

import math
import re
from difflib import SequenceMatcher

import duckdb
import pandas as pd

PREFIX = re.compile(r"^(INV|INVOICE|IN|NO|#)+")


def norm_invoice(s: str) -> str:
    """Normalize an invoice number the way duplicate-payment auditors do."""
    s = re.sub(r"[^A-Z0-9]", "", str(s).upper())
    s = PREFIX.sub("", s)
    return s.lstrip("0") or "0"


def _one_edit_or_swap(a: str, b: str) -> bool:
    if a == b or abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        diff = [i for i in range(len(a)) if a[i] != b[i]]
        if len(diff) == 1:
            return True
        return len(diff) == 2 and diff[1] == diff[0] + 1 and a[diff[0]] == b[diff[1]] and a[diff[1]] == b[diff[0]]
    short, long_ = sorted((a, b), key=len)
    return any(long_[:i] + long_[i + 1:] == short for i in range(len(long_)))


def _f(row, **kw):
    return dict(row, **kw)


def duplicate_payments(inv: pd.DataFrame, window_days: int = 14) -> list[dict]:
    con = duckdb.connect()
    con.register("inv", inv)
    pairs = con.execute(
        """
        SELECT a.invoice_id AS a_id, b.invoice_id AS b_id, a.vendor_id AS a_vendor, b.vendor_id AS b_vendor,
               a.vendor_name AS a_name, b.vendor_name AS b_name,
               a.invoice_number AS a_num, b.invoice_number AS b_num, a.inv_norm AS a_norm, b.inv_norm AS b_norm,
               a.amount, abs(date_diff('day', a.invoice_date, b.invoice_date)) AS days
        FROM inv a JOIN inv b
          ON a.invoice_id < b.invoice_id AND abs(a.amount - b.amount) < 0.01
         AND (a.vendor_id = b.vendor_id OR a.inv_norm = b.inv_norm)
        """
    ).df()
    con.close()
    out, seen = [], set()
    for p in pairs.itertuples():
        same_vendor = p.a_vendor == p.b_vendor
        ids = f"{p.a_id}, {p.b_id}"
        money = float(p.amount)
        if not same_vendor:
            if p.a_norm == p.b_norm:
                out.append(dict(check="Duplicate across vendor records", severity="Recoverable", vendor=f"{p.a_name} / {p.b_name}",
                                invoices=ids, amount=money,
                                evidence=f"Invoice {p.a_num} for ${money:,.2f} paid to two vendor IDs ({p.a_vendor}, {p.b_vendor})."))
                seen.add((p.a_id, p.b_id))
            continue
        if p.a_num == p.b_num:
            check, sev, ev = "Exact duplicate payment", "Recoverable", f"Same invoice {p.a_num}, same amount, paid twice."
        elif p.a_norm == p.b_norm:
            check, sev, ev = "Duplicate (reformatted invoice #)", "Recoverable", f"'{p.a_num}' and '{p.b_num}' are the same invoice once formatting is removed."
        elif _one_edit_or_swap(p.a_norm, p.b_norm):
            check, sev, ev = "Likely duplicate (keying error)", "Recoverable", f"'{p.a_num}' vs '{p.b_num}': one character off or two digits swapped, same amount."
        elif p.days <= window_days and money >= 250:
            check, sev, ev = "Possible duplicate (same amount)", "Review", f"Same vendor and amount {int(p.days)} days apart, different invoice numbers."
        else:
            continue
        out.append(dict(check=check, severity=sev, vendor=p.a_name, invoices=ids, amount=money, evidence=ev))
    return out


def po_overbilling(inv: pd.DataFrame, po: pd.DataFrame, receipts: pd.DataFrame, price_tol: float = 0.005) -> list[dict]:
    out = []
    m = inv.merge(po, on=["po_number", "item"], how="inner")
    over = m[m.unit_price > m.po_unit_price * (1 + price_tol)]
    for r in over.itertuples():
        amt = round((r.unit_price - r.po_unit_price) * r.qty, 2)
        out.append(dict(check="Billed above PO price", severity="Recoverable", vendor=r.vendor_name, invoices=r.invoice_id,
                        amount=amt, evidence=f"{r.item}: billed ${r.unit_price:,.2f} vs PO ${r.po_unit_price:,.2f} x {r.qty:,.0f} units."))
    billed = inv.groupby(["po_number", "item"], as_index=False).agg(
        billed_qty=("qty", "sum"), invoices=("invoice_id", lambda s: ", ".join(map(str, s))), vendor_name=("vendor_name", "first"))
    q = billed.merge(receipts, on=["po_number", "item"], how="left").merge(po, on=["po_number", "item"], how="left")
    q["qty_received"] = q["qty_received"].fillna(0)
    for r in q[q.billed_qty > q.qty_received].itertuples():
        units = r.billed_qty - r.qty_received
        price = r.po_unit_price if not math.isnan(r.po_unit_price) else 0.0
        out.append(dict(check="Billed for goods not received", severity="Recoverable", vendor=r.vendor_name, invoices=r.invoices,
                        amount=round(units * price, 2),
                        evidence=f"PO {r.po_number} {r.item}: billed {r.billed_qty:,.0f}, received {r.qty_received:,.0f}."))
    return out


def vendor_master(vendors: pd.DataFrame, inv: pd.DataFrame, name_ratio: float = 0.88) -> list[dict]:
    out = []
    spend = inv.groupby("vendor_id").amount.sum()
    for bank, g in vendors.dropna(subset=["bank_account"]).groupby("bank_account"):
        if g.vendor_id.nunique() > 1:
            out.append(dict(check="Vendors share a bank account", severity="Control", vendor=" / ".join(g.name),
                            invoices="", amount=float(spend.reindex(g.vendor_id).fillna(0).sum()),
                            evidence=f"{len(g)} vendor IDs pay into the same account (ending {str(bank)[-4:]}). Classic fictitious-vendor pattern."))
    v = vendors.assign(key=vendors.name.str.upper().str.replace(r"[^A-Z0-9 ]", "", regex=True)
                       .str.replace(r"\b(INC|LLC|CO|CORP|LTD|THE|COMPANY)\b", "", regex=True).str.strip())
    rows = list(v.itertuples())
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            a, b = rows[i], rows[j]
            if a.key[:3] != b.key[:3]:
                continue
            if SequenceMatcher(None, a.key, b.key).ratio() >= name_ratio:
                out.append(dict(check="Duplicate vendor record", severity="Control", vendor=f"{a.name} / {b.name}", invoices="",
                                amount=0.0, evidence=f"Near-identical names ({a.vendor_id}, {b.vendor_id}). Duplicate records let invoices get paid twice."))
    return out


def split_invoices(inv: pd.DataFrame, threshold: float = 5000.0) -> list[dict]:
    out = []
    near = inv[(inv.amount < threshold) & (inv.amount >= threshold * 0.6)]
    for (vid, day), g in near.groupby(["vendor_id", near.invoice_date.dt.date]):
        if len(g) >= 2 and g.amount.sum() > threshold:
            out.append(dict(check="Split to avoid approval limit", severity="Control", vendor=g.vendor_name.iloc[0],
                            invoices=", ".join(map(str, g.invoice_id)), amount=float(g.amount.sum()),
                            evidence=f"{len(g)} invoices on {day}, each under the ${threshold:,.0f} approval limit, total ${g.amount.sum():,.2f}."))
    return out


BENFORD = {d: math.log10(1 + 1 / d) for d in range(1, 10)}


def benford_mad(amounts: pd.Series) -> float:
    """Mean absolute deviation from Benford's first-digit law (Nigrini: > 0.015 is nonconforming)."""
    fd = pd.to_numeric(amounts.abs().astype(str).str.lstrip("0.").str[0], errors="coerce").dropna()
    obs = fd.value_counts(normalize=True)
    return sum(abs(obs.get(d, 0) - p) for d, p in BENFORD.items()) / 9


def amount_patterns(inv: pd.DataFrame, min_n: int = 20, round_limit: float = 0.4, mad_limit: float = 0.015) -> list[dict]:
    """Round-dollar invoicing per vendor, plus a Benford test on the whole population.

    Benford needs hundreds of records to mean anything, so it is applied to the full
    invoice set, never to a single small vendor.
    """
    out = []
    for vid, g in inv.groupby("vendor_id"):
        share = (g.amount % 100 == 0).mean()
        if len(g) >= min_n and share > round_limit:
            out.append(dict(check="Round-dollar invoicing", severity="Control", vendor=g.vendor_name.iloc[0], invoices="",
                            amount=float(g.amount.sum()),
                            evidence=f"{share:.0%} of {len(g)} invoices are round hundreds. Real goods rarely price that way; common in padded or fictitious billing."))
    if len(inv) >= 500 and (mad := benford_mad(inv.amount)) > mad_limit:
        out.append(dict(check="Benford's law nonconformity", severity="Control", vendor="All vendors", invoices="",
                        amount=0.0, evidence=f"First-digit MAD {mad:.4f} across {len(inv):,} invoices (> {mad_limit}). Worth a closer look at outliers."))
    return out
