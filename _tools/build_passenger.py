"""
CarStats.ie | Native overview pages for passenger cars (new cars, used imports)

Builds /new-cars/ and /used-imports/ (the section overviews) with charts drawn in
the page (ECharts, self-hosted), from CSVs exported by _tools/export_site_data.py.
Totals, makes, engine types and counties run to the latest month. Models come
from the detailed archive, which ends in September 2026: the models card says so.
The Looker Studio pages of each section stay as "detailed dashboards".

Usage (from the repo root):
    python _tools/build_passenger.py <dir with new_*.csv and used_*.csv>
"""

import os
import re
import csv
import sys
import json
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_commercial import ENGINES, group_engine, PAGE_CSS  # noqa: E402
import static_figures as sf  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(BASE, "_tools", "page_template.html")
MODELS_MAX = 50   # models kept per year for the "Show top 50 models" list

SECTIONS = {
    "new": dict(
        path="new-cars", h1="New Cars", crumb="New Cars",
        title="New Car Registrations in Ireland: Makes, Models, Engine Types | CarStats.ie",
        lead="New cars registered in Ireland each month by make, model, engine type and county.",
        desc=("Monthly new car registrations in Ireland since 2010: top makes and models, electric and hybrid "
              "share, registrations by county. Based on SIMI data, updated every month."),
        switch=("new", "/new-cars/", "/used-imports/"), words=("new cars", "were registered in Ireland"),
        detailed=[("Registrations over time", "/registrations-over-time/"), ("Monthly trends by year", "/monthly-trends-by-year/"),
                  ("Cumulative trends", "/cumulative-trends-by-year/"), ("By make", "/by-make/"),
                  ("Top 30 models", "/top-30-models/"), ("Top 10 models by year", "/top-10-models-by-year/"),
                  ("Engine type by year", "/engine-type-by-year/"), ("Transmission", "/by-transmission/"),
                  ("Engine type by county", "/engine-type-by-county/"), ("Map", "/map-view/")]),
    "used": dict(
        path="used-imports", h1="Used Imports", crumb="Used Imports",
        title="Used Car Imports in Ireland: Makes, Models, Engine Types | CarStats.ie",
        lead="Used cars imported into Ireland and registered for the first time, by make, model, engine type and county.",
        desc=("Monthly used car imports into Ireland since 2010: top makes and models, electric and hybrid share, "
              "imports by county. Based on SIMI data, updated every month."),
        switch=("used", "/new-cars/", "/used-imports/"), words=("used cars", "were imported into Ireland and registered"),
        detailed=[("Imports over time", "/used-imports/registrations-over-time/"), ("Monthly trends by year", "/used-imports/monthly-trends-by-year/"),
                  ("Cumulative trends", "/used-imports/cumulative-trends-by-year/"), ("By make", "/used-imports/by-make/"),
                  ("Top models", "/used-imports/top-30-models/"), ("Top 10 models by year", "/used-imports/top-10-models-by-year/"),
                  ("Engine type by year", "/used-imports/engine-type-by-year/"), ("Engine type by county", "/used-imports/engine-type-by-county/"),
                  ("By county", "/used-imports/by-county/"), ("Map", "/used-imports/map-view/")]),
}


def rows(src, name):
    return list(csv.DictReader(open(os.path.join(src, name), encoding="utf-8")))


def per_year(src, name, key, through):
    """year -> sorted [[item, n_engine...]] by total desc."""
    acc = defaultdict(lambda: defaultdict(lambda: [0] * len(ENGINES)))
    for r in rows(src, name):
        acc[r["year"]][r[key]][ENGINES.index(group_engine(r["engine_type"]))] += int(r["registrations"])
    out = {}
    for y, items in acc.items():
        if y not in through:
            continue
        out[y] = sorted(([k] + v for k, v in items.items()), key=lambda r: -sum(r[1:]))
    return out


def build_data(src, seg):
    monthly = defaultdict(lambda: [0] * len(ENGINES))
    for r in rows(src, f"{seg}_monthly.csv"):
        monthly[r["date"][:7]][ENGINES.index(group_engine(r["engine_type"]))] += int(r["registrations"])
    m_rows = [[ym] + monthly[ym] for ym in sorted(monthly)]
    through = {}
    for ym in sorted(monthly):
        through[ym[:4]] = ym
    makes = per_year(src, f"{seg}_make_year.csv", "make", through)
    counties = per_year(src, f"{seg}_county_year.csv", "county", through)
    models_acc = defaultdict(lambda: defaultdict(lambda: [0] * len(ENGINES)))
    model_through = {}
    for r in rows(src, f"{seg}_model_year.csv"):
        name = (r["make"] + " " + r["model"]).strip().upper()
        models_acc[r["year"]][name][ENGINES.index(group_engine(r["engine_type"]))] += int(r["registrations"])
        model_through[r["year"]] = r["data_through"][:7]
    models = {y: sorted(([k] + v for k, v in it.items()), key=lambda r: -sum(r[1:]))[:MODELS_MAX] for y, it in models_acc.items()}
    years = sorted(through)
    return {
        "engines": ENGINES, "monthly": m_rows, "latest_month": m_rows[-1][0],
        "logos": json.load(open(os.path.join(BASE, "site-assets", "data", "make_logos.json"), encoding="utf-8")),
        # make and county pages that exist, so chart rows can link to them (built before this page)
        "pages": {k: sorted(d for d in os.listdir(os.path.join(BASE, k)) if os.path.exists(os.path.join(BASE, k, d, "index.html")))
                  for k in ("make", "county") if os.path.isdir(os.path.join(BASE, k))},
        "years": {y: {"through": through[y], "Make": makes.get(y, []), "County": counties.get(y, []),
                      "Model": models.get(y, []), "model_through": model_through.get(y)} for y in years},
    }


