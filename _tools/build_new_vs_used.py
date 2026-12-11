"""
CarStats.ie | New cars vs used imports (native charts)

Builds /new-vs-used/: every car added to the Irish fleet, new or imported second hand.
Data: new_cars.json and used_cars.json (build_passenger.py) for months, the CSV export for makes,
counties and fuel. Run after build_passenger.py:
    python _tools/build_new_vs_used.py <dir with the CSV export>
"""

import hashlib
import json
import os
import re
import sys
from html import escape

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "_tools"))
from build_commercial import PAGE_CSS, TEMPLATE  # noqa: E402
import static_figures as sf  # noqa: E402

DATA = os.path.join(BASE, "site-assets", "data")
SECTION = "new-vs-used"
MIN_MAKE = 300          # makes with at least this many cars (new + used) in a year are compared


def load(n):
    return json.load(open(os.path.join(DATA, n), encoding="utf-8"))


def build_data(src):
    """Monthly totals from the JSON files; makes, counties and fuel from the full CSV export (the JSON keeps only top lists)."""
    import csv
    from collections import defaultdict
    from build_commercial import group_engine
    new, used = load("new_cars.json"), load("used_cars.json")
    logos = load("make_logos.json")
    E = new["engines"]
    tot = lambda r: sum(r[1:])  # noqa: E731
    nm = {r[0]: r for r in new["monthly"]}
    um = {r[0]: r for r in used["monthly"]}
    months = sorted(set(nm) | set(um))
    out = {"engines": E, "latest": new["latest_month"], "logos": {},
           "monthly": [[m, tot(nm[m]) if m in nm else 0, tot(um[m]) if m in um else 0] for m in months],
           "years": sorted(set(new["years"]) & set(used["years"]), key=int), "y": {}}
    mk = defaultdict(lambda: [0, 0])            # (year, make) -> [new, used]
    cc = defaultdict(lambda: [0, 0])            # (year, county) -> [new, used]
    eng = defaultdict(lambda: [[0] * len(E), [0] * len(E)])
    for k, seg in ((0, "new"), (1, "used")):
        for r in csv.DictReader(open(os.path.join(src, f"{seg}_make_year.csv"), encoding="utf-8")):
            n = int(r["registrations"])
            mk[(r["year"], r["make"].upper())][k] += n
            eng[r["year"]][k][E.index(group_engine(r["engine_type"]))] += n
        for r in csv.DictReader(open(os.path.join(src, f"{seg}_county_year.csv"), encoding="utf-8")):
            cc[(r["year"], r["county"])][k] += int(r["registrations"])
    for y in out["years"]:
        makes = [[m, a, b] for (yy, m), (a, b) in mk.items() if yy == y and a + b >= MIN_MAKE]
        makes.sort(key=lambda r: -(r[1] + r[2]))
        for m, _, _ in makes[:30]:
            if m in logos:
                out["logos"][m] = logos[m]
        out["y"][y] = {"through": new["years"][y]["through"], "makes": makes[:30],
                       "county": {c: v for (yy, c), v in cc.items() if yy == y},
                       "eng": eng[y]}
    return out


EXTRA_CSS = """
  .cv-card.map .cv-chart { height: 460px; }
  .cv-card.tall .cv-chart { height: 640px; }
  .lc-note { font-size: 13px; color: #8b949e; margin: -4px 2px 14px; max-width: 900px; line-height: 1.5; }
"""

BODY = """
  <div class="cv-wrap">
    <div class="cv-bar">
      <select id="cv-year" aria-label="Year"></select>
      <div class="cv-note" id="cv-note"></div>
    </div>
    <p class="lc-note">Every car added to Irish roads is either registered new or imported second hand, mostly from the UK and Japan, and registered here for the first time. This page puts the two side by side, for passenger cars.</p>
    <div class="cv-kpis" id="cv-kpis">__KPIS__</div>
    <div class="cv-grid">
      <div class="cv-card wide"><h2>Cars added each year</h2><p class="sub" id="sub-years"></p><div class="cv-chart" id="ch-years"></div></div>
      <div class="cv-card wide"><h2>Share of used imports by month</h2><p class="sub">Used imports as a share of all cars registered each month. January and July are low because most new cars are bought with the new plate</p><div class="cv-chart" id="ch-share"></div></div>
      <div class="cv-card wide tall"><h2>New or imported, by make</h2><p class="sub" id="sub-make"></p><div class="cv-chart" id="ch-make"></div></div>
      <div class="cv-card map"><h2>Share of used imports by county</h2><p class="sub" id="sub-map"></p><div class="cv-chart" id="ch-map"></div></div>
      <div class="cv-card map"><h2>Fuel type: new cars vs used imports</h2><p class="sub" id="sub-eng"></p><div class="cv-mini-legend" id="lg-eng"></div><div class="cv-chart" id="ch-eng"></div></div>
      __FIGURES__
    </div>
  </div>
"""

