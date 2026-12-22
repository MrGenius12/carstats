"""
CarStats.ie | New car models (CSO monthly data, native charts)

SIMI stopped publishing models in October 2026; the CSO still publishes new
private cars by make and model every month (TEM20, since 2014) and by fuel
(TEM28, since 2024). Builds /models/ from the CSV export:
  cso_models_month.csv        month, make_model, cars
  cso_models_fuel_month.csv   month, fuel, make_model, cars

Usage (from the repo root):
    python _tools/build_models.py <dir with the CSV export>
    python _tools/build_models.py --json   # rebuild the page from the committed models.json

The page targets "most popular car in Ireland" searches: title, lead and an FAQ
(with FAQPage schema) are filled from the latest data on every build.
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
import static_figures as sf  # noqa: E402

SECTION = "models"
DATA = os.path.join(BASE, "site-assets", "data")
MULTI = ("Alfa Romeo", "Land Rover", "Aston Martin", "Mercedes Benz", "Mercedes-Benz", "Lynk & Co", "Rolls Royce", "Range Rover")
FUEL = {"Petrol": "Petrol", "Diesel": "Diesel", "Electric": "Electric", "Petrol and electric hybrid": "Hybrid",
        "Diesel and electric hybrid": "Hybrid", "Petrol or Diesel plug-in hybrid electric": "Plug-in hybrid"}
FUELS = ["Petrol", "Diesel", "Hybrid", "Plug-in hybrid", "Electric"]


# CSO spellings that hide the make: (prefix, make, model shown without the make)
ODD = {"Countryman Cooper": ("Mini", "Countryman"), "MG5 SW EV": ("MG", "MG5 SW EV"), "MGS6": ("MG", "MGS6")}
TYPO = {"Landrover": "Land Rover", "Volkwagen": "Volkswagen"}


def split(mm):
    if mm in ODD:
        return ODD[mm]
    first = mm.split(" ", 1)[0]
    if first in TYPO:
        return TYPO[first], mm[len(first) + 1:]
    for m in MULTI:
        if mm.startswith(m + " "):
            return ("Mercedes-Benz" if m.startswith("Mercedes") else m), mm[len(m) + 1:]
    a, _, b = mm.partition(" ")
    return a, b


def build_data(src):
    rows = list(csv.DictReader(open(os.path.join(src, "cso_models_month.csv"), encoding="utf-8")))
    months = sorted({r["month"][:7] for r in rows})
    mi = {m: i for i, m in enumerate(months)}
    per = defaultdict(dict)                         # model -> {month index: cars}
    other = defaultdict(int)
    for r in rows:
        if r["make_model"] == "Other":
            other[mi[r["month"][:7]]] += int(r["cars"])
        else:
            per[r["make_model"]][mi[r["month"][:7]]] = per[r["make_model"]].get(mi[r["month"][:7]], 0) + int(r["cars"])
    fuel = defaultdict(lambda: defaultdict(dict))   # model -> fuel -> {month index: cars}
    fmonths = set()
    for r in csv.DictReader(open(os.path.join(src, "cso_models_fuel_month.csv"), encoding="utf-8")):
        if r["make_model"] == "Other":
            continue
        f = FUEL.get(r["fuel"])
        if not f:
            continue
        k = mi.get(r["month"][:7])
        if k is None:
            continue
        fmonths.add(k)
        fuel[r["make_model"]][f][k] = fuel[r["make_model"]][f].get(k, 0) + int(r["cars"])
    logo_dir = os.path.join(BASE, "site-assets", "img", "makes")
    models, logos = [], {}
    # one spelling per make ("KIA EV5" and "Kia Sportage" are the same make): the most common one wins
    spell = defaultdict(lambda: defaultdict(int))
    for mm in per:
        mk = split(mm)[0]
        spell[mk.lower()][mk] += sum(per[mm].values())
    canon = {k: max(v, key=v.get) for k, v in spell.items()}
    for mm in sorted(per, key=lambda m: -sum(per[m].values())):
        make, model = split(mm)
        make = canon[make.lower()]
        sl = slugify(make)
        if os.path.exists(os.path.join(logo_dir, sl + ".webp")):
            logos[make] = sl
        fu = {FUELS.index(f): {str(k): v for k, v in d.items()} for f, d in fuel[mm].items()} if mm in fuel else {}
        name = mm if mm.startswith(make) else f"{make} {model}"
        models.append({"n": name, "mk": make, "m": {str(k): v for k, v in per[mm].items()}, "f": fu})
    return {"months": months, "fuels": FUELS, "fuel_from": min(fmonths) if fmonths else None,
            "other": {str(k): v for k, v in other.items()}, "models": models, "logos": logos}


EXTRA_CSS = """
  .cv-card.tall .cv-chart { height: 620px; }
  .md-faq details { border-top: 1px solid #2a2f38; padding: 10px 0; }
  .md-faq details:first-of-type { border-top: 0; }
  .md-faq summary { cursor: pointer; font-size: 15px; color: #e8eaed; font-weight: 600; }
  .md-faq p { font-size: 14px; line-height: 1.6; color: #c9d1d9; max-width: 900px; margin: 8px 0 2px; }
  .lc-note { font-size: 13px; color: #8b949e; margin: -4px 2px 14px; max-width: 900px; line-height: 1.5; }
  .md-table { width: 100%; border-collapse: collapse; font-size: 13px; font-variant-numeric: tabular-nums; }
  .md-table th { text-align: right; font-weight: 500; color: #8b949e; padding: 6px; border-bottom: 1px solid #2a2f38; }
  .md-table th:nth-child(-n+3), .md-table td:nth-child(-n+3) { text-align: left; }
  .md-table td { text-align: right; padding: 6px; border-bottom: 1px solid #1f242c; color: #c9d1d9; }
  .md-table td:first-child { color: #8b949e; width: 28px; }
  .md-table img { width: 27px; height: 18px; border-radius: 4px; vertical-align: middle; }
  .md-up { color: #3fb950; } .md-down { color: #f85149; } .md-new { color: #d28e05; }
  .md-scroll { max-height: 640px; overflow: auto; }
"""

BODY = """
  <div class="cv-wrap">
    <div class="cv-bar">
      <select id="md-year" aria-label="Year"></select>
      <select id="md-month" aria-label="Month"></select>
      <select id="md-fuel" aria-label="Fuel"></select>
      <select id="md-make" aria-label="Make"></select>
      <div class="cv-note" id="cv-note"></div>
    </div>
    <div class="cv-kpis" id="cv-kpis">__KPIS__</div>
    <div class="cv-grid">
      <div class="cv-card tall"><h2>Top 20 models</h2><p class="sub" id="sub-top"></p><div class="cv-chart" id="ch-top"></div></div>
      <div class="cv-card tall"><h2>Full ranking</h2><p class="sub" id="sub-rank"></p><div class="md-scroll" id="md-rank"></div></div>
      <div class="cv-card wide"><h2>Top models month by month</h2><p class="sub" id="sub-trend"></p><div class="cv-chart" id="ch-trend"></div></div>
      <div class="cv-card wide"><h2>Top models year by year</h2><p class="sub" id="sub-years"></p><div class="cv-chart" id="ch-years"></div></div>
      __FIGURES__
    </div>
  </div>
"""

SCRIPT = r"""
<script src="/site-assets/js/echarts-5.5.1.min.js"></script>
<script>
(function () {
  const C = { text: '#e8eaed', muted: '#8b949e', grid: '#232a33', surface: '#161b22' };
  const FUEL_COLORS = { 'Petrol': '#e76624', 'Diesel': '#338ced', 'Hybrid': '#e24d8b', 'Plug-in hybrid': '#d28e05', 'Electric': '#00a888' };
  const LINE = ['#338ced', '#e76624', '#00a888', '#e24d8b', '#d28e05', '#9d7bea'];
  const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const LONG = ['January','February','March','April','May','June','July','August','September','October','November','December'];
  const fmt = n => n.toLocaleString('en-IE');
  let D, year, month = 'all', fuel = 'all', make = 'all';
  const charts = {};
  const chart = id => charts[id] || (charts[id] = echarts.init(document.getElementById(id), null, { renderer: 'svg' }));
  const base = () => ({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300,
    tooltip: { confine: true, backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text } } });
  const axis = { axisLine: { lineStyle: { color: C.grid } }, axisTick: { show: false }, axisLabel: { color: C.muted }, splitLine: { lineStyle: { color: C.grid } } };
  const shadow = { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } };
  const legendTop = { top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8, itemGap: 18 };
  const lastIdx = () => D.months.length - 1;
  const latestY = () => D.months[lastIdx()].slice(0, 4);
  const latestM = () => +D.months[lastIdx()].slice(5);

  // month indexes of the chosen period; the same months a year earlier for the rank change
  function idx(y, m) {
    const out = [];
    D.months.forEach((ym, i) => { if (ym.slice(0, 4) === String(y) && (m === 'all' || +ym.slice(5) === +m)) out.push(i); });
    return out;
  }
  function prevIdx() {
    const cur = idx(year, month); if (!cur.length) return [];
    const lastM = +D.months[cur[cur.length - 1]].slice(5);
    return idx(+year - 1, month).filter(i => +D.months[i].slice(5) <= lastM);
  }
  const fuelOk = () => fuel === 'all' || D.fuel_from !== null;
  function val(md, ids) {
    let s = 0;
    if (fuel === 'all') { for (const i of ids) s += md.m[i] || 0; }
    else { const f = md.f[D.fuels.indexOf(fuel)]; if (f) for (const i of ids) s += f[i] || 0; }
    return s;
  }
  function ranking(ids) {
    return D.models.filter(md => make === 'all' || md.mk === make).map(md => [md, val(md, ids)]).filter(r => r[1] > 0).sort((a, b) => b[1] - a[1]);
  }
  const period = () => month === 'all' ? (year === latestY() ? 'Jan to ' + MONTHS[latestM() - 1] + ' ' + year : year) : LONG[month - 1] + ' ' + year;
  const what = () => (fuel === 'all' ? '' : fuel.toLowerCase() + ' ') + 'new cars' + (make === 'all' ? '' : ', ' + make);

  function render() {
    const ids = idx(year, month), R = ranking(ids), P = ranking(prevIdx());
    const pr = new Map(P.map((r, i) => [r[0].n, i + 1]));
    const tot = R.reduce((a, r) => a + r[1], 0);
    const ev = fuel === 'all' && D.fuel_from !== null && ids[0] >= D.fuel_from ? D.models.map(md => [md, (md.f[4] ? ids.reduce((a, i) => a + (md.f[4][i] || 0), 0) : 0)]).filter(r => make === 'all' || r[0].mk === make).sort((a, b) => b[1] - a[1])[0] : null;
    const kp = [
      ['Best seller', R.length ? R[0][0].n : '–', R.length ? fmt(R[0][1]) + ' cars, ' + period() : ''],
      ['Second', R[1] ? R[1][0].n : '–', R[1] ? fmt(R[1][1]) + ' cars' : ''],
      ['Third', R[2] ? R[2][0].n : '–', R[2] ? fmt(R[2][1]) + ' cars' : ''],
      ev && ev[1] ? ['Top electric model', ev[0].n, fmt(ev[1]) + ' cars'] : ['Models with sales', fmt(R.length), what()]
    ];
    document.getElementById('cv-kpis').innerHTML = kp.map(([l, v, n]) => '<div class="cv-kpi"><div class="l">' + l + '</div><div class="v" style="font-size:22px">' + v + '</div><div class="d">' + n + '</div></div>').join('');

    // top 20 bar with logos
    const top = R.slice(0, 20).reverse();
    document.getElementById('sub-top').textContent = period() + ', ' + what() + '. Share of the cars shown';
    const rich = { t: { color: C.text, fontSize: 12, padding: [0, 0, 0, 8] } };
    top.forEach((r, j) => { const s = D.logos[r[0].mk]; rich['l' + j] = s ? { width: 27, height: 18, backgroundColor: { image: '/site-assets/img/makes/' + s + '.webp' } } : { width: 27 }; });
    const narrow = document.getElementById('ch-top').clientWidth < 520;
    chart('ch-top').setOption(Object.assign(base(), {
      grid: narrow ? { left: 8, right: 70, top: 4, bottom: 4, containLabel: true } : { left: 196, right: 100, top: 4, bottom: 4 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', axisPointer: shadow, formatter: ps => { const r = top[ps[0].dataIndex], p = pr.get(r[0].n), now = R.indexOf(r) + 1;
        return '<b>' + r[0].n + '</b>: ' + fmt(r[1]) + ' (' + (r[1] / tot * 100).toFixed(1) + '%)<br>#' + now + (p ? ' (a year earlier #' + p + ')' : ''); } }),
      xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false } },
      yAxis: Object.assign({ type: 'category', data: top.map(r => r[0].n) }, axis, { axisLine: { show: false },
        axisLabel: narrow ? { color: C.text, width: 110, overflow: 'truncate' } : { color: C.text, align: 'left', margin: 190, formatter: (v, j) => `{l${j}|}{t|${v.length > 19 ? v.slice(0, 18) + '…' : v}}`, rich } }),
      series: [{ type: 'bar', barWidth: '62%', data: top.map(r => r[1]), itemStyle: { color: fuel === 'all' ? '#338ced' : FUEL_COLORS[fuel], borderRadius: [0, 3, 3, 0] },
        label: { show: true, position: 'right', color: C.muted, formatter: p => fmt(p.value) + (narrow ? '' : ' (' + (p.value / tot * 100).toFixed(1) + '%)') } }]
    }), true);

    // full ranking table with rank change
    document.getElementById('sub-rank').textContent = period() + ', ' + what() + '. Change in rank against the same months a year earlier';
    document.getElementById('md-rank').innerHTML = '<table class="md-table"><tr><th>#</th><th></th><th>Model</th><th>Cars</th><th>Share</th><th>Rank change</th></tr>' +
      R.slice(0, 100).map((r, i) => { const p = pr.get(r[0].n), s = D.logos[r[0].mk];
        const ch = !p ? '<span class="md-new">new</span>' : p === i + 1 ? '–' : p > i + 1 ? '<span class="md-up">▲ ' + (p - i - 1) + '</span>' : '<span class="md-down">▼ ' + (i + 1 - p) + '</span>';
        return '<tr><td>' + (i + 1) + '</td><td>' + (s ? '<img src="/site-assets/img/makes/' + s + '.webp" alt="" loading="lazy">' : '') + '</td><td>' + r[0].n + '</td><td>' + fmt(r[1]) + '</td><td>' + (r[1] / tot * 100).toFixed(1) + '%</td><td>' + ch + '</td></tr>'; }).join('') + '</table>';

    // last 24 months for the top 6 of the period
    const six = R.slice(0, 6).map(r => r[0]);
    const span = D.months.map((m, i) => i).slice(-24).filter(i => fuel === 'all' || i >= D.fuel_from);
    document.getElementById('sub-trend').textContent = 'Cars each month, last ' + span.length + ' months, for the top ' + six.length + ' models of ' + period();
    chart('ch-trend').setOption(Object.assign(base(), {
      legend: Object.assign({ data: six.map(m => m.n) }, legendTop),
      grid: { left: 48, right: 20, top: 56, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', order: 'valueDesc', valueFormatter: v => v == null ? '–' : fmt(v) }),
      xAxis: Object.assign({ type: 'category', data: span.map(i => MONTHS[+D.months[i].slice(5) - 1] + ' ' + D.months[i].slice(2, 4)), boundaryGap: false }, axis, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axis),
      series: six.map((md, k) => ({ name: md.n, type: 'line', symbol: 'circle', symbolSize: 6, lineStyle: { width: 2 }, itemStyle: { color: LINE[k] }, data: span.map(i => val(md, [i])) }))
    }), true);

    // year by year (to the same month in the latest year)
    const ys = [...new Set(D.months.map(m => m.slice(0, 4)))].filter(y => fuel === 'all' || idx(y, 'all').some(i => i >= D.fuel_from));
    document.getElementById('sub-years').textContent = 'Cars per year for the same 6 models. ' + latestY() + ' is January to ' + LONG[latestM() - 1];
    chart('ch-years').setOption(Object.assign(base(), {
      legend: Object.assign({ data: six.map(m => m.n) }, legendTop),
      grid: { left: 52, right: 30, top: 56, bottom: 28 },
      tooltip: Object.assign(base().tooltip, { trigger: 'axis', order: 'valueDesc', valueFormatter: v => v == null ? '–' : fmt(v) }),
      xAxis: Object.assign({ type: 'category', data: ys.map(y => y === latestY() ? y + ' YTD' : y), boundaryGap: false }, axis, { splitLine: { show: false }, axisLabel: { color: C.muted, hideOverlap: true } }),
      yAxis: Object.assign({ type: 'value' }, axis),
      series: six.map((md, k) => ({ name: md.n, type: 'line', symbol: 'circle', symbolSize: 6, lineStyle: { width: 2 }, itemStyle: { color: LINE[k] }, data: ys.map(y => val(md, idx(y, 'all'))) }))
    }), true);
  }

  function options() {
    const ys = [...new Set(D.months.map(m => m.slice(0, 4)))].reverse();
    if (fuel !== 'all') ys.splice(0, ys.length, ...ys.filter(y => idx(y, 'all').some(i => i >= D.fuel_from)));
    if (!ys.includes(year)) year = ys[0];
    document.getElementById('md-year').innerHTML = ys.map(y => '<option value="' + y + '"' + (y === year ? ' selected' : '') + '>' + y + (y === latestY() ? ' (YTD)' : '') + '</option>').join('');
    const ms = D.months.filter(m => m.slice(0, 4) === year).map(m => +m.slice(5));
    if (month !== 'all' && !ms.includes(+month)) month = 'all';
    document.getElementById('md-month').innerHTML = '<option value="all">' + (year === latestY() ? 'Year to date' : 'Full year') + '</option>' + ms.map(m => '<option value="' + m + '"' + (String(m) === String(month) ? ' selected' : '') + '>' + LONG[m - 1] + '</option>').join('');
    document.getElementById('md-fuel').innerHTML = '<option value="all">All fuel types</option>' + D.fuels.map(f => '<option value="' + f + '"' + (f === fuel ? ' selected' : '') + '>' + f + ' (from 2024)</option>').join('');
    const mks = [...new Set(D.models.map(m => m.mk))].sort((a, b) => a.localeCompare(b));
    document.getElementById('md-make').innerHTML = '<option value="all">All makes</option>' + mks.map(m => '<option value="' + m + '"' + (m === make ? ' selected' : '') + '>' + m + '</option>').join('');
    const u = new URL(location);
    [['year', year, latestY()], ['month', month, 'all'], ['fuel', fuel, 'all'], ['make', make, 'all']].forEach(([k, v, d]) => v === d ? u.searchParams.delete(k) : u.searchParams.set(k, v));
    history.replaceState(null, '', u);
  }
  function sync() { options(); setTimeout(render, 0); }
  function setup() {
    const p = new URLSearchParams(location.search);
    year = p.get('year') || latestY(); month = p.get('month') || 'all';
    fuel = D.fuels.includes(p.get('fuel')) ? p.get('fuel') : 'all'; make = p.get('make') || 'all';
    document.getElementById('md-year').addEventListener('change', e => { year = e.target.value; sync(); });
    document.getElementById('md-month').addEventListener('change', e => { month = e.target.value; sync(); });
    document.getElementById('md-fuel').addEventListener('change', e => { fuel = e.target.value; sync(); });
    document.getElementById('md-make').addEventListener('change', e => { make = e.target.value; sync(); });
    document.getElementById('cv-note').textContent = 'CSO data to ' + LONG[latestM() - 1] + ' ' + latestY();
    sync();
    window.addEventListener('resize', () => Object.values(charts).forEach(c => c.resize()));
  }
  fetch('/site-assets/data/models.json?v=__VERSION__').then(r => r.json()).then(d => { D = d; setup(); });
})();
</script>
"""


def static_parts(D):
    fmt = lambda n: f"{n:,}"  # noqa: E731
    last = D["months"][-1]
    y, lm = last[:4], int(last[5:])
    ids = [str(i) for i, m in enumerate(D["months"]) if m[:4] == y]
    li = str(len(D["months"]) - 1)
    ytd = sorted(((md["n"], sum(md["m"].get(i, 0) for i in ids)) for md in D["models"]), key=lambda r: -r[1])
    mon = sorted(((md["n"], md["m"].get(li, 0)) for md in D["models"]), key=lambda r: -r[1])
    per = sf.period_short(int(y), lm)
    month_name = sf.MONTHS[lm - 1] + " " + y
    ev = []
    if D["fuel_from"] is not None:
        ev = sorted(((md["n"], sum(md["f"].get(4, {}).get(i, 0) for i in ids)) for md in D["models"]), key=lambda r: -r[1])
    texts = [f"The best-selling new car in Ireland {sf.period_words(int(y), lm)} was the {escape(ytd[0][0])} with {fmt(ytd[0][1])} cars, "
             f"ahead of the {escape(ytd[1][0])} ({fmt(ytd[1][1])}) and the {escape(ytd[2][0])} ({fmt(ytd[2][1])}).",
             f"In {month_name} the top model was the {escape(mon[0][0])} ({fmt(mon[0][1])})."]
    if ev and ev[0][1]:
        texts.append(f"The most popular electric model was the {escape(ev[0][0])} ({fmt(ev[0][1])}), then the {escape(ev[1][0])} ({fmt(ev[1][1])}).")
    t1 = "".join(f"<tr><td>{k + 1}</td><td>{escape(n)}</td><td>{fmt(v)}</td></tr>" for k, (n, v) in enumerate(ytd[:20]))
    t2 = "".join(f"<tr><td>{k + 1}</td><td>{escape(n)}</td><td>{fmt(v)}</td></tr>" for k, (n, v) in enumerate(mon[:10]))
    t3 = "".join(f"<tr><td>{k + 1}</td><td>{escape(n)}</td><td>{fmt(v)}</td></tr>" for k, (n, v) in enumerate(ev[:10])) if ev else ""
    tables = (f'<div><h3>Top 20 new car models, {per}</h3><table class="cv-table"><tr><th>#</th><th>Model</th><th>Cars</th></tr>{t1}</table></div>'
              f'<div><h3>Top 10 models, {month_name}</h3><table class="cv-table"><tr><th>#</th><th>Model</th><th>Cars</th></tr>{t2}</table></div>'
              + (f'<div><h3>Top 10 electric models, {per}</h3><table class="cv-table"><tr><th>#</th><th>Model</th><th>Cars</th></tr>{t3}</table></div>' if t3 else ""))
    card = f'<div class="cv-card wide"><h2>{y} in numbers</h2><p class="cv-summary">' + " ".join(texts) + f'</p><div class="cv-figs">{tables}</div><p class="lc-note" style="margin-top:12px">New private cars licensed (taxed) for the first time, by model, from the CSO. SIMI no longer publishes models, so this is the most current model ranking for Ireland. Fuel is available from 2024. CSO figures differ slightly from SIMI registrations.</p></div>'
    kpis = "".join(f'<div class="cv-kpi"><div class="l">{l}</div><div class="v" style="font-size:22px">{escape(n)}</div><div class="d">{fmt(v)} cars</div></div>'
                   for l, (n, v) in zip(("Best seller", "Second", "Third"), ytd[:3]))
    if ev and ev[0][1]:
        kpis += f'<div class="cv-kpi"><div class="l">Top electric model</div><div class="v" style="font-size:22px">{escape(ev[0][0])}</div><div class="d">{fmt(ev[0][1])} cars</div></div>'
    pw = sf.period_words(int(y), lm)
    lead = (f"The most popular new car in Ireland {pw} was the {ytd[0][0]} ({fmt(ytd[0][1])} cars), "
            f"ahead of the {ytd[1][0]} and the {ytd[2][0]}.")
    top10 = ", ".join(f"{k + 1}. {n}" for k, (n, _) in enumerate(ytd[:10]))
    faq = [
        ("What is the most popular car in Ireland?",
         f"The {ytd[0][0]} is the most popular new car in Ireland {pw}, with {fmt(ytd[0][1])} new cars licensed. "
         f"The {ytd[1][0]} ({fmt(ytd[1][1])}) and the {ytd[2][0]} ({fmt(ytd[2][1])}) are second and third."),
        (f"What are the 10 most popular cars in Ireland in {y}?",
         f"Ranked by new cars licensed {pw}: {top10}."),
    ]
    if ev and ev[0][1]:
        faq.append(("What is the most popular electric car in Ireland?",
                    f"The {ev[0][0]} is the most popular electric model {pw} ({fmt(ev[0][1])} cars), followed by the {ev[1][0]} ({fmt(ev[1][1])})."))
    faq += [
        (f"What was the best-selling car in Ireland in {month_name}?",
         f"The {mon[0][0]}, with {fmt(mon[0][1])} new cars licensed, ahead of the {mon[1][0]} ({fmt(mon[1][1])})."),
        ("Where do these figures come from?",
         "From the CSO, which publishes new private cars licensed (taxed) for the first time by make and model every month. "
         "SIMI no longer publishes a model ranking, so this is the most current one for Ireland. CSO figures differ slightly from SIMI registrations."),
    ]
    card += ('<div class="cv-card wide md-faq"><h2>FAQ</h2>'
             + "".join(f"<details><summary>{escape(q)}</summary><p>{escape(a)}</p></details>" for q, a in faq) + "</div>")
    return kpis, card, lead, faq


def load_json():
    D = json.load(open(os.path.join(DATA, "models.json"), encoding="utf-8"))
    for md in D["models"]:
        md["f"] = {int(k): v for k, v in md["f"].items()}   # fuel index keys are ints in build_data
    return D


def main():
    D = load_json() if sys.argv[1] == "--json" else build_data(sys.argv[1])
    kpis, figures, lead, faq = static_parts(D)
    blob = json.dumps(D, separators=(",", ":"))
    path = os.path.join(DATA, "models.json")
    open(path, "w", encoding="utf-8").write(blob)
    s = open(TEMPLATE, encoding="utf-8").read()
    title = f"Most Popular Cars in Ireland {D['months'][-1][:4]}: Best-Selling New Car Models"
    url = f"https://carstats.ie/{SECTION}/"
    desc = lead + " Every new car model ranked by month and year since 2014, including electric and hybrid, from CSO data."
    s = re.sub(r"<title>.*?</title>", f"<title>{title}</title>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(desc) + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + title + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": "https://carstats.ie/"},
        {"@type": "ListItem", "position": 2, "name": "Car Models", "item": url}]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    fq = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in faq]}
    s = s.replace("</head>", '<script type="application/ld+json">' + json.dumps(fq) + "</script>\n</head>", 1)
    s = s.replace("</style>", PAGE_CSS + sf.CSS + EXTRA_CSS + "</style>", 1)
    s = re.sub(r'<div class="breadcrumb">.*?</div>', '<div class="breadcrumb"><a href="/">CarStats.ie</a> / Car Models</div>', s, count=1, flags=re.S)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)',
               r"\1Most Popular Cars in Ireland\2Every new car model in Ireland ranked month by month since 2014 (CSO data). <a href='/about-the-data/' style='color:#4f8cff;text-decoration:none'>About the data</a>\3",
               s, count=1, flags=re.S)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', '', s)
    start = s.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s.index('<section class="feedback-section">')
    s = s[:start] + BODY.strip().replace("__FIGURES__", figures).replace("__KPIS__", kpis) + "\n\n  " + s[end:]
    s = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>", "", s, count=1, flags=re.S)
    s = s.replace("</body>", SCRIPT.replace("__VERSION__", hashlib.md5(blob.encode()).hexdigest()[:8]) + "\n</body>", 1)
    out = os.path.join(BASE, SECTION, "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    print("built", out, "| data", os.path.getsize(path), "bytes |", lead)


if __name__ == "__main__":
    main()