EXTRA_CSS = """
  .cv-h-link { color: inherit; text-decoration: none; }
  .cv-h-link[href]::after { content: " →"; color: #58a6ff; }
  .cv-h-link[href]:hover { color: #58a6ff; text-decoration: underline; text-underline-offset: 3px; }
  .cv-more { display: block; margin: 6px auto 0; background: none; border: 1px solid #30363d; color: #58a6ff; border-radius: 8px; padding: 6px 14px; font: inherit; font-size: 13px; cursor: pointer; }
  .cv-more:hover { border-color: #58a6ff; }
  .cv-back { background: none; border: 1px solid #30363d; color: #58a6ff; border-radius: 6px; padding: 2px 10px; font: inherit; font-size: 12px; cursor: pointer; margin-right: 6px; }
  .cv-back:hover { border-color: #58a6ff; }
  .cv-kpi { position: relative; }
  .cv-callout { border-left: 3px solid #338ced; background: rgba(51,140,237,.07); border-radius: 0 10px 10px 0; padding: 12px 16px; margin: 8px 0 14px; font-size: 14px; line-height: 1.6; color: #c9d1d9; }
  .cv-callout b { color: #e8eaed; margin-right: 4px; }
  .cv-callout a { color: #58a6ff; white-space: nowrap; }
  a.cv-kpi-link { display: block; color: inherit; text-decoration: none; transition: border-color .15s, background .15s; }
  a.cv-kpi-link:hover { border-color: #58a6ff; background: #1a2130; }
  a.cv-kpi-link .l::after { content: " →"; color: #58a6ff; opacity: 0; transition: opacity .15s; }
  a.cv-kpi-link:hover .l::after, a.cv-kpi-link:focus-visible .l::after { opacity: 1; }
  @media (hover: none) { a.cv-kpi-link .l::after { opacity: .8; } }
  .cv-spark { position: absolute; right: 18px; top: 18px; width: 36%; max-width: 130px; height: 40px; }
  .cv-spark rect { transition: opacity .15s; }
  .cv-kpi.has-spark .v { max-width: calc(100% - min(36%, 130px) - 10px); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
  .cv-kpi .v.long { font-size: 22px; padding-top: 4px; }
  @media (max-width: 1150px) { .cv-kpi.has-spark .v { max-width: none; } }
  @media (max-width: 1150px) { .cv-spark { position: static; display: block; width: 100%; max-width: none; height: 26px; margin-top: 8px; } }
  .cv-switch { display: inline-flex; gap: 4px; padding: 3px; background: #161b22; border: 1px solid #2a2f38; border-radius: 8px; margin: 10px 0 2px; }
  .cv-switch a { font-size: 13px; padding: 5px 12px; border-radius: 6px; color: #8b949e; text-decoration: none; }
  .cv-switch a:hover { color: #fff; } .cv-switch a.active { background: #2F6FED; color: #fff; }
  .cv-badge { display: inline-block; font-size: 11px; font-weight: 500; padding: 1px 7px; border-radius: 4px; background: rgba(210,153,34,.15); color: #d29922; margin-left: 6px; vertical-align: 1px; }
  .cv-links { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
  .cv-links a { font-size: 13px; padding: 6px 12px; border: 1px solid #2a2f38; border-radius: 8px; color: #c9d1d9; text-decoration: none; background: #0f1419; }
  .cv-links a:hover { border-color: #2F6FED; color: #fff; }
"""

