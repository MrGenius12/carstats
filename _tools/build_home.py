"""
CarStats.ie | Homepage overview (native charts, no Looker Studio)

Builds the market overview on the homepage from the JSON files that
build_passenger.py and build_commercial.py write: one card per section
(new cars, used imports, commercial vehicles), registrations by month for
the last 24 months, the electric share by month and a summary in words.
Every number on the cards and in the summary is in the HTML.

Run after build_commercial.py and build_passenger.py:
    python _tools/build_home.py
"""

import os
import re
import sys
import json
from html import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_commercial import PAGE_CSS  # noqa: E402
import static_figures as sf  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "site-assets", "data")
HOME = os.path.join(BASE, "index.html")
START, END = "<!-- home:start -->", "<!-- home:end -->"
COLOURS = {"new": "#338ced", "used": "#e76624", "commercial": "#d28e05", "electric": "#00a888", "licensing": "#9d7bea", "explore": "#2F6FED", "models": "#e24d8b", "places": "#6e7681"}
LEAD = ("New cars, used imports, electric cars, vans, trucks, buses and every other vehicle type registered in Ireland, "
        "by make, model, fuel type and county. Updated every month.")

HOME_CSS = """
  /* home overview */
  .hm-cards { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 12px; }
  @media (max-width: 1200px) { .hm-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .hm-card { display: flex; flex-direction: column; gap: 4px; background: #161b22; border: 1px solid #2a2f38; border-top: 3px solid var(--c); border-radius: 12px; padding: 16px 18px; color: inherit; text-decoration: none; transition: border-color .15s, transform .15s; }
  .hm-card:hover { border-color: #444c56; border-top-color: var(--c); transform: translateY(-2px); }
  .hm-label { font-size: 13px; font-weight: 600; color: #e8eaed; }
  .hm-period { font-size: 12px; color: #8b949e; }
  .hm-v { font-size: 30px; font-weight: 600; color: #e8eaed; margin-top: 4px; font-variant-numeric: tabular-nums; }
  .hm-d { font-size: 13px; color: #8b949e; } .hm-d.up { color: #3fb950; } .hm-d.down { color: #f85149; }
  .hm-meta { font-size: 13px; color: #c9d1d9; margin-top: 6px; line-height: 1.5; }
  .hm-go { font-size: 13px; color: #4f8cff; margin-top: auto; padding-top: 8px; }
  .hm-note { font-size: 13px; color: #8b949e; margin: 0 0 12px; }
  .hm-month { font-size: 12px; color: #8b949e; margin-top: 2px; }
  .mv-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 18px; margin: 8px 0 10px; }
  .mv-col h3 { font-size: 13px; font-weight: 600; color: #e8eaed; margin: 0; }
  .mv-note { font-size: 12px; color: #8b949e; margin: 2px 0 8px; }
  .mv-col ul { list-style: none; margin: 0; padding: 0; }
  .mv-col li { display: grid; grid-template-columns: 1fr auto 82px; gap: 8px; align-items: baseline; padding: 6px 0; border-bottom: 1px solid #1f242c; font-size: 13px; font-variant-numeric: tabular-nums; }
  .mv-n a { color: #c9d1d9; text-decoration: none; border-bottom: 1px dotted #444c56; }
  .mv-n a:hover { color: #fff; }
  .mv-v { color: #8b949e; }
  .mv-col .hm-d { text-align: right; }
  @media (max-width: 900px) { .mv-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  @media (max-width: 560px) { .mv-grid { grid-template-columns: minmax(0, 1fr); } }
  .hm-month b { color: #c9d1d9; font-weight: 600; }
  .hm-img { display: block; width: 100%; height: 150px; object-fit: cover; object-position: top; border-radius: 8px; border: 1px solid #232a33; margin: 6px 0 2px; }
  @media (max-width: 900px) { .hm-cards { grid-template-columns: minmax(0, 1fr); } }
"""


def load(name):
    return json.load(open(os.path.join(DATA, name), encoding="utf-8"))


