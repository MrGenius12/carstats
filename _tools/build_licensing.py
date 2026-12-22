"""
CarStats.ie | Vehicle licensing dashboard (CSO annual data, native charts)

Builds /licensing/ from the CSO PxStat tables loaded into BigQuery (cso_data)
and exported to CSV (branch site-data of the pipeline repo):
  cso_make_year.csv     all vehicles by make and taxation class, new and used (TEA25)
  cso_fuel_year.csv     all vehicles by fuel and taxation class (TEA27)
  cso_models_year.csv   new private cars by make and model (TEA28)
  cso_county_year.csv   private cars by licensing authority, new and used (TEA29)

CSO counts vehicles licensed for the first time in Ireland, so the figures
cover every vehicle type (motorcycles and tractors too) but only whole years.

Usage (from the repo root):
    python _tools/build_licensing.py <dir with the cso_*.csv files>
"""

import csv
import hashlib
import json
import os
import re
import sys
from collections import defaultdict
from html import escape

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "_tools"))
from build_commercial import PAGE_CSS, TEMPLATE  # noqa: E402
from build_makes import slugify  # noqa: E402

SECTION = "licensing"
# CSO taxation class stem -> (id, label, plural noun used in the summary)
CLASSES = [("Private Cars", "cars", "Private cars", "private cars"),
           ("Goods Vehicles", "goods", "Goods vehicles", "goods vehicles"),
           ("Motor Cycles", "motorcycles", "Motorcycles", "motorcycles"),
           ("Tractors", "tractors", "Tractors", "tractors"),
           ("Other Vehicles", "other", "Other vehicles", "other vehicles")]
STATUS = {"All": "all", "New": "new", "Secondhand": "used"}
FUELS = ["Petrol", "Diesel", "Hybrid", "Electric", "Other fuel types"]
TOP_MAKES = 40


def split_class(tc):
    """'Secondhand Motor Cycles' -> ('used', 'motorcycles')"""
    st, rest = tc.split(" ", 1)
    cid = next(c[1] for c in CLASSES if c[0] == rest)
    return STATUS[st], cid


def nice_make(m):
    return {"Aprilla": "Aprilia", "Mercedes Benz": "Mercedes-Benz", "Massey-Ferguson": "Massey Ferguson"}.get(m, m)


