"""Interactive HTML report and formatted Excel workbook."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.formatting.rule import DataBarRule
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.table import Table, TableStyleInfo

from .engine import AuditResult

SEV_COLORS = {"Recoverable": "#34d399", "Review": "#fbbf24", "Control": "#a78bfa"}


def render_html(res: AuditResult, path) -> Path:
    data = {
        "company": res.company, "generated": datetime.now().strftime("%b %d, %Y"),
        "summary": res.summary, "colors": SEV_COLORS,
        "checks": json.loads(res.by_check.to_json(orient="records")),
        "vendors": json.loads(res.by_vendor.to_json(orient="records")),
        "rows": json.loads(res.findings.to_json(orient="records")),
    }
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(TEMPLATE.replace("__DATA__", json.dumps(data)), encoding="utf-8")
    return path


def render_excel(res: AuditResult, path) -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Summary"
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["B"].width, ws.column_dimensions["C"].width = 34, 20
    ws["B2"], ws["B3"] = res.company.upper(), "Accounts Payable Leak Audit"
    ws["B2"].font, ws["B3"].font = Font(bold=True, color="10B981", size=10), Font(bold=True, size=20, color="0B1226")
    s = res.summary
    rows = [("Period", s["period"], None), ("Invoices reviewed", s["invoices"], "#,##0"), ("Vendors", s["vendors"], "#,##0"),
            ("Spend reviewed", s["spend"], '"$"#,##0'), ("Recoverable", s["recoverable"], '"$"#,##0'),
            ("Recoverable % of spend", s["recoverable_pct"], "0.00%"), ("Needs review", s["review"], '"$"#,##0'),
            ("Control flags", s["control_flags"], "#,##0")]
    for i, (k, v, fmt) in enumerate(rows, 5):
        ws.cell(row=i, column=2, value=k)
        c = ws.cell(row=i, column=3, value=v)
        c.font, c.alignment = Font(bold=True, size=12), Alignment(horizontal="right")
        if fmt:
            c.number_format = fmt
    for name, df, widths in [("Findings", res.findings, {"evidence": 90, "vendor": 34, "check": 32, "invoices": 22}),
                             ("By Check", res.by_check, {"check": 34}), ("By Vendor", res.by_vendor, {"vendor": 40})]:
        w = wb.create_sheet(name)
        w.sheet_view.showGridLines = False
        cols = list(df.columns)
        for j, h in enumerate(cols, 1):
            c = w.cell(row=1, column=j, value=h.replace("_", " ").title())
            c.font, c.fill = Font(bold=True, color="FFFFFF"), PatternFill("solid", fgColor="0B1226")
            w.column_dimensions[get_column_letter(j)].width = widths.get(h, 14)
        for i, row in enumerate(df.itertuples(index=False), 2):
            for j, v in enumerate(row, 1):
                c = w.cell(row=i, column=j, value=v)
                if cols[j - 1] == "amount":
                    c.number_format = '"$"#,##0.00'
        if len(df):
            w.add_table(Table(displayName=name.replace(" ", ""), ref=f"A1:{get_column_letter(len(cols))}{len(df) + 1}",
                              tableStyleInfo=TableStyleInfo(name="TableStyleMedium2", showRowStripes=True)))
            col = get_column_letter(cols.index("amount") + 1)
            w.conditional_formatting.add(f"{col}2:{col}{len(df) + 1}", DataBarRule(start_type="num", start_value=0, end_type="max", color="34D399"))
        w.freeze_panes = "A2"
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>AP Leak Audit</title><style>
:root{--bg:#060a14;--p:rgba(255,255,255,.035);--l:rgba(255,255,255,.08);--t:#e8edf7;--m:#8b97b3;--f:#5b6684;--g:#34d399;--a:#fbbf24;--v:#a78bfa}
*{box-sizing:border-box;margin:0;padding:0}body{font:14px/1.5 "Segoe UI",Inter,system-ui,sans-serif;color:var(--t);min-height:100vh;
background:radial-gradient(1100px 560px at 90% -10%,rgba(16,185,129,.2),transparent 60%),radial-gradient(900px 500px at -10% 15%,rgba(251,191,36,.1),transparent 60%),var(--bg)}
.w{max-width:1280px;margin:0 auto;padding:36px 28px 56px}.num{font-variant-numeric:tabular-nums}
header{display:flex;justify-content:space-between;align-items:flex-end;flex-wrap:wrap;gap:16px;margin-bottom:26px}
.brand{display:flex;gap:14px;align-items:center}.logo{width:46px;height:46px;border-radius:14px;display:grid;place-items:center;background:linear-gradient(135deg,rgba(52,211,153,.2),rgba(251,191,36,.18));border:1px solid var(--l)}
.ey{font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:var(--g);font-weight:600}h1{font-size:28px;letter-spacing:-.02em}
.chip{font-size:12px;color:var(--m);padding:6px 11px;border-radius:99px;background:var(--p);border:1px solid var(--l)}.chip b{color:var(--t)}
.card{background:var(--p);border:1px solid var(--l);border-radius:18px;padding:20px;position:relative;overflow:hidden}
.card h2{font-size:13px;color:var(--m);font-weight:600;margin-bottom:14px;display:flex;justify-content:space-between}
.g{display:grid;gap:16px}.k{grid-template-columns:repeat(6,1fr);margin-bottom:16px}.k .lb{font-size:11px;color:var(--m);text-transform:uppercase;letter-spacing:.08em}
.k .v{font-size:26px;font-weight:700;margin-top:6px;letter-spacing:-.02em}.k .s{font-size:12px;color:var(--f)}
.hero{grid-template-columns:1.1fr 1.4fr 1fr;margin-bottom:16px}.big{font-size:54px;font-weight:800;letter-spacing:-.03em;color:var(--g);text-shadow:0 0 40px rgba(52,211,153,.35)}
.bar{display:grid;grid-template-columns:230px 1fr 100px;gap:12px;align-items:center;padding:7px 0;font-size:13px}
.tr{height:10px;border-radius:9px;background:rgba(255,255,255,.05);overflow:hidden}.fl{height:100%;width:0;border-radius:9px;transition:width 1.1s cubic-bezier(.2,.8,.2,1)}
.dot{width:8px;height:8px;border-radius:50%;display:inline-block;margin-right:8px}.r{text-align:right}
.tb{display:flex;gap:10px;flex-wrap:wrap;margin-bottom:14px}.q{flex:1;min-width:220px;background:rgba(0,0,0,.25);border:1px solid var(--l);border-radius:12px;padding:10px 14px;color:var(--t);font:inherit;outline:none}
.ft{cursor:pointer;font-size:12px;padding:6px 11px;border-radius:99px;border:1px solid var(--l);background:var(--p);color:var(--m)}.ft.on{color:var(--t);border-color:rgba(255,255,255,.25)}
.tw{overflow:auto;max-height:640px;border:1px solid var(--l);border-radius:12px}table{width:100%;border-collapse:collapse;font-size:13px}
th{position:sticky;top:0;background:#0c1222;text-align:left;color:var(--m);font-size:11.5px;text-transform:uppercase;letter-spacing:.06em;padding:11px 12px;border-bottom:1px solid var(--l)}
td{padding:11px 12px;border-bottom:1px solid rgba(255,255,255,.045);vertical-align:top}tr:hover td{background:rgba(255,255,255,.03)}
.tag{font-size:11.5px;padding:3px 9px;border-radius:99px;border:1px solid;white-space:nowrap}.ev{color:var(--m);font-size:12px;max-width:420px}
.inv{font-family:ui-monospace,Menlo,monospace;font-size:12px;color:#c7d2fe}footer{margin-top:26px;color:var(--f);font-size:12px;display:flex;justify-content:space-between}
.fade{opacity:0;transform:translateY(8px);animation:in .6s ease forwards}@keyframes in{to{opacity:1;transform:none}}
@media(max-width:1100px){.k{grid-template-columns:repeat(3,1fr)}.hero{grid-template-columns:1fr}}@media(max-width:640px){.k{grid-template-columns:repeat(2,1fr)}.bar{grid-template-columns:140px 1fr 80px}}
</style></head><body><div class="w">
<header class="fade"><div class="brand"><div class="logo"><svg width="26" height="26" viewBox="0 0 26 26"><defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="#34d399"/><stop offset="1" stop-color="#fbbf24"/></linearGradient></defs><path d="M2 21 L9.5 8.5 L13.5 14 L16.5 9.5 L24 21 Z" fill="url(#lg)"/></svg></div>
<div><div class="ey" id="co"></div><h1>Accounts Payable Leak Audit</h1></div></div><div style="display:flex;gap:8px;flex-wrap:wrap" id="meta"></div></header>
<section class="g k" id="kpis"></section>
<section class="g hero">
<div class="card fade"><h2>Money you can recover</h2><div class="big num" id="big"></div><div style="color:var(--m);margin-top:4px" id="bigsub"></div>
<div style="margin-top:14px;font-size:12.5px;color:var(--m)">Duplicate payments, overbilling against purchase orders and charges for goods that never arrived, each with the invoice IDs and evidence a vendor needs to issue a credit.</div>
<h2 style="margin-top:22px">Control risks <span style="color:var(--f);font-weight:400">spend exposed</span></h2><div id="ctrl"></div></div>
<div class="card fade"><h2>Where the money is leaking <span style="color:var(--f);font-weight:400">recoverable + review $</span></h2><div id="checks"></div></div>
<div class="card fade"><h2>Top vendors to call <span style="color:var(--f);font-weight:400">recoverable $</span></h2><div id="vendors"></div></div></section>
<section class="card fade"><h2>Findings <span id="cnt" style="color:var(--f);font-weight:400"></span></h2>
<div class="tb"><input class="q" id="q" placeholder="Search vendor, invoice or evidence…"><div id="fil" style="display:flex;gap:6px;flex-wrap:wrap"></div></div>
<div class="tw"><table><thead><tr><th>Type</th><th>Check</th><th>Vendor</th><th class="r">Amount</th><th>Invoices</th><th>Evidence</th></tr></thead><tbody id="rows"></tbody></table></div></section>
<footer><span>Generated by <b>ap-leakfinder</b> · Blue Peak Intelligence</span><span id="gen"></span></footer></div>
<script>
const D=__DATA__,S=D.summary,C=D.colors,$=i=>document.getElementById(i);
const money=(v,d=0)=>v.toLocaleString(undefined,{style:'currency',currency:'USD',maximumFractionDigits:d});
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const rgba=(h,a)=>{const n=parseInt(h.slice(1),16);return `rgba(${n>>16},${n>>8&255},${n&255},${a})`};
$('co').textContent=D.company;$('gen').textContent=D.generated;
$('meta').innerHTML=[['Period',S.period],['Invoices',S.invoices.toLocaleString()],['Vendors',S.vendors]].map(([k,v])=>`<span class="chip">${k} <b>${esc(v)}</b></span>`).join('');
$('kpis').innerHTML=[['Spend reviewed',money(S.spend),`${S.invoices.toLocaleString()} invoices`,''],['Recoverable',money(S.recoverable),`${S.recoverable_findings} findings`,'color:var(--g)'],
['% of spend',(S.recoverable_pct*100).toFixed(2)+'%','leaked to vendors','color:var(--g)'],['Needs review',money(S.review),'possible duplicates','color:var(--a)'],
['Control flags',S.control_flags,'fraud and process risks','color:var(--v)'],['Total findings',S.findings,'ranked by dollars','']]
.map(([l,v,s,st],i)=>`<div class="card fade" style="animation-delay:${i*.05}s"><div class="lb">${l}</div><div class="v num" style="${st}">${v}</div><div class="s">${s}</div></div>`).join('');
(function(){let t0=null;const tgt=S.recoverable;function step(ts){t0??=ts;const p=Math.min(1,(ts-t0)/1400),e=1-Math.pow(1-p,3);$('big').textContent=money(tgt*e);if(p<1)requestAnimationFrame(step)}requestAnimationFrame(step);
$('bigsub').textContent=`${(S.recoverable_pct*100).toFixed(2)}% of ${money(S.spend)} in spend`;})();
const money_checks=D.checks.filter(c=>c.severity!=='Control'),mx=Math.max(...money_checks.map(c=>c.amount),1);
$('ctrl').innerHTML=D.checks.filter(c=>c.severity==='Control').map(c=>`<div style="display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px solid rgba(255,255,255,.05);font-size:13px"><span><span class="dot" style="background:${C.Control}"></span>${esc(c.check)} <span style="color:var(--f)">×${c.findings}</span></span><span class="num" style="color:var(--m)">${c.amount?money(c.amount):'—'}</span></div>`).join('')||'<div style="color:var(--f)">None found</div>';
$('checks').innerHTML=money_checks.map(c=>`<div class="bar"><div><span class="dot" style="background:${C[c.severity]}"></span>${esc(c.check)}</div><div class="tr"><div class="fl" data-w="${c.amount/mx*100}" style="background:${C[c.severity]}"></div></div><div class="r num">${money(c.amount)}<div style="font-size:11px;color:var(--f)">${c.findings} found</div></div></div>`).join('');
const vm=Math.max(...D.vendors.map(v=>v.amount),1);
$('vendors').innerHTML=D.vendors.slice(0,12).map(v=>`<div class="bar" style="grid-template-columns:1fr 80px 90px"><div style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(v.vendor)}</div><div class="tr"><div class="fl" data-w="${v.amount/vm*100}" style="background:var(--g)"></div></div><div class="r num">${money(v.amount)}</div></div>`).join('');
setTimeout(()=>document.querySelectorAll('.fl').forEach(f=>f.style.width=f.dataset.w+'%'),250);
let act=new Set(),q='';$('fil').innerHTML=Object.keys(C).map(s=>`<span class="ft" data-s="${s}"><span class="dot" style="background:${C[s]}"></span>${s}</span>`).join('');
$('fil').onclick=e=>{const f=e.target.closest('.ft');if(!f)return;act.has(f.dataset.s)?act.delete(f.dataset.s):act.add(f.dataset.s);f.classList.toggle('on');draw()};
$('q').oninput=e=>{q=e.target.value.toLowerCase();draw()};
function draw(){const r=D.rows.filter(x=>(!act.size||act.has(x.severity))&&(!q||[x.vendor,x.invoices,x.evidence,x.check].join(' ').toLowerCase().includes(q)));
$('cnt').textContent=`${r.length} of ${D.rows.length}`;
$('rows').innerHTML=r.map(x=>{const c=C[x.severity];return `<tr><td><span class="tag" style="color:${c};border-color:${rgba(c,.35)};background:${rgba(c,.08)}">${x.severity}</span></td><td>${esc(x.check)}</td><td>${esc(x.vendor)}</td><td class="r num" style="font-weight:600;${x.severity==='Recoverable'?'color:var(--g)':''}">${money(x.amount,2)}</td><td class="inv">${esc(x.invoices)}</td><td class="ev">${esc(x.evidence)}</td></tr>`}).join('')}
draw();
</script></body></html>"""
