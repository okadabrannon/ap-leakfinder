import pandas as pd

from leakfinder import audit
from leakfinder.checks import _one_edit_or_swap, norm_invoice


def inv(rows):
    cols = ["invoice_id", "vendor_id", "vendor_name", "invoice_number", "invoice_date", "amount", "po_number", "item", "qty", "unit_price"]
    return pd.DataFrame(rows, columns=cols)


def row(i, num, amt, vendor="V1", name="Acme", day="2026-03-01", po="PO-1", item="A", qty=1, price=None):
    return [i, vendor, name, num, day, amt, po, item, qty, amt if price is None else price]


def checks_of(res):
    return list(res.findings.check)


def test_normalize_invoice_numbers():
    assert norm_invoice("INV-00123") == norm_invoice("123") == "123"
    assert norm_invoice("in#0042a") == "42A"


def test_keying_errors():
    assert _one_edit_or_swap("12345", "12435")
    assert _one_edit_or_swap("12345", "1245")
    assert not _one_edit_or_swap("12345", "54321")


def test_exact_and_reformatted_duplicates():
    r = audit(inv([row(1, "5521", 812.40), row(2, "5521", 812.40, day="2026-03-20", po="PO-2"),
                   row(3, "7001", 99.10, po="PO-3"), row(4, "INV-007001", 99.10, day="2026-04-01", po="PO-4")]))
    assert "Exact duplicate payment" in checks_of(r)
    assert "Duplicate (reformatted invoice #)" in checks_of(r)
    assert round(r.summary["recoverable"], 2) == 911.50


def test_cross_vendor_duplicate():
    r = audit(inv([row(1, "880", 450.00), row(2, "880", 450.00, vendor="V9", name="ACME Inc", po="PO-2")]))
    assert checks_of(r) == ["Duplicate across vendor records"]


def test_price_and_quantity_overbilling():
    po = pd.DataFrame([["PO-1", "A", 10, 5.00]], columns=["po_number", "item", "po_qty", "po_unit_price"])
    rec = pd.DataFrame([["PO-1", "A", 8]], columns=["po_number", "item", "qty_received"])
    r = audit(inv([row(1, "1", 55.0, qty=10, price=5.50)]), po=po, receipts=rec)
    f = r.findings.set_index("check").amount
    assert round(f["Billed above PO price"], 2) == 5.00
    assert round(f["Billed for goods not received"], 2) == 10.00


def test_duplicate_not_double_counted_in_po_checks():
    po = pd.DataFrame([["PO-1", "A", 10, 5.0]], columns=["po_number", "item", "po_qty", "po_unit_price"])
    rec = pd.DataFrame([["PO-1", "A", 10]], columns=["po_number", "item", "qty_received"])
    r = audit(inv([row(1, "9", 50.0, qty=10, price=5.0), row(2, "9", 50.0, qty=10, price=5.0, day="2026-03-09")]), po=po, receipts=rec)
    assert checks_of(r) == ["Exact duplicate payment"]


def test_vendor_master_and_split():
    vendors = pd.DataFrame([["V1", "Acme Industrial Supply", "1 Main", "111222333"],
                            ["V2", "ACME Industrial Supply Inc", "1 Main", "999"],
                            ["V3", "Ghost Services", "PO Box 1", "111222333"]],
                           columns=["vendor_id", "name", "address", "bank_account"])
    r = audit(inv([row(1, "1", 4200.0), row(2, "2", 4300.0, po="PO-2"), row(3, "3", 10.0, vendor="V3", name="Ghost", po="PO-3")]), vendors=vendors)
    c = checks_of(r)
    assert "Vendors share a bank account" in c and "Duplicate vendor record" in c and "Split to avoid approval limit" in c