BODY = """
  <div class="cv-wrap">
    <div class="cv-bar">
      <select id="cv-year" aria-label="Year"></select>
      <div class="cv-note" id="cv-note"></div>
    </div>
    <div class="cv-kpis" id="cv-kpis"></div>
    <div class="cv-grid">
      <div class="cv-card wide"><h2>Registrations by month</h2><p class="sub" id="sub-month"></p><div class="cv-years" id="cv-years" aria-label="Years to compare"></div><div class="cv-chart" id="ch-month"></div></div>
      <div class="cv-card wide"><h2>Year on year</h2><p class="sub" id="sub-yoy"></p><div class="cv-mini-legend"></div><div class="cv-chart" id="ch-yoy"></div></div>
      <div class="cv-card"><h2><a class="cv-h-link" href="/make/" id="h-make">Top 10 makes</a></h2><p class="sub" id="sub-make"></p><div class="cv-mini-legend"></div><div class="cv-chart" id="ch-make"></div><button type="button" class="cv-more" id="more-make" hidden></button></div>
      <div class="cv-card"><h2><a class="cv-h-link" href="/models/" id="h-model">Top 10 models</a> <span class="cv-badge" id="badge-model" hidden></span></h2><p class="sub" id="sub-model"></p><div class="cv-mini-legend"></div><div class="cv-chart" id="ch-model"></div><button type="button" class="cv-more" id="more-model" hidden></button></div>
      <div class="cv-card"><h2>Engine type by year</h2><p class="sub" id="sub-engine">Share of registrations, last 10 years</p><div class="cv-mini-legend"></div><div class="cv-chart" id="ch-engine"></div><button type="button" class="cv-more" id="more-engine" hidden></button></div>
      <div class="cv-card"><h2><a class="cv-h-link" href="/county/" id="h-county">Top 12 counties</a></h2><p class="sub" id="sub-county"></p><div class="cv-mini-legend"></div><div class="cv-chart" id="ch-county"></div><button type="button" class="cv-more" id="more-county" hidden></button></div>
      <div class="cv-card wide"><h2>When in the year cars are registered</h2><p class="sub" id="sub-season"></p><div class="cv-chart" id="ch-season"></div>
        <div class="cv-callout" id="season-note"><b>Why January and July?</b> Irish plates change twice a year: a "1" plate from January (for example 261) and a "2" plate from July (262). Many buyers wait for the new plate, so new car registrations peak in those two months and dip in June and December. Used imports are spread more evenly through the year. <a href="/guides/registration-plates-explained/">How Irish reg plates work →</a></div></div>
      __FIGURES__
      <div class="cv-card wide"><h2>Explore with filters <span class="cv-badge">data to September 2026</span></h2>
        <p class="sub">Dashboards with filters by make, model, engine type, transmission and county at once. SIMI stopped publishing these details after September 2026. <a href="/explore/" style="color:#4f8cff">All Explore dashboards</a></p>
        <div class="cv-links">__LINKS__</div><div style="height:10px"></div></div>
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
  const makeCache = {};
  const slugOf = n => n.toLowerCase().replace(/&/g, ' and ').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
  const ACCENT = '__ACCENT__', SEG = '__SEG__', MODELS_MAX = __MODELS_MAX__;
  const nice = s => s.toLowerCase().replace(/(^|[\\s-])([a-z])/g, (m, a, b) => a + b.toUpperCase()).replace(/\\bBmw\\b/, 'BMW').replace(/\\bByd\\b/, 'BYD').replace(/\\bMg\\b/, 'MG').replace(/\\bDs\\b/, 'DS');
  const YEAR_COLORS = ['#338ced', '#e76624', '#00a888', '#e24d8b', '#d28e05', '#9d7bea'];
  const GREY = '#4b535e';
  let picked = null;  // year -> colour, in order picked
  const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const fmt = n => n.toLocaleString('en-IE');
  const monthName = ym => MONTHS[+ym.slice(5, 7) - 1] + ' ' + ym.slice(0, 4);
  const sumRow = r => { let s = 0; for (let i = 1; i < r.length; i++) s += r[i]; return s; };
  let D, year;
  const charts = {};
  const chart = id => charts[id] || (charts[id] = echarts.init(document.getElementById(id), null, { renderer: 'svg' }));
  const tip = () => ({ confine: true, backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text } });
  const base = () => ({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300, tooltip: tip() });
  const axisCommon = { axisLine: { lineStyle: { color: C.grid } }, axisTick: { show: false }, axisLabel: { color: C.muted }, splitLine: { lineStyle: { color: C.grid } } };
  const shadow = { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } };
  const yearTotal = (y, lastM) => D.monthly.filter(r => r[0].slice(0, 4) === String(y) && +r[0].slice(5) <= lastM).reduce((a, r) => a + sumRow(r), 0);
  const yearEngines = (y, lastM) => D.engines.map((e, i) => D.monthly.filter(r => r[0].slice(0, 4) === String(y) && +r[0].slice(5) <= lastM).reduce((a, r) => a + r[i + 1], 0));

  // brand logo chip for a make, or for a model's make (longest matching make name), see _tools/import_logos.py
  const logoFor = (name, kind) => { const L = D.logos || {};
    if (kind === 'make') return L[name];
    let best = null; for (const m in L) if ((name === m || name.startsWith(m + ' ')) && (!best || m.length > best.length)) best = m;
    return best ? L[best] : null; };
  function hbar(id, rows, n, total, kind, link) {
    link = link || (kind === 'make' ? 'make' : null);
    rows = rows.slice(0, n).reverse();
    const N = rows.length, el = document.getElementById(id);
    // expanded lists grow the card downwards (no scroll box inside the page); 28px a row
    el.style.height = n > 12 ? (N * 28 + 8) + 'px' : '';
    if (charts[id]) charts[id].resize();
    let ylab = { color: C.text, width: 175, overflow: 'truncate' }, gutter = 0;
    if (kind || link) {
      // logo first, then the name, left-aligned in a fixed gutter (containLabel does not measure rich labels)
      const narrow = document.getElementById(id).clientWidth < 520;
      const max = kind === 'model' ? (narrow ? 14 : 22) : 14;
      const longest = Math.min(max, Math.max(...rows.map(r => r[0].length)));
      const rw = N >= 10 ? 26 : 18;   // rank column
      const lw = kind ? 27 + 8 : 0;   // logo column (makes and models only)
      gutter = rw + lw + Math.ceil(longest * 8.2) + 14;
      const rich = { t: { color: C.text, fontSize: 12, padding: [0, 0, 0, 8] }, r: { color: C.muted, fontSize: 12, width: rw, align: 'left' } };
      if (kind) rows.forEach((r, j) => { const s = logoFor(r[0], kind); rich['l' + j] = s ? { width: 27, height: 18, backgroundColor: { image: '/site-assets/img/makes/' + s + '.webp' } } : { width: 27 }; });
      ylab = { color: C.text, align: 'left', margin: gutter - 4, formatter: (v, j) => `{r|${N - j}}` + (kind ? `{l${j}|}` : '') + `{t|${v.length > max ? v.slice(0, max - 1) + '…' : v}}`, rich };
    }
    chart(id).setOption(Object.assign(base(), {
      grid: gutter ? { left: gutter, right: 100, top: 4, bottom: 4 } : { left: 8, right: 100, top: 4, bottom: 4, containLabel: true },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: shadow,
        formatter: ps => { const t = ps.reduce((a, p) => a + (p.value || 0), 0); return '<b>' + ps[0].name + '</b>: ' + fmt(t) + (total ? ' (' + (t / total * 100).toFixed(1) + '% of all)' : '') + '<br>' +
          ps.filter(p => p.value).map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + (p.value / t * 100).toFixed(1) + '%)').join('<br>'); } }),
      xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false }, axisLine: { show: false } },
      yAxis: Object.assign({ type: 'category', data: rows.map(r => r[0]) }, axisCommon, { axisLabel: ylab, axisLine: { show: false } }),
      series: D.engines.map((e, i) => ({ name: e, type: 'bar', stack: 't', barWidth: '62%', itemStyle: { color: ENGINE_COLORS[e], borderColor: C.surface, borderWidth: 1 },
        data: rows.map(r => r[i + 1]),
        label: i === D.engines.length - 1 ? { show: true, position: 'right', color: C.muted, formatter: p => { const v = sumRow(rows[p.dataIndex]); return fmt(v) + (total ? ' (' + (v / total * 100).toFixed(1) + '%)' : ''); } } : undefined }))
    }), true);
    // a click on a row (name, logo or bar) opens that make's or county's page
    const ch = charts[id], pages = new Set(((D.pages || {})[link]) || []);
    ch._rows = rows; ch._link = link; ch._pages = pages;
    if (link && !ch._linked) {
      ch._linked = true;
      const rowAt = ev => { const g = ch.getModel().getComponent('grid').coordinateSystem.getRect();
        if (ev.offsetY < g.y || ev.offsetY > g.y + g.height) return null;
        const yi = Math.round(ch.convertFromPixel({ gridIndex: 0 }, [g.x + 1, ev.offsetY])[1]);
        const r = ch._rows[yi]; if (!r) return null;
        const sl = slugOf(r[0]); return ch._pages.has(sl) ? '/' + ch._link + '/' + sl + '/' : null; };
      ch.getZr().on('click', ev => { const u = rowAt(ev); if (u) location.href = u; });
      ch.getZr().on('mousemove', ev => { ch.getZr().setCursorStyle(rowAt(ev) ? 'pointer' : 'default'); });
    }
  }

  function renderChips() {
    const box = document.getElementById('cv-years');
    const ys = Object.keys(D.years).sort();
    box.innerHTML = ys.map(y => {
      const on = picked.has(y), c = picked.get(y);
      return '<button type="button" data-y="' + y + '" class="' + (on ? 'on' : '') + '"' + (on && c ? ' style="border-color:' + c + '"' : '') +
        ' aria-pressed="' + on + '">' + (on ? '<i style="background:' + (c || GREY) + '"></i>' : '') + y + '</button>';
    }).join('') + '<span class="cv-years-sep"></span><button type="button" data-act="all">Select all</button><button type="button" data-act="none">Clear</button>';
  }
  function renderMonthly() {
    const ys = [...picked.keys()].sort();
    document.getElementById('sub-month').textContent = 'Pick the years to compare. The first ' + YEAR_COLORS.length + ' get their own colour, the rest are grey. Peaks in January and July are new plate periods';
    chart('ch-month').setOption(Object.assign(base(), {
      legend: { show: false },
      grid: { left: 56, right: 16, top: 16, bottom: 28 },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: C.muted } }, valueFormatter: v => v == null ? '–' : fmt(v) }),
      xAxis: Object.assign({ type: 'category', data: MONTHS, boundaryGap: false }, axisCommon, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon),
      series: ys.map(y => ({ name: y, type: 'line', symbol: 'circle', symbolSize: 8, showSymbol: y === String(year),
        lineStyle: { width: y === String(year) ? 3 : (picked.get(y) ? 2 : 1) }, itemStyle: { color: picked.get(y) || GREY }, z: picked.get(y) ? 3 : 1,
        data: MONTHS.map((m, mi) => { const r = D.monthly.find(r => r[0] === y + '-' + String(mi + 1).padStart(2, '0')); return r ? sumRow(r) : null; }) }))
    }), true);
  }
  function freeColour() { const used = new Set(picked.values()); return YEAR_COLORS.find(c => !used.has(c)) || null; }
  function togglePick(y) {
    if (y === 'all') { Object.keys(D.years).sort().reverse().forEach(k => { if (!picked.has(k)) picked.set(k, freeColour()); }); }
    else if (y === 'none') { picked = new Map([[String(year), YEAR_COLORS[0]]]); }
    else if (picked.has(y)) { if (picked.size > 1) picked.delete(y); }
    else picked.set(y, freeColour());
    renderChips(); renderMonthly();
  }

  // year on year, same months each year, stacked by engine type. All years are always shown.
  // Clicking a year makes it the year of the whole page (same as the year picker) and opens it month by month;
  // a click on the month view (or "All years") goes back to the years, with the page's year highlighted.
  let yoyYear = null;
  const latestYear = () => Object.keys(D.years).sort().pop();
  function setYear(y, keepDrill) {
    year = String(y);
    if (!keepDrill) yoyYear = null;
    const sel = document.getElementById('cv-year'); if (sel) sel.value = year;
    const u = new URL(location); if (year === latestYear()) u.searchParams.delete('year'); else u.searchParams.set('year', year);
    history.replaceState(null, '', u);
    render();
  }
  function renderYoy() {
    const LY = latestYear(), lastM = +D.years[LY].through.slice(5), partial = lastM !== 12;
    const el = document.getElementById('ch-yoy'), sub = document.getElementById('sub-yoy');
    const tipF = ps => { const t = ps.reduce((a, p) => a + (p.value || 0), 0); if (!t) return '<b>' + ps[0].name + '</b>: no data yet';
      return '<b>' + ps[0].name + (yoyYear ? ' ' + yoyYear : '') + '</b>: ' + fmt(t) + '<br>' + ps.filter(p => p.value).map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + (p.value / t * 100).toFixed(1) + '%)').join('<br>') +
        '<br><span style="opacity:.7">' + (yoyYear ? 'Click to go back to all years' : 'Click to show ' + ps[0].name + ' on the whole page') + '</span>'; };
    let cats, data;
    if (yoyYear) {
      cats = MONTHS.map(m => m.slice(0, 3));
      const rows = MONTHS.map((m, mi) => D.monthly.find(r => r[0] === yoyYear + '-' + String(mi + 1).padStart(2, '0')));
      data = i => rows.map(r => r ? r[i + 1] : null);
      sub.innerHTML = '<button type="button" class="cv-back" id="yoy-back">← All years</button> ' + yoyYear + ' month by month, by engine type. Click the chart to go back';
      document.getElementById('yoy-back').onclick = () => { yoyYear = null; renderYoy(); };
    } else {
      cats = Object.keys(D.years).sort();
      const hi = String(year) !== LY;   // the page's year is always highlighted; "Back to" only when it is not the latest
      data = i => cats.map(y => ({ value: yearEngines(y, lastM)[i], itemStyle: { opacity: y === String(year) ? 1 : 0.55 } }));
      sub.innerHTML = (partial ? 'January to ' + MONTHS[lastM - 1] + ' of each year' : 'Full years') + ', by engine type. Click a year to show it on the whole page' +
        ' · <b style="color:#e8eaed">Showing ' + year + '</b>' + (hi ? ' <button type="button" class="cv-back" id="yoy-reset">Back to ' + LY + '</button>' : '');
      if (hi) document.getElementById('yoy-reset').onclick = () => setYear(LY);
    }
    const ch = chart('ch-yoy');
    ch.setOption(Object.assign(base(), {
      grid: { left: 56, right: 16, top: 10, bottom: 28 },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: shadow, formatter: tipF }),
      xAxis: Object.assign({ type: 'category', data: cats }, axisCommon, { splitLine: { show: false }, axisLabel: Object.assign({}, axisCommon.axisLabel, { hideOverlap: true, interval: yoyYear ? 'auto' : (el.clientWidth < 500 ? 3 : 'auto') }) }),
      yAxis: Object.assign({ type: 'value' }, axisCommon),
      series: D.engines.map((e, i) => ({ name: e, type: 'bar', stack: 'y', barWidth: '60%', itemStyle: { color: ENGINE_COLORS[e], borderColor: C.surface, borderWidth: 1 }, data: data(i) }))
    }), true);
    el.style.cursor = 'pointer';
    if (!el._drill) {
      el._drill = true;
      // a click anywhere in a year's column (not only on a bar) picks that year
      ch.getZr().on('click', ev => {
        const pt = [ev.offsetX, ev.offsetY];
        if (!ch.containPixel('grid', pt)) return;
        if (yoyYear) { yoyYear = null; renderYoy(); return; }   // in the month view any click goes back
        const xi = ch.convertFromPixel({ seriesIndex: 0 }, pt)[0];
        const ys = ch.getOption().xAxis[0].data;
        if (ys[xi]) { yoyYear = ys[xi]; setYear(ys[xi], true); }
      });
    }
  }

  // Top 10 makes / models with a "Show all" button that grows the chart; the heading links to the full page
  const expanded = { make: false, model: false, county: false, engine: false };
  const NOUN = { make: 'makes', model: 'models', county: 'counties' };
  const DEF = { make: 10, model: 10, county: 12 };
  function renderTop(kind, rows, total) {
    const btn = document.getElementById('more-' + kind), h = document.getElementById('h-' + kind);
    const def = DEF[kind], all = rows.length, open = expanded[kind] && all > def;
    if (kind === 'county') hbar('ch-county', rows, open ? all : def, total, null, 'county');
    else hbar('ch-' + kind, rows, open ? all : def, total, kind);
    h.textContent = (open ? (kind === 'model' ? 'Top ' + all + ' ' : 'All ' + all + ' ') : 'Top ' + def + ' ') + NOUN[kind];
    btn.hidden = all <= def;
    btn.textContent = open ? 'Show top ' + def + ' only' : (kind === 'model' ? 'Show top ' + all + ' models' : 'Show all ' + all + ' ' + NOUN[kind]);
    btn.onclick = () => {
      expanded[kind] = !expanded[kind];
      renderTop(kind, rows, total);
      if (!expanded[kind]) btn.closest('.cv-card').scrollIntoView({ block: 'nearest' });
    };
  }
  if (SEG === 'used') { const hm = document.getElementById('h-model'); hm.removeAttribute('href'); hm.classList.add('plain'); }

  function render() {
    const Y = D.years[year], through = Y.through, lastM = +through.slice(5), partial = lastM !== 12;
    const period = partial ? 'Jan to ' + MONTHS[lastM - 1] + ' ' + year : 'Full year ' + year;
    document.getElementById('cv-note').textContent = 'Data current through ' + monthName(D.latest_month);

    const cur = yearTotal(year, lastM), prev = yearTotal(+year - 1, lastM);
    const eng = yearEngines(year, lastM), tot = eng.reduce((a, b) => a + b, 0) || 1;
    const ev = eng[D.engines.indexOf('Electric')] / tot * 100;
    const evPrevE = yearEngines(+year - 1, lastM), evPrevT = evPrevE.reduce((a, b) => a + b, 0);
    const evPrev = evPrevT ? evPrevE[D.engines.indexOf('Electric')] / evPrevT * 100 : null;
    const lastRow = D.monthly.filter(r => r[0].slice(0, 4) === String(year)).pop();
    const sameLast = lastRow ? D.monthly.find(r => r[0] === (+year - 1) + lastRow[0].slice(4)) : null;
    const pct = (a, b) => b ? (a - b) / b * 100 : null;
    const k = [
      [partial ? 'Registrations YTD' : 'Registrations ' + year, fmt(cur), pct(cur, prev), 'vs ' + (partial ? 'same months ' : '') + (year - 1)],
      ['Top make', Y.Make.length ? nice(Y.Make[0][0]) : '–', null, Y.Make.length ? fmt(sumRow(Y.Make[0])) + ' registrations' : ''],
      ['Electric share', ev.toFixed(1) + '%', evPrev === null ? null : ev - evPrev, evPrev === null ? period : 'pts vs ' + (year - 1), true],
      ['Latest month', lastRow ? fmt(sumRow(lastRow)) : '–', lastRow && sameLast ? pct(sumRow(lastRow), sumRow(sameLast)) : null, lastRow ? monthName(lastRow[0]) + ' vs ' + (year - 1) : '']
    ];
    // mini bar charts: the same months in each of the last 8 years (last bar = the card's number),
    // and for the top make, the top 5 makes of the period (first bar = the card's make)
    const SP = 8, ys8 = Object.keys(D.years).sort().filter(y => +y <= +year).slice(-SP);
    const perShort = lastM === 12 ? 'full year' : 'Jan' + (lastM > 1 ? ' to ' + MONTHS[lastM - 1] : '');
    const spark = (vals, labels, col, hi, fmtV) => {
      if (vals.length < 3 || !vals.some((v, i) => i !== hi && v)) return '';
      const W = 120, H = 40, gap = 3, bw = (W - gap * (vals.length - 1)) / vals.length, mx = Math.max(...vals) || 1;
      return '<svg class="cv-spark" viewBox="0 0 ' + W + ' ' + H + '" preserveAspectRatio="none" aria-hidden="true">' + vals.map((v, i) => {
        const h = Math.max(2, v / mx * (H - 2));
        return '<rect x="' + (i * (bw + gap)).toFixed(1) + '" y="' + (H - h).toFixed(1) + '" width="' + bw.toFixed(1) + '" height="' + h.toFixed(1) + '" rx="1.5" fill="' + col + '" opacity="' + (i === hi ? 1 : 0.38) + '"><title>' + labels[i] + ': ' + fmtV(v) + '</title></rect>';
      }).join('') + '</svg>';
    };
    const iE = D.engines.indexOf('Electric');
    const lastMo = lastRow ? +lastRow[0].slice(5) : null;
    const monthVal = y => { const r = D.monthly.find(r => r[0] === y + '-' + String(lastMo).padStart(2, '0')); return r ? sumRow(r) : 0; };
    const sparks = [
      spark(ys8.map(y => yearTotal(y, lastM)), ys8.map(y => y + ', ' + perShort), ACCENT, ys8.length - 1, fmt),
      '<span class="cv-spark-slot" id="spark-top"></span>',   // filled below from the make's own data: same months, last 8 years
      spark(ys8.map(y => { const e = yearEngines(y, lastM), t = e.reduce((a, b) => a + b, 0); return t ? e[iE] / t * 100 : 0; }), ys8.map(y => y + ', ' + perShort), ENGINE_COLORS['Electric'], ys8.length - 1, v => v.toFixed(1) + '%'),
      lastMo ? spark(ys8.map(monthVal), ys8.map(y => MONTHS[lastMo - 1] + ' ' + y), ACCENT, ys8.length - 1, fmt) : ''
    ];
    // cards that lead somewhere: the top make's page, the electric dashboard, the month's report
    const slug = n => n.toLowerCase().replace(/&/g, ' and ').replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '');
    const hrefs = [null, Y.Make.length ? '/make/' + slug(Y.Make[0][0]) + '/' : null, '/electric/',
      lastRow && lastRow[0] >= '2025-01' ? '/reports/' + lastRow[0] + '/' : null];
    const hint = [null, 'See ' + (Y.Make.length ? nice(Y.Make[0][0]) : '') + ' in detail', 'Electric cars dashboard', 'Read the ' + (lastRow ? monthName(lastRow[0]) : '') + ' report'];
    document.getElementById('cv-kpis').innerHTML = k.map(([l, v, d, note, pts], i) => {
      let dd = '<div class="d">' + note + '</div>';
      if (d !== null && isFinite(d)) dd = '<div class="d ' + (d >= 0 ? 'up' : 'down') + '">' + (d >= 0 ? '▲ ' : '▼ ') + Math.abs(d).toFixed(1) + (pts ? ' ' : '% ') + note + '</div>';
      const vc = 'v' + (String(v).length > 8 ? ' long' : '');
      const tag = hrefs[i] ? 'a' : 'div', at = hrefs[i] ? ' href="' + hrefs[i] + '" title="' + hint[i] + '"' : '';
      return '<' + tag + at + ' class="cv-kpi' + (sparks[i] ? ' has-spark' : '') + (hrefs[i] ? ' cv-kpi-link' : '') + '"><div class="l">' + l + '</div><div class="' + vc + '">' + v + '</div>' + dd + (sparks[i] || '') + '</' + tag + '>';
    }).join('');

    // top make: its registrations in the same months of each of the last 8 years (like the other cards)
    if (Y.Make.length) {
      const mk = Y.Make[0][0], url = '/site-assets/data/makes/' + slug(mk) + '.json';
      const fill = md => { const el = document.getElementById('spark-top'); if (!el || !md) return;
        const mon = ((md.segs || {})[SEG] || {}).monthly || [];
        const tot = y => mon.filter(r => r[0].slice(0, 4) === y && +r[0].slice(5) <= lastM).reduce((a, r) => a + sumRow(r), 0);
        el.outerHTML = spark(ys8.map(tot), ys8.map(y => nice(mk) + ', ' + y + ', ' + perShort), ACCENT, ys8.length - 1, fmt) || ''; };
      (makeCache[url] ? Promise.resolve(makeCache[url]) : fetch(url).then(r => r.ok ? r.json() : null).then(d => (makeCache[url] = d)))
        .then(fill).catch(() => {});
    }

    renderMonthly();

    renderYoy();

    renderTop('make', Y.Make, cur);
    document.getElementById('sub-make').textContent = period + ', by engine type';
    renderTop('county', Y.County, cur);
    document.getElementById('sub-county').textContent = period + ', by engine type';
    const badge = document.getElementById('badge-model');
    const mt = Y.model_through;
    if (Y.Model.length) {
      renderTop('model', Y.Model, mt ? yearTotal(year, +mt.slice(5)) : null);
      const mPartial = mt && mt.slice(5) !== '12';
      document.getElementById('sub-model').textContent = (mPartial ? 'Jan to ' + MONTHS[+mt.slice(5) - 1] + ' ' + year : 'Full year ' + year) + ', by engine type';
      badge.hidden = !(mt && mt < through);
      badge.textContent = mt ? 'data to ' + monthName(mt) : '';
    } else {
      if (charts['ch-model']) charts['ch-model'].clear();
      document.getElementById('sub-model').textContent = 'SIMI no longer publishes models for this period';
      badge.hidden = true;
    }

    // engine mix, last 10 years (or all years), 100% stacked
    const allEY = Object.keys(D.years).sort().filter(y => y <= year);
    const last10 = expanded.engine ? allEY : allEY.slice(-10);
    const eBtn = document.getElementById('more-engine'), eEl = document.getElementById('ch-engine');
    eBtn.hidden = allEY.length <= 10;
    eBtn.textContent = expanded.engine ? 'Show last 10 years only' : 'Show all years since ' + allEY[0];
    eBtn.onclick = () => { expanded.engine = !expanded.engine; render(); if (!expanded.engine) eBtn.closest('.cv-card').scrollIntoView({ block: 'nearest' }); };
    document.getElementById('sub-engine').textContent = 'Share of registrations, ' + (expanded.engine ? allEY[0] + ' to ' + year : 'last 10 years');
    eEl.style.height = last10.length > 12 ? (last10.length * 28 + 30) + 'px' : '';
    if (charts['ch-engine']) charts['ch-engine'].resize();
    const mix = last10.map(y => { const t = yearEngines(y, +D.years[y].through.slice(5)); const s = t.reduce((a, b) => a + b, 0) || 1; return t.map(v => v / s * 100); });
    chart('ch-engine').setOption(Object.assign(base(), {
      grid: { left: 8, right: 16, top: 4, bottom: 4, containLabel: true },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: shadow,
        formatter: ps => '<b>' + ps[0].name + '</b><br>' + ps.filter(p => p.value > 0).map(p => p.marker + p.seriesName + ': ' + p.value.toFixed(1) + '%').join('<br>') }),
      xAxis: { type: 'value', max: 100, axisLabel: { color: C.muted, formatter: '{value}%' }, splitLine: { lineStyle: { color: C.grid } } },
      yAxis: Object.assign({ type: 'category', data: last10.map(y => D.years[y].through.slice(5) === '12' ? y : y + ' YTD'), inverse: true }, axisCommon, { axisLabel: { color: C.text }, axisLine: { show: false } }),
      series: D.engines.map((e, i) => ({ name: e, type: 'bar', stack: 'm', barWidth: '60%', itemStyle: { color: ENGINE_COLORS[e], borderColor: C.surface, borderWidth: 1 },
        data: mix.map(r => +r[i].toFixed(2)) }))
    }), true);
  }

  // average share of a full year registered in each month, against the last full year and this year
  function season() {
    const full = Object.keys(D.years).filter(y => D.years[y].through.slice(5) === '12' && +y >= 2015 && y !== '2020').sort();
    if (!full.length) return;
    const share = y => { const t = yearTotal(y, 12) || 1; return MONTHS.map((m, i) => { const r = D.monthly.find(r => r[0] === y + '-' + String(i + 1).padStart(2, '0')); return r ? sumRow(r) / t * 100 : 0; }); };
    const avg = MONTHS.map((m, i) => full.reduce((a, y) => a + share(y)[i], 0) / full.length);
    const last = full[full.length - 1];
    document.getElementById('sub-season').textContent = 'Share of a full year registered in each month: average of ' + full[0] + ' to ' + last + ' (2020 left out, COVID), and ' + last + ' alone';
    chart('ch-season').setOption(Object.assign(base(), {
      legend: { top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8, itemGap: 20 },
      grid: { left: 44, right: 16, top: 36, bottom: 28 },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: shadow, valueFormatter: v => v == null ? '–' : v.toFixed(1) + '% of the year' }),
      xAxis: Object.assign({ type: 'category', data: MONTHS }, axisCommon, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon, { axisLabel: { color: C.muted, formatter: '{value}%' } }),
      series: [{ name: 'Average ' + full[0] + ' to ' + last, type: 'bar', barWidth: '55%',
                 // the two plate changes, labelled on the chart
                 data: avg.map((v, i) => i === 0 || i === 6 ? { value: +v.toFixed(2), label: { show: true, position: 'top', distance: 16, color: C.text, fontSize: 12, fontWeight: 600,
                   formatter: i === 0 ? 'New "1" plate' : 'New "2" plate' } } : +v.toFixed(2)),
                 itemStyle: { color: '#338ced', borderRadius: [3, 3, 0, 0] } },
               { name: last, type: 'line', data: share(last).map(v => +v.toFixed(2)), symbol: 'circle', symbolSize: 7, lineStyle: { width: 2 }, itemStyle: { color: '#e76624' } }]
    }), true);
  }

  function setup() {
    const lg = D.engines.map(e => '<span><i style="background:' + ENGINE_COLORS[e] + '"></i>' + e + '</span>').join('');
    document.querySelectorAll('.cv-mini-legend').forEach(el => el.innerHTML = lg);
    const ys = Object.keys(D.years).sort().reverse();
    const p = new URLSearchParams(location.search).get('year');
    year = ys.includes(p) ? p : ys[0];
    const sel = document.getElementById('cv-year');
    sel.innerHTML = ys.map(y => '<option value="' + y + '"' + (y === year ? ' selected' : '') + '>' + y + (D.years[y].through.slice(5) === '12' ? '' : ' (YTD)') + '</option>').join('');
    picked = new Map();
    [String(+year - 2), String(+year - 1), String(year)].filter(y => D.years[y]).forEach((y, i) => picked.set(y, YEAR_COLORS[i]));
    renderChips();
    document.getElementById('cv-years').addEventListener('click', e => { const b = e.target.closest('button'); if (b) togglePick(b.dataset.act || b.dataset.y); });
    sel.addEventListener('change', e => setYear(e.target.value));
    render(); season();
    window.addEventListener('resize', () => Object.values(charts).forEach(c => c.resize()));
  }
  fetch('__DATA__').then(r => r.json()).then(d => { D = d; setup(); });
})();
</script>
"""


