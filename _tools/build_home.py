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
COLOURS = {"new": "#338ced", "used": "#e76624", "commercial": "#d28e05"}
LEAD = ("New cars, used imports and commercial vehicles registered in Ireland, by make, model, fuel type "
        "and county. Updated every month.")

HOME_CSS = """
  /* home overview */
  .hm-cards { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 12px; margin-bottom: 12px; }
  .hm-card { display: flex; flex-direction: column; gap: 4px; background: #161b22; border: 1px solid #2a2f38; border-top: 3px solid var(--c); border-radius: 12px; padding: 16px 18px; color: inherit; text-decoration: none; transition: border-color .15s, transform .15s; }
  .hm-card:hover { border-color: #444c56; border-top-color: var(--c); transform: translateY(-2px); }
  .hm-label { font-size: 13px; font-weight: 600; color: #e8eaed; }
  .hm-period { font-size: 12px; color: #8b949e; }
  .hm-v { font-size: 30px; font-weight: 600; color: #e8eaed; margin-top: 4px; font-variant-numeric: tabular-nums; }
  .hm-d { font-size: 13px; color: #8b949e; } .hm-d.up { color: #3fb950; } .hm-d.down { color: #f85149; }
  .hm-meta { font-size: 13px; color: #c9d1d9; margin-top: 6px; line-height: 1.5; }
  .hm-go { font-size: 13px; color: #4f8cff; margin-top: auto; padding-top: 8px; }
  .hm-note { font-size: 13px; color: #8b949e; margin: 0 0 12px; }
  @media (max-width: 900px) { .hm-cards { grid-template-columns: minmax(0, 1fr); } }
"""


def load(name):
    return json.load(open(os.path.join(DATA, name), encoding="utf-8"))


def combine_commercial(c):
    """Monthly rows summed over vans, trucks and buses."""
    acc = {}
    for S in c["segments"]:
        for r in S["monthly"]:
            row = acc.setdefault(r[0], [0] * (len(r) - 1))
            for i, v in enumerate(r[1:]):
                row[i] += v
    return [[ym] + acc[ym] for ym in sorted(acc)]


def card(key, label, href, f, lines):
    d = ""
    if f["change"] is not None:
        up = f["change"] >= 0
        d = (f'<span class="hm-d {"up" if up else "down"}">{"▲" if up else "▼"} {abs(f["change"]):.1f}% vs '
             f'{"same months " if f["last_m"] != 12 else ""}{f["year"] - 1}</span>')
    meta = "<br>".join(lines)
    return (f'<a class="hm-card" href="{href}" style="--c:{COLOURS[key]}"><span class="hm-label">{label}</span>'
            f'<span class="hm-period">{sf.period_short(f["year"], f["last_m"])}</span>'
            f'<span class="hm-v">{sf.fmt(f["cur"])}</span>{d}<span class="hm-meta">{meta}</span>'
            f'<span class="hm-go">Open the {label.lower()} dashboard →</span></a>')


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
             [f"Electric share {fn['ev_share']:.1f}%", f"Top make {escape(top(new['years'][year]))}"]),
        card("used", "Used imports", "/used-imports/", fu,
             [f"Electric share {fu['ev_share']:.1f}%", f"Top make {escape(top(used['years'][year]))}"]),
        card("commercial", "Commercial vehicles", "/commercial/", fc,
             [f"Vans {sf.fmt(seg_f['lcv']['cur'])}, trucks {sf.fmt(seg_f['hcv']['cur'])}, buses {sf.fmt(seg_f['bus']['cur'])}",
              f"Top van make {escape(top(seg['lcv']['years'][year]))}"]),
    ])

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
    {MAKES_LINK}
    <div class="cv-grid">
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
  a.setOption({ textStyle: { color: C.text, fontFamily: 'inherit' }, animationDuration: 300,
    grid: { left: 56, right: 28, top: 12, bottom: 28 },
    tooltip: Object.assign({ trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } },
      formatter: ps => { const t = ps.reduce((s, p) => s + (p.value || 0), 0);
        return '<b>' + ps[0].name + '</b>: ' + fmt(t) + '<br>' + ps.map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + (t ? ' (' + (p.value / t * 100).toFixed(1) + '%)' : '')).join('<br>'); } }, tip),
    xAxis: Object.assign({ type: 'category', data: lab }, axis, { splitLine: { show: false } }),
    yAxis: Object.assign({ type: 'value' }, axis),
    series: D.series.map(s => ({ name: s.name, type: 'bar', stack: 'm', barWidth: '62%', data: s.total,
      itemStyle: { color: s.color, borderColor: C.surface, borderWidth: 1 } })) });
  b.setOption({ textStyle: { color: C.text, fontFamily: 'inherit' }, animationDuration: 300,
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
    desc = (f"{sf.fmt(fn['cur'])} new cars and {sf.fmt(fu['cur'])} used imports registered in Ireland "
            f"{sf.period_words(fn['year'], fn['last_m'])}. Monthly statistics by make, model, fuel type and county.")
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + desc + m.group(2), s, count=1)
    open(HOME, "w", encoding="utf-8", newline="\n").write(s)
    print("built", HOME, "|", desc)


if __name__ == "__main__":
    build()