def combine_commercial(c):
    """Monthly rows summed over vans, trucks and buses."""
    acc = {}
    for S in c["segments"]:
        if S["id"].endswith("_used"):        # new vehicles only, as on the card and in the chart
            continue
        for r in S["monthly"]:
            row = acc.setdefault(r[0], [0] * (len(r) - 1))
            for i, v in enumerate(r[1:]):
                row[i] += v
    return [[ym] + acc[ym] for ym in sorted(acc)]


def month_line(rows):
    """'Nov 2026: 9,123 (▲ 4.1% vs Nov 2025)' from monthly rows [ym, n1, n2, ...]."""
    by = {r[0]: sf.total_row(r) for r in rows}
    ym = max(by)
    cur, prev = by[ym], by.get(f"{int(ym[:4]) - 1}{ym[4:]}")
    lab = sf.SHORT[int(ym[5:]) - 1]
    d = ""
    if prev:
        ch = (cur - prev) / prev * 100
        d = f' <span class="hm-d {"up" if ch >= 0 else "down"}">{"▲" if ch >= 0 else "▼"} {abs(ch):.1f}% vs {lab} {int(ym[:4]) - 1}</span>'
    return f'<span class="hm-month">{lab} {ym[:4]}: <b>{sf.fmt(cur)}</b>{d}</span>'


def card(key, label, href, f, lines, rows=None):
    d = ""
    if f["change"] is not None:
        up = f["change"] >= 0
        d = (f'<span class="hm-d {"up" if up else "down"}">{"▲" if up else "▼"} {abs(f["change"]):.1f}% vs '
             f'{"same months " if f["last_m"] != 12 else ""}{f["year"] - 1}</span>')
    meta = "<br>".join(lines)
    return (f'<a class="hm-card" href="{href}" style="--c:{COLOURS[key]}"><span class="hm-label">{label}</span>'
            f'<span class="hm-period">{sf.period_short(f["year"], f["last_m"])}</span>'
            f'<span class="hm-v">{sf.fmt(f["cur"])}</span>{d}{month_line(rows) if rows else ""}<span class="hm-meta">{meta}</span>'
            f'<span class="hm-go">Open {label.lower()} →</span></a>')


