<div align="center">

# ▲ ap-leakfinder

**Find the money leaking out of accounts payable.**
Duplicate payments, overbilling against purchase orders, charges for goods that never arrived, and vendor fraud flags. Every finding is ranked by dollars and comes with the evidence a vendor needs to issue a credit.

![Python](https://img.shields.io/badge/python-3.10%2B-34d399?style=flat-square)
![DuckDB](https://img.shields.io/badge/engine-DuckDB-fbbf24?style=flat-square)
![License](https://img.shields.io/badge/license-MIT-a78bfa?style=flat-square)
[![CI](https://github.com/okadabrannon/ap-leakfinder/actions/workflows/ci.yml/badge.svg)](https://github.com/okadabrannon/ap-leakfinder/actions/workflows/ci.yml)

### [▶ Open the live demo report](https://okadabrannon.github.io/ap-leakfinder/)

<a href="https://okadabrannon.github.io/ap-leakfinder/"><img src="docs/preview.svg" alt="ap-leakfinder report" width="960"></a>

</div>

---

## The problem nobody is looking at

Large companies pay recovery-audit firms to comb through their payables, because duplicate and erroneous payments are a well-documented source of leakage. Small and mid-size businesses almost never do. Their accounting software pays what it is told to pay, nobody cross-checks invoices against each other, and the vendor rarely calls to return the extra money.

`ap-leakfinder` runs the checks a recovery auditor runs, on a plain export from QuickBooks, Xero, NetSuite, Sage or any ERP, in seconds.

## What it finds

| Type | Check | How it works |
|---|---|---|
| 💵 Recoverable | **Exact duplicate payment** | Same vendor, invoice number and amount paid twice |
| 💵 Recoverable | **Duplicate (reformatted invoice #)** | `INV-00123` and `123` normalized to the same invoice |
| 💵 Recoverable | **Likely duplicate (keying error)** | Invoice numbers one character apart or with two digits swapped, same amount |
| 💵 Recoverable | **Duplicate across vendor records** | Same invoice paid under two vendor IDs |
| 💵 Recoverable | **Billed above PO price** | Invoice unit price higher than the agreed purchase-order price |
| 💵 Recoverable | **Billed for goods not received** | Billed quantity exceeds the quantity received |
| 🔎 Review | **Possible duplicate (same amount)** | Same vendor and amount within 14 days, different invoice numbers |
| 🛡 Control | **Vendors share a bank account** | Different vendor IDs paying into one account (a classic fictitious-vendor pattern) |
| 🛡 Control | **Duplicate vendor record** | Near-identical vendor names that let invoices get paid twice |
| 🛡 Control | **Split to avoid approval limit** | Several invoices on one day, each just under the approval threshold |
| 🛡 Control | **Round-dollar invoicing** | Vendors billing mostly round hundreds |
| 🛡 Control | **Benford's law nonconformity** | First-digit test across the whole invoice population |

A duplicate's second copy is counted once and kept out of the PO checks, so no dollar is counted twice.

## Quick start

```bash
git clone https://github.com/okadabrannon/ap-leakfinder.git
cd ap-leakfinder
pip install -e .

python scripts/generate_sample_data.py      # seeded demo company with planted leaks
leakfinder sample_data/invoices.csv --vendors sample_data/vendors.csv \
           --po sample_data/po_lines.csv --receipts sample_data/receipts.csv
```

```
  ▲ ap-leakfinder v0.1.0  ·  Jan 01, 2026 – Dec 30, 2026

  Spend reviewed         28,924,095 USD  (2,447 invoices, 42 vendors)
  Recoverable               313,859 USD  (1.09% of spend)
  Needs review              104,234 USD
  Control flags                  12
```

You get an interactive HTML report (`reports/ap_leak_audit.html`) and a formatted Excel workbook (`reports/ap_leak_audit.xlsx`).

## Your data

Only the invoices file is required. Each extra file switches on more checks.

| File | Columns | Unlocks |
|---|---|---|
| **Invoices** (required) | `invoice_id, vendor_id, invoice_number, invoice_date, amount`, optional `vendor_name`, and `po_number, item, qty, unit_price` for the PO checks | All duplicate checks, split invoices, amount patterns |
| **PO lines** | `po_number, item, po_qty, po_unit_price` | Billed above PO price |
| **Receipts** | `po_number, item, qty_received` | Billed for goods not received |
| **Vendor master** | `vendor_id, name, address, bank_account` | Shared bank accounts, duplicate vendors |

From Python:

```python
from leakfinder import audit, render_html, render_excel

res = audit("invoices.csv", vendors="vendors.csv", po="po_lines.csv", receipts="receipts.csv", approval_limit=2500)
print(res.summary["recoverable"])
res.findings            # pandas DataFrame, ranked by dollars
render_html(res, "out/report.html")
```

## Roadmap

- [ ] Vendor statement reconciliation (find open credits vendors never applied)
- [ ] Sales-tax and freight overcharge checks
- [ ] AI-drafted credit-request letters per vendor
- [ ] Monthly monitoring mode that alerts on new duplicates before they are paid

## Want this run on your payables?

Built by **Brannon Okada** of **Blue Peak Intelligence**: 8+ years in inventory control and audit, now applying the same discipline to accounts payable for small and mid-size businesses.

📧 okadabrannon@gmail.com

---

<sub>MIT licensed. Sample data is synthetic. Findings flag likely issues for review; confirm with the vendor before requesting a credit.</sub>
