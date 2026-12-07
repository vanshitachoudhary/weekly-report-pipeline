"""Weekly report pipeline.
1. PULL  : read the business data (a Google Sheet published as CSV, or a local CSV).
2. CLEAN : fix types, drop duplicates and unusable rows.
3. BUILD : work out weekly numbers and the latest complete week (Monday to Sunday).
4. WRITE : refresh docs/index.html (the report), output/weekly_summary.csv and .xlsx.
Run it by hand:  python pipeline.py      Run it every week: see .github/workflows/weekly_report.yml
"""
import json, os, sys
from datetime import datetime, timezone
import pandas as pd

DATA_URL = os.environ.get("DATA_URL", "").strip()          # live source (optional)
LOCAL_FILE = os.environ.get("DATA_FILE", "data/sales.csv")  # used when DATA_URL is empty
REQUIRED = ["Order ID", "Order Date", "Customer ID", "Region", "Category", "Product Name", "Sales"]
OUT_HTML, OUT_CSV, OUT_XLSX = "docs/index.html", "output/weekly_summary.csv", "output/weekly_summary.xlsx"

def pull():
    src = DATA_URL or LOCAL_FILE
    print(f"[1/4] Pulling data from: {'DATA_URL (live source)' if DATA_URL else LOCAL_FILE}")
    df = pd.read_csv(src)           # a bad link or missing file stops the run, so the weekly job shows as failed
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing: sys.exit(f"ERROR: these columns are missing from the data: {missing}")
    return df

def clean(df):
    n0 = len(df)
    d = pd.to_datetime(df["Order Date"], format="%d/%m/%Y", errors="coerce")
    d = d.fillna(pd.to_datetime(df.loc[d.isna(), "Order Date"], errors="coerce"))   # also accept YYYY-MM-DD
    df = df.assign(**{"Order Date": d, "Sales": pd.to_numeric(df["Sales"], errors="coerce")})
    df = df.dropna(subset=["Order Date", "Sales"]).drop_duplicates()
    print(f"[2/4] Cleaned: {n0} rows in, {len(df)} rows kept ({n0 - len(df)} dropped)")
    return df

def weekly_table(df):
    ws = df["Order Date"].dt.normalize() - pd.to_timedelta(df["Order Date"].dt.weekday, unit="D")
    g = df.assign(week_start=ws).groupby("week_start").agg(sales=("Sales", "sum"), orders=("Order ID", "nunique"), customers=("Customer ID", "nunique"))
    g = g.reindex(pd.date_range(g.index.min(), g.index.max(), freq="7D"), fill_value=0)
    g.index.name = "week_start"
    g["avg_order_value"] = (g["sales"] / g["orders"].replace(0, pd.NA)).astype(float).round(2).fillna(0)
    g["sales"] = g["sales"].round(2)
    return g

def report_week(df):
    last = df["Order Date"].max().normalize()
    start = last - pd.Timedelta(days=last.weekday())
    if last.weekday() != 6: start -= pd.Timedelta(days=7)      # the newest week is not finished yet
    return start

def pct(a, b): return None if not b else round(100 * (a - b) / b, 1)

def build(df):
    wk = weekly_table(df); ws = report_week(df); prev = ws - pd.Timedelta(days=7)
    cur, pre = wk.loc[ws], wk.loc[prev] if prev in wk.index else None
    base4 = wk.loc[ws - pd.Timedelta(days=28): prev]
    in_week = df[(df["Order Date"] >= ws) & (df["Order Date"] < ws + pd.Timedelta(days=7))]
    kpis = {}
    for k in ["sales", "orders", "customers", "avg_order_value"]:
        kpis[k] = {"value": float(cur[k]), "vs_prev": pct(cur[k], pre[k]) if pre is not None else None, "vs_4wk": pct(cur[k], base4[k].mean()) if len(base4) else None}
    top = in_week.groupby("Product Name")["Sales"].sum().nlargest(5).round(2)
    reg = in_week.groupby("Region")["Sales"].sum().round(2).sort_values(ascending=False)
    cat = in_week.groupby("Category")["Sales"].sum().round(2).sort_values(ascending=False)
    trend = wk["sales"].tail(12)
    return wk, {"week_start": ws.strftime("%d %b %Y"), "week_end": (ws + pd.Timedelta(days=6)).strftime("%d %b %Y"),
        "data_through": df["Order Date"].max().strftime("%d %b %Y"), "built_at": datetime.now(timezone.utc).strftime("%d %b %Y %H:%M UTC"),
        "kpis": kpis, "top": [[k, float(v)] for k, v in top.items()], "region": [[k, float(v)] for k, v in reg.items()],
        "category": [[k, float(v)] for k, v in cat.items()], "trend": [[d.strftime("%d %b"), float(v)] for d, v in trend.items()]}