def extra_cards():
    """Electric, Vehicle licensing (CSO) and Explore cards."""
    out = []
    el = json.load(open(os.path.join(DATA, "electric.json"), encoding="utf-8")) if os.path.exists(os.path.join(DATA, "electric.json")) else None
    if el:
        y = el["years"][-1]
        th = el["new"]["through"][y]
        lm = int(th[5:])
        rows = [r for r in el["new_m"] if r[0][:4] == y]
        prev = [r for r in el["new_m"] if r[0][:4] == str(int(y) - 1) and int(r[0][5:]) <= lm]
        e, t, ep = sum(r[2] for r in rows), sum(r[1] for r in rows), sum(r[2] for r in prev)
        ch = (e - ep) / ep * 100 if ep else 0
        ue = sum(r[2] for r in el["used_m"] if r[0][:4] == y)
        top = el["new"]["makes"][y][0][0] if el["new"]["makes"].get(y) else "–"
        out.append(f'<a class="hm-card" href="/electric/" style="--c:{COLOURS["electric"]}"><span class="hm-label">Electric cars</span>'
                   f'<span class="hm-period">{sf.period_short(int(y), lm)}, new</span><span class="hm-v">{sf.fmt(e)}</span>'
                   f'<span class="hm-d {"up" if ch >= 0 else "down"}">{"▲" if ch >= 0 else "▼"} {abs(ch):.1f}% vs same months {int(y) - 1}</span>'
                   f'<span class="hm-meta">Electric share {e / t * 100:.1f}% of new cars<br>Used electric imports {sf.fmt(ue)}<br>Top electric make {escape(sf.nice(top))}</span>'
                   f'<span class="hm-go">Open the electric cars dashboard →</span></a>')
    lp = os.path.join(DATA, "licensing.json")
    if os.path.exists(lp):
        L = json.load(open(lp, encoding="utf-8"))
        i = len(L["years"]) - 1
        y = L["years"][i]
        tot = sum(c["total"]["all"][i] for c in L["classes"])
        prev = sum(c["total"]["all"][i - 1] for c in L["classes"])
        ch = (tot - prev) / prev * 100
        k = {c["id"]: c["total"]["all"][i] for c in L["classes"]}
        out.append(f'<a class="hm-card" href="/licensing/" style="--c:{COLOURS["licensing"]}"><span class="hm-label">All vehicle types (CSO)</span>'
                   f'<span class="hm-period">Full year {y}, licensed for the first time</span><span class="hm-v">{sf.fmt(tot)}</span>'
                   f'<span class="hm-d {"up" if ch >= 0 else "down"}">{"▲" if ch >= 0 else "▼"} {abs(ch):.1f}% vs {int(y) - 1}</span>'
                   f'<span class="hm-meta">Cars {sf.fmt(k["cars"])}, goods vehicles {sf.fmt(k["goods"])}<br>Motorcycles {sf.fmt(k["motorcycles"])}, tractors {sf.fmt(k["tractors"])}</span>'
                   f'<span class="hm-go">Open the vehicle licensing dashboard →</span></a>')
    mp = os.path.join(DATA, "models.json")
    if os.path.exists(mp):
        M = json.load(open(mp, encoding="utf-8"))
        last = M["months"][-1]
        ids = [str(i) for i, m in enumerate(M["months"]) if m[:4] == last[:4]]
        top = sorted(((md["n"], sum(md["m"].get(i, 0) for i in ids)) for md in M["models"]), key=lambda r: -r[1])[:3]
        out.append(f'<a class="hm-card" href="/models/" style="--c:{COLOURS["models"]}"><span class="hm-label">Car models</span>'
                   f'<span class="hm-period">{sf.period_short(int(last[:4]), int(last[5:]))}, new cars (CSO)</span>'
                   f'<span class="hm-v" style="font-size:24px">{escape(top[0][0])}</span><span class="hm-d">best seller, {sf.fmt(top[0][1])} cars</span>'
                   f'<span class="hm-meta">2. {escape(top[1][0])} ({sf.fmt(top[1][1])})<br>3. {escape(top[2][0])} ({sf.fmt(top[2][1])})</span>'
                   f'<span class="hm-go">See every model →</span></a>')
    out.append(f'<a class="hm-card" href="/explore/" style="--c:{COLOURS["explore"]}"><span class="hm-label">Explore</span>'
               f'<span class="hm-period">8 interactive dashboards, cars since 2010</span>'
               f'<img class="hm-img" src="/site-assets/img/explore/by-make.webp" width="640" height="360" loading="lazy" alt="Preview of the make ranking in Explore">'
               f'<span class="hm-meta">Filter by make, model, fuel and county, compare models, click any chart to drill down</span>'
               f'<span class="hm-go">Open Explore →</span></a>')
    nm = len([f for f in os.listdir(os.path.join(DATA, "makes")) if f.endswith(".json")]) if os.path.isdir(os.path.join(DATA, "makes")) else 0
    nc = len([f for f in os.listdir(os.path.join(DATA, "counties")) if f.endswith(".json")]) if os.path.isdir(os.path.join(DATA, "counties")) else 0
    out.append(f'<div class="hm-card" style="--c:{COLOURS["places"]}"><span class="hm-label">Makes and counties</span>'
               f'<span class="hm-period">A page for every brand and every county</span>'
               f'<span class="hm-meta"><a href="/make/" style="color:#e8eaed">{nm} makes</a>: sales by year and month, models, engine mix, rank<br><br>'
               f'<a href="/county/" style="color:#e8eaed">{nc} counties</a>: top makes and models, electric share, vans and imports</span>'
               f'<span class="hm-go"><a href="/make/" style="color:#4f8cff">All makes →</a> &nbsp; <a href="/county/" style="color:#4f8cff">All counties →</a></span></div>')
    return "".join(out)