SCRIPT = r"""
<script src="/site-assets/js/echarts-5.5.1.min.js"></script>
<script>
(function () {
  const C = { text: '#e8eaed', muted: '#8b949e', grid: '#232a33', surface: '#161b22' };
  const NEW = '#338ced', USED = '#d28e05';
  const ENGINE_COLORS = { 'Petrol': '#e76624', 'Diesel': '#338ced', 'Gas and other': '#6e7681', 'Hybrid': '#e24d8b', 'Plug-in hybrid': '#d28e05', 'Electric': '#00a888' };
  const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const fmt = n => n.toLocaleString('en-IE');
  const pc = (a, b) => b ? (a / b * 100).toFixed(1) + '%' : '–';
  const nice = s => s.toLowerCase().replace(/(^|[\s-])([a-z])/g, (m, a, b) => a + b.toUpperCase()).replace(/\bBmw\b/, 'BMW').replace(/\bByd\b/, 'BYD').replace(/\bMg\b/, 'MG').replace(/\bDs\b/, 'DS');
  let D, year;
  const charts = {};
  const chart = id => charts[id] || (charts[id] = echarts.init(document.getElementById(id), null, { renderer: 'svg' }));
  const base = () => ({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300,
    tooltip: { backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text } } });
  const axis = { axisLine: { lineStyle: { color: C.grid } }, axisTick: { show: false }, axisLabel: { color: C.muted }, splitLine: { lineStyle: { color: C.grid } } };
  const shadow = { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } };
  const legendTop = { top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8, itemGap: 20 };
  const yl = y => D.y[y].through.slice(5) !== '12' ? y + ' YTD' : y;
  const period = y => D.y[y].through.slice(5) !== '12' ? 'Jan to ' + MONTHS[+D.y[y].through.slice(5) - 1] + ' ' + y : y;

  function render() {
    const Y = D.y[year], lm = +Y.through.slice(5);
    const sumY = (y, upto) => D.monthly.filter(r => r[0].slice(0, 4) === String(y) && +r[0].slice(5) <= upto).reduce((a, r) => [a[0] + r[1], a[1] + r[2]], [0, 0]);
    const [n, u] = sumY(year, lm), [pn, pu] = sumY(year - 1, lm);
    const t = n + u, pt = pn + pu, ch = pt ? (t - pt) / pt * 100 : null;
    const cs = Object.entries(Y.county).filter(([, v]) => v[0] + v[1] >= 500).map(([c, v]) => [c, v[1] / (v[0] + v[1]) * 100]).sort((a, b) => b[1] - a[1]);
    const imp = Y.makes.filter(r => r[1] + r[2] >= 1000).map(r => [r[0], r[2] / (r[1] + r[2]) * 100]).sort((a, b) => b[1] - a[1]);
    const kp = [
      ['Cars added ' + yl(year), fmt(t), ch, 'vs ' + (lm !== 12 ? 'same months ' : '') + (year - 1)],
      ['Share of used imports', pc(u, t), null, pt ? pc(pu, pt) + ' in ' + (year - 1) : ''],
      ['Most imported make', imp.length ? nice(imp[0][0]) : '–', null, imp.length ? imp[0][1].toFixed(0) + '% of its cars are imports' : ''],
      ['Highest import share', cs.length ? cs[0][0] : '–', null, cs.length ? cs[0][1].toFixed(1) + '% of cars in the county' : '']
    ];
    document.getElementById('cv-kpis').innerHTML = kp.map(([l, v, d, note]) => {
      let x = '<div class="d">' + note + '</div>';
      if (d !== null && isFinite(d)) x = '<div class="d ' + (d >= 0 ? 'up' : 'down') + '">' + (d >= 0 ? '▲ ' : '▼ ') + Math.abs(d).toFixed(1) + '% ' + note + '</div>';
      return '<div class="cv-kpi"><div class="l">' + l + '</div><div class="v">' + v + '</div>' + x + '</div>';
    }).join('');

    // per year
    const ys = D.years;
    const yt = ys.map(y => sumY(y, 12));
    document.getElementById('sub-years').textContent = 'New cars and used imports registered each year. Click a year to select it. YTD marks a part year';
    chart('ch-years').setOption(Object.assign(base(), {
      legend: Object.assign({ data: ['New cars', 'Used imports'] }, legendTop),
      grid: { left: 60, right: 16, top: 36, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: shadow, formatter: ps => { const a = ps.reduce((s, p) => s + p.value, 0);
        return '<b>' + ps[0].name + '</b>: ' + fmt(a) + '<br>' + ps.map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + pc(p.value, a) + ')').join('<br>'); } }),
      xAxis: Object.assign({ type: 'category', data: ys.map(yl) }, axis, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axis),
      series: [['New cars', 0, NEW], ['Used imports', 1, USED]].map(([nm, k, col]) => ({ name: nm, type: 'bar', stack: 't', barWidth: '60%',
        itemStyle: { color: col, borderColor: C.surface, borderWidth: 1 }, data: yt.map((v, j) => ({ value: v[k], itemStyle: { opacity: ys[j] === year ? 1 : 0.55 } })) }))
    }), true);

    // share of imports by month, with Brexit marked
    const ms = D.monthly.filter(r => r[1] + r[2] > 0);
    chart('ch-share').setOption(Object.assign(base(), {
      grid: { left: 44, right: 24, top: 24, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', formatter: ps => { const r = ms[ps[0].dataIndex];
        return '<b>' + ps[0].name + '</b>: ' + ps[0].value.toFixed(1) + '% used imports<br>New ' + fmt(r[1]) + ', used ' + fmt(r[2]); } }),
      xAxis: Object.assign({ type: 'category', data: ms.map(r => MONTHS[+r[0].slice(5) - 1] + ' ' + r[0].slice(2, 4)), boundaryGap: false }, axis, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value', max: 100 }, axis, { axisLabel: { color: C.muted, formatter: '{value}%' } }),
      series: [{ type: 'line', showSymbol: false, data: ms.map(r => +(r[2] / (r[1] + r[2]) * 100).toFixed(2)), lineStyle: { width: 1.5 }, itemStyle: { color: USED },
        areaStyle: { color: 'rgba(210,142,5,0.12)' },
        markLine: { symbol: 'none', silent: true, lineStyle: { color: C.muted, type: 'dashed' }, label: { color: C.muted, formatter: 'Brexit customs rules', position: 'insideEndTop' },
          data: [{ xAxis: 'Jan 21' }] } }]
    }), true);

    // makes: 100% split new / used, sorted by import share
    const mk = Y.makes.slice(0, 25).sort((a, b) => b[2] / (b[1] + b[2]) - a[2] / (a[1] + a[2])).reverse();
    document.getElementById('sub-make').textContent = period(year) + '. The 25 biggest makes, from the most imported to the most bought new. Hover for numbers';
    const rich = { t: { color: C.text, fontSize: 12, padding: [0, 0, 0, 8] } };
    mk.forEach((r, j) => { const s = D.logos[r[0]]; rich['l' + j] = s ? { width: 27, height: 18, backgroundColor: { image: '/site-assets/img/makes/' + s + '.webp' } } : { width: 27 }; });
    const narrow = document.getElementById('ch-make').clientWidth < 520;
    chart('ch-make').setOption(Object.assign(base(), {
      legend: Object.assign({ data: ['New', 'Used imports'] }, legendTop),
      grid: narrow ? { left: 8, right: 12, top: 32, bottom: 24, containLabel: true } : { left: 176, right: 20, top: 32, bottom: 24 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: shadow, formatter: ps => { const r = mk[ps[0].dataIndex];
        return '<b>' + nice(r[0]) + '</b>: ' + fmt(r[1] + r[2]) + '<br>New ' + fmt(r[1]) + ' (' + pc(r[1], r[1] + r[2]) + ')<br>Used imports ' + fmt(r[2]) + ' (' + pc(r[2], r[1] + r[2]) + ')'; } }),
      xAxis: { type: 'value', max: 100, splitNumber: narrow ? 2 : 5, axisLabel: { color: C.muted, formatter: '{value}%' }, splitLine: { lineStyle: { color: C.grid } } },
      yAxis: Object.assign({ type: 'category', data: mk.map(r => nice(r[0])) }, axis, { axisLine: { show: false },
        axisLabel: narrow ? { color: C.text, width: 96, overflow: 'truncate' } : { color: C.text, align: 'left', margin: 170, formatter: (v, j) => `{l${j}|}{t|${v.length > 16 ? v.slice(0, 15) + '…' : v}}`, rich } }),
      series: [['New', 1, NEW], ['Used imports', 2, USED]].map(([nm, k, col]) => ({ name: nm, type: 'bar', stack: 's', barWidth: '62%',
        itemStyle: { color: col, borderColor: C.surface, borderWidth: 1 }, data: mk.map(r => +(r[k] / (r[1] + r[2]) * 100).toFixed(2)),
        label: k === 2 ? { show: true, position: 'insideRight', color: '#0d1117', fontSize: 11, formatter: p => p.value >= (narrow ? 20 : 8) ? p.value.toFixed(0) + '%' : '' } : undefined }))
    }), true);

    // county map: import share
    const cc = Object.entries(Y.county).map(([c, v]) => [c, v[0] + v[1] ? v[1] / (v[0] + v[1]) * 100 : 0, v[0], v[1]]);
    const mx = Math.max(...cc.map(r => r[1])), mn = Math.min(...cc.map(r => r[1]));
    const w = document.getElementById('ch-map').clientWidth;
    document.getElementById('sub-map').textContent = period(year) + ', used imports as a share of all cars registered in each county';
    const data = cc.map(([c, s, a, b]) => ({ name: c, value: s, a, b, label: { color: s > mn + 0.7 * (mx - mn) ? '#0d1117' : '#e8eaed' } }));
    data.push({ name: 'Northern Ireland', value: null, itemStyle: { areaColor: '#1f242c' }, emphasis: { disabled: true }, label: { show: false }, tooltip: { show: false } });
    chart('ch-map').setOption(Object.assign(base(), {
      tooltip: Object.assign(base().tooltip, { trigger: 'item', formatter: p => !p.data || p.data.a == null ? '' : '<b>' + p.name + '</b>: ' + p.data.value.toFixed(1) + '% used imports<br>New ' + fmt(p.data.a) + ', used ' + fmt(p.data.b) }),
      visualMap: { show: true, type: 'continuous', min: Math.floor(mn), max: Math.ceil(mx), calculable: false, hoverLink: false, left: 4, bottom: 4, itemHeight: 110, itemWidth: 10,
        text: [Math.ceil(mx) + '%', Math.floor(mn) + '%'], textStyle: { color: C.muted, fontSize: 11 }, seriesIndex: 0, inRange: { color: ['#2a2210', '#6b4f0a', '#d28e05', '#f5d58a'] } },
      series: [{ type: 'map', map: 'ireland', roam: false, showLegendSymbol: false, select: { disabled: true }, nameProperty: 'name', layoutCenter: ['50%', '50%'], layoutSize: '96%',
        itemStyle: { borderColor: '#0d1117', borderWidth: 1, areaColor: '#2a2210' }, emphasis: { label: { show: true, color: '#fff' }, itemStyle: { areaColor: '#338ced' } },
        label: { show: w >= 420, fontSize: 9, formatter: p => p.data && p.data.a != null ? p.name : '' }, data }]
    }), true);

    // engine mix: new vs used, for every year
    document.getElementById('sub-eng').textContent = 'Share of each fuel type, new cars (N) and used imports (U) by year';
    document.getElementById('lg-eng').innerHTML = D.engines.map(e => '<span><i style="background:' + ENGINE_COLORS[e] + '"></i>' + e + '</span>').join('');
    const eys = ys.slice(-6), cats = [], vals = D.engines.map(() => []);
    eys.forEach(y => [['N', 0], ['U', 1]].forEach(([l, k]) => { const r = D.y[y].eng[k], s = r.reduce((a, b) => a + b, 0) || 1;
      cats.push(yl(y) + ' ' + l); r.forEach((v, i) => vals[i].push(+(v / s * 100).toFixed(2))); }));
    chart('ch-eng').setOption(Object.assign(base(), {
      grid: { left: 8, right: 16, top: 4, bottom: 4, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: shadow, formatter: ps => '<b>' + ps[0].name.replace(/ N$/, ', new cars').replace(/ U$/, ', used imports') + '</b><br>' + ps.filter(p => p.value > 0).map(p => p.marker + p.seriesName + ': ' + p.value.toFixed(1) + '%').join('<br>') }),
      xAxis: { type: 'value', max: 100, axisLabel: { color: C.muted, formatter: '{value}%' }, splitLine: { lineStyle: { color: C.grid } } },
      yAxis: Object.assign({ type: 'category', data: cats, inverse: true }, axis, { axisLabel: { color: C.text }, axisLine: { show: false } }),
      series: D.engines.map((e, i) => ({ name: e, type: 'bar', stack: 'e', barWidth: '62%', itemStyle: { color: ENGINE_COLORS[e], borderColor: C.surface, borderWidth: 1 }, data: vals[i] }))
    }), true);
  }

  function setup() {
    document.getElementById('cv-year').addEventListener('change', e => { year = e.target.value; sync(); });
    chart('ch-years').on('click', p => { year = D.years[p.dataIndex]; sync(); });
    const p = new URLSearchParams(location.search);
    year = D.years.includes(p.get('year')) ? p.get('year') : D.years[D.years.length - 1];
    document.getElementById('cv-note').textContent = 'Data current through ' + MONTHS[+D.latest.slice(5) - 1] + ' ' + D.latest.slice(0, 4);
    sync();
    window.addEventListener('resize', () => Object.values(charts).forEach(c => c.resize()));
  }
  function sync() {
    document.getElementById('cv-year').innerHTML = D.years.slice().reverse().map(y => '<option value="' + y + '"' + (y === year ? ' selected' : '') + '>' + yl(y) + '</option>').join('');
    const u = new URL(location); u.searchParams.set('year', year); history.replaceState(null, '', u);
    setTimeout(render, 0);
  }
  Promise.all([fetch('/site-assets/data/new_vs_used.json?v=__VERSION__').then(r => r.json()),
    fetch('/site-assets/data/explore/ireland.geojson?v=1').then(r => r.json())])
    .then(([d, g]) => { D = d; echarts.registerMap('ireland', g); setup(); });
})();
</script>
"""


