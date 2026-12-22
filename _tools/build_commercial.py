"""
CarStats.ie | Commercial vehicles dashboard (native charts)

Builds /commercial/ without Looker Studio: the data is a small
JSON file made from the CSV export of BigQuery (branch site-data of the pipeline
repo), the charts are drawn in the page with ECharts in the site's dark theme.

Usage (from the repo root):
    python _tools/build_commercial.py <dir with commercial_monthly.csv and commercial_ytd.csv>
"""

import os
import re
import csv
import sys
import json
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SECTION = "commercial"
TEMPLATE = os.path.join(BASE, "_tools", "page_template.html")
SEGMENTS = [("lcv", "Vans (LCV)"), ("hcv", "Trucks (HCV)"), ("bus", "Buses"),
            ("lcv_used", "Vans (LCV)"), ("hcv_used", "Trucks (HCV)"), ("bus_used", "Buses")]
ENGINE_GROUP = {
    "Diesel": "Diesel", "Petrol": "Petrol", "Electric": "Electric",
    "Petrol Electric (Hybrid)": "Hybrid", "Diesel Electric (Hybrid)": "Hybrid",
    "Petrol/Plug-In Electric Hybrid": "Plug-in hybrid", "Diesel/Plug-In Electric Hybrid": "Plug-in hybrid",
}
ENGINES = ["Petrol", "Diesel", "Gas and other", "Hybrid", "Plug-in hybrid", "Electric"]


def group_engine(e):
    return ENGINE_GROUP.get(e, "Gas and other")


def kg_key(item):
    m = re.match(r"(\d+)", item)
    return int(m.group(1)) if m else 10 ** 9


def build_data(src):
    monthly = defaultdict(int)          # (seg, 'YYYY-MM', engine) -> n
    for r in csv.DictReader(open(os.path.join(src, "commercial_monthly.csv"), encoding="utf-8")):
        monthly[(r["segment"], r["date"][:7], group_engine(r["engine_type"]))] += int(r["registrations"])
    ytd = defaultdict(int)              # (seg, year, breakdown, item, engine) -> n
    through = {}
    for r in csv.DictReader(open(os.path.join(src, "commercial_ytd.csv"), encoding="utf-8")):
        ytd[(r["segment"], r["year"], r["breakdown"], r["item"], group_engine(r["engine_type"]))] += int(r["registrations"])
        through[(r["segment"], r["year"])] = r["data_through"][:7]

    out = {"engines": ENGINES, "segments": []}
    for seg, label in SEGMENTS:
        months = sorted({k[1] for k in monthly if k[0] == seg})
        if not months:
            continue
        m_rows = [[ym] + [monthly.get((seg, ym, e), 0) for e in ENGINES] for ym in months]
        years = sorted({k[1] for k in ytd if k[0] == seg})
        breakdowns = {}
        for y in years:
            per = {}
            for bd in ("Make", "County", "Weight"):
                items = defaultdict(lambda: [0] * len(ENGINES))
                for (s, yy, b, item, e), n in ytd.items():
                    if s == seg and yy == y and b == bd:
                        items[item][ENGINES.index(e)] += n
                if not items:
                    continue
                rows = [[item] + v for item, v in items.items()]
                if bd == "Weight":
                    rows.sort(key=lambda r: kg_key(r[0]))
                else:
                    rows.sort(key=lambda r: -sum(r[1:]))
                per[bd] = rows
            breakdowns[y] = {"through": through[(seg, y)], **per}
        out["segments"].append({"id": seg, "label": label, "monthly": m_rows, "years": breakdowns})
    out["latest_month"] = max(r[0] for s in out["segments"] for r in s["monthly"])
    return out