def movers():
    """Who grew and who fell this year: makes, counties and engine types, same months as last year.
    Reads the per-make and per-county JSON files (full lists, unlike the top 10 in new_cars.json)."""
    import glob
    new = load("new_cars.json")
    lm, year = int(new["latest_month"][5:]), int(new["latest_month"][:4])
    eng = new["engines"]

    def ytd(monthly, y):
        return sum(sum(r[1:]) for r in monthly if r[0][:4] == str(y) and int(r[0][5:]) <= lm)

    def ranked(folder, min_prev, link):
        out = []
        for f in glob.glob(os.path.join(DATA, folder, "*.json")):
            d = json.load(open(f, encoding="utf-8"))
            mon = d["segs"].get("new", {}).get("monthly", [])
            cur, prev = ytd(mon, year), ytd(mon, year - 1)
            if prev >= min_prev:
                out.append((d["name"], cur, prev, (cur - prev) / prev * 100, link + os.path.basename(f)[:-5] + "/"))
        return sorted(out, key=lambda r: -r[3])

    mk = ranked("makes", 500, "/make/")
    cc = ranked("counties", 300, "/county/")
    en = []
    for i, e in enumerate(eng):
        cur = sum(r[i + 1] for r in new["monthly"] if r[0][:4] == str(year) and int(r[0][5:]) <= lm)
        prev = sum(r[i + 1] for r in new["monthly"] if r[0][:4] == str(year - 1) and int(r[0][5:]) <= lm)
        if prev >= 200:
            en.append((e, cur, prev, (cur - prev) / prev * 100, None))
    en.sort(key=lambda r: -r[3])

    def li(r):
        name = f'<a href="{r[4]}">{escape(r[0])}</a>' if r[4] else escape(r[0])
        cls = "up" if r[3] >= 0 else "down"
        return (f'<li><span class="mv-n">{name}</span><span class="mv-v">{sf.fmt(r[1])}</span>'
                f'<span class="hm-d {cls}">{"▲" if r[3] >= 0 else "▼"} {abs(r[3]):.1f}%</span></li>')

    def col(title, rows, note):
        return f'<div class="mv-col"><h3>{title}</h3><p class="mv-note">{note}</p><ul>{"".join(li(r) for r in rows)}</ul></div>'

    per = sf.period_short(year, lm)
    cols = (col("Makes growing fastest", mk[:5], "At least 500 cars a year earlier")
            + col("Makes falling most", mk[::-1][:5], "At least 500 cars a year earlier")
            + col("Counties", cc[:3] + cc[-3:], "Top 3 and bottom 3")
            + col("Engine types", en, "All new cars"))
    return (f'<div class="cv-card wide"><h2>Movers in {year}</h2><p class="sub">New car registrations, {per} compared with the same months of {year - 1}</p>'
            f'<div class="mv-grid">{cols}</div></div>')


MAKES_LINK = ('<p class="hm-note" style="margin-top:-2px">Looking for one brand? '
              '<a href="/make/" style="color:#4f8cff">Registrations by make</a>. Or one county? '
              '<a href="/county/" style="color:#4f8cff">Registrations by county</a>.</p>')


