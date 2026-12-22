"""
CarStats.ie | Electric vehicles hub (native charts)

Builds /electric/ from the JSON files the other builders write:
  new_cars.json, used_cars.json   monthly by engine type, makes and counties by year (build_passenger.py)
  commercial.json                 vans, trucks and buses (build_commercial.py)
  licensing.json                  CSO first licensing, motorcycles included (build_licensing.py)
  electric_models.json            top electric models from the SIMI archive (export_electric_archive.py)

Run after build_passenger.py, build_commercial.py and build_licensing.py:
    python _tools/build_electric.py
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
SECTION = "electric"
TOP = 25


def load(n):
    return json.load(open(os.path.join(DATA, n), encoding="utf-8"))


def build_data():
    new, used, com, lic, mod = load("new_cars.json"), load("used_cars.json"), load("commercial.json"), load("licensing.json"), load("electric_models.json")
    logos = load("make_logos.json")
    E = new["engines"]
    ev, ph, hy = E.index("Electric") + 1, E.index("Plug-in hybrid") + 1, E.index("Hybrid") + 1
    tot = lambda r: sum(r[1:])  # noqa: E731
    out = {"latest": new["latest_month"], "logos": {}}
    for key, d in (("new", new), ("used", used)):
        out[key + "_m"] = [[r[0], tot(r), r[ev], r[ph], r[hy]] for r in d["monthly"]]
        makes, county, through = {}, {}, {}
        for y, Y in d["years"].items():
            through[y] = Y["through"]
            rows = sorted(([r[0], r[ev], tot(r)] for r in Y.get("Make", []) if r[ev]), key=lambda r: -r[1])[:TOP]
            makes[y] = rows
            for m, _, _ in rows:
                if m in logos:
                    out["logos"][m] = logos[m]
            county[y] = {r[0]: [r[ev], tot(r)] for r in Y.get("County", [])}
        out[key] = {"makes": makes, "county": county, "through": through}
    out["years"] = sorted(new["years"], key=int)
    out["models"] = {"new": mod["new"], "used": mod["used"], "through": mod["new_through"]}

    # new electric models from the CSO (new cars licensed by model and fuel, TEM28, monthly from fuel_from = Jan 2024).
    # Kept apart from the SIMI archive above: the two sources sit on separate cards.
    cso = load("models.json")
    fe = str(cso["fuels"].index("Electric"))
    by_year = {}
    for i, ym in enumerate(cso["months"]):
        if i >= cso["fuel_from"]:
            by_year.setdefault(ym[:4], []).append(str(i))
    years = {}
    for y, idx in by_year.items():
        rows = [[md["n"], sum(md.get("f", {}).get(fe, {}).get(k, 0) for k in idx)] for md in cso["models"]]
        rows = sorted((r for r in rows if r[1]), key=lambda r: -r[1])[:25]
        if rows:
            years[y] = rows
    out["cso_models"] = {"latest": cso["months"][-1], "from": cso["months"][cso["fuel_from"]], "years": years}

    # electric share beyond cars: vans, trucks, buses (SIMI, new) and motorcycles (CSO)
    def share_by_year(seg):
        res = {}
        for y, Y in seg["years"].items():
            rows = Y.get("Make", [])
            t = sum(tot(r) for r in rows)
            if t:
                res[y] = [sum(r[ev] for r in rows), t, Y["through"]]
        return res
    segs = {S["id"]: S for S in com["segments"]}
    beyond = {k: share_by_year(segs[k]) for k in ("lcv", "hcv", "bus") if k in segs}
    moto = next(c for c in lic["classes"] if c["id"] == "motorcycles")
    fi = lic["fuels"].index("Electric")
    beyond["moto"] = {y: [moto["fuel"]["all"][i][fi], sum(moto["fuel"]["all"][i]), y + "-12"] for i, y in enumerate(lic["years"])}
    out["beyond"] = beyond
    return out


EXTRA_CSS = """
  .fl-bars { display: grid; gap: 14px; margin: 8px 0 14px; }
  .fl-row { display: grid; grid-template-columns: minmax(150px, 260px) 1fr 56px; align-items: center; gap: 12px; }
  .fl-l { font-size: 14px; color: #e8eaed; }
  .fl-track { height: 22px; background: #0f1419; border-radius: 4px; overflow: hidden; }
  .fl-bar { height: 100%; border-radius: 0 4px 4px 0; }
  .fl-v { font-size: 18px; font-weight: 600; text-align: right; font-variant-numeric: tabular-nums; }
  .fl-text { font-size: 14px; line-height: 1.55; color: #c9d1d9; margin: 0 0 8px; }
  @media (max-width: 600px) { .fl-row { grid-template-columns: 1fr 52px; } .fl-l { grid-column: 1 / -1; font-size: 13px; } }
  .cv-card.map .cv-chart { height: 460px; }
  .lc-note { font-size: 13px; color: #8b949e; margin: -4px 2px 14px; max-width: 900px; line-height: 1.5; }
"""

BODY = """
  <div class="cv-wrap">
    <div class="cv-bar">
      <div class="cv-seg" id="cv-st" role="tablist" aria-label="New or used"><button data-st="new">New cars</button><button data-st="used">Used imports</button></div>
      <select id="cv-year" aria-label="Year"></select>
      <div class="cv-note" id="cv-note"></div>
    </div>
    <div class="cv-kpis" id="cv-kpis">__KPIS__</div>
    <div class="cv-grid">
      <div class="cv-card wide"><h2>Electric share by month</h2><p class="sub" id="sub-share"></p><div class="cv-chart" id="ch-share"></div></div>
      <div class="cv-card wide"><h2>Electric cars per year</h2><p class="sub" id="sub-years"></p><div class="cv-chart" id="ch-years"></div></div>
      __FLEET__
      <div class="cv-card"><h2>Top electric makes</h2><p class="sub" id="sub-make"></p><div class="cv-chart" id="ch-make"></div></div>
      <div class="cv-card"><h2>Top new electric models</h2><p class="sub" id="sub-cso"></p><div class="cv-chart" id="ch-cso"></div><p class="lc-note" id="note-cso" hidden></p></div>
      <div class="cv-card map"><h2>Electric share by county</h2><p class="sub" id="sub-map"></p><div class="cv-chart" id="ch-map"></div></div>
      <div class="cv-card map"><h2>Electric makes over the years</h2><p class="sub" id="sub-trend"></p><div class="cv-chart" id="ch-trend"></div></div>
      <div class="cv-card wide"><h2>Electric models, SIMI archive</h2><p class="sub" id="sub-models"></p><div class="cv-chart" id="ch-models"></div></div>
      <div class="cv-card wide"><h2>Beyond cars: vans, trucks, buses and motorcycles</h2><p class="sub">Electric share of new vehicles each year. YTD marks a part year</p><div class="cv-chart" id="ch-beyond"></div></div>
      __FIGURES__
    </div>
  </div>
"""

SCRIPT = """
<script src="/site-assets/js/echarts-5.5.1.min.js"></script>
<script>
(function () {
  const C = { text: '#e8eaed', muted: '#8b949e', grid: '#232a33', surface: '#161b22' };
  const GREEN = '#00a888', PH = '#d28e05', HY = '#e24d8b', BLUE = '#338ced', ORANGE = '#e76624';
  const LINE = ['#00a888', '#338ced', '#e76624', '#e24d8b', '#d28e05', '#9d7bea'];
  const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const fmt = n => n.toLocaleString('en-IE');
  const pc = (a, b) => b ? (a / b * 100).toFixed(1) + '%' : '–';
  const nice = s => s.toLowerCase().replace(/(^|[\\s-])([a-z])/g, (m, a, b) => a + b.toUpperCase()).replace(/\\bBmw\\b/, 'BMW').replace(/\\bByd\\b/, 'BYD').replace(/\\bMg\\b/, 'MG').replace(/\\bId\\./, 'ID.').replace(/\\bEv(\\d)/, 'EV$1').replace(/\\bIx(\\d)?/, (m, d) => 'iX' + (d || ''));
  let D, st = 'new', year;
  const charts = {};
  const chart = id => charts[id] || (charts[id] = echarts.init(document.getElementById(id), null, { renderer: 'svg' }));
  const base = () => ({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300,
    tooltip: { confine: true, backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text } } });
  const axisCommon = { axisLine: { lineStyle: { color: C.grid } }, axisTick: { show: false }, axisLabel: { color: C.muted }, splitLine: { lineStyle: { color: C.grid } } };
  const shadow = { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } };
  const yl = (y, th) => th && th.slice(5) !== '12' ? y + ' YTD' : y;
  const period = (y, th) => th && th.slice(5) !== '12' ? 'Jan to ' + MONTHS[+th.slice(5) - 1] + ' ' + y : y;

  function hbar(id, rows, logos, tip) {
    rows = rows.slice().reverse();
    const rich = { t: { color: C.text, fontSize: 12, padding: [0, 0, 0, 8] } };
    if (logos) rows.forEach((r, j) => { const s = D.logos[r[2]]; rich['l' + j] = s ? { width: 27, height: 18, backgroundColor: { image: '/site-assets/img/makes/' + s + '.webp' } } : { width: 27 }; });
    const lab = logos ? { color: C.text, align: 'left', margin: 170, formatter: (v, j) => `{l${j}|}{t|${v.length > 16 ? v.slice(0, 15) + '…' : v}}`, rich }
                      : { color: C.text, width: 150, overflow: 'truncate' };
    chart(id).setOption(Object.assign(base(), {
      grid: logos ? { left: 176, right: 110, top: 4, bottom: 4 } : { left: 8, right: 70, top: 4, bottom: 4, containLabel: true },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: shadow, formatter: ps => tip(rows[ps[0].dataIndex]) }),
      xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false } },
      yAxis: Object.assign({ type: 'category', data: rows.map(r => r[0]) }, axisCommon, { axisLabel: lab, axisLine: { show: false } }),
      series: [{ type: 'bar', barWidth: '62%', itemStyle: { color: GREEN, borderRadius: [0, 3, 3, 0] }, data: rows.map(r => r[1]),
        label: { show: true, position: 'right', color: C.muted, formatter: p => fmt(p.value) + (rows[p.dataIndex][3] ? ' (' + pc(p.value, rows[p.dataIndex][3]) + ')' : '') } }]
    }), true);
  }

  function render() {
    const S = D[st], th = S.through[year];
    const M = D[st + '_m'];
    const yrows = M.filter(r => r[0].slice(0, 4) === year), lastM = th ? +th.slice(5) : 12;
    const prow = M.filter(r => r[0].slice(0, 4) === String(year - 1) && +r[0].slice(5) <= lastM);
    const sum = (rows, k) => rows.reduce((a, r) => a + r[k], 0);
    const evN = sum(yrows, 2), tN = sum(yrows, 1), evP = sum(prow, 2), tP = sum(prow, 1);
    const ch = evP ? (evN - evP) / evP * 100 : null;
    const mk = S.makes[year] || [];
    const kp = [
      ['Electric ' + (st === 'new' ? 'cars' : 'imports') + ' ' + yl(year, th), fmt(evN), ch, 'vs ' + (th && th.slice(5) !== '12' ? 'same months ' : '') + (year - 1)],
      ['Electric share', pc(evN, tN), null, (evP ? pc(evP, tP) + ' in ' + (year - 1) : '')],
      ['Plug-in share', pc(evN + sum(yrows, 3), tN), null, 'Electric and plug-in hybrid'],
      ['Top electric make', mk.length ? nice(mk[0][0]) : '–', null, mk.length ? fmt(mk[0][1]) + ' cars' : '']
    ];
    document.getElementById('cv-kpis').innerHTML = kp.map(([l, v, dd, note]) => {
      let x = '<div class="d">' + note + '</div>';
      if (dd !== null && isFinite(dd)) x = '<div class="d ' + (dd >= 0 ? 'up' : 'down') + '">' + (dd >= 0 ? '▲ ' : '▼ ') + Math.abs(dd).toFixed(1) + '% ' + note + '</div>';
      return '<div class="cv-kpi"><div class="l">' + l + '</div><div class="v">' + v + '</div>' + x + '</div>';
    }).join('');

    // share by month since 2015, new and used
    const from = '2015-01', ms = D.new_m.filter(r => r[0] >= from).map(r => r[0]);
    const share = (rows, k) => { const by = Object.fromEntries(rows.map(r => [r[0], r])); return ms.map(m => by[m] && by[m][1] ? +(by[m][k] / by[m][1] * 100).toFixed(2) : null); };
    document.getElementById('sub-share').textContent = 'Fully electric and plug-in hybrid cars as a share of each month. December spikes come from very small totals';
    chart('ch-share').setOption(Object.assign(base(), {
      legend: { top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8, itemGap: 22 },
      grid: { left: 44, right: 20, top: 36, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: C.muted } }, valueFormatter: v => v == null ? '–' : v.toFixed(1) + '%' }),
      xAxis: Object.assign({ type: 'category', data: ms.map(m => MONTHS[+m.slice(5) - 1] + ' ' + m.slice(2, 4)), boundaryGap: false }, axisCommon, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon, { axisLabel: { color: C.muted, formatter: '{value}%' } }),
      series: [['Electric (new)', D.new_m, 2, GREEN, 2], ['Plug-in hybrid (new)', D.new_m, 3, PH, 1.5], ['Electric (used imports)', D.used_m, 2, BLUE, 1.5]].map(([n, rows, k, col, w]) =>
        ({ name: n, type: 'line', showSymbol: false, data: share(rows, k), lineStyle: { width: w }, itemStyle: { color: col } }))
    }), true);

    // per year, new and used
    const ys = D.years;
    const ysum = (rows, y, k) => rows.filter(r => r[0].slice(0, 4) === y).reduce((a, r) => a + r[k], 0);
    document.getElementById('sub-years').textContent = 'Fully electric cars registered each year, new and used imports. Click a year to select it. YTD marks a part year';
    chart('ch-years').setOption(Object.assign(base(), {
      legend: { data: ['New', 'Used imports'], top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8, itemGap: 22 },
      grid: { left: 56, right: 16, top: 36, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: shadow, formatter: ps => { const t = ps.reduce((a, p) => a + p.value, 0);
        return '<b>' + ps[0].name + '</b>: ' + fmt(t) + '<br>' + ps.map(p => p.marker + p.seriesName + ': ' + fmt(p.value)).join('<br>'); } }),
      xAxis: Object.assign({ type: 'category', data: ys.map(y => yl(y, D.new.through[y])) }, axisCommon, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon),
      series: [['New', D.new_m, GREEN], ['Used imports', D.used_m, BLUE]].map(([n, rows, col]) => ({ name: n, type: 'bar', stack: 't', barWidth: '60%',
        itemStyle: { color: col, borderColor: C.surface, borderWidth: 1 }, data: ys.map(y => ({ value: ysum(rows, y, 2), itemStyle: { opacity: y === year ? 1 : 0.55 } })) }))
    }), true);

    // makes
    document.getElementById('sub-make').textContent = period(year, th) + ', ' + (st === 'new' ? 'new cars' : 'used imports') + '. In brackets: share of the make\\'s own registrations that are electric';
    hbar('ch-make', mk.slice(0, 15).map(r => [nice(r[0]), r[1], r[0], r[2]]), true, r => '<b>' + r[0] + '</b>: ' + fmt(r[1]) + ' electric of ' + fmt(r[3]) + ' (' + pc(r[1], r[3]) + ')');

    // new electric models, CSO (new cars licensed; model and fuel detail from Jan 2024)
    const CM = D.cso_models, cm = (CM.years[year] || []).slice(0, 15), cEl = document.getElementById('ch-cso'), cNote = document.getElementById('note-cso');
    const cLast = CM.latest, cPer = year === cLast.slice(0, 4) ? (+cLast.slice(5) === 12 ? year : 'Jan to ' + MONTHS[+cLast.slice(5) - 1] + ' ' + year) : year;
    const cLink = ' <a href="/models/?fuel=Electric&year=' + year + '" style="color:#4f8cff">All electric models</a>';
    if (cm.length) {
      cEl.hidden = false; cNote.hidden = true;
      chart('ch-cso').resize();   // the card may have been hidden (a year before 2024)
      document.getElementById('sub-cso').innerHTML = cPer + ', new cars licensed, CSO data.' + (st === 'used' ? ' The CSO gives models for new cars only.' : '') + cLink;
      hbar('ch-cso', cm.map(r => [r[0], r[1]]), false, r => '<b>' + r[0] + '</b>: ' + fmt(r[1]) + ' new electric cars licensed');
    } else {
      cEl.hidden = true; cNote.hidden = false;
      document.getElementById('sub-cso').textContent = year + ', new cars licensed, CSO data';
      cNote.innerHTML = 'The CSO publishes new cars by model and fuel from ' + MONTHS[+CM.from.slice(5) - 1] + ' ' + CM.from.slice(0, 4) + '. For ' + year + ' see the SIMI archive below.' + (st === 'used' ? ' The CSO gives models for new cars only.' : '');
    }

    // models (SIMI archive)
    const mrows = (D.models[st][year] || []).slice(0, 15);
    const mt = D.models.through;
    document.getElementById('sub-models').textContent = mrows.length ? (year === mt.slice(0, 4) ? 'Jan to ' + MONTHS[+mt.slice(4) - 1] + ' ' + year : year) + '. Model detail ends in ' + MONTHS[+mt.slice(4) - 1] + ' ' + mt.slice(0, 4) : 'Model detail is available up to ' + MONTHS[+mt.slice(4) - 1] + ' ' + mt.slice(0, 4);
    hbar('ch-models', mrows.map(r => [nice(r[0]), r[1]]), false, r => '<b>' + r[0] + '</b>: ' + fmt(r[1]));

    // county map: electric share
    const cc = S.county[year] || {};
    const shares = Object.entries(cc).map(([k, v]) => [k, v[1] ? v[0] / v[1] * 100 : 0, v[0], v[1]]);
    const mx = Math.max(1, ...shares.map(r => r[1])), mn = Math.min(...shares.map(r => r[1]));
    const w = document.getElementById('ch-map').clientWidth;
    document.getElementById('sub-map').textContent = period(year, th) + ', electric share of ' + (st === 'new' ? 'new cars' : 'used imports') + ' in each county';
    const data = shares.map(([k, s, e, t]) => ({ name: k, value: s, e, t, label: { color: s > mn + 0.7 * (mx - mn) ? '#0d1117' : '#e8eaed' } }));
    data.push({ name: 'Northern Ireland', value: null, itemStyle: { areaColor: '#1f242c' }, emphasis: { disabled: true }, label: { show: false }, tooltip: { show: false } });
    chart('ch-map').setOption(Object.assign(base(), {
      tooltip: Object.assign(base().tooltip, { trigger: 'item', formatter: p => !p.data || p.data.t == null ? '' : '<b>' + p.name + '</b>: ' + p.data.value.toFixed(1) + '% electric<br>' + fmt(p.data.e) + ' of ' + fmt(p.data.t) }),
      visualMap: { show: true, type: 'continuous', min: Math.floor(mn), max: Math.ceil(mx), calculable: false, hoverLink: false, left: 4, bottom: 4, itemHeight: 110, itemWidth: 10,
        text: [Math.ceil(mx) + '%', Math.floor(mn) + '%'], textStyle: { color: C.muted, fontSize: 11 }, seriesIndex: 0, inRange: { color: ['#10302b', '#0d6b5a', '#00a888', '#9be8d6'] } },
      series: [{ type: 'map', map: 'ireland', roam: false, showLegendSymbol: false, select: { disabled: true }, nameProperty: 'name', layoutCenter: ['50%', '50%'], layoutSize: '96%',
        itemStyle: { borderColor: '#0d1117', borderWidth: 1, areaColor: '#10302b' }, emphasis: { label: { show: true, color: '#fff' }, itemStyle: { areaColor: '#e76624' } },
        label: { show: w >= 420, fontSize: 9, formatter: p => p.data && p.data.t ? p.name : '' }, data }]
    }), true);

    // electric makes over the years
    const top = mk.slice(0, 6).map(r => r[0]);
    const tys = ys.filter(y => +y >= 2015);
    document.getElementById('sub-trend').textContent = 'Electric ' + (st === 'new' ? 'cars' : 'imports') + ' per year for the top ' + top.length + ' electric makes of ' + year;
    chart('ch-trend').setOption(Object.assign(base(), {
      legend: { data: top.map(nice), top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8, itemGap: 22 },
      grid: { left: 52, right: 30, top: 56, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', order: 'valueDesc', valueFormatter: v => v == null ? '–' : fmt(v) }),
      xAxis: Object.assign({ type: 'category', data: tys.map(y => yl(y, S.through[y])), boundaryGap: false }, axisCommon, { splitLine: { show: false }, axisLabel: { color: C.muted, hideOverlap: true } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon),
      series: top.map((m, k) => ({ name: nice(m), type: 'line', symbol: 'circle', symbolSize: 6, lineStyle: { width: 2 }, itemStyle: { color: LINE[k] },
        data: tys.map(y => { const r = (S.makes[y] || []).find(r => r[0] === m); return r ? r[1] : 0; }) }))
    }), true);

    // beyond cars
    const B = D.beyond, bys = [...new Set(Object.values(B).flatMap(o => Object.keys(o)))].filter(y => +y >= 2015).sort();
    const thOf = y => (B.lcv && B.lcv[y] && B.lcv[y][2]) || y + '-12';
    chart('ch-beyond').setOption(Object.assign(base(), {
      legend: { top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8, itemGap: 22 },
      grid: { left: 44, right: 30, top: 36, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', valueFormatter: v => v == null ? '–' : v.toFixed(1) + '%' }),
      xAxis: Object.assign({ type: 'category', data: bys.map(y => yl(y, thOf(y))), boundaryGap: false }, axisCommon, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axisCommon, { axisLabel: { color: C.muted, formatter: '{value}%' } }),
      series: [['Vans', 'lcv', GREEN], ['Trucks', 'hcv', ORANGE], ['Buses', 'bus', BLUE], ['Motorcycles (CSO, new and used)', 'moto', HY]].filter(s => B[s[1]]).map(([n, k, col]) =>
        ({ name: n, type: 'line', symbol: 'circle', symbolSize: 6, itemStyle: { color: col }, lineStyle: { width: 2 }, connectNulls: false,
           data: bys.map(y => B[k][y] && B[k][y][1] ? +(B[k][y][0] / B[k][y][1] * 100).toFixed(2) : null) }))
    }), true);
  }

  function setup() {
    document.getElementById('cv-st').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { st = b.dataset.st; sync(); } });
    document.getElementById('cv-year').addEventListener('change', e => { year = e.target.value; sync(); });
    chart('ch-years').on('click', p => { year = D.years[p.dataIndex]; sync(); });
    const p = new URLSearchParams(location.search);
    if (p.get('st') === 'used') st = 'used';
    year = D.years.includes(p.get('year')) ? p.get('year') : D.years[D.years.length - 1];
    document.getElementById('cv-note').textContent = 'Data current through ' + MONTHS[+D.latest.slice(5) - 1] + ' ' + D.latest.slice(0, 4);
    sync();
    window.addEventListener('resize', () => Object.values(charts).forEach(c => c.resize()));
  }
  function sync() {
    document.querySelectorAll('#cv-st button').forEach(b => { b.classList.toggle('on', b.dataset.st === st); b.setAttribute('aria-selected', b.dataset.st === st); });
    const ys = D.years.filter(y => D[st].through[y]).slice().reverse();
    if (!ys.includes(year)) year = ys[0];
    document.getElementById('cv-year').innerHTML = ys.map(y => '<option value="' + y + '"' + (y === year ? ' selected' : '') + '>' + yl(y, D[st].through[y]) + '</option>').join('');
    const u = new URL(location); st === 'used' ? u.searchParams.set('st', 'used') : u.searchParams.delete('st'); u.searchParams.set('year', year); history.replaceState(null, '', u);
    setTimeout(render, 0);
  }
  Promise.all([fetch('/site-assets/data/electric.json?v=__VERSION__').then(r => r.json()),
    fetch('/site-assets/data/explore/ireland.geojson?v=1').then(r => r.json())])
    .then(([d, g]) => { D = d; echarts.registerMap('ireland', g); setup(); });
})();
</script>
"""


# CSO, Composition of Ireland's Vehicle Fleet (annual). Update when the next edition is out.
FLEET = {"as_of": "June 2026", "private_ev": 124753, "private": 2589622, "all_ev": 134475, "all": 3340922,
         "ev_young": 81.1, "dub_cork": 49,
         "url": "https://www.cso.ie/en/releasesandpublications/ep/p-civf/compositionofirelandsvehiclefleet2026/keyfindings/"}


def fleet_card(new_share, per):
    F = FLEET
    road = F["private_ev"] / F["private"] * 100
    bar = lambda label, v, strong: (
        f'<div class="fl-row"><div class="fl-l">{label}</div><div class="fl-track"><div class="fl-bar" style="width:{max(v, 0.6):.1f}%;'
        f'background:{"#00a888" if strong else "#2f6f62"}"></div></div><div class="fl-v">{v:.1f}%</div></div>')
    return (f'<div class="cv-card wide" id="on-the-road"><h2>Electric cars on Irish roads</h2>'
            f'<p class="sub">Electric share of new cars against all private vehicles licensed, CSO fleet data for {F["as_of"]}</p>'
            '<div class="fl-bars">' + bar(f"New cars, {per}", new_share, True) + bar(f"All private vehicles on the road, {F['as_of']}", road, False) + '</div>'
            f'<p class="fl-text">{F["private_ev"]:,} private electric vehicles were licensed in {F["as_of"]}, {road:.1f}% of {F["private"]:,}. '
            f'Counting vans, trucks and other vehicles, {F["all_ev"]:,} of {F["all"]:,} licensed vehicles are electric ({F["all_ev"] / F["all"] * 100:.1f}%). '
            f'The electric fleet is young: {F["ev_young"]:.0f}% of private electric vehicles are under five years old. '
            f'Dublin and Cork hold {F["dub_cork"]}% of them, against about 40% of the population.</p>'
            f'<p class="lc-note">Source: <a href="{F["url"]}" style="color:#4f8cff" target="_blank" rel="noopener">CSO, Composition of Ireland\'s Vehicle Fleet 2026</a>. Updated once a year. '
            'New car share: SIMI registrations.</p></div>')


def static_parts(D):
    fmt = lambda n: f"{n:,}"  # noqa: E731
    y = D["years"][-1]
    th = D["new"]["through"][y]
    last_m = int(th[5:])
    per = sf.period_words(int(y), last_m)
    out = {}
    for st in ("new", "used"):
        rows = [r for r in D[st + "_m"] if r[0][:4] == y]
        prev = [r for r in D[st + "_m"] if r[0][:4] == str(int(y) - 1) and int(r[0][5:]) <= last_m]
        out[st] = (sum(r[2] for r in rows), sum(r[1] for r in rows), sum(r[2] for r in prev), sum(r[1] for r in prev), sum(r[3] for r in rows))
    e, t, ep, tp, ph = out["new"]
    ue, ut = out["used"][:2]
    mk = D["new"]["makes"][y][:5]
    cc = sorted(((k, v[0] / v[1] * 100) for k, v in D["new"]["county"][y].items() if v[1] >= 200), key=lambda r: -r[1])
    texts = [
        f"{fmt(e)} new fully electric cars were registered in Ireland {per}, {e / t * 100:.1f}% of all new cars "
        f"(the same months of {int(y) - 1}: {fmt(ep)}, {ep / tp * 100:.1f}%). With plug-in hybrids the share is {(e + ph) / t * 100:.1f}%.",
        f"{fmt(ue)} used electric cars were imported, {ue / ut * 100:.1f}% of all used imports.",
        "The top electric makes were " + ", ".join(f"{escape(sf.nice(m))} ({fmt(n)})" for m, n, _ in mk) + ".",
        f"The highest electric share was in {cc[0][0]} ({cc[0][1]:.1f}%) and {cc[1][0]} ({cc[1][1]:.1f}%), the lowest in {cc[-1][0]} ({cc[-1][1]:.1f}%).",
    ]
    mrows = "".join(f"<tr><td>{k + 1}</td><td>{escape(sf.nice(m))}</td><td>{fmt(n)}</td><td>{n / tt * 100:.1f}%</td></tr>"
                    for k, (m, n, tt) in enumerate(D["new"]["makes"][y][:10]))
    crow = "".join(f"<tr><td>{k + 1}</td><td>{escape(c)}</td><td>{s:.1f}%</td></tr>" for k, (c, s) in enumerate(cc[:10]))
    tables = (f'<div><h3>Top 10 electric makes, {sf.period_short(int(y), last_m)}</h3><table class="cv-table"><tr><th>#</th><th>Make</th><th>Electric</th><th>Of make</th></tr>{mrows}</table></div>'
              f'<div><h3>Highest electric share by county</h3><table class="cv-table"><tr><th>#</th><th>County</th><th>Share</th></tr>{crow}</table></div>')
    card = (f'<div class="cv-card wide"><h2>{y} in numbers</h2><p class="cv-summary">' + " ".join(texts) + f'</p><div class="cv-figs">{tables}</div><p class="lc-note" style="margin-top:12px">Electric means fully battery electric. Plug-in hybrids and hybrids are shown separately. Passenger car figures come from SIMI, motorcycles from the CSO.</p></div>')
    kpis = (f'<div class="cv-kpi"><div class="l">Electric cars {y}</div><div class="v">{fmt(e)}</div><div class="d">{per}</div></div>'
            f'<div class="cv-kpi"><div class="l">Electric share</div><div class="v">{e / t * 100:.1f}%</div><div class="d">{ep / tp * 100:.1f}% in {int(y) - 1}</div></div>'
            f'<div class="cv-kpi"><div class="l">Plug-in share</div><div class="v">{(e + ph) / t * 100:.1f}%</div><div class="d">Electric and plug-in hybrid</div></div>'
            f'<div class="cv-kpi"><div class="l">Top electric make</div><div class="v">{escape(sf.nice(mk[0][0]))}</div><div class="d">{fmt(mk[0][1])} cars</div></div>')
    lead = f"{fmt(e)} new electric cars were registered in Ireland {per}, {e / t * 100:.1f}% of all new cars."
    return kpis, card, lead, fleet_card(e / t * 100, sf.period_short(int(y), last_m))


def main():
    D = build_data()
    kpis, figures, lead, fleet = static_parts(D)
    blob = json.dumps(D, separators=(",", ":"))
    path = os.path.join(DATA, "electric.json")
    open(path, "w", encoding="utf-8").write(blob)

    s = open(TEMPLATE, encoding="utf-8").read()
    title = "Electric Car Sales in Ireland: EV Registrations, Share, Makes and Models | CarStats.ie"
    url = f"https://carstats.ie/{SECTION}/"
    desc = lead + " Monthly electric car registrations in Ireland, new and used imports, by make, model and county, plus electric vans, buses and motorcycles."
    s = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + desc + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + title + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": "https://carstats.ie/"},
        {"@type": "ListItem", "position": 2, "name": "Electric Cars", "item": url}]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    s = s.replace("</style>", PAGE_CSS + sf.CSS + EXTRA_CSS + "</style>", 1)
    s = re.sub(r'<div class="breadcrumb">.*?</div>', '<div class="breadcrumb"><a href="/">CarStats.ie</a> / Electric Cars</div>', s, count=1, flags=re.S)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)',
               r"\1Electric Cars in Ireland\2How many electric cars are registered, which makes and models lead and where they are bought, updated every month.\3",
               s, count=1, flags=re.S)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', '', s)
    start = s.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s.index('<section class="feedback-section">')
    s = s[:start] + BODY.strip().replace("__FIGURES__", figures).replace("__KPIS__", kpis).replace("__FLEET__", fleet) + "\n\n  " + s[end:]
    s = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>", "", s, count=1, flags=re.S)
    s = s.replace("</body>", SCRIPT.replace("__VERSION__", hashlib.md5(blob.encode()).hexdigest()[:8]) + "\n</body>", 1)
    out = os.path.join(BASE, SECTION, "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    print("built", out, "| data", os.path.getsize(path), "bytes |", lead)


if __name__ == "__main__":
    main()