def static_parts(cfg, data):
    """KPI cards, a summary in words and tables, all in the HTML."""
    year = max(data["years"])
    Y = data["years"][year]
    f = sf.facts(data["monthly"], data["engines"], year)
    ev = data["engines"].index("Electric") + 1
    subject, verb = cfg["words"]
    period = sf.period_short(f["year"], f["last_m"])
    def make_link(name):
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower().replace("&", " and ")).strip("-")
        return f"/make/{slug}/" if os.path.isdir(os.path.join(BASE, "make", slug)) else None
    tables = [sf.table(f"Top 10 makes, {period}", Y["Make"], f["cur"], 10, ev, link=make_link, href="/make/")]
    mt = Y.get("model_through")
    if Y.get("Model") and mt:
        m_total = sum(map(sf.total_row, sf.months_of(data["monthly"], year, int(mt[5:7]))))
        tables.append(sf.table(f"Top 10 models, {sf.period_short(int(year), int(mt[5:7]))}", Y["Model"], m_total, 10, ev, href=None if cfg is SECTIONS.get("used") else "/models/"))
    def county_link(name):
        slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
        return f"/county/{slug}/" if os.path.isdir(os.path.join(BASE, "county", slug)) else None
    tables.append(sf.table(f"Top 12 counties, {period}", Y["County"], f["cur"], 12, ev, link=county_link, href="/county/"))
    text = sf.summary(f, Y["Make"], Y["County"], subject, verb) + ' <a href="/make/" style="color:#4f8cff">All makes</a>'

    card = sf.card(f"{year} in numbers", text, tables)
    return sf.kpi_cards(f, Y["Make"]), card, sf.meta_lead(f, subject, verb)