def build():
    new, used, com = load("new_cars.json"), load("used_cars.json"), load("commercial.json")
    engines = new["engines"]
    year = max(new["years"])
    fn = sf.facts(new["monthly"], engines, year)
    fu = sf.facts(used["monthly"], engines, year)
    com_monthly = combine_commercial(com)
    fc = sf.facts(com_monthly, engines, year)
    seg = {S["id"]: S for S in com["segments"]}
    seg_f = {k: sf.facts(S["monthly"], engines, year) for k, S in seg.items()}
    top = lambda Y: sf.nice(Y["Make"][0][0]) if Y.get("Make") else "–"  # noqa: E731

    cards = "".join([
        card("new", "New cars", "/new-cars/", fn,
             [f"Electric share {fn['ev_share']:.1f}%", f"Top make {escape(top(new['years'][year]))}"], new["monthly"]),
        card("used", "Used imports", "/used-imports/", fu,
             [f"Electric share {fu['ev_share']:.1f}%", f"Top make {escape(top(used['years'][year]))}"], used["monthly"]),
        card("commercial", "Commercial vehicles", "/commercial/", fc,
             [f"New vans {sf.fmt(seg_f['lcv']['cur'])}, trucks {sf.fmt(seg_f['hcv']['cur'])}, buses {sf.fmt(seg_f['bus']['cur'])}",
              f"Used imports {sf.fmt(sum(seg_f[k]['cur'] for k in ('lcv_used', 'hcv_used', 'bus_used') if k in seg_f))}",
              f"Top van make {escape(top(seg['lcv']['years'][year]))}"], com_monthly),
    ]) + extra_cards()

    texts = [
        sf.summary(fn, new["years"][year]["Make"], new["years"][year]["County"], "new cars", "were registered in Ireland"),
        sf.summary(fu, used["years"][year]["Make"], used["years"][year]["County"], "used cars",
                   "were imported into Ireland and registered"),
        sf.summary(seg_f["lcv"], seg["lcv"]["years"][year].get("Make", []), seg["lcv"]["years"][year].get("County", []),
                   "new vans", "were registered in Ireland"),
    ]
    summary = sf.card(f"{year} in numbers", '</p><p class="cv-summary">'.join(texts), [])

    # last 24 months for the charts
    months = sorted({r[0] for r in new["monthly"]})[-24:]
    ev = engines.index("Electric") + 1

    def series(rows):
        by = {r[0]: r for r in rows}
        return ([sf.total_row(by[m]) if m in by else None for m in months],
                [round(by[m][ev] / sf.total_row(by[m]) * 100, 2) if m in by and sf.total_row(by[m]) else None for m in months])

    chart_data = {"months": months, "series": []}
    for key, label, rows in (("new", "New cars", new["monthly"]), ("used", "Used imports", used["monthly"]),
                             ("commercial", "Commercial vehicles", com_monthly)):
        tot, share = series(rows)
        chart_data["series"].append({"name": label, "color": COLOURS[key], "total": tot, "ev": share})

    latest = sf.SHORT[int(new["latest_month"][5:7]) - 1] + " " + new["latest_month"][:4]
    legend = "".join(f'<span><i style="background:{s["color"]}"></i>{s["name"]}</span>' for s in chart_data["series"])
    body = f"""{START}
  <div class="cv-wrap" id="dashboard">
    <p class="hm-note">Data current through {latest}</p>
    <div class="hm-cards">{cards}</div>
    <div class="cv-grid">
      {movers()}
      <div class="cv-card wide"><h2>Registrations by month</h2><p class="sub">Last 24 months, new cars, used imports and commercial vehicles stacked</p><div class="cv-mini-legend">{legend}</div><div class="cv-chart" id="ch-market"></div></div>
      <div class="cv-card wide"><h2>Electric share by month</h2><p class="sub">Fully electric vehicles as a share of each month&#39;s registrations. December peaks are real but small: few cars are registered that month, as buyers wait for the new January plate</p><div class="cv-mini-legend">{legend}</div><div class="cv-chart" id="ch-ev"></div></div>
      {summary}
    </div>
  </div>
{END}"""

    script = """
<script src="/site-assets/js/echarts-5.5.1.min.js"></script>
<script>
(function () {
  const D = __DATA__;
  const C = { text: '#e8eaed', muted: '#8b949e', grid: '#232a33', surface: '#161b22' };
  const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const lab = D.months.map(m => MONTHS[+m.slice(5) - 1] + ' ' + m.slice(2, 4));
  const fmt = n => n == null ? '–' : n.toLocaleString('en-IE');
  const tip = { backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text } };
  const axis = { axisLine: { lineStyle: { color: C.grid } }, axisTick: { show: false }, axisLabel: { color: C.muted }, splitLine: { lineStyle: { color: C.grid } } };
  const init = id => echarts.init(document.getElementById(id), null, { renderer: 'svg' });
  const a = init('ch-market'), b = init('ch-ev');
  a.setOption({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300,
    grid: { left: 56, right: 28, top: 12, bottom: 28 },
    tooltip: Object.assign({ trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } },
      formatter: ps => { const t = ps.reduce((s, p) => s + (p.value || 0), 0);
        return '<b>' + ps[0].name + '</b>: ' + fmt(t) + '<br>' + ps.map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + (t ? ' (' + (p.value / t * 100).toFixed(1) + '%)' : '')).join('<br>'); } }, tip),
    xAxis: Object.assign({ type: 'category', data: lab }, axis, { splitLine: { show: false } }),
    yAxis: Object.assign({ type: 'value' }, axis),
    series: D.series.map(s => ({ name: s.name, type: 'bar', stack: 'm', barWidth: '62%', data: s.total,
      itemStyle: { color: s.color, borderColor: C.surface, borderWidth: 1 } })) });
  b.setOption({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300,
    grid: { left: 48, right: 28, top: 12, bottom: 28 },
    tooltip: Object.assign({ trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: C.muted } }, valueFormatter: v => v == null ? '–' : v.toFixed(1) + '%' }, tip),
    xAxis: Object.assign({ type: 'category', data: lab, boundaryGap: false }, axis, { splitLine: { show: false } }),
    yAxis: Object.assign({ type: 'value', axisLabel: { color: C.muted, formatter: '{value}%' } }, axis, { axisLabel: { color: C.muted, formatter: '{value}%' } }),
    series: D.series.map(s => ({ name: s.name, type: 'line', data: s.ev, symbol: 'circle', symbolSize: 8, showSymbol: false,
      lineStyle: { width: 2 }, itemStyle: { color: s.color } })) });
  window.addEventListener('resize', () => { a.resize(); b.resize(); });
})();
</script>
""".replace("__DATA__", json.dumps(chart_data, separators=(",", ":")))

    s = open(HOME, encoding="utf-8").read()
    if START in s:
        s = s[:s.index(START)] + body + s[s.index(END) + len(END):]
    else:
        a, b = s.index('<div class="dashboard-wrapper" id="dashboard">'), s.index('<section class="popular-links">')
        s = s[:a] + body + "\n\n  " + s[b:]
    # heading: new lead, no New/Used switch (the cards lead to the sections)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', "", s)
    s = re.sub(r'(<div class="page-heading">\s*<h1>.*?</h1>\s*<p>).*?(</p>)', lambda m: m.group(1) + LEAD + m.group(2),
               s, count=1, flags=re.S)
    # the status sheet only fed the old "Data current through" line
    s = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>\s*", "", s, count=1, flags=re.S)
    css = PAGE_CSS + sf.CSS + HOME_CSS
    s = re.sub(r"\n  /\* home-native:start \*/.*?/\* home-native:end \*/", "", s, flags=re.S)
    s = s.replace("</style>", "\n  /* home-native:start */" + css + "  /* home-native:end */</style>", 1)
    s = re.sub(r'\n<script src="/site-assets/js/echarts-5\.5\.1\.min\.js"></script>\n<script>\n\(function \(\) \{\n  const D = .*?</script>\n', "", s, flags=re.S)
    s = s.replace("</body>", script + "</body>", 1)
    # Copy link / CSV buttons, same tag as in page_template.html
    tpl_tag = re.search(r'<script src="/site-assets/js/share-tools\.js[^"]*" defer></script>\n', open(os.path.join(BASE, "_tools", "page_template.html"), encoding="utf-8").read())
    s = re.sub(r'<script src="/site-assets/js/share-tools\.js[^"]*" defer></script>\n', "", s)
    if tpl_tag:
        s = s.replace("</body>", tpl_tag.group(0) + "</body>", 1)
    desc = (f"{sf.fmt(fn['cur'])} new cars and {sf.fmt(fu['cur'])} used imports registered in Ireland "
            f"{sf.period_words(fn['year'], fn['last_m'])}. Monthly statistics by make, model, fuel type and county.")
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + desc + m.group(2), s, count=1)
    open(HOME, "w", encoding="utf-8", newline="\n").write(s)
    print("built", HOME, "|", desc)


if __name__ == "__main__":
    build()
