"""
CarStats.ie | Cars by engine size (native charts)

Builds /engine-size/: new and used imported cars licensed for the first time, by engine capacity band,
make, county and month. Source: CSO TEM24 (new) and TEM25 (used), table cso_data.engine_size_month.
CSO only: no SIMI figures on this page. The CSO publishes bands, not exact sizes, and puts electric
cars in "Up to 900 cc", so that band is labelled "mostly electric" everywhere.

    python _tools/build_engine_size.py <dir with cso_engine_size_month.csv>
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
import static_figures as sf  # noqa: E402

DATA = os.path.join(BASE, "site-assets", "data")
SECTION = "engine-size"
# CSO label -> (from, to, label on the page)
BANDS = [("Up to 900 cc", 0, 900, "Up to 900 cc"), ("901-1000 cc", 901, 1000, "901 to 1,000"), ("1001-1300 cc", 1001, 1300, "1,001 to 1,300"),
         ("1301-1400 cc", 1301, 1400, "1,301 to 1,400"), ("1401-1500 cc", 1401, 1500, "1,401 to 1,500"), ("1501-1600 cc", 1501, 1600, "1,501 to 1,600"),
         ("1601-2000 cc", 1601, 2000, "1,601 to 2,000"), ("2001-2400 cc", 2001, 2400, "2,001 to 2,400"), (">2400 cc", 2401, None, "Over 2,400")]
KEY = {b[0]: i for i, b in enumerate(BANDS)}


def build_data(src):
    rows = list(csv.DictReader(open(os.path.join(src, "cso_engine_size_month.csv"), encoding="utf-8")))
    makes = sorted({r["make"] for r in rows} - {"All other makes"}) + ["All other makes"]
    counties = sorted({r["county"] for r in rows})
    mi, ci = {m: i for i, m in enumerate(makes)}, {c: i for i, c in enumerate(counties)}
    cube = {"new": defaultdict(lambda: defaultdict(int)), "used": defaultdict(lambda: defaultdict(int))}
    for r in rows:
        k = (KEY[r["engine"]] * len(makes) + mi[r["make"]]) * len(counties) + ci[r["county"]]
        cube[r["status"]][r["month"][:7]][k] += int(r["cars"])
    out = {"bands": [[b[1], b[2], b[3]] for b in BANDS], "makes": makes, "counties": counties}
    for st, months in cube.items():
        out[st] = {}
        for m in sorted(months):            # [key step, cars, key step, cars, ...]: small numbers compress well
            flat, last = [], 0
            for k in sorted(months[m]):
                flat += [k - last, months[m][k]]
                last = k
            out[st][m] = flat
    out["latest"] = max(out["new"])
    return out


EXTRA_CSS = """
  .cv-bar label { display: inline-flex; align-items: center; gap: 7px; font-size: 13px; color: #8b949e; }
  .es-reset { font: inherit; font-size: 13px; padding: 7px 12px; border-radius: 8px; border: 1px solid #2a2f38; background: transparent; color: #8b949e; cursor: pointer; }
  .es-reset:hover { color: #fff; border-color: #444c56; }
  .cv-table.es td:first-child, .cv-table.es th:first-child { width: auto; white-space: nowrap; padding-right: 10px; color: #e8eaed; }
  .cv-table.es td:nth-child(2), .cv-table.es th:nth-child(2) { text-align: right; }
  .lc-note { font-size: 13px; color: #8b949e; margin: 12px 2px 8px; max-width: 900px; line-height: 1.5; }
  @media (max-width: 600px) { .cv-bar label { width: calc(50% - 6px); flex-direction: column; align-items: stretch; gap: 3px; } .cv-bar label select { width: 100%; } }
"""

BODY = """
  <div class="cv-wrap">
    <div class="cv-bar">
      <div class="cv-seg" id="es-st" role="group" aria-label="New or used"><button data-st="new">New cars</button><button data-st="used">Used imports</button></div>
      <label>Year <select id="es-year"></select></label>
      <label>Month <select id="es-month"></select></label>
      <label>Engine from <select id="es-from"></select></label>
      <label>to <select id="es-to"></select></label>
      <label>Make <select id="es-make"></select></label>
      <label>County <select id="es-county"></select></label>
      <button class="es-reset" id="es-reset" type="button">Reset</button>
      <div class="cv-note" id="cv-note"></div>
    </div>
    <div class="cv-kpis" id="cv-kpis" aria-live="polite">__KPIS__</div>
    <div class="cv-grid">
      <div class="cv-card wide"><h2>Cars by engine size</h2><p class="sub" id="sub-size"></p><div class="cv-chart" id="ch-size"></div></div>
      <div class="cv-card wide"><h2>By month</h2><p class="sub" id="sub-month"></p><div class="cv-chart" id="ch-month"></div></div>
      <div class="cv-card"><h2>Top makes</h2><p class="sub" id="sub-make"></p><div class="cv-chart" id="ch-make"></div></div>
      <div class="cv-card"><h2>Top counties</h2><p class="sub" id="sub-county"></p><div class="cv-chart" id="ch-county"></div></div>
      <div class="cv-card wide"><h2>Engine size mix by year</h2><p class="sub" id="sub-mix"></p><div class="cv-chart" id="ch-mix"></div></div>
      __FIGURES__
    </div>
  </div>
"""

SCRIPT = r"""
<script src="/site-assets/js/echarts-5.5.1.min.js"></script>
<script>
(function () {
  const C = { text: '#e8eaed', muted: '#8b949e', grid: '#232a33', surface: '#161b22' };
  const BLUE = '#338ced', GREEN = '#00a888', DIM = '#2b3a4d', DIMG = '#1f453f';
  const YEAR_COL = ['#338ced', '#e76624', '#00a888', '#d28e05', '#e24d8b'];
  const MIX = ['#00a888', '#d6e8fb', '#a9cff6', '#7db5f0', '#529be8', '#338ced', '#2670c0', '#1b5291', '#143a66'];
  const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const $ = id => document.getElementById(id);
  const fmt = n => n.toLocaleString('en-IE');
  const pc = (a, b) => b ? (a / b * 100).toFixed(1) + '%' : '–';
  const DEF = { st: 'new', year: '', month: '', from: '0', to: '8', make: '', county: '' };
  let D, S, NM, NC;
  const charts = {};
  const chart = id => charts[id] || (charts[id] = echarts.init($(id), null, { renderer: 'svg' }));
  const base = () => ({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300 });
  const tip = o => Object.assign({ confine: true, backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text } }, o);
  const ax = { axisLine: { lineStyle: { color: C.grid } }, axisTick: { show: false }, axisLabel: { color: C.muted }, splitLine: { lineStyle: { color: C.grid } } };
  const shadow = { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } };
  const up = t => t.charAt(0).toUpperCase() + t.slice(1);
  const band = i => D.bands[i][2] + (i === 0 ? ', mostly electric' : ' cc');
  const months = y => Object.keys(D[S.st]).filter(m => m.slice(0, 4) === y);
  const lastM = y => Math.max(...months(y).map(m => +m.slice(5)));
  const firstM = y => Math.min(...months(y).map(m => +m.slice(5)));
  const years = () => [...new Set(Object.keys(D[S.st]).map(m => m.slice(0, 4)))].filter(y => firstM(y) === 1);
  const partial = y => lastM(y) < 12;

  // visit every (band, make, county, cars) of a month
  function each(m, f) {
    const a = D[S.st][m]; if (!a) return;
    let k = 0;
    for (let i = 0; i < a.length; i += 2) { k += a[i]; const q = Math.floor(k / NC); f(Math.floor(q / NM), q % NM, k % NC, a[i + 1]); }
  }
  const okMake = m => S.make === '' || m === +S.make, okCounty = c => S.county === '' || c === +S.county;
  const inRange = b => b >= +S.from && b <= +S.to;
  const allRange = () => S.from === '0' && S.to === '8';
  const rangeText = () => { const a = +S.from, b = +S.to; if (a === 0 && b === 8) return 'all engine sizes';
    if (a === b) return band(a); const lo = D.bands[a][0], hi = D.bands[b][1];
    return hi === null ? 'from ' + fmt(lo) + ' cc' : a === 0 ? 'up to ' + fmt(hi) + ' cc, electric included' : fmt(lo) + ' to ' + fmt(hi) + ' cc'; };
  const scope = () => [S.make === '' ? '' : D.makes[+S.make], S.county === '' ? '' : D.counties[+S.county]].filter(Boolean).join(', ');
  const kind = () => S.st === 'new' ? 'new cars' : 'used imports';
  const period = (y, short) => S.month ? MONTHS[+S.month - 1] + ' ' + y : partial(y) ? 'Jan to ' + MONTHS[lastM(y) - 1] + ' ' + y : y;
  const picked = (y, cap) => months(y).filter(m => S.month ? m.slice(5) === S.month : +m.slice(5) <= cap);

  function hbar(id, rows, total, onclick, sel) {
    rows = rows.slice().reverse();
    const c = chart(id);
    c.setOption(Object.assign(base(), {
      grid: { left: 8, right: 104, top: 4, bottom: 4, containLabel: true },
      tooltip: tip({ trigger: 'axis', axisPointer: shadow, formatter: p => { const r = rows[p[0].dataIndex]; return '<b>' + r[0] + '</b>: ' + fmt(r[1]) + '<br>' + pc(r[1], r[3]) + ' of all its ' + kind(); } }),
      xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false } },
      yAxis: Object.assign({ type: 'category', data: rows.map(r => r[0]) }, ax, { axisLabel: { color: C.text }, axisLine: { show: false } }),
      series: [{ type: 'bar', barWidth: '62%', cursor: 'pointer', data: rows.map(r => ({ value: r[1], itemStyle: { color: BLUE, borderRadius: [0, 3, 3, 0] } })),
        label: { show: true, position: 'right', color: C.muted, formatter: p => fmt(p.value) + (allRange() ? '' : ' (' + pc(p.value, rows[p.dataIndex][3]) + ')') } }]
    }), true);
    c.off('click'); c.on('click', p => { const i = String(rows[p.dataIndex][2]); S[sel] = S[sel] === i ? '' : i; sync(); });
  }

  function render() {
    const y = S.year, cap = lastM(y), Y = years();
    const size = Array(9).fill(0), prevAll = { sel: 0, n: 0 }, mk = {}, cc = {}, mkAll = {}, ccAll = {};
    picked(y, 12).forEach(m => each(m, (b, k, c, n) => {
      if (okMake(k) && okCounty(c)) size[b] += n;
      if (okCounty(c)) { mkAll[k] = (mkAll[k] || 0) + n; if (inRange(b)) mk[k] = (mk[k] || 0) + n; }
      if (okMake(k)) { ccAll[c] = (ccAll[c] || 0) + n; if (inRange(b)) cc[c] = (cc[c] || 0) + n; }
    }));
    const py = String(y - 1), hasPrev = Y.includes(py);
    if (hasPrev) picked(py, cap).forEach(m => each(m, (b, k, c, n) => { if (okMake(k) && okCounty(c)) { prevAll.n += n; if (inRange(b)) prevAll.sel += n; } }));
    const all = size.reduce((a, b) => a + b, 0), sel = size.reduce((a, n, b) => a + (inRange(b) ? n : 0), 0);
    const fuel = all - size[0], top = size.reduce((a, n, b) => b && n > size[a] ? b : a, 1);
    const ch = hasPrev && prevAll.sel ? (sel - prevAll.sel) / prevAll.sel * 100 : null;
    const same = S.month || partial(y) ? (S.month ? MONTHS[+S.month - 1] + ' ' : 'same months ') + py : py;
    const card = (l, v, d) => '<div class="cv-kpi"><div class="l">' + l + '</div><div class="v">' + v + '</div>' + d + '</div>';
    const note = t => '<div class="d">' + t + '</div>';
    $('cv-kpis').innerHTML =
      card((S.st === 'new' ? 'New cars' : 'Used imports') + ', ' + rangeText(), fmt(sel), note(period(y))) +
      card('Change', ch === null ? '–' : (ch >= 0 ? '+' : '') + ch.toFixed(1) + '%', ch === null ? note('No earlier data to compare') : '<div class="d ' + (ch >= 0 ? 'up' : 'down') + '">' + fmt(prevAll.sel) + ' in ' + same + '</div>') +
      card('Share of ' + (scope() || kind()), pc(sel, all), note(hasPrev && prevAll.n ? pc(prevAll.sel, prevAll.n) + ' in ' + same : fmt(all) + ' in total')) +
      card('Most common size', fuel ? D.bands[top][2] + ' cc' : '–', note(fuel ? pc(size[top], fuel) + ' of cars above 900 cc' : 'No cars above 900 cc'));

    const sc = scope() ? scope() + ', ' : '';
    $('sub-size').textContent = up(sc + kind()) + ', ' + period(y) + '. Click a bar to pick that size. The CSO counts electric cars as up to 900 cc';
    chart('ch-size').setOption(Object.assign(base(), {
      grid: { left: 8, right: 12, top: 28, bottom: 6, containLabel: true },
      tooltip: tip({ trigger: 'axis', axisPointer: shadow, formatter: p => '<b>' + band(p[0].dataIndex) + '</b><br>' + fmt(p[0].value) + ' cars, ' + pc(p[0].value, all) }),
      xAxis: Object.assign({ type: 'category', data: D.bands.map((b, i) => i ? b[2] : 'Up to 900,\nmostly electric') }, ax, { splitLine: { show: false }, axisLabel: { color: C.muted, interval: 0, rotate: innerWidth < 760 ? 45 : 0, fontSize: 11 } }),
      yAxis: Object.assign({ type: 'value' }, ax),
      series: [{ type: 'bar', barWidth: '62%', cursor: 'pointer', data: size.map((n, b) => ({ value: n, itemStyle: { color: b ? (inRange(b) ? BLUE : DIM) : (inRange(b) ? GREEN : DIMG), borderRadius: [3, 3, 0, 0] } })),
        label: { show: innerWidth >= 760, position: 'top', color: C.muted, formatter: p => pc(p.value, all) } }]
    }), true);

    const last5 = Y.slice(-5).reverse();
    const line = yy => MONTHS.map((_, i) => { const m = yy + '-' + String(i + 1).padStart(2, '0'); if (!D[S.st][m]) return null; let t = 0;
      each(m, (b, k, c, n) => { if (inRange(b) && okMake(k) && okCounty(c)) t += n; }); return t; });
    $('sub-month').textContent = up(sc + kind()) + ', ' + rangeText() + ', each year compared';
    chart('ch-month').setOption(Object.assign(base(), {
      legend: { top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8, itemGap: 20 },
      grid: { left: 8, right: 16, top: 36, bottom: 6, containLabel: true },
      tooltip: tip({ trigger: 'axis', valueFormatter: v => v == null ? '–' : fmt(v) }),
      xAxis: Object.assign({ type: 'category', data: MONTHS, boundaryGap: false }, ax, { splitLine: { show: false } }), yAxis: Object.assign({ type: 'value' }, ax),
      series: last5.map((yy, i) => ({ name: yy, type: 'line', symbol: 'circle', symbolSize: 6, data: line(yy), itemStyle: { color: YEAR_COL[Y.slice().reverse().indexOf(yy) % 5] }, lineStyle: { width: yy === y ? 3 : 1.5, opacity: yy === y ? 1 : 0.65 }, z: yy === y ? 5 : 2 }))
    }), true);

    const rank = (o, a, names) => Object.entries(o).map(([k, n]) => [names[k], n, k, a[k]]).filter(r => r[0] !== 'All other makes').sort((p, q) => q[1] - p[1]).slice(0, 12);
    const inB = allRange() ? '' : '. In brackets: share of ';
    $('sub-make').textContent = up((S.county === '' ? '' : D.counties[+S.county] + ', ') + rangeText()) + ', ' + period(y) + (inB ? inB + 'the make\'s own cars' : '') + '. Click to filter';
    $('sub-county').textContent = up((S.make === '' ? '' : D.makes[+S.make] + ', ') + rangeText()) + ', ' + period(y) + (inB ? inB + 'the county\'s cars' : '') + '. Click to filter';
    hbar('ch-make', rank(mk, mkAll, D.makes), sel, 0, 'make');
    hbar('ch-county', rank(cc, ccAll, D.counties), sel, 0, 'county');

    const mix = Y.map(yy => { const a = Array(9).fill(0); picked(yy, 12).forEach(m => each(m, (b, k, c, n) => { if (okMake(k) && okCounty(c)) a[b] += n; })); return a; });
    const tot = mix.map(a => a.reduce((p, q) => p + q, 0));
    $('sub-mix').textContent = up(sc + 'share of ') + kind() + (S.month ? ' in ' + MONTHS[+S.month - 1] : '') + (partial(Y[Y.length - 1]) && !S.month ? '. YTD marks a part year' : '');
    chart('ch-mix').setOption(Object.assign(base(), {
      legend: { type: innerWidth < 760 ? 'scroll' : 'plain', top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8, itemGap: 14, pageTextStyle: { color: C.muted }, pageIconColor: C.muted },
      grid: { left: 8, right: 16, top: innerWidth < 760 ? 40 : 58, bottom: 6, containLabel: true },
      tooltip: tip({ trigger: 'item', formatter: p => '<b>' + p.seriesName + '</b>, ' + p.name + '<br>' + fmt(mix[p.dataIndex][p.seriesIndex]) + ' cars, ' + p.value.toFixed(1) + '%' }),
      xAxis: Object.assign({ type: 'value', max: 100 }, ax, { axisLabel: { color: C.muted, formatter: '{value}%' } }),
      yAxis: Object.assign({ type: 'category', inverse: true, data: Y.map(yy => yy + (partial(yy) && !S.month ? ' YTD' : '')) }, ax, { axisLabel: { color: C.text } }),
      series: D.bands.map((_, b) => ({ name: band(b), type: 'bar', stack: 'a', barWidth: '64%', itemStyle: { color: MIX[b], borderColor: C.surface, borderWidth: 1 }, data: mix.map((a, i) => tot[i] ? a[b] / tot[i] * 100 : 0),
        label: { show: innerWidth >= 760, color: b === 0 || (b > 0 && b < 5) ? '#0d1117' : '#fff', fontSize: 11, formatter: p => p.value >= 5 ? p.value.toFixed(0) + '%' : '' } }))
    }), true);
  }

  const opts = (id, rows, v) => { $(id).innerHTML = rows.map(([k, t]) => '<option value="' + k + '"' + (String(k) === v ? ' selected' : '') + '>' + t + '</option>').join(''); };
  function sync() {
    const Y = years();
    if (!Y.includes(S.year)) S.year = Y[Y.length - 1];
    if (S.month && +S.month > lastM(S.year)) S.month = '';
    if (+S.from > +S.to) [S.from, S.to] = [S.to, S.from];
    document.querySelectorAll('#es-st button').forEach(b => { b.classList.toggle('on', b.dataset.st === S.st); b.setAttribute('aria-pressed', b.dataset.st === S.st); });
    opts('es-year', Y.slice().reverse().map(y => [y, y + (partial(y) ? ' YTD' : '')]), S.year);
    opts('es-month', [['', 'All']].concat(MONTHS.slice(0, lastM(S.year)).map((m, i) => [String(i + 1).padStart(2, '0'), m])), S.month);
    opts('es-from', D.bands.map((b, i) => [i, i ? fmt(b[0]) + ' cc' : 'Any, electric included']), S.from);
    opts('es-to', D.bands.map((b, i) => [i, b[1] === null ? 'Any' : fmt(b[1]) + ' cc']), S.to);
    opts('es-make', [['', 'All makes']].concat(D.makes.map((m, i) => [i, m])), S.make);
    opts('es-county', [['', 'All counties']].concat(D.counties.map((m, i) => [i, m])), S.county);
    const u = new URL(location);
    Object.keys(DEF).forEach(k => { const v = k === 'make' && S.make !== '' ? D.makes[+S.make] : k === 'county' && S.county !== '' ? D.counties[+S.county] : S[k];
      S[k] === DEF[k] || (k === 'year' && S.year === Y[Y.length - 1]) ? u.searchParams.delete(k) : u.searchParams.set(k, v); });
    try { history.replaceState(null, '', u); } catch (e) {}
    render();
  }
  function setup() {
    NM = D.makes.length; NC = D.counties.length;
    S = Object.assign({}, DEF);
    const p = new URLSearchParams(location.search);
    if (p.get('st') === 'used') S.st = 'used';
    if (p.get('year')) S.year = p.get('year');
    if (/^(0[1-9]|1[0-2])$/.test(p.get('month'))) S.month = p.get('month');
    ['from', 'to'].forEach(k => { if (/^[0-8]$/.test(p.get(k))) S[k] = p.get(k); });
    [['make', D.makes], ['county', D.counties]].forEach(([k, l]) => { const i = l.indexOf(p.get(k)); if (i >= 0) S[k] = String(i); });
    $('es-st').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { S.st = b.dataset.st; sync(); } });
    ['year', 'month', 'from', 'to', 'make', 'county'].forEach(k => $('es-' + k).addEventListener('change', e => { S[k] = e.target.value; sync(); }));
    $('es-reset').addEventListener('click', () => { S = Object.assign({}, DEF, { st: S.st }); sync(); });
    chart('ch-size').on('click', q => { const b = String(q.dataIndex); if (S.from === b && S.to === b) { S.from = '0'; S.to = '8'; } else S.from = S.to = b; sync(); });
    $('cv-note').textContent = 'Data current through ' + MONTHS[+D.latest.slice(5) - 1] + ' ' + D.latest.slice(0, 4);
    sync();
    let t; window.addEventListener('resize', () => { clearTimeout(t); t = setTimeout(() => { Object.values(charts).forEach(c => c.resize()); render(); }, 150); });
  }
  fetch('/site-assets/data/engine_size.json?v=__VERSION__').then(r => r.json()).then(d => { D = d; setup(); });
})();
</script>
"""

SOURCE = ('<p class="src-line" style="max-width:1400px;margin:20px auto 0;padding:0 4px;font-size:13px;line-height:1.5;color:#8b949e">'
          'Source: <a href="https://www.cso.ie/en/statistics/transport/vehicleslicensedforthefirsttime/" target="_blank" rel="noopener" style="color:#8b949e;text-decoration:underline">CSO</a>, '
          'private cars licensed for the first time (tables TEM24 and TEM25). Updated monthly. Figures differ from SIMI registrations: '
          '<a href="/about-the-data/" style="color:#8b949e;text-decoration:underline">about the data</a>.</p>')


def by_band(D, st, year, last_m):
    nm, nc = len(D["makes"]), len(D["counties"])
    out = [0] * len(BANDS)
    for m, a in D[st].items():
        if m[:4] == str(year) and int(m[5:]) <= last_m:
            k = 0
            for i in range(0, len(a), 2):
                k += a[i]
                out[k // nc // nm] += a[i + 1]
    return out


def static_parts(D):
    y, lm = int(D["latest"][:4]), int(D["latest"][5:])
    per = sf.period_words(y, lm)
    now = {st: by_band(D, st, y, lm) for st in ("new", "used")}
    prev = {st: by_band(D, st, y - 1, lm) for st in ("new", "used")}
    top = {st: max(range(1, len(BANDS)), key=lambda b: now[st][b]) for st in now}
    n, u = sum(now["new"]), sum(now["used"])
    fuel = {st: sum(now[st][1:]) for st in now}
    big = lambda a: sum(a[7:]) / sum(a) * 100  # noqa: E731
    text = " ".join([
        f"{sf.fmt(n)} new cars and {sf.fmt(u)} used imports were licensed for the first time in Ireland {per}.",
        f"Among new cars above 900 cc, the most common engine size was {BANDS[top['new']][3]} cc ({now['new'][top['new']] / fuel['new'] * 100:.1f}%).",
        f"Among used imports it was {BANDS[top['used']][3]} cc ({now['used'][top['used']] / fuel['used'] * 100:.1f}%).",
        f"Engines above 2,000 cc made up {big(now['new']):.1f}% of new cars and {big(now['used']):.1f}% of used imports."])

    def table(st, h):
        t = sum(now[st])
        body = "".join(f"<tr><td>{escape(b[3])}{', mostly electric' if not i else ' cc'}</td><td>{sf.fmt(now[st][i])}</td><td>{now[st][i] / t * 100:.1f}%</td>"
                       f"<td>{sf.chg((now[st][i] - prev[st][i]) / prev[st][i] * 100 if prev[st][i] else None)}</td></tr>" for i, b in enumerate(BANDS))
        return f'<div><h3>{h}, {sf.period_short(y, lm)}</h3><table class="cv-table es"><tr><th>Engine size</th><th>Cars</th><th>Share</th><th>vs {y - 1}</th></tr>{body}</table></div>'
    card = (f'<div class="cv-card wide" id="key-figures"><h2>{y} in numbers</h2><p class="cv-summary">{text}</p><div class="cv-figs">{table("new", "New cars")}{table("used", "Used imports")}</div>'
            '<p class="lc-note">The CSO publishes engine sizes in nine bands, so exact sizes are not available. Electric cars have no engine capacity and appear in the smallest band, up to 900 cc, '
            'together with a small number of cars with very small petrol engines. Used imports start in January 2022, new cars in January 2023.</p></div>')
    k = lambda l, v, d: f'<div class="cv-kpi"><div class="l">{l}</div><div class="v">{v}</div><div class="d">{d}</div></div>'  # noqa: E731
    kpis = (k("New cars", sf.fmt(n), sf.period_short(y, lm)) + k("Used imports", sf.fmt(u), sf.period_short(y, lm))
            + k("Most common size, new", BANDS[top["new"]][3] + " cc", "Cars above 900 cc") + k("Most common size, used", BANDS[top["used"]][3] + " cc", "Cars above 900 cc"))
    return kpis, card, f"New cars and used imports in Ireland by engine size, {sf.period_short(y, lm)}: filter by cc range, make, county and month. CSO data."


def main():
    D = build_data(sys.argv[1])
    kpis, figures, desc = static_parts(D)
    blob = json.dumps(D, separators=(",", ":"))
    path = os.path.join(DATA, "engine_size.json")
    open(path, "w", encoding="utf-8").write(blob)
    s = open(TEMPLATE, encoding="utf-8").read()
    title = "Cars by Engine Size in Ireland: New Cars and Used Imports by CC | CarStats.ie"
    url = f"https://carstats.ie/{SECTION}/"
    s = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + desc + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + title + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": "https://carstats.ie/"},
        {"@type": "ListItem", "position": 2, "name": "Engine Size", "item": url}]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    s = s.replace("</style>", PAGE_CSS + sf.CSS + EXTRA_CSS + "</style>", 1)
    s = re.sub(r'<div class="breadcrumb">.*?</div>', '<div class="breadcrumb"><a href="/">CarStats.ie</a> / Engine Size</div>', s, count=1, flags=re.S)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)',
               r"\1Cars by Engine Size\2New cars and used imports by engine capacity. Pick a range from and to, then narrow it by make, county and month.\3", s, count=1, flags=re.S)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', '', s)
    start = s.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s.index('<section class="feedback-section">')
    s = s[:start] + BODY.strip().replace("__FIGURES__", figures).replace("__KPIS__", kpis) + "\n  " + SOURCE + "\n\n  " + s[end:]
    s = re.sub(r"<script>\s*// Load the data date.*?</script>", "", s, count=1, flags=re.S)
    s = s.replace("</body>", SCRIPT.replace("__VERSION__", hashlib.md5(blob.encode()).hexdigest()[:8]) + "\n</body>", 1)
    out = os.path.join(BASE, SECTION, "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    print("built", out, "| data", os.path.getsize(path), "bytes")


if __name__ == "__main__":
    main()
