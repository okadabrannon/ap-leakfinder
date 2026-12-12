"""`leakfinder invoices.csv --vendors vendors.csv --po po.csv --receipts receipts.csv`"""
from __future__ import annotations

import argparse
from pathlib import Path

from . import __version__
from .engine import audit
from .report import render_excel, render_html


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="leakfinder", description="Find money leaking out of accounts payable.")
    p.add_argument("invoices", help="Paid invoices export (CSV or XLSX)")
    p.add_argument("--vendors", help="Vendor master export")
    p.add_argument("--po", help="Purchase order lines")
    p.add_argument("--receipts", help="Goods received lines")
    p.add_argument("--approval-limit", type=float, default=5000, help="Invoice approval threshold (default 5000)")
    p.add_argument("--company", default="Blue Peak Intelligence")
    p.add_argument("--out", default="reports")
    p.add_argument("--version", action="version", version=f"ap-leakfinder {__version__}")
    a = p.parse_args(argv)

    res = audit(a.invoices, a.vendors, a.po, a.receipts, a.approval_limit, a.company)
    out = Path(a.out)
    html, xlsx = render_html(res, out / "ap_leak_audit.html"), render_excel(res, out / "ap_leak_audit.xlsx")
    s = res.summary
    print(f"\n  \033[92m\033[1m▲ ap-leakfinder\033[0m v{__version__}  ·  {s['period']}\n")
    print(f"  Spend reviewed     {s['spend']:>14,.0f} USD  ({s['invoices']:,} invoices, {s['vendors']} vendors)")
    print(f"  \033[92mRecoverable        {s['recoverable']:>14,.0f} USD  ({s['recoverable_pct']:.2%} of spend)\033[0m")
    print(f"  Needs review       {s['review']:>14,.0f} USD")
    print(f"  Control flags      {s['control_flags']:>14}\n")
    for r in res.by_check.itertuples():
        print(f"  • {r.check:<36}{r.findings:>4}  {r.amount:>12,.0f} USD  [{r.severity}]")
    print(f"\n  ✓ {html}\n  ✓ {xlsx}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
