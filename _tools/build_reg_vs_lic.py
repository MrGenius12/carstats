"""
CarStats.ie | Registered vs taxed (/registrations-vs-licensing/)

New private cars registered (SIMI) against new private cars licensed for the first time (CSO),
for the market each year since 2010 and for each make. The gap is an upper bound on cars
registered but not put on the road that year, mostly dealer pre-registration; timing and the
way the two sources classify some vehicles also play a part. Full years only.
    python _tools/build_reg_vs_lic.py
"""

import glob
import json
import os
import re
import sys
from html import escape

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "_tools"))
from build_commercial import PAGE_CSS, TEMPLATE  # noqa: E402
import static_figures as sf  # noqa: E402

PATH = "/registrations-vs-licensing/"
DATA = os.path.join(BASE, "site-assets", "data")
MIN_CARS = 1000          # makes with at least this many registrations in the latest full year
AVG_YEARS = 5            # average gap over the last N full years


def load(n):
    return json.load(open(os.path.join(DATA, n), encoding="utf-8"))


def norm(n):
    return n.lower().replace("-", " ").strip()


def collect():
    lic, new = load("licensing.json"), load("new_cars.json")
    cars = next(c for c in lic["classes"] if c["id"] == "cars")
    years = [str(y) for y in lic["years"] if any(r[0] == f"{y}-12" for r in new["monthly"])]
    idx = {str(y): i for i, y in enumerate(lic["years"])}
    market = []
    for y in years:
        s = sum(sum(r[1:]) for r in new["monthly"] if r[0][:4] == y)
        c = cars["total"]["new"][idx[y]]
        market.append((y, s, c))
    simi, slug = {}, {}
    for f in glob.glob(os.path.join(DATA, "makes", "*.json")):
        d = json.load(open(f, encoding="utf-8"))
        slug[d["name"]] = os.path.basename(f)[:-5]
        for r in d["segs"].get("new", {}).get("monthly", []):
            simi.setdefault(r[0][:4], {}).setdefault(d["name"], 0)
            simi[r[0][:4]][d["name"]] += sum(r[1:])
    cso = {y: {norm(k): v for k, v in cars["makes"]["new"].get(y, [])} for y in years}
    last = years[-1]
    avg_years = years[-AVG_YEARS:]
    makes = []
    for name, v in simi.get(last, {}).items():
        cv = cso[last].get(norm(name))
        if v < MIN_CARS or cv is None:
            continue
        # only years where both sources list the make (the CSO counted Cupra under Seat at first, for example)
        ok = [yy for yy in avg_years if simi.get(yy, {}).get(name, 0) and cso[yy].get(norm(name), 0)]
        s_sum = sum(simi[yy][name] for yy in ok) if len(ok) >= 3 else 0
        c_sum = sum(cso[yy][norm(name)] for yy in ok) if len(ok) >= 3 else 0
        makes.append({"name": name, "slug": slug[name], "s": v, "c": cv, "gap": v - cv, "pct": (v - cv) / v * 100,
                      "avg": (s_sum - c_sum) / s_sum * 100 if s_sum and c_sum else None})
    makes.sort(key=lambda m: -m["pct"])
    missing = sorted(n for n, v in simi.get(last, {}).items() if v >= MIN_CARS and cso[last].get(norm(n)) is None)
    return market, makes, last, avg_years, missing


CSS = """
  .rl-wrap { max-width: 1000px; }
  .rl-wrap p, .rl-wrap li { font-size: 15px; line-height: 1.65; color: #c9d1d9; }
  .rl-wrap a { color: #4f8cff; }
  .rl-kpis { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 10px; margin: 0 0 14px; }
  .rl-k { background: #161b22; border: 1px solid #2a2f38; border-radius: 12px; padding: 14px 16px; }
  .rl-k .l { font-size: 12px; color: #8b949e; }
  .rl-k .v { font-size: 28px; font-weight: 700; color: #e8eaed; margin-top: 4px; }
  .rl-k .s { font-size: 13px; color: #8b949e; margin-top: 2px; }
  .rl-tbl td.num, .rl-tbl th.num { text-align: right; white-space: nowrap; }
  .rl-tbl td a { color: #c9d1d9; text-decoration: none; border-bottom: 1px dotted #444c56; }
  .rl-bar { display: inline-block; height: 8px; border-radius: 4px; background: #d28e05; vertical-align: middle; margin-left: 6px; }
  .rl-bar.neg { background: #338ced; }
  .rl-note { font-size: 13px; color: #8b949e; }
  @media (max-width: 700px) { .rl-kpis { grid-template-columns: 1fr 1fr; } .rl-k .v { font-size: 22px; } .rl-hide, .rl-bar { display: none; }
    .rl-tbl td, .rl-tbl th { font-size: 13px; padding-left: 4px; padding-right: 4px; } }
"""