PAGE_CSS = """
  .cv-wrap { width: 100%; max-width: 1400px; }
  .cv-bar { display: flex; flex-wrap: wrap; align-items: center; gap: 12px; margin-bottom: 16px; }
  .cv-seg { display: inline-flex; gap: 4px; padding: 3px; background: #161b22; border: 1px solid #2a2f38; border-radius: 8px; }
  .cv-seg button { font: inherit; font-size: 14px; padding: 7px 14px; border: 0; border-radius: 6px; background: transparent; color: #8b949e; cursor: pointer; }
  .cv-seg button:hover { color: #fff; }
  .cv-seg button.on { background: #2F6FED; color: #fff; }
  .cv-bar select { font: inherit; font-size: 14px; padding: 7px 10px; background: #161b22; color: #e8eaed; border: 1px solid #2a2f38; border-radius: 8px; }
  .cv-bar .cv-note { margin-left: auto; font-size: 13px; color: #8b949e; }
  .cv-kpis { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 12px; }
  .cv-kpi { background: #161b22; border: 1px solid #2a2f38; border-radius: 12px; padding: 16px 18px; }
  .cv-kpi .l { font-size: 13px; color: #8b949e; }
  .cv-kpi .v { font-size: 28px; font-weight: 600; margin-top: 6px; color: #e8eaed; }
  .cv-kpi .d { font-size: 13px; margin-top: 4px; color: #8b949e; }
  .cv-kpi .d.up { color: #3fb950; } .cv-kpi .d.down { color: #f85149; }
  .cv-legend { display: flex; flex-wrap: wrap; gap: 6px 16px; font-size: 13px; color: #8b949e; margin: 4px 2px 12px; }
  .cv-legend i { display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 6px; vertical-align: -1px; }
  .cv-kpis { margin-bottom: 12px; }
  .cv-mini-legend { display: flex; flex-wrap: wrap; gap: 4px 12px; font-size: 12px; color: #8b949e; margin: 0 0 8px; }
  .cv-mini-legend i { display: inline-block; width: 9px; height: 9px; border-radius: 2px; margin-right: 5px; vertical-align: -1px; }
  .cv-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
  .cv-card { background: #161b22; border: 1px solid #2a2f38; border-radius: 12px; padding: 16px 18px 8px; min-width: 0; }
  .cv-card.wide { grid-column: 1 / -1; }
  .cv-card h2 { font-size: 15px; font-weight: 600; margin: 0 0 2px; color: #e8eaed; }
  .cv-card .sub { font-size: 12px; color: #8b949e; margin: 0 0 6px; }
  .cv-chart { width: 100%; height: 320px; }
  .cv-card.wide .cv-chart { height: 340px; }
  .cv-years { display: flex; flex-wrap: wrap; gap: 6px; margin: 2px 0 6px; align-items: center; }
  .cv-years button { font: inherit; font-size: 12px; padding: 3px 9px; border-radius: 999px; border: 1px solid #2a2f38; background: transparent; color: #8b949e; cursor: pointer; }
  .cv-years button:hover { color: #fff; border-color: #444c56; }
  .cv-years button.on { color: #e8eaed; background: #0f1419; }
  .cv-years button i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 5px; }
  .cv-years-sep { width: 1px; height: 18px; background: #2a2f38; margin: 0 4px; }
  .cv-chips { display: flex; flex-wrap: wrap; gap: 6px; }
  .cv-chips button { font: inherit; font-size: 13px; padding: 5px 10px; border-radius: 999px; border: 1px solid #2F6FED; background: rgba(47,111,237,.15); color: #e8eaed; cursor: pointer; }
  .cv-chips button b { margin-left: 6px; color: #8b949e; font-weight: 400; }
  .cv-hint { font-size: 12px; color: #8b949e; margin: -6px 2px 12px; }
  .cv-card.map .cv-chart { height: 460px; }
  @media (max-width: 900px) {
    .cv-kpis { grid-template-columns: repeat(2, minmax(0, 1fr)); }
    .cv-grid { grid-template-columns: minmax(0, 1fr); }
    .cv-bar .cv-note { margin-left: 0; width: 100%; }
    .cv-kpi .v { font-size: 22px; }
  }
"""