def build_data(src):
    rd = lambda n: list(csv.DictReader(open(os.path.join(src, n), encoding="utf-8")))
    totals = defaultdict(int)                           # (cid, st, year) -> n
    makes = defaultdict(list)                           # (cid, st, year) -> [(make, n)]
    for r in rd("cso_make_year.csv"):
        st, cid = split_class(r["taxation_class"])
        n = int(r["vehicles"])
        totals[(cid, st, r["year"])] += n
        makes[(cid, st, r["year"])].append((nice_make(r["make"]), n))
    fuel = defaultdict(lambda: [0] * len(FUELS))
    for r in rd("cso_fuel_year.csv"):
        st, cid = split_class(r["taxation_class"])
        fuel[(cid, st, r["year"])][FUELS.index(r["fuel"])] += int(r["vehicles"])
    years = sorted({k[2] for k in totals}, key=int)

    logo_dir = os.path.join(BASE, "site-assets", "img", "makes")
    logos = {}
    out = {"years": years, "fuels": FUELS, "classes": []}
    for _, cid, label, noun in CLASSES:
        C = {"id": cid, "label": label, "noun": noun, "total": {}, "fuel": {}, "makes": {}}
        for st in ("new", "used", "all"):
            C["total"][st] = [totals.get((cid, st, y), 0) for y in years]
            C["fuel"][st] = [fuel.get((cid, st, y), [0] * len(FUELS)) for y in years]
            per = {}
            for y in years:
                rows = sorted(makes.get((cid, st, y), []), key=lambda r: -r[1])
                other = sum(n for m, n in rows if m == "All other makes")
                rows = [[m, n] for m, n in rows if m != "All other makes"]
                per[y] = rows[:TOP_MAKES] + ([["All other makes", other + sum(n for _, n in rows[TOP_MAKES:])]] if other or rows[TOP_MAKES:] else [])
                for m, _ in per[y]:
                    sl = slugify(m)
                    if m not in logos and os.path.exists(os.path.join(logo_dir, sl + ".webp")):
                        logos[m] = sl
            C["makes"][st] = per
        out["classes"].append(C)

    models = defaultdict(list)
    for r in rd("cso_models_year.csv"):
        if r["make_model"] in ("Other", "All models"):
            continue
        models[r["year"]].append([r["make_model"], int(r["cars"])])
    out["models"] = {y: sorted(v, key=lambda r: -r[1])[:50] for y, v in models.items()}
    county = defaultdict(dict)
    for r in rd("cso_county_year.csv"):
        county[(r["status"], r["year"])][r["county"]] = int(r["cars"])
    out["county"] = {st: {y: county[(st, y)] for y in sorted({k[1] for k in county}, key=int) if (st, y) in county} for st in ("new", "used", "all")}
    out["logos"] = logos

    # monthly first licensing by type (TEM21), when the export has it
    MCLS = {"Private Cars": "cars", "Goods Vehicles": "goods", "Motor Cycles": "motorcycles", "Tractors": "tractors",
            "Other Vehicles": "other", "Exempt Vehicles": "other",
            "public service vehicles, heavy agricultural and plant machinery and vehicles (NEC)": "other"}
    mp = os.path.join(src, "cso_class_month.csv")
    if os.path.exists(mp):
        mon = defaultdict(lambda: defaultdict(lambda: defaultdict(int)))
        for r in rd("cso_class_month.csv"):
            st, _, rest = r["taxation_class"].partition(" ")
            if st not in ("New", "Secondhand") or rest not in MCLS:
                continue
            k, ym, n = MCLS[rest], r["month"][:7], int(r["vehicles"])
            mon[k][STATUS[st]][ym] += n
            mon[k]["all"][ym] += n
        out["monthly"] = {k: {st: dict(sorted(v.items())) for st, v in d.items()} for k, d in mon.items()}
        out["monthly_latest"] = max(ym for d in mon.values() for v in d.values() for ym in v)
    return out


EXTRA_CSS = """
  .cv-card.map .cv-chart { height: 460px; }
  .lc-note { font-size: 13px; color: #8b949e; margin: -4px 2px 14px; max-width: 900px; line-height: 1.5; }
  .lc-hide { display: none !important; }
"""

BODY = """
  <div class="cv-wrap">
    <div class="cv-bar">
      <div class="cv-seg" id="cv-seg" role="tablist" aria-label="Vehicle type"></div>
      <div class="cv-seg" id="cv-st" role="tablist" aria-label="New or used"><button data-st="new">New</button><button data-st="used">Used imports</button><button data-st="all">All</button></div>
      <select id="cv-year" aria-label="Year"></select>
      <div class="cv-note" id="cv-note"></div>
    </div>
    <div class="cv-kpis" id="cv-kpis">__KPIS__</div>
    <div class="cv-grid">
      <div class="cv-card wide"><h2>Vehicles licensed per year</h2><p class="sub" id="sub-years"></p><div class="cv-chart" id="ch-years"></div></div>
      <div class="cv-card wide" id="card-month"><h2>Vehicles licensed by month</h2><p class="sub" id="sub-month"></p><div class="cv-chart" id="ch-month"></div></div>
      <div class="cv-card"><h2>Top makes</h2><p class="sub" id="sub-make"></p><div class="cv-chart" id="ch-make"></div></div>
      <div class="cv-card"><h2>Fuel type by year</h2><p class="sub" id="sub-fuel"></p><div class="cv-mini-legend" id="fuel-legend"></div><div class="cv-chart" id="ch-fuel"></div></div>
      <div class="cv-card wide"><h2>Top makes over the years</h2><p class="sub" id="sub-trend"></p><div class="cv-chart" id="ch-trend"></div></div>
      <div class="cv-card map lc-cars"><h2>Private cars by county</h2><p class="sub" id="sub-map"></p><div class="cv-chart" id="ch-map"></div></div>
      <div class="cv-card map lc-cars"><h2>Top 20 new car models</h2><p class="sub" id="sub-models"></p><div class="cv-chart" id="ch-models"></div></div>
      <div class="cv-card wide"><h2>All vehicle types</h2><p class="sub" id="sub-all"></p><div class="cv-chart" id="ch-all"></div></div>
      __FIGURES__
    </div>
  </div>
"""

