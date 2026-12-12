"""Seeded sample AP data for a mid-size distributor, with planted leaks."""
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

random.seed(7)
OUT = Path(__file__).resolve().parent.parent / "sample_data"
OUT.mkdir(exist_ok=True)

NAMES = ["Acme Industrial Supply", "Northline Packaging", "Peachtree Freight", "Summit Electrical", "Delta Fasteners",
         "Harbor Chemical", "Blue Ridge Pallets", "Keystone Safety", "Metro Janitorial", "Pinnacle Steel", "Riverbend Plastics",
         "Granite Tool & Die", "Lakeside Uniforms", "Atlas Hydraulics", "Crescent Labels", "Ironwood Lumber", "Coastal Batteries",
         "Magnolia Office", "Patriot Forklift Service", "Sterling Bearings", "Evergreen Waste", "Falcon Courier",
         "Oakmont Corrugated", "Redline Abrasives", "Silverline IT", "Titan Belting", "Union Gas & Welding", "Valley Filters",
         "Westgate Hardware", "Zenith Lighting", "Cardinal Coatings", "Horizon Staffing", "Liberty Seals", "Monarch Motors",
         "Northstar Racking", "Piedmont Paper", "Quantum Sensors", "Ridgeview HVAC", "Southern Tape", "Trident Pumps"]
vendors = [dict(vendor_id=f"V{101 + i}", name=n, address=f"{random.randint(100, 9999)} {random.choice(['Industrial', 'Commerce', 'Peachtree', 'Fulton', 'Airport'])} Blvd",
                bank_account=f"{random.randint(10**9, 10**10 - 1)}") for i, n in enumerate(NAMES)]
# Duplicate vendor record and a fictitious vendor sharing a bank account
vendors.append(dict(vendor_id="V141", name="ACME Industrial Supply Inc", address=vendors[0]["address"], bank_account=vendors[0]["bank_account"][:-1] + "9"))
vendors.append(dict(vendor_id="V142", name="Prime Logistics Svc", address="PO Box 4471", bank_account=vendors[20]["bank_account"]))

items = {v["vendor_id"]: [(f"{v['vendor_id']}-SKU{j}", round(random.uniform(4, 380), 2)) for j in range(1, 6)] for v in vendors}
start = date(2026, 1, 1)
inv, po, rec = [], [], []
iid, pon = 50001, 70001


def add(v, item, price, qty, d, num=None, po_price=None, received=None):
    global iid, pon
    p = f"PO-{pon}"
    pon += 1
    po.append(dict(po_number=p, item=item, po_qty=qty, po_unit_price=po_price or price))
    rec.append(dict(po_number=p, item=item, qty_received=qty if received is None else received))
    row = dict(invoice_id=iid, vendor_id=v["vendor_id"], vendor_name=v["name"], invoice_number=num or f"{random.randint(10000, 99999)}",
               invoice_date=d.isoformat(), amount=round(price * qty, 2), po_number=p, item=item, qty=qty, unit_price=price)
    inv.append(row)
    iid += 1
    return row


for v in vendors[:40]:
    for _ in range(random.randint(30, 85)):
        item, price = random.choice(items[v["vendor_id"]])
        add(v, item, price, random.randint(3, 120), start + timedelta(days=random.randint(0, 340)))


def dup(row, num, days):
    global iid
    r = dict(row, invoice_id=iid, invoice_number=num,
             invoice_date=(date.fromisoformat(row["invoice_date"]) + timedelta(days=days)).isoformat())
    inv.append(r)
    iid += 1


normal = [r for r in inv]
for r in random.sample(normal, 9):
    dup(r, r["invoice_number"], random.randint(4, 45))                         # exact duplicates
for r in random.sample(normal, 6):
    dup(r, f"INV-00{r['invoice_number']}", random.randint(10, 60))              # reformatted
for r in random.sample(normal, 5):
    n = r["invoice_number"]
    dup(r, n[:2] + n[3] + n[2] + n[4:], random.randint(5, 30))                  # transposed digits
acme2 = vendors[40]
for r in [x for x in normal if x["vendor_id"] == "V101"][:3]:
    global_row = dict(r, vendor_id=acme2["vendor_id"], vendor_name=acme2["name"])
    dup(global_row, r["invoice_number"], random.randint(20, 50))                # paid under duplicate vendor record
for r in random.sample(normal, 24):                                            # billed above PO price
    r["unit_price"] = round(r["unit_price"] * random.uniform(1.04, 1.14), 2)
    r["amount"] = round(r["unit_price"] * r["qty"], 2)
for r in random.sample(normal, 8):                                             # short receipts
    for x in rec:
        if x["po_number"] == r["po_number"]:
            x["qty_received"] = max(0, r["qty"] - random.randint(2, max(3, r["qty"] // 3)))
fake = vendors[41]                                                             # fictitious vendor, round amounts
for _ in range(44):
    add(fake, f"{fake['vendor_id']}-SVC", random.choice([1200, 1500, 2400, 2500, 3000, 4500, 4800, 900]), 1,
        start + timedelta(days=random.randint(0, 340)))
for v in random.sample(vendors[:40], 3):                                       # split to dodge the approval limit
    d = start + timedelta(days=random.randint(30, 300))
    for _ in range(3):
        item, _p = items[v["vendor_id"]][0]
        add(v, item, round(random.uniform(3600, 4900), 2), 1, d)

pd.DataFrame(inv).sort_values("invoice_date").to_csv(OUT / "invoices.csv", index=False)
pd.DataFrame(vendors).to_csv(OUT / "vendors.csv", index=False)
pd.DataFrame(po).to_csv(OUT / "po_lines.csv", index=False)
pd.DataFrame(rec).to_csv(OUT / "receipts.csv", index=False)
print(f"Wrote {len(inv)} invoices, {len(vendors)} vendors, {len(po)} PO lines to {OUT}")