def build_page(seg, cfg, data):
    kpis, figures, lead = static_parts(cfg, data)
    cfg = dict(cfg, desc=lead + " " + cfg["desc"])
    s = open(TEMPLATE, encoding="utf-8").read()
    url = f"https://carstats.ie/{cfg['path']}/"
    s = re.sub(r"<title>.*?</title>", f"<title>{cfg['title']}</title>", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + cfg["desc"] + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + cfg["title"] + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\g<2>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\g<2>", s, count=1)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": "https://carstats.ie/"},
        {"@type": "ListItem", "position": 2, "name": cfg["crumb"], "item": url}]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    s = s.replace("</style>", PAGE_CSS + EXTRA_CSS + sf.CSS + "</style>", 1)
    s = re.sub(r'<div class="breadcrumb">.*?</div>', f'<div class="breadcrumb"><a href="/">CarStats.ie</a> / {cfg["crumb"]}</div>',
               s, count=1, flags=re.S)
    active, new_href, used_href = cfg["switch"]
    switch = (f'<div class="cv-switch" aria-label="Data set"><a href="{new_href}"{" class=\"active\"" if active == "new" else ""}>New cars</a>'
              f'<a href="{used_href}"{" class=\"active\"" if active == "used" else ""}>Used imports</a></div>')
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', "", s)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)',
               lambda m: m.group(1) + cfg["h1"] + m.group(2) + cfg["lead"] + m.group(3) + "\n    " + switch, s, count=1, flags=re.S)
    def explore(h):
        slug = h.strip("/").split("/")[-1]
        return f"/explore/{slug}/" + ("?type=used" if h.startswith("/used-imports/") else "")
    links = "".join(f'<a href="{explore(h)}">{t}</a>' for t, h in cfg["detailed"])
    start = s.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s.index('<section class="feedback-section">')
    s = s[:start] + BODY.strip().replace("__LINKS__", links).replace("__FIGURES__", figures).replace('<div class="cv-kpis" id="cv-kpis"></div>', f'<div class="cv-kpis" id="cv-kpis">{kpis}</div>') + "\n  " + sf.SOURCE_SIMI + "\n\n  " + s[end:]
    s = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>", "", s, count=1, flags=re.S)
    import hashlib
    ver = hashlib.md5(json.dumps(data, separators=(",", ":")).encode()).hexdigest()[:8]
    data_url = f"/site-assets/data/{seg}_cars.json?v={ver}"
    s = s.replace("</body>", SCRIPT.replace("__ACCENT__", "#e76624" if seg == "used" else "#338ced").replace("__SEG__", seg).replace("__MODELS_MAX__", str(MODELS_MAX)).replace("__DATA__", data_url) + "\n</body>", 1)
    out = os.path.join(BASE, cfg["path"], "index.html")
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    return out


def main():
    src = sys.argv[1]
    for seg, cfg in SECTIONS.items():
        data = build_data(src, seg)
        path = os.path.join(BASE, "site-assets", "data", f"{seg}_cars.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, separators=(",", ":"))
        out = build_page(seg, cfg, data)
        print("built", out, "| data", os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