HTML = """<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Weekly Sales Report</title><style>
:root{--bg:#f6f4f0;--card:#fff;--text:#1d1d1f;--muted:#6b6b70;--line:#e3e0da;--up:#1b7f3b;--down:#b3261e}
@media (prefers-color-scheme:dark){:root{--bg:#17130f;--card:#241d17;--text:#f2ece4;--muted:#a79d90;--line:#3a3027;--up:#6fd08c;--down:#ff8a80}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font-family:system-ui,Segoe UI,Arial,sans-serif}.w{max-width:1100px;margin:auto;padding:22px 16px 40px}
h1{margin:0;font-size:24px}.s{color:var(--muted);font-size:13px;margin:4px 0 16px}.k{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-bottom:14px}
.c{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:14px}.c small{color:var(--muted);font-size:11px;text-transform:uppercase}.c b{display:block;font-size:26px;margin:4px 0}.up{color:var(--up)}.down{color:var(--down)}
.g{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:12px}.box{position:relative;height:250px}.wide{grid-column:1/-1}h2{font-size:14px;margin:0 0 8px}
table{width:100%;border-collapse:collapse;font-size:13px}td{padding:6px 4px;border-top:1px solid var(--line)}td:last-child{text-align:right}@media(max-width:760px){.g{grid-template-columns:1fr}}
</style></head><body><div class="w"><h1>Weekly Sales Report</h1><div class="s" id="s"></div><div class="k" id="k"></div>
<div class="g"><div class="c wide"><h2>Sales, last 12 weeks ($)</h2><div class="box"><canvas id="a"></canvas></div></div>
<div class="c"><h2>Top 5 products this week</h2><table id="t"></table></div><div class="c"><h2>Sales by region this week ($)</h2><div class="box"><canvas id="b"></canvas></div></div></div>
<p class="s" id="f"></p></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script><script>
const R=__DATA__,$=i=>document.getElementById(i),m=v=>"$"+Math.round(v).toLocaleString("en-US");
$("s").textContent="Week of "+R.week_start+" to "+R.week_end+" (Monday to Sunday). Data through "+R.data_through+".";
const L={sales:["Sales",m],orders:["Orders",v=>Math.round(v).toLocaleString("en-US")],customers:["Customers",v=>Math.round(v).toLocaleString("en-US")],avg_order_value:["Average order value",v=>"$"+v.toFixed(2)]};
const d=(p,t)=>p==null?"":`<span class="${p>=0?"up":"down"}">${p>=0?"+":""}${p}% ${t}</span> `;
$("k").innerHTML=Object.keys(L).map(k=>{const x=R.kpis[k];return `<div class="c"><small>${L[k][0]}</small><b>${L[k][1](x.value)}</b><div>${d(x.vs_prev,"vs last week")}</div><div>${d(x.vs_4wk,"vs 4-week avg")}</div></div>`}).join("");
$("t").innerHTML=R.top.map(r=>`<tr><td>${r[0]}</td><td>${m(r[1])}</td></tr>`).join("");
Chart.defaults.maintainAspectRatio=false;Chart.defaults.color=getComputedStyle(document.documentElement).getPropertyValue("--muted");
new Chart($("a"),{type:"line",data:{labels:R.trend.map(x=>x[0]),datasets:[{data:R.trend.map(x=>x[1]),borderColor:"#7b4a2d",backgroundColor:"#7b4a2d33",fill:true,tension:.25}]},options:{plugins:{legend:{display:false}}}});
new Chart($("b"),{type:"bar",data:{labels:R.region.map(x=>x[0]),datasets:[{data:R.region.map(x=>x[1]),backgroundColor:"#3b7a78"}]},options:{plugins:{legend:{display:false}}}});
$("f").textContent="Built automatically on "+R.built_at+". Source: sales data pulled by pipeline.py.";
</script></body></html>"""

def write(wk, rep):
    for p in (OUT_HTML, OUT_CSV): os.makedirs(os.path.dirname(p), exist_ok=True)
    open(OUT_HTML, "w", encoding="utf-8").write(HTML.replace("__DATA__", json.dumps(rep)))
    wk.reset_index().to_csv(OUT_CSV, index=False); wk.reset_index().to_excel(OUT_XLSX, index=False, sheet_name="Weekly summary")
    print(f"[4/4] Wrote {OUT_HTML}, {OUT_CSV}, {OUT_XLSX}")

if __name__ == "__main__":
    data = clean(pull()); wk, rep = build(data)
    print(f"[3/4] Report week: {rep['week_start']} to {rep['week_end']} | sales ${rep['kpis']['sales']['value']:,.0f} ({rep['kpis']['sales']['vs_prev']}% vs last week)")
    write(wk, rep)