BODY = """
  <div class="cv-wrap">
    <div class="cv-bar">
      <div class="cv-seg" id="cv-seg" role="tablist" aria-label="Vehicle type"></div>
      <div class="cv-seg" id="cv-reg" role="tablist" aria-label="New or used imports"><button data-reg="new">New</button><button data-reg="used">Used imports</button></div>
      <select id="cv-year" aria-label="Year"></select>
      <div class="cv-chips" id="cv-chips"></div>
      <div class="cv-note" id="cv-note"></div>
    </div>
    <div class="cv-kpis" id="cv-kpis"></div>
    <p class="cv-hint">Click an engine type in any chart to filter the whole page. Click it again to clear.</p>
    <div class="cv-grid">
      <div class="cv-card wide"><h2>Registrations by month</h2><p class="sub" id="sub-month"></p><div class="cv-years" id="cv-years" aria-label="Years to compare"></div><div class="cv-chart" id="ch-month"></div></div>
      <div class="cv-card"><h2>Top 10 makes</h2><p class="sub" id="sub-make"></p><div class="cv-mini-legend"></div><div class="cv-chart" id="ch-make"></div></div>
      <div class="cv-card"><h2>Engine type by year</h2><p class="sub">Share of registrations, year to date</p><div class="cv-mini-legend"></div><div class="cv-chart" id="ch-engine"></div></div>
      <div class="cv-card map"><h2>Registrations by county</h2><p class="sub" id="sub-map"></p><div class="cv-chart" id="ch-map"></div></div>
      <div class="cv-card map"><h2>Top 12 counties</h2><p class="sub" id="sub-county"></p><div class="cv-mini-legend"></div><div class="cv-chart" id="ch-county"></div></div>
      <div class="cv-card wide"><h2>Top makes over the years</h2><p class="sub" id="sub-trend"></p><div class="cv-chart" id="ch-trend"></div></div>
      <div class="cv-card"><h2>New vs used imports</h2><p class="sub" id="sub-nvu"></p><div class="cv-chart" id="ch-nvu"></div></div>
      <div class="cv-card" id="card-weight"><h2>Weight class</h2><p class="sub" id="sub-weight"></p><div class="cv-mini-legend"></div><div class="cv-chart" id="ch-weight"></div></div>
      __FIGURES__
    </div>
  </div>
"""