def static_parts(D):
    fmt = lambda n: f"{n:,}"  # noqa: E731
    y = D["years"][-1]
    Y = D["y"][y]
    lm = int(Y["through"][5:])
    per = sf.period_words(int(y), lm)

    def s(yy, upto):
        rows = [r for r in D["monthly"] if r[0][:4] == str(yy) and int(r[0][5:]) <= upto]
        return sum(r[1] for r in rows), sum(r[2] for r in rows)
    n, u = s(y, lm)
    pn, pu = s(int(y) - 1, lm)
    yrs = [yy for yy in D["years"] if D["y"][yy]["through"][5:] == "12"]
    peak = max(yrs, key=lambda yy: s(yy, 12)[1] / sum(s(yy, 12)))
    pk = s(peak, 12)
    imp = sorted(([m, b / (a + b) * 100, a, b] for m, a, b in Y["makes"] if a + b >= 1000), key=lambda r: -r[1])
    cs = sorted(([c, v[1] / (v[0] + v[1]) * 100] for c, v in Y["county"].items() if v[0] + v[1] >= 500), key=lambda r: -r[1])
    texts = [
        f"{fmt(n + u)} cars were added to Irish roads {per}: {fmt(n)} new and {fmt(u)} used imports. "
        f"Used imports were {u / (n + u) * 100:.1f}% of the total, against {pu / (pn + pu) * 100:.1f}% in the same months of {int(y) - 1}.",
        f"The highest full-year share of imports was in {peak}, {pk[1] / sum(pk) * 100:.1f}% ({fmt(pk[1])} used imports).",
        "Among makes with at least 1,000 cars, the most imported were " + ", ".join(f"{escape(sf.nice(m))} ({p:.0f}% used)" for m, p, _, _ in imp[:3])
        + ", and the most bought new " + ", ".join(f"{escape(sf.nice(m))} ({100 - p:.0f}% new)" for m, p, _, _ in imp[-3:][::-1]) + ".",
        f"By county, used imports made up the largest share in {cs[0][0]} ({cs[0][1]:.1f}%) and {cs[1][0]} ({cs[1][1]:.1f}%), the smallest in {cs[-1][0]} ({cs[-1][1]:.1f}%).",
    ]
    mrows = "".join(f"<tr><td>{k + 1}</td><td>{escape(sf.nice(m))}</td><td>{fmt(a)}</td><td>{fmt(b)}</td><td>{p:.1f}%</td></tr>" for k, (m, p, a, b) in enumerate(imp[:10]))
    crow = "".join(f"<tr><td>{k + 1}</td><td>{escape(c)}</td><td>{p:.1f}%</td></tr>" for k, (c, p) in enumerate(cs[:10]))
    tables = (f'<div><h3>Most imported makes, {sf.period_short(int(y), lm)}</h3><table class="cv-table"><tr><th>#</th><th>Make</th><th>New</th><th>Used</th><th>Used share</th></tr>{mrows}</table></div>'
              f'<div><h3>Highest share of used imports by county</h3><table class="cv-table"><tr><th>#</th><th>County</th><th>Used share</th></tr>{crow}</table></div>')
    card = f'<div class="cv-card wide"><h2>{y} in numbers</h2><p class="cv-summary">' + " ".join(texts) + f'</p><div class="cv-figs">{tables}</div></div>'
    ch = ((n + u) - (pn + pu)) / (pn + pu) * 100
    kpis = (f'<div class="cv-kpi"><div class="l">Cars added {y}</div><div class="v">{fmt(n + u)}</div><div class="d">{"▲" if ch >= 0 else "▼"} {abs(ch):.1f}% vs same months {int(y) - 1}</div></div>'
            f'<div class="cv-kpi"><div class="l">Share of used imports</div><div class="v">{u / (n + u) * 100:.1f}%</div><div class="d">{pu / (pn + pu) * 100:.1f}% in {int(y) - 1}</div></div>'
            f'<div class="cv-kpi"><div class="l">Most imported make</div><div class="v">{escape(sf.nice(imp[0][0]))}</div><div class="d">{imp[0][1]:.0f}% of its cars are imports</div></div>'
            f'<div class="cv-kpi"><div class="l">Highest import share</div><div class="v">{escape(cs[0][0])}</div><div class="d">{cs[0][1]:.1f}% of cars in the county</div></div>')
    lead = f"{fmt(n + u)} cars were added to Irish roads {per}, {u / (n + u) * 100:.1f}% of them used imports."
    return kpis, card, lead