SCRIPT = """
<script src="/site-assets/js/echarts-5.5.1.min.js"></script>
<script>
(function () {
  const C = { text: '#e8eaed', muted: '#8b949e', grid: '#232a33', surface: '#161b22' };
  const FUEL_COLORS = { 'Petrol': '#e76624', 'Diesel': '#338ced', 'Hybrid': '#e24d8b', 'Electric': '#00a888', 'Other fuel types': '#6e7681' };
  const CLASS_COLORS = { cars: '#338ced', goods: '#e76624', motorcycles: '#e24d8b', tractors: '#00a888', other: '#d28e05' };
  const LINE = ['#338ced', '#e76624', '#00a888', '#e24d8b', '#d28e05', '#9d7bea'];
  const STL = { new: 'new', used: 'used imports', all: 'new and used' };
  const fmt = n => n.toLocaleString('en-IE');
  let D, cls = 'cars', st = 'new', year;
  const charts = {};
  const chart = id => charts[id] || (charts[id] = echarts.init(document.getElementById(id), null, { renderer: 'svg' }));
  const base = () => ({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300,
    tooltip: { confine: true, backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text } } });
  const axisCommon = { axisLine: { lineStyle: { color: C.grid } }, axisTick: { show: false }, axisLabel: { color: C.muted }, splitLine: { lineStyle: { color: C.grid } } };
  const shadow = { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } };
  const K = () => D.classes.find(c => c.id === cls);
  const yi = () => D.years.indexOf(year);

  function hbar(id, rows, total, logos) {
    rows = rows.slice().reverse();
    const rich = { t: { color: C.text, fontSize: 12, padding: [0, 0, 0, 8] } };
    if (logos) rows.forEach((r, j) => { const s = D.logos[r[0]]; rich['l' + j] = s ? { width: 27, height: 18, backgroundColor: { image: '/site-assets/img/makes/' + s + '.webp' } } : { width: 27 }; });
    const lab = logos ? { color: C.text, align: 'left', margin: 170, formatter: (v, j) => `{l${j}|}{t|${v.length > 16 ? v.slice(0, 15) + '…' : v}}`, rich }
                      : { color: C.text, width: 150, overflow: 'truncate' };
    chart(id).setOption(Object.assign(base(), {
      grid: logos ? { left: 176, right: 100, top: 4, bottom: 4 } : { left: 8, right: 100, top: 4, bottom: 4, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: shadow, formatter: ps => '<b>' + ps[0].name + '</b>: ' + fmt(ps[0].value) + ' (' + (ps[0].value / total * 100).toFixed(1) + '%)' }),
      xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false } },
      yAxis: Object.assign({ type: 'category', data: rows.map(r => r[0]) }, axisCommon, { axisLabel: lab, axisLine: { show: false } }),
      series: [{ type: 'bar', barWidth: '62%', itemStyle: { color: '#338ced', borderRadius: [0, 3, 3, 0] }, data: rows.map(r => r[1]),
        label: { show: true, position: 'right', color: C.muted, formatter: p => fmt(p.value) + ' (' + (p.value / total * 100).toFixed(1) + '%)' } }]
    }), true);
  }

  function render() {
    const c = K(), i = yi(), tot = c.total[st][i], prev = i > 0 ? c.total[st][i - 1] : 0;
    const mk = c.makes[st][year] || [], named = mk.filter(r => r[0] !== 'All other makes');
    const f = c.fuel[st][i], ft = f.reduce((a, b) => a + b, 0) || 1;
    const ev = f[D.fuels.indexOf('Electric')] / ft * 100, hy = f[D.fuels.indexOf('Hybrid')] / ft * 100;
    const d = prev ? (tot - prev) / prev * 100 : null;
    const kp = [
      [c.label + ' ' + year, fmt(tot), d, 'vs ' + (year - 1)],
      ['Top make', named.length ? named[0][0] : '–', null, named.length ? fmt(named[0][1]) + ' vehicles' : ''],
      ['Electric share', ev.toFixed(1) + '%', null, year + ', ' + STL[st]],
      ['Hybrid share', hy.toFixed(1) + '%', null, year + ', ' + STL[st]]
    ];
    document.getElementById('cv-kpis').innerHTML = kp.map(([l, v, dd, note]) => {
      let x = '<div class="d">' + note + '</div>';
      if (dd !== null && isFinite(dd)) x = '<div class="d ' + (dd >= 0 ? 'up' : 'down') + '">' + (dd >= 0 ? '▲ ' : '▼ ') + Math.abs(dd).toFixed(1) + '% ' + note + '</div>';
      return '<div class="cv-kpi"><div class="l">' + l + '</div><div class="v">' + v + '</div>' + x + '</div>';
    }).join('');

    // per year: new and used stacked
    const ys = D.years;
    document.getElementById('sub-years').textContent = c.label + ' licensed for the first time, new and used imports. Click a year to select it';
    chart('ch-years').setOption(Object.assign(base(), {
      legend: { data: ['New', 'Used imports'], top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8 },
      grid: { left: 56, right: 16, top: 36, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: shadow, formatter: ps => { const t = ps.reduce((a, p) => a + p.value, 0);
        return '<b>' + ps[0].name + '</b>: ' + fmt(t) + '<br>' + ps.map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + (p.value / (t || 1) * 100).toFixed(1) + '%)').join('<br>'); } }),
      xAxis: Object.assign({ type: 'category', data: ys }, axisCommon, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon),
      series: [['New', 'new', '#338ced'], ['Used imports', 'used', '#d28e05']].map(([n, k, col]) => ({ name: n, type: 'bar', stack: 't', barWidth: '60%',
        itemStyle: { color: col, borderColor: C.surface, borderWidth: 1 },
        data: c.total[k].map((v, j) => ({ value: v, itemStyle: { opacity: ys[j] === year ? 1 : 0.55 } })) }))
    }), true);

    const shown = named.slice(0, 15);
    document.getElementById('sub-make').textContent = year + ', ' + STL[st] + '. Share of all ' + c.noun;
    hbar('ch-make', shown, tot || 1, true);

    // fuel mix, 100% stacked
    document.getElementById('sub-fuel').textContent = 'Share of ' + STL[st] + ' ' + c.noun + ' by fuel';
    document.getElementById('fuel-legend').innerHTML = D.fuels.map(x => '<span><i style="background:' + FUEL_COLORS[x] + '"></i>' + x + '</span>').join('');
    const mix = c.fuel[st].map(r => { const s = r.reduce((a, b) => a + b, 0) || 1; return r.map(v => v / s * 100); });
    chart('ch-fuel').setOption(Object.assign(base(), {
      grid: { left: 8, right: 16, top: 4, bottom: 4, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: shadow, formatter: ps => '<b>' + ps[0].name + '</b><br>' + ps.filter(p => p.value > 0).map(p => p.marker + p.seriesName + ': ' + p.value.toFixed(1) + '%').join('<br>') }),
      xAxis: { type: 'value', max: 100, axisLabel: { color: C.muted, formatter: '{value}%' }, splitLine: { lineStyle: { color: C.grid } } },
      yAxis: Object.assign({ type: 'category', data: ys, inverse: true }, axisCommon, { axisLabel: { color: C.text }, axisLine: { show: false } }),
      series: D.fuels.map((x, k) => ({ name: x, type: 'bar', stack: 'm', barWidth: '60%', itemStyle: { color: FUEL_COLORS[x], borderColor: C.surface, borderWidth: 1 },
        data: mix.map(r => +r[k].toFixed(2)) }))
    }), true);

    // top makes over the years
    const top = named.slice(0, 6).map(r => r[0]);
    document.getElementById('sub-trend').textContent = 'Vehicles per year for the top ' + top.length + ' makes of ' + year + ', ' + STL[st];
    chart('ch-trend').setOption(Object.assign(base(), {
      legend: { data: top, top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8 },
      grid: { left: 56, right: 24, top: 36, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', order: 'valueDesc', valueFormatter: v => v == null ? '–' : fmt(v) }),
      xAxis: Object.assign({ type: 'category', data: ys, boundaryGap: false }, axisCommon, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon),
      series: top.map((m, k) => ({ name: m, type: 'line', symbol: 'circle', symbolSize: 6, lineStyle: { width: 2 }, itemStyle: { color: LINE[k] },
        data: ys.map(y => { const r = (c.makes[st][y] || []).find(r => r[0] === m); return r ? r[1] : 0; }) }))
    }), true);

    // month by month: the chosen year, the year before and the latest year (CSO monthly table)
    renderMonthly();

    // cars only: county map and top models
    document.querySelectorAll('.lc-cars').forEach(el => el.classList.toggle('lc-hide', cls !== 'cars'));
    if (cls === 'cars') { renderMap(); renderModels(); }

    // all vehicle types, stacked
    document.getElementById('sub-all').textContent = 'All vehicles licensed for the first time, ' + STL[st] + ', by type';
    chart('ch-all').setOption(Object.assign(base(), {
      legend: { data: D.classes.map(k => k.label), top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8 },
      grid: { left: 64, right: 16, top: 36, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: shadow, formatter: ps => { const t = ps.reduce((a, p) => a + p.value, 0);
        return '<b>' + ps[0].name + '</b>: ' + fmt(t) + '<br>' + ps.map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + (p.value / (t || 1) * 100).toFixed(1) + '%)').join('<br>'); } }),
      xAxis: Object.assign({ type: 'category', data: ys }, axisCommon, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon),
      series: D.classes.map(k => ({ name: k.label, type: 'bar', stack: 'a', barWidth: '60%', itemStyle: { color: CLASS_COLORS[k.id], borderColor: C.surface, borderWidth: 1 }, data: k.total[st] }))
    }), true);
  }

  function renderMonthly() {
    const card = document.getElementById('card-month');
    const M = D.monthly && D.monthly[cls] && D.monthly[cls][st];
    if (!M) { card.style.display = 'none'; return; }
    card.style.display = '';
    const MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    const latest = D.monthly_latest, ly = latest.slice(0, 4), lm = +latest.slice(5);
    const ys = [...new Set([String(+year - 1), year, ly])].filter(y => Object.keys(M).some(k => k.startsWith(y + '-'))).sort();
    const cols = ['#4b535e', '#338ced', '#e76624', '#00a888'];
    const tot = (y, upto) => Object.entries(M).filter(([k]) => k.startsWith(y + '-') && +k.slice(5) <= upto).reduce((a, [, v]) => a + v, 0);
    const cur = tot(ly, lm), prev = tot(String(+ly - 1), lm), ch = prev ? (cur - prev) / prev * 100 : 0;
    document.getElementById('sub-month').textContent = K().label + ', ' + STL[st] + ', each month. ' + ly + ' so far (Jan to ' + MON[lm - 1] + '): ' + fmt(cur) + ', ' + (ch >= 0 ? 'up ' : 'down ') + Math.abs(ch).toFixed(1) + '% on the same months of ' + (+ly - 1);
    chart('ch-month').setOption(Object.assign(base(), {
      legend: { data: ys, top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8, itemGap: 18 },
      grid: { left: 52, right: 20, top: 36, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: C.muted } }, valueFormatter: v => v == null ? '–' : fmt(v) }),
      xAxis: Object.assign({ type: 'category', data: MON, boundaryGap: false }, axisCommon, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon),
      series: ys.map((y, i) => ({ name: y, type: 'line', symbol: 'circle', symbolSize: 7, showSymbol: y === ly,
        lineStyle: { width: y === ly ? 3 : 2 }, itemStyle: { color: cols[cols.length - ys.length + i] },
        data: MON.map((m, j) => { const v = M[y + '-' + String(j + 1).padStart(2, '0')]; return v == null ? null : v; }) }))
    }), true);
  }

  function renderMap() {
    const yrs = Object.keys(D.county[st]);
    const y = D.county[st][year] ? year : yrs[yrs.length - 1];
    const c = D.county[st][y] || {}; const all = Object.values(c).reduce((a, b) => a + b, 0);
    const max = Math.max(1, ...Object.values(c));
    const w = document.getElementById('ch-map').clientWidth;
    document.getElementById('sub-map').textContent = y + ', ' + STL[st] + ' private cars by licensing authority' + (y !== year ? ' (county data starts in ' + yrs[0] + ')' : '');
    const data = Object.keys(c).map(k => ({ name: k, value: Math.sqrt(c[k]), n: c[k], label: { color: Math.sqrt(c[k]) > 0.7 * Math.sqrt(max) ? '#0d1117' : '#e8eaed' } }));
    data.push({ name: 'Northern Ireland', value: null, itemStyle: { areaColor: '#1f242c' }, emphasis: { disabled: true }, label: { show: false }, tooltip: { show: false } });
    chart('ch-map').setOption(Object.assign(base(), {
      tooltip: Object.assign(base().tooltip, { trigger: 'item', formatter: p => !p.data || p.data.n == null ? '' : '<b>' + p.name + '</b>: ' + fmt(p.data.n) + ' (' + (p.data.n / (all || 1) * 100).toFixed(1) + '%)' }),
      visualMap: { show: true, type: 'continuous', min: 0, max: Math.sqrt(max), calculable: false, hoverLink: false, left: 4, bottom: 4, itemHeight: 110, itemWidth: 10,
        text: [fmt(max), '0'], textStyle: { color: C.muted, fontSize: 11 }, seriesIndex: 0, inRange: { color: ['#16263d', '#1d4f8f', '#338ced', '#a9d1ff'] } },
      series: [{ type: 'map', map: 'ireland', roam: false, showLegendSymbol: false, select: { disabled: true }, nameProperty: 'name', layoutCenter: ['50%', '50%'], layoutSize: '96%',
        itemStyle: { borderColor: '#0d1117', borderWidth: 1, areaColor: '#16263d' }, emphasis: { label: { show: true, color: '#fff' }, itemStyle: { areaColor: '#e76624' } },
        label: { show: w >= 420, fontSize: 9, formatter: p => p.data && p.data.n ? p.name : '' }, data }]
    }), true);
  }

  function renderModels() {
    const yrs = Object.keys(D.models);
    const y = D.models[year] ? year : null;
    const rows = y ? D.models[y].slice(0, 20) : [];
    document.getElementById('sub-models').textContent = y ? y + ', new private cars (CSO). Models are not split by new and used' : 'CSO model data starts in ' + yrs[0];
    const t = K().total.new[yi()] || 1;
    hbar('ch-models', rows, t, false);
  }

  function setup() {
    const seg = document.getElementById('cv-seg');
    seg.innerHTML = D.classes.map(c => '<button role="tab" data-c="' + c.id + '">' + c.label + '</button>').join('');
    seg.addEventListener('click', e => { const b = e.target.closest('button'); if (b) { cls = b.dataset.c; sync(); } });
    document.getElementById('cv-st').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { st = b.dataset.st; sync(); } });
    document.getElementById('cv-year').addEventListener('change', e => { year = e.target.value; sync(); });
    chart('ch-years').on('click', p => { year = D.years[p.dataIndex]; sync(); });
    const p = new URLSearchParams(location.search);
    if (D.classes.some(c => c.id === p.get('type'))) cls = p.get('type');
    if (['new', 'used', 'all'].includes(p.get('st'))) st = p.get('st');
    year = D.years.includes(p.get('year')) ? p.get('year') : D.years[D.years.length - 1];
    document.getElementById('cv-note').textContent = 'CSO data for full years ' + D.years[0] + ' to ' + D.years[D.years.length - 1];
    sync();
    window.addEventListener('resize', () => Object.values(charts).forEach(c => c.resize()));
  }
  function sync() {
    document.querySelectorAll('#cv-seg button').forEach(b => { b.classList.toggle('on', b.dataset.c === cls); b.setAttribute('aria-selected', b.dataset.c === cls); });
    document.querySelectorAll('#cv-st button').forEach(b => { b.classList.toggle('on', b.dataset.st === st); b.setAttribute('aria-selected', b.dataset.st === st); });
    document.getElementById('cv-year').innerHTML = D.years.slice().reverse().map(y => '<option value="' + y + '"' + (y === year ? ' selected' : '') + '>' + y + '</option>').join('');
    const u = new URL(location); u.searchParams.set('type', cls); u.searchParams.set('st', st); u.searchParams.set('year', year); history.replaceState(null, '', u);
    setTimeout(render, 0);
  }
  Promise.all([fetch('/site-assets/data/licensing.json?v=__VERSION__').then(r => r.json()),
    fetch('/site-assets/data/explore/ireland.geojson?v=1').then(r => r.json())])
    .then(([d, g]) => { D = d; echarts.registerMap('ireland', g); setup(); });
})();
</script>
"""