SCRIPT = """
<script src="/site-assets/js/echarts-5.5.1.min.js"></script>
<script>
(function () {
  const C = { text: '#e8eaed', muted: '#8b949e', grid: '#232a33', surface: '#161b22' };
  const ENGINE_COLORS = { 'Petrol': '#e76624', 'Diesel': '#338ced', 'Gas and other': '#6e7681',
    'Hybrid': '#e24d8b', 'Plug-in hybrid': '#d28e05', 'Electric': '#00a888' };
  const YEAR_COLORS = ['#338ced', '#e76624', '#00a888', '#e24d8b', '#d28e05', '#9d7bea'];
  const GREY = '#4b535e';
  let picked = null;  // year -> colour, in order picked
  const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const fmt = n => n.toLocaleString('en-IE');
  const monthName = ym => MONTHS[+ym.slice(5, 7) - 1] + ' ' + ym.slice(0, 4);
  let DATA, LOGOS = {}, seg, year, type = 'lcv', reg = 'new', eng = '';
  const segOf = () => type + (reg === 'used' ? '_used' : '');
  // engine filter: keep only the chosen engine's column
  const fe = r => !eng ? r : [r[0]].concat(DATA.engines.map((e, i) => e === eng ? r[i + 1] : 0));
  const fr = (rows, keep) => { rows = (rows || []).map(fe).filter(r => sumRow(r) > 0); return keep ? rows : rows.sort((a, b) => sumRow(b) - sumRow(a)); };
  const charts = {};
  const chart = id => charts[id] || (charts[id] = echarts.init(document.getElementById(id), null, { renderer: 'svg' }));
  const base = () => ({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300,
    tooltip: { confine: true, backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text } } });
  const axisCommon = { axisLine: { lineStyle: { color: C.grid } }, axisTick: { show: false }, axisLabel: { color: C.muted }, splitLine: { lineStyle: { color: C.grid } } };

  function sumRow(r) { let s = 0; for (let i = 1; i < r.length; i++) s += r[i]; return s; }

  function render() {
    const S = DATA.segments.find(s => s.id === seg);
    const Y = S.years[year];
    const latestYear = Object.keys(S.years).sort().pop();
    const through = Y.through, partial = through.slice(5) !== '12';
    const period = partial ? 'Jan to ' + MONTHS[+through.slice(5) - 1] + ' ' + year : 'Full year ' + year;
    document.getElementById('cv-note').textContent = 'Data current through ' + monthName(DATA.latest_month);

    // KPIs from the monthly series: same months, this year vs last year
    const lastM = +through.slice(5);
    const MON = S.monthly.map(fe);
    const tot = y => MON.filter(r => r[0].slice(0, 4) === String(y) && +r[0].slice(5) <= lastM).reduce((a, r) => a + sumRow(r), 0);
    const cur = tot(year), prev = tot(+year - 1);
    const all = Y.Make || [], makes = fr(Y.Make);
    const engTot = DATA.engines.map((e, i) => all.reduce((a, r) => a + r[i + 1], 0));
    const allT = engTot.reduce((a, b) => a + b, 0) || 1;
    const shareEng = eng || 'Electric';
    const ev = engTot[DATA.engines.indexOf(shareEng)] / allT * 100;
    const lastRow = MON.filter(r => r[0].slice(0, 4) === String(year)).pop();
    const k = [
      [partial ? 'Registrations YTD' : 'Registrations ' + year, fmt(cur), prev ? ((cur - prev) / prev * 100) : null, 'vs ' + (partial ? 'same months ' : '') + (year - 1)],
      ['Top make', makes.length ? makes[0][0] : '–', null, makes.length ? fmt(sumRow(makes[0])) + ' registrations' : ''],
      [shareEng + ' share', ev.toFixed(1) + '%', null, period],
      ['Latest month', lastRow ? fmt(sumRow(lastRow)) : '–', null, lastRow ? monthName(lastRow[0]) : '']
    ];
    document.getElementById('cv-kpis').innerHTML = k.map(([l, v, d, note]) => {
      let dd = '<div class="d">' + note + '</div>';
      if (d !== null && isFinite(d)) dd = '<div class="d ' + (d >= 0 ? 'up' : 'down') + '">' + (d >= 0 ? '▲ ' : '▼ ') + Math.abs(d).toFixed(1) + '% ' + note + '</div>';
      return '<div class="cv-kpi"><div class="l">' + l + '</div><div class="v">' + v + '</div>' + dd + '</div>';
    }).join('');

    renderMonthly();

    // Horizontal stacked bars by engine type
    function hbar(id, rows, n, logos) {
      const total = rows.reduce((a, r) => a + sumRow(r), 0);
      rows = rows.slice(0, n).reverse();
      // brand logo chips before make names (site-assets/img/makes, see _tools/import_logos.py)
      const rich = { t: { color: C.text, fontSize: 12, padding: [0, 0, 0, 8] } };
      if (logos) rows.forEach((r, j) => { rich['l' + j] = LOGOS[r[0]] ? { width: 27, height: 18, backgroundColor: { image: '/site-assets/img/makes/' + LOGOS[r[0]] + '.webp' } } : { width: 27 }; });
      const lab = logos ? { color: C.text, align: 'left', margin: 170, formatter: (v, j) => `{l${j}|}{t|${v.length > 16 ? v.slice(0, 15) + '…' : v}}`, rich }
                        : { color: C.text, width: 120, overflow: 'truncate' };
      chart(id).setOption(Object.assign(base(), {
        legend: { show: false },
        grid: logos ? { left: 176, right: 100, top: 4, bottom: 4 } : { left: 8, right: 100, top: 4, bottom: 4, containLabel: true },
        tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } },
          formatter: ps => { const t = ps.reduce((a, p) => a + (p.value || 0), 0); return '<b>' + ps[0].name + '</b>: ' + fmt(t) + ' (' + (t / total * 100).toFixed(1) + '% of all)<br>' +
            ps.filter(p => p.value).map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + (p.value / t * 100).toFixed(1) + '%)').join('<br>'); } }),
        xAxis: Object.assign({ type: 'value', axisLabel: { show: false } }, { splitLine: { show: false }, axisLine: { show: false } }),
        yAxis: Object.assign({ type: 'category', data: rows.map(r => r[0]) }, axisCommon, { axisLabel: lab, axisLine: { show: false } }),
        series: DATA.engines.map((e, i) => ({ name: e, type: 'bar', stack: 't', barWidth: '62%', itemStyle: { color: ENGINE_COLORS[e], borderColor: C.surface, borderWidth: 1 },
          emphasis: { focus: 'none' }, data: rows.map(r => r[i + 1]),
          label: i === DATA.engines.length - 1 ? { show: true, position: 'right', color: C.muted, formatter: p => { const v = sumRow(rows[p.dataIndex]); return fmt(v) + ' (' + (v / total * 100).toFixed(1) + '%)'; } } : undefined }))
      }), true);
    }
    // the label on the last (often zero) series sits at the end of the full bar
    hbar('ch-make', makes, 10, true);
    document.getElementById('sub-make').textContent = period + ', by engine type';
    hbar('ch-county', fr(Y.County), 12);
    renderMap(fr(Y.County), period);
    renderTrend(S);
    renderNvu();
    document.getElementById('sub-county').textContent = period + ', by engine type';
    const wc = document.getElementById('card-weight');
    if (Y.Weight && Y.Weight.length) {
      wc.style.display = '';
      hbar('ch-weight', fr(Y.Weight, true), 20);
      document.getElementById('sub-weight').textContent = period + ', gross vehicle weight';
    } else { wc.style.display = 'none'; }

    // Engine mix by year, 100% stacked
    const ys = Object.keys(S.years).sort();
    const mix = ys.map(y => { const m = S.years[y].Make || []; const t = DATA.engines.map((e, i) => m.reduce((a, r) => a + r[i + 1], 0)); const s = t.reduce((a, b) => a + b, 0) || 1; return t.map(v => v / s * 100); });
    chart('ch-engine').setOption(Object.assign(base(), {
      legend: { show: false },
      grid: { left: 8, right: 16, top: 4, bottom: 4, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } },
        formatter: ps => '<b>' + ps[0].name + '</b><br>' + ps.filter(p => p.value > 0).map(p => p.marker + p.seriesName + ': ' + p.value.toFixed(1) + '%').join('<br>') }),
      xAxis: { type: 'value', max: 100, axisLabel: { color: C.muted, formatter: '{value}%' }, splitLine: { lineStyle: { color: C.grid } } },
      yAxis: Object.assign({ type: 'category', data: ys.map(y => S.years[y].through.slice(5) === '12' ? y : y + ' YTD') }, axisCommon, { axisLabel: { color: C.text }, axisLine: { show: false } }),
      series: DATA.engines.map((e, i) => ({ name: e, type: 'bar', stack: 'm', barWidth: '55%', itemStyle: { color: ENGINE_COLORS[e], borderColor: C.surface, borderWidth: 1, opacity: !eng || e === eng ? 1 : 0.2 },
        data: mix.map(r => +r[i].toFixed(2)) }))
    }), true);
  }

  function renderMap(rows, period) {
    const c = {}; let all = 0;
    rows.forEach(r => { c[r[0]] = sumRow(r); all += sumRow(r); });
    const max = Math.max(1, ...Object.values(c));
    const w = document.getElementById('ch-map').clientWidth;
    document.getElementById('sub-map').textContent = period + (eng ? ', ' + eng.toLowerCase() : '') + '. Brighter means more registrations';
    const data = Object.keys(c).map(k => ({ name: k, value: Math.sqrt(c[k]), n: c[k],
      label: { color: Math.sqrt(c[k]) > 0.7 * Math.sqrt(max) ? '#0d1117' : '#e8eaed' } }));
    data.push({ name: 'Northern Ireland', value: null, itemStyle: { areaColor: '#1f242c' }, emphasis: { disabled: true }, label: { show: false }, tooltip: { show: false } });
    chart('ch-map').setOption(Object.assign(base(), {
      tooltip: Object.assign(base().tooltip, { trigger: 'item', formatter: p => !p.data || p.data.n == null ? (p.name === 'Northern Ireland' ? '' : '<b>' + p.name + '</b>: 0') : '<b>' + p.name + '</b>: ' + fmt(p.data.n) + ' (' + (p.data.n / (all || 1) * 100).toFixed(1) + '%)' }),
      visualMap: { show: true, type: 'continuous', min: 0, max: Math.sqrt(max), calculable: false, hoverLink: false, left: 4, bottom: 4, itemHeight: 110, itemWidth: 10,
        text: [fmt(max), '0'], textStyle: { color: C.muted, fontSize: 11 }, seriesIndex: 0, inRange: { color: ['#16263d', '#1d4f8f', '#338ced', '#a9d1ff'] } },
      series: [{ type: 'map', map: 'ireland', roam: false, showLegendSymbol: false, select: { disabled: true }, nameProperty: 'name', layoutCenter: ['50%', '50%'], layoutSize: '96%',
        itemStyle: { borderColor: '#0d1117', borderWidth: 1, areaColor: '#16263d' },
        emphasis: { label: { show: true, color: '#fff' }, itemStyle: { areaColor: '#e76624' } },
        label: { show: w >= 420, fontSize: 9, formatter: p => p.data && p.data.n ? p.name : '' }, data }]
    }), true);
  }
  const LINE = ['#338ced', '#e76624', '#00a888', '#e24d8b', '#d28e05', '#9d7bea'];
  function renderTrend(S) {
    const ys = Object.keys(S.years).sort();
    const top = fr(S.years[year].Make).slice(0, 6).map(r => r[0]);
    document.getElementById('sub-trend').textContent = 'Registrations per year of the top ' + top.length + ' makes of ' + year + (eng ? ', ' + eng.toLowerCase() : '') + '. YTD marks a part year';
    chart('ch-trend').setOption(Object.assign(base(), {
      legend: { data: top, top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8 },
      grid: { left: 52, right: 40, top: 36, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', order: 'valueDesc', valueFormatter: v => v == null ? '–' : fmt(v) }),
      xAxis: Object.assign({ type: 'category', data: ys.map(y => S.years[y].through.slice(5) === '12' ? y : y + ' YTD'), boundaryGap: false }, axisCommon, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon),
      series: top.map((m, i) => ({ name: m, type: 'line', symbol: 'circle', symbolSize: 6, lineStyle: { width: 2 }, itemStyle: { color: LINE[i] },
        data: ys.map(y => { const r = (S.years[y].Make || []).find(r => r[0] === m); return r ? sumRow(fe(r)) : 0; }) }))
    }), true);
  }
  function renderNvu() {
    const N = DATA.segments.find(s => s.id === type), U = DATA.segments.find(s => s.id === type + '_used');
    const el = document.getElementById('ch-nvu').closest('.cv-card');
    if (!N || !U) { el.style.display = 'none'; return; }
    el.style.display = '';
    const ys = Object.keys(N.years).filter(y => U.years[y]).sort();
    const t = (S, y) => fr(S.years[y].Make).reduce((a, r) => a + sumRow(r), 0);
    document.getElementById('sub-nvu').textContent = 'New registrations and used imports per year' + (eng ? ', ' + eng.toLowerCase() : '') + '. YTD marks a part year';
    chart('ch-nvu').setOption(Object.assign(base(), {
      legend: { data: ['New', 'Used imports'], top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8 },
      grid: { left: 52, right: 12, top: 36, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } }, valueFormatter: v => fmt(v) }),
      xAxis: Object.assign({ type: 'category', data: ys.map(y => N.years[y].through.slice(5) === '12' ? y : y + ' YTD') }, axisCommon, { splitLine: { show: false }, axisLabel: { color: C.muted, hideOverlap: true } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon),
      series: [{ name: 'New', type: 'bar', itemStyle: { color: '#338ced', borderRadius: [3, 3, 0, 0] }, data: ys.map(y => t(N, y)) },
               { name: 'Used imports', type: 'bar', itemStyle: { color: '#d28e05', borderRadius: [3, 3, 0, 0] }, data: ys.map(y => t(U, y)) }]
    }), true);
  }
  function setEng(e) {
    eng = eng === e ? '' : e;
    const u = new URL(location); eng ? u.searchParams.set('engine', eng) : u.searchParams.delete('engine'); history.replaceState(null, '', u);
    renderFilterChips(); setTimeout(() => { render(); }, 0);
  }
  function renderFilterChips() {
    document.getElementById('cv-chips').innerHTML = eng ? '<button type="button" data-clear="1" title="Clear the filter">Engine: ' + eng + '<b>×</b></button>' : '';
  }

  function renderChips() {
    const S = DATA.segments.find(s => s.id === seg);
    const ys = [...new Set(S.monthly.map(r => r[0].slice(0, 4)))].sort();
    document.getElementById('cv-years').innerHTML = ys.map(y => {
      const on = picked.has(y), c = picked.get(y);
      return '<button type="button" data-y="' + y + '" class="' + (on ? 'on' : '') + '"' + (on && c ? ' style="border-color:' + c + '"' : '') +
        ' aria-pressed="' + on + '">' + (on ? '<i style="background:' + (c || GREY) + '"></i>' : '') + y + '</button>';
    }).join('') + '<span class="cv-years-sep"></span><button type="button" data-act="all">Select all</button><button type="button" data-act="none">Clear</button>';
  }
  function renderMonthly() {
    const S = DATA.segments.find(s => s.id === seg);
    const ys = [...picked.keys()].sort();
    document.getElementById('sub-month').textContent = 'Pick the years to compare. The first ' + YEAR_COLORS.length + ' get their own colour, the rest are grey';
    chart('ch-month').setOption(Object.assign(base(), {
      legend: { show: false },
      grid: { left: 48, right: 16, top: 16, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: C.muted } }, valueFormatter: v => v == null ? '–' : fmt(v) }),
      xAxis: Object.assign({ type: 'category', data: MONTHS, boundaryGap: false }, axisCommon, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon),
      series: ys.map(y => ({ name: y, type: 'line', symbol: 'circle', symbolSize: 8, showSymbol: y === String(year),
        lineStyle: { width: y === String(year) ? 3 : (picked.get(y) ? 2 : 1) }, itemStyle: { color: picked.get(y) || GREY }, z: picked.get(y) ? 3 : 1,
        data: MONTHS.map((m, mi) => { const r = S.monthly.find(r => r[0] === y + '-' + String(mi + 1).padStart(2, '0')); return r ? sumRow(fe(r)) : null; }) }))
    }), true);
  }
  function freeColour() { const used = new Set(picked.values()); return YEAR_COLORS.find(c => !used.has(c)) || null; }
  function resetPicked() {
    const S = DATA.segments.find(s => s.id === seg);
    const have = new Set(S.monthly.map(r => r[0].slice(0, 4)));
    picked = new Map();
    [String(+year - 2), String(+year - 1), String(year)].filter(y => have.has(y)).forEach((y, i) => picked.set(y, YEAR_COLORS[i]));
  }
  function togglePick(y) {
    const S = DATA.segments.find(s => s.id === seg);
    if (y === 'all') { [...new Set(S.monthly.map(r => r[0].slice(0, 4)))].sort().reverse().forEach(k => { if (!picked.has(k)) picked.set(k, freeColour()); }); }
    else if (y === 'none') { picked = new Map([[String(year), YEAR_COLORS[0]]]); }
    else if (picked.has(y)) { if (picked.size > 1) picked.delete(y); }
    else picked.set(y, freeColour());
    renderChips(); renderMonthly();
  }

  function legend() { const h = DATA.engines.map(e => '<span><i style="background:' + ENGINE_COLORS[e] + '"></i>' + e + '</span>').join(''); document.querySelectorAll('.cv-mini-legend').forEach(el => el.innerHTML = h); }
  function setup() {
    legend();
    const segBox = document.getElementById('cv-seg');
    segBox.innerHTML = DATA.segments.filter(s => !s.id.endsWith('_used')).map(s => '<button role="tab" data-seg="' + s.id + '">' + s.label + '</button>').join('');
    segBox.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; type = b.dataset.seg; sync(); });
    document.getElementById('cv-reg').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; reg = b.dataset.reg; sync(); });
    document.getElementById('cv-chips').addEventListener('click', e => { if (e.target.closest('button')) setEng(eng); });
    ['ch-make', 'ch-county', 'ch-weight', 'ch-engine'].forEach(id => chart(id).on('click', p => { if (DATA.engines.includes(p.seriesName)) setEng(p.seriesName); }));
    document.getElementById('cv-year').addEventListener('change', e => { year = e.target.value; if (!picked.has(year)) picked.set(year, freeColour()); renderChips(); render(); });
    document.getElementById('cv-years').addEventListener('click', e => { const b = e.target.closest('button'); if (b) togglePick(b.dataset.act || b.dataset.y); });
    const p = new URLSearchParams(location.search);
    type = ['lcv', 'hcv', 'bus'].includes(p.get('type')) ? p.get('type') : 'lcv';
    reg = p.get('reg') === 'used' ? 'used' : 'new';
    eng = DATA.engines.includes(p.get('engine')) ? p.get('engine') : '';
    renderFilterChips();
    sync();
    window.addEventListener('resize', () => Object.values(charts).forEach(c => c.resize()));
  }
  function sync() {
    if (!DATA.segments.some(s => s.id === segOf())) reg = 'new';
    seg = segOf();
    document.querySelectorAll('#cv-seg button').forEach(b => { b.classList.toggle('on', b.dataset.seg === type); b.setAttribute('aria-selected', b.dataset.seg === type); });
    document.querySelectorAll('#cv-reg button').forEach(b => { b.classList.toggle('on', b.dataset.reg === reg); b.setAttribute('aria-selected', b.dataset.reg === reg); });
    const S = DATA.segments.find(s => s.id === seg);
    const ys = Object.keys(S.years).sort().reverse();
    if (!ys.includes(year)) year = ys[0];
    document.getElementById('cv-year').innerHTML = ys.map(y => '<option value="' + y + '"' + (y === year ? ' selected' : '') + '>' + y + (S.years[y].through.slice(5) === '12' ? '' : ' (YTD)') + '</option>').join('');
    const u = new URL(location); u.searchParams.set('type', type); reg === 'used' ? u.searchParams.set('reg', 'used') : u.searchParams.delete('reg'); history.replaceState(null, '', u);
    resetPicked(); renderChips();
    render();
  }
  Promise.all([fetch('/site-assets/data/commercial.json?v=__VERSION__').then(r => r.json()),
    fetch('/site-assets/data/make_logos.json').then(r => r.ok ? r.json() : {}).catch(() => ({})),
    fetch('/site-assets/data/explore/ireland.geojson?v=1').then(r => r.json())])
    .then(([d, l, g]) => { DATA = d; LOGOS = l; echarts.registerMap('ireland', g); setup(); });
})();
</script>
"""