def build():
    market, makes, last, avg_years, missing = collect()
    y, s, c = market[-1]
    gaps = [(m[1] - m[2]) / m[1] * 100 for m in market]
    lo, hi = min(gaps), max(gaps)
    total_gap = sum(m[1] - m[2] for m in market)
    mx = max(abs(m["pct"]) for m in makes) or 1
    for m in makes:
        m["avg_s"] = "" if m["avg"] is None else f'{m["avg"]:.1f}%'
    rows = "".join(
        f'<tr><td><a href="/make/{m["slug"]}/">{escape(m["name"])}</a></td><td class="num">{sf.fmt(m["s"])}</td>'
        f'<td class="num">{sf.fmt(m["c"])}</td><td class="num rl-hide">{sf.fmt(m["gap"])}</td>'
        f'<td class="num">{m["pct"]:.1f}%<span class="rl-bar{" neg" if m["pct"] < 0 else ""}" style="width:{abs(m["pct"]) / mx * 46:.0f}px"></span></td>'
        f'<td class="num rl-hide">{m["avg_s"]}</td></tr>' for m in makes)
    above = [m["name"] for m in makes[:3]]
    below = [m["name"] for m in makes if m["pct"] < 0]
    chart = {"years": [m[0] for m in market], "simi": [m[1] for m in market], "cso": [m[2] for m in market],
             "gap": [round(g, 2) for g in gaps]}
    lead_text = (f"In {y}, {sf.fmt(s)} new cars were registered in Ireland but {sf.fmt(c)} were taxed for the first time: "
                 f"{sf.fmt(s - c)} fewer ({(s - c) / s * 100:.1f}%).")
    body = f"""
<div class="cv-wrap rl-wrap">
  <div class="rl-kpis">
    <div class="rl-k"><div class="l">Registered in {y} (SIMI)</div><div class="v">{sf.fmt(s)}</div><div class="s">new private cars</div></div>
    <div class="rl-k"><div class="l">Taxed for the first time (CSO)</div><div class="v">{sf.fmt(c)}</div><div class="s">new private cars</div></div>
    <div class="rl-k"><div class="l">Registered, not taxed that year</div><div class="v">{sf.fmt(s - c)}</div><div class="s">{(s - c) / s * 100:.1f}% of registrations</div></div>
  </div>

  <div class="cv-card wide">
    <h2>The gap every year since {market[0][0]}</h2>
    <p class="sub">New private cars: registered (SIMI) minus taxed for the first time (CSO), as a share of registrations</p>
    <div class="cv-chart" id="ch-gap" style="height:320px"></div>
    <p>Every year since {market[0][0]}, between {lo:.1f}% and {hi:.1f}% of new cars registered in Ireland were not taxed for the first time in the same year, about {sf.fmt(int(round(total_gap / len(market), -2)))} cars a year. Because so few cars are registered in December, the gap is not just cars registered at the end of one year and taxed early the next.</p>
  </div>

  <div class="cv-card wide">
    <h2>By make, {last}</h2>
    <p class="sub">Makes with at least {sf.fmt(MIN_CARS)} new cars registered in {last}. Average over {avg_years[0]} to {avg_years[-1]} for a steadier view</p>
    <div style="overflow-x:auto"><table class="cv-table rl-tbl">
      <tr><th>Make</th><th class="num">Registered (SIMI)</th><th class="num">Taxed (CSO)</th><th class="num rl-hide">Difference</th><th class="num">Gap</th><th class="num rl-hide">Gap {avg_years[0]}–{avg_years[-1][2:]}</th></tr>
      {rows}
    </table></div>
    <p>The gap was widest for {", ".join(above[:-1])} and {above[-1]}{f". {', '.join(below[:-1]) + ' and ' + below[-1] if len(below) > 1 else below[0] if below else ''} had more cars taxed than registered, which can happen when cars registered late in the previous year are taxed in this one, or when the two sources classify a model differently" if below else ""}.</p>
    <p class="rl-note">{"Not shown, because the CSO groups them under other makes: " + ", ".join(missing) + ". " if missing else ""}Small differences between the sources are normal.</p>
  </div>

  <div class="cv-card wide">
    <h2>What the gap means, and what it does not</h2>
    <ul>
      <li><b>Mostly pre-registration.</b> Dealers and importers register some new cars themselves to reach targets. Until a buyer takes the car, it usually is not taxed. See <a href="/about-the-data/">about the data</a>.</li>
      <li><b>Not all of it.</b> Some registered cars are taxed only the next year, some are classified differently by the two sources, and a few may leave the country before being taxed.</li>
      <li><b>Not a verdict on any make.</b> A larger gap can also come from fleet, rental and demonstrator cars that are registered and taxed at different times. Use it as a signal, and look at several years before drawing conclusions.</li>
    </ul>
    <p class="rl-note">Sources: SIMI registration statistics and CSO vehicles licensed for the first time (new private cars, full years). Calculated by CarStats.ie.</p>
  </div>
</div>
"""
    js = """
<script src="/site-assets/js/echarts-5.5.1.min.js"></script>
<script>
(function () {
  var D = __DATA__;
  var el = document.getElementById('ch-gap'); if (!el || !window.echarts) return;
  var c = echarts.init(el, null, { renderer: 'canvas' });
  c.setOption({
    textStyle: { fontFamily: getComputedStyle(document.body).fontFamily },
    grid: { left: 40, right: 12, top: 20, bottom: 28 },
    tooltip: { trigger: 'axis', confine: true, backgroundColor: '#161b22', borderColor: '#2a2f38', textStyle: { color: '#e8eaed' },
      formatter: function (p) { var i = p[0].dataIndex; return '<b>' + D.years[i] + '</b><br>Registered: ' + D.simi[i].toLocaleString('en-IE')
        + '<br>Taxed: ' + D.cso[i].toLocaleString('en-IE') + '<br>Gap: ' + (D.simi[i] - D.cso[i]).toLocaleString('en-IE') + ' (' + D.gap[i].toFixed(1) + '%)'; } },
    xAxis: { type: 'category', data: D.years.map(function (y) { return "'" + y.slice(2); }), axisLine: { lineStyle: { color: '#232a33' } }, axisLabel: { color: '#8b949e' }, axisTick: { show: false } },
    yAxis: { type: 'value', axisLabel: { color: '#8b949e', formatter: '{value}%' }, splitLine: { lineStyle: { color: '#232a33' } } },
    series: [{ type: 'bar', data: D.gap, barWidth: '58%', itemStyle: { color: '#d28e05', borderRadius: [4, 4, 0, 0] },
      label: { show: true, position: 'top', color: '#c9d1d9', fontSize: 11, formatter: function (p) { return p.value.toFixed(1); } } }]
  });
  window.addEventListener('resize', function () { c.resize(); });
})();
</script>
""".replace("__DATA__", json.dumps(chart))

    s0 = open(TEMPLATE, encoding="utf-8").read()
    title = f"Registered but Not on the Road: Irish New Car Registrations vs Licensing by Make | CarStats.ie"
    h1 = "Registered vs taxed"
    desc = (lead_text + " Every year since 2010, and by make: how many new cars are registered but not taxed, mostly dealer pre-registration.")
    url = "https://carstats.ie" + PATH
    s0 = re.sub(r"<title>.*?</title>", f"<title>{escape(title)}</title>", s0, count=1)
    s0 = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\2", s0, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s0 = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(desc) + m.group(2), s0, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s0 = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(title) + m.group(2), s0, count=1)
    s0 = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\2", s0, count=1)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": "https://carstats.ie/"},
        {"@type": "ListItem", "position": 2, "name": "Registered vs taxed", "item": url}]}
    s0 = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
                lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s0, count=1, flags=re.S)
    ds = {"@context": "https://schema.org", "@type": "Dataset", "name": "Irish new car registrations vs first licensing by make",
          "description": desc, "url": url, "creator": {"@type": "Organization", "name": "CarStats.ie"},
          "temporalCoverage": f"{market[0][0]}/{market[-1][0]}", "spatialCoverage": "Ireland",
          "license": "https://carstats.ie/about/#using-the-figures"}
    s0 = s0.replace("</head>", '<script type="application/ld+json">' + json.dumps(ds) + "</script>\n</head>", 1)
    s0 = s0.replace("</style>", PAGE_CSS + sf.CSS + CSS + "</style>", 1)
    s0 = re.sub(r'<div class="breadcrumb">.*?</div>', '<div class="breadcrumb"><a href="/">CarStats.ie</a> / Registered vs taxed</div>', s0, count=1, flags=re.S)
    lead = escape(lead_text) + ' The difference is mostly cars registered by dealers before they are sold. <a href="/about-the-data/" style="color:#4f8cff;text-decoration:none">About the data</a>'
    s0 = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)', lambda m: m.group(1) + h1 + m.group(2) + lead + m.group(3), s0, count=1, flags=re.S)
    s0 = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', '', s0)
    start = s0.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s0.index('<section class="feedback-section">')
    s0 = s0[:start] + body + "\n  " + sf.SOURCE_SIMI + "\n\n  " + s0[end:]
    s0 = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>", "", s0, count=1, flags=re.S)
    s0 = s0.replace("</body>", js + "</body>", 1)
    out = os.path.join(BASE, PATH.strip("/"), "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\n").write(s0)
    print("built", PATH, lead_text, "| makes", len(makes), "| missing", missing)


if __name__ == "__main__":
    build()