def static_parts(D):
    """Summary in words, KPI cards for new private cars and small tables, so the figures are in the HTML."""
    y = D["years"][-1]
    i = len(D["years"]) - 1
    fmt = lambda n: f"{n:,}"
    texts, tables = [], []
    for c in D["classes"]:
        new, used = c["total"]["new"][i], c["total"]["used"][i]
        prev = c["total"]["all"][i - 1]
        allv = new + used
        ch = (allv - prev) / prev * 100 if prev else 0
        top = [r for r in c["makes"]["all"][y] if r[0] != "All other makes"][:3]
        texts.append(f"In {y}, {fmt(allv)} {c['noun']} were licensed for the first time in Ireland "
                     f"({fmt(new)} new and {fmt(used)} used imports), {abs(ch):.1f}% {'more' if ch >= 0 else 'fewer'} than in {int(y) - 1}. "
                     f"The top makes were " + ", ".join(f"{escape(m)} ({fmt(n)})" for m, n in top) + ".")
        rows = "".join(f"<tr><td>{k + 1}</td><td>{escape(m)}</td><td>{fmt(n)}</td></tr>"
                       for k, (m, n) in enumerate([r for r in c["makes"]["all"][y] if r[0] != "All other makes"][:10]))
        tables.append(f'<div><h3>{escape(c["label"])}: top 10 makes, {y}</h3><table class="cv-table"><tr><th>#</th><th>Make</th><th>Vehicles</th></tr>{rows}</table></div>')
    mrows = "".join(f"<tr><td>{k + 1}</td><td>{escape(m)}</td><td>{fmt(n)}</td></tr>" for k, (m, n) in enumerate(D["models"][y][:10]))
    tables.insert(1, f'<div><h3>Top 10 new car models, {y}</h3><table class="cv-table"><tr><th>#</th><th>Model</th><th>Cars</th></tr>{mrows}</table></div>')
    card = (f'<div class="cv-card wide"><h2>{y} in numbers</h2><p class="cv-summary">' + "</p><p class=\"cv-summary\">".join(texts)
            + '</p><div class="cv-figs">' + "".join(tables) + "</div>"
            '<p class="lc-note" style="margin-top:12px">CSO counts vehicles licensed for the first time in Ireland, by year. Licensing means motor tax paid for the first time, so the vehicle is on the road. '
            'Used means second-hand vehicles imported and taxed here for the first time. The figures differ slightly from SIMI registrations.</p></div>')
    c = D["classes"][0]
    f = c["fuel"]["new"][i]
    ft = sum(f) or 1
    tot, prev = c["total"]["new"][i], c["total"]["new"][i - 1]
    top = [r for r in c["makes"]["new"][y] if r[0] != "All other makes"][0]
    kpis = (f'<div class="cv-kpi"><div class="l">Private cars {y}</div><div class="v">{fmt(tot)}</div><div class="d">vs {int(y) - 1}: {fmt(prev)}</div></div>'
            f'<div class="cv-kpi"><div class="l">Top make</div><div class="v">{escape(top[0])}</div><div class="d">{fmt(top[1])} vehicles</div></div>'
            f'<div class="cv-kpi"><div class="l">Electric share</div><div class="v">{f[FUELS.index("Electric")] / ft * 100:.1f}%</div><div class="d">{y}, new</div></div>'
            f'<div class="cv-kpi"><div class="l">Hybrid share</div><div class="v">{f[FUELS.index("Hybrid")] / ft * 100:.1f}%</div><div class="d">{y}, new</div></div>')
    allv = sum(k["total"]["all"][i] for k in D["classes"])
    lead = f"{fmt(allv)} vehicles were licensed for the first time in Ireland in {y}, of them {fmt(D['classes'][0]['total']['all'][i])} private cars."
    return kpis, card, lead