def static_parts(data):
    """Key figures for every vehicle type in the HTML; KPI cards for vans, the default view."""
    import static_figures as sf  # noqa: F811
    words = {"lcv": ("new vans", "were registered in Ireland"), "hcv": ("new trucks", "were registered in Ireland"),
             "bus": ("new buses and coaches", "were registered in Ireland"),
             "lcv_used": ("used vans", "were imported into Ireland"), "hcv_used": ("used trucks", "were imported into Ireland"),
             "bus_used": ("used buses and coaches", "were imported into Ireland")}
    ev = ENGINES.index("Electric") + 1
    texts, tables, kpis, lead = [], [], "", ""
    for S in data["segments"]:
        year = max(S["years"])
        Y = S["years"][year]
        f = sf.facts(S["monthly"], ENGINES, year)
        subject, verb = words[S["id"]]
        texts.append(sf.summary(f, Y.get("Make", []), Y.get("County", []), subject, verb))
        tables.append(sf.table(f"{S['label']}{' used imports' if S['id'].endswith('_used') else ''}: top 10 makes, {sf.period_short(f['year'], f['last_m'])}", Y.get("Make", []), f["cur"], 10, ev))
        if S["id"] == "lcv":
            kpis = sf.kpi_cards(f, Y.get("Make", []))
            lead = sf.meta_lead(f, subject, verb)
    card = sf.card(f"{year} in numbers", "</p><p class=\"cv-summary\">".join(texts), tables)
    return kpis, card, lead, sf.CSS