def main():
    D = build_data(sys.argv[1])
    kpis, figures, lead = static_parts(D)
    blob = json.dumps(D, separators=(",", ":"))
    path = os.path.join(DATA, "new_vs_used.json")
    open(path, "w", encoding="utf-8").write(blob)
    s = open(TEMPLATE, encoding="utf-8").read()
    title = "New Cars vs Used Imports in Ireland: Every Car Added to Irish Roads | CarStats.ie"
    url = f"https://carstats.ie/{SECTION}/"
    desc = lead + " New and imported used cars in Ireland compared by year, month, make, county and fuel type, based on SIMI data."
    s = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + desc + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + title + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": "https://carstats.ie/"},
        {"@type": "ListItem", "position": 2, "name": "New vs Used Imports", "item": url}]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    s = s.replace("</style>", PAGE_CSS + sf.CSS + EXTRA_CSS + "</style>", 1)
    s = re.sub(r'<div class="breadcrumb">.*?</div>', '<div class="breadcrumb"><a href="/">CarStats.ie</a> / New vs Used Imports</div>', s, count=1, flags=re.S)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)',
               r"\1New Cars vs Used Imports\2Every car added to Irish roads, bought new or imported second hand, compared by year, make, county and fuel.\3",
               s, count=1, flags=re.S)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', '', s)
    start = s.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s.index('<section class="feedback-section">')
    s = s[:start] + BODY.strip().replace("__FIGURES__", figures).replace("__KPIS__", kpis) + "\n  " + sf.SOURCE_SIMI + "\n\n  " + s[end:]
    s = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>", "", s, count=1, flags=re.S)
    s = s.replace("</body>", SCRIPT.replace("__VERSION__", hashlib.md5(blob.encode()).hexdigest()[:8]) + "\n</body>", 1)
    out = os.path.join(BASE, SECTION, "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    print("built", out, "| data", os.path.getsize(path), "bytes |", lead)


if __name__ == "__main__":
    main()
