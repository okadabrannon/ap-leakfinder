"""Load AP exports, run every detector, rank findings by dollars."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from . import checks

SEVERITY_ORDER = {"Recoverable": 0, "Review": 1, "Control": 2}


@dataclass
class AuditResult:
    findings: pd.DataFrame
    summary: dict
    by_check: pd.DataFrame
    by_vendor: pd.DataFrame
    company: str = "Blue Peak Intelligence"


def _read(p) -> pd.DataFrame:
    if p is None:
        return pd.DataFrame()
    if isinstance(p, pd.DataFrame):
        df = p.copy()
    else:
        p = Path(p)
        df = pd.read_excel(p) if p.suffix.lower() in {".xlsx", ".xls"} else pd.read_csv(p)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    return df


def audit(invoices, vendors=None, po=None, receipts=None, approval_limit: float = 5000.0,
          company: str = "Blue Peak Intelligence") -> AuditResult:
    inv = _read(invoices)
    need = {"invoice_id", "vendor_id", "invoice_number", "invoice_date", "amount"}
    if missing := need - set(inv.columns):
        raise ValueError(f"invoices file is missing columns: {sorted(missing)}")
    inv["invoice_date"] = pd.to_datetime(inv["invoice_date"])
    inv["amount"] = pd.to_numeric(inv["amount"], errors="coerce").fillna(0.0)
    if "vendor_name" not in inv:
        inv["vendor_name"] = inv["vendor_id"].astype(str)
    inv["inv_norm"] = inv["invoice_number"].map(checks.norm_invoice)
    ven, pos, rec = _read(vendors), _read(po), _read(receipts)

    found = checks.duplicate_payments(inv)
    # A duplicate's second copy is already counted in full; keep it out of the PO checks so no dollar is counted twice.
    dup_copies = {int(f["invoices"].split(",")[-1]) for f in found if f["severity"] == "Recoverable"}
    if not pos.empty and {"po_number", "item", "qty", "unit_price"} <= set(inv.columns):
        found += checks.po_overbilling(inv[~inv.invoice_id.isin(dup_copies)], pos,
                                       rec if not rec.empty else pd.DataFrame(columns=["po_number", "item", "qty_received"]))
    if not ven.empty:
        found += checks.vendor_master(ven, inv)
    found += checks.split_invoices(inv, approval_limit)
    found += checks.amount_patterns(inv)

    cols = ["severity", "check", "vendor", "amount", "invoices", "evidence"]
    f = pd.DataFrame(found, columns=cols)
    f["rank"] = f.severity.map(SEVERITY_ORDER)
    f = f.sort_values(["rank", "amount"], ascending=[True, False]).drop(columns="rank").reset_index(drop=True)

    by_check = (f.groupby(["severity", "check"], as_index=False)
                .agg(findings=("check", "size"), amount=("amount", "sum"))
                .assign(rank=lambda d: d.severity.map(SEVERITY_ORDER))
                .sort_values(["rank", "amount"], ascending=[True, False]).drop(columns="rank"))
    rec_ = f[f.severity == "Recoverable"]
    by_vendor = (rec_.groupby("vendor", as_index=False).agg(findings=("check", "size"), amount=("amount", "sum"))
                 .sort_values("amount", ascending=False).head(12))

    spend = float(inv.amount.sum())
    recoverable = float(rec_.amount.sum())
    summary = {
        "invoices": int(len(inv)),
        "vendors": int(inv.vendor_id.nunique()),
        "spend": spend,
        "recoverable": recoverable,
        "recoverable_pct": recoverable / spend if spend else 0.0,
        "review": float(f.loc[f.severity == "Review", "amount"].sum()),
        "findings": int(len(f)),
        "recoverable_findings": int(len(rec_)),
        "control_flags": int((f.severity == "Control").sum()),
        "period": f"{inv.invoice_date.min():%b %d, %Y} – {inv.invoice_date.max():%b %d, %Y}",
    }
    return AuditResult(findings=f, summary=summary, by_check=by_check, by_vendor=by_vendor, company=company)