def main():
    src = sys.argv[1]
    data = build_data(src)
    kpis, figures, lead, fig_css = static_parts(data)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import static_figures as sf
    path = os.path.join(BASE, "site-assets", "data", "commercial.json")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, separators=(",", ":"))

    s = open(TEMPLATE, encoding="utf-8").read()
    title = "Commercial Vehicle Registrations in Ireland: Vans, Trucks and Buses | CarStats.ie"
    s = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', r"\1https://carstats.ie/commercial/\2", s, count=1)
    desc = lead + (" Monthly registrations of new vans (LCV), trucks (HCV) and buses in Ireland, and used imports, by make, county, "
            "engine type and weight class, based on SIMI data.")
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + desc + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + title + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', r"\1https://carstats.ie/commercial/\2", s, count=1)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": "https://carstats.ie/"},
        {"@type": "ListItem", "position": 2, "name": "Commercial Vehicles", "item": "https://carstats.ie/commercial/"}]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    s = s.replace("</style>", PAGE_CSS + fig_css + "</style>", 1)
    s = re.sub(r'<div class="breadcrumb">.*?</div>',
               '<div class="breadcrumb"><a href="/">CarStats.ie</a> / Commercial Vehicles</div>', s, count=1, flags=re.S)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)',
               r"\1Commercial Vehicles\2New vans, trucks and buses registered in Ireland, and used ones imported.\3", s, count=1, flags=re.S)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', '', s)
    start = s.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s.index('<section class="feedback-section">')
    body = BODY.strip().replace("__FIGURES__", figures).replace('<div class="cv-kpis" id="cv-kpis"></div>', f'<div class="cv-kpis" id="cv-kpis">{kpis}</div>')
    s = s[:start] + body + "\n  " + sf.SOURCE_SIMI + "\n\n  " + s[end:]
    # the status-sheet script is not needed here
    s = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>", "", s, count=1, flags=re.S)
    s = s.replace("</body>", SCRIPT.replace("__VERSION__", __import__("hashlib").md5(json.dumps(data, separators=(",", ":")).encode()).hexdigest()[:8]) + "\n</body>", 1)
    out = os.path.join(BASE, SECTION, "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    print("built", out, "| data", os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