def main():
    src = sys.argv[1]
    D = build_data(src)
    import static_figures as sf
    kpis, figures, lead = static_parts(D)
    path = os.path.join(BASE, "site-assets", "data", "licensing.json")
    blob = json.dumps(D, separators=(",", ":"))
    open(path, "w", encoding="utf-8").write(blob)

    s = open(TEMPLATE, encoding="utf-8").read()
    title = "Vehicle Licensing in Ireland: Cars, Vans, Motorcycles and Tractors (CSO) | CarStats.ie"
    url = f"https://carstats.ie/{SECTION}/"
    desc = lead + (" Vehicles licensed for the first time in Ireland each year since " + D["years"][0] +
                   ", new and used imports, by type, make, fuel and county, based on CSO data.")
    s = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + desc + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + title + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": "https://carstats.ie/"},
        {"@type": "ListItem", "position": 2, "name": "Vehicle Licensing", "item": url}]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    s = s.replace("</style>", PAGE_CSS + sf.CSS + EXTRA_CSS + "</style>", 1)
    s = re.sub(r'<div class="breadcrumb">.*?</div>',
               '<div class="breadcrumb"><a href="/">CarStats.ie</a> / Vehicle Licensing</div>', s, count=1, flags=re.S)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)',
               r"\1Vehicle Licensing\2Every vehicle licensed for the first time in Ireland, from cars to motorcycles and tractors (CSO data). <a href='/about-the-data/' style='color:#4f8cff;text-decoration:none'>How this differs from registrations</a>\3",
               s, count=1, flags=re.S)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', '', s)
    start = s.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s.index('<section class="feedback-section">')
    body = BODY.strip().replace("__FIGURES__", figures).replace("__KPIS__", kpis)
    s = s[:start] + body + "\n\n  " + s[end:]
    s = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>", "", s, count=1, flags=re.S)
    s = s.replace("</body>", SCRIPT.replace("__VERSION__", hashlib.md5(blob.encode()).hexdigest()[:8]) + "\n</body>", 1)
    out = os.path.join(BASE, SECTION, "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    print("built", out, "| data", os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
