/* CarStats.ie | Explore dashboards: the SIMI archive (Parquet) filtered in the browser.
   Page config: window.EXPLORE = { view: 'monthly' | 'cumulative' | 'same_month' | 'ytd_month' | 'top_models' | 'map' | 'transmission' | 'transmission_year' } */
import { parquetRead } from '/site-assets/js/hyparquet.min.js';

const C = { text: '#e8eaed', muted: '#8b949e', grid: '#232a33', surface: '#161b22' };
const YEAR_COLORS = ['#338ced', '#e76624', '#00a888', '#e24d8b', '#d28e05', '#9d7bea'];
const GREY = '#4b535e';
const ENGINE_COLORS = { 'Petrol': '#e76624', 'Diesel': '#338ced', 'Gas and other': '#6e7681', 'Hybrid': '#e24d8b', 'Plug-in hybrid': '#d28e05', 'Electric': '#00a888' };
const TR_COLORS = { 'Manual': '#338ced', 'Automatic': '#e76624', 'CTB / Linear Gear': '#6e7681' };
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const LONG = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const ENGINES = Object.keys(ENGINE_COLORS);
const SEGS = { new: { label: 'New cars', tr: true }, used: { label: 'Used imports', tr: false } };
const DIMS = [
  { key: 'make', label: 'Make', all: 'All makes', alpha: true },
  { key: 'model', label: 'Model', all: 'All models', needs: 'make' },
  { key: 'engine', label: 'Engine type', all: 'All engine types', order: ENGINES },
  { key: 'transmission', label: 'Transmission', all: 'All transmissions', onlyIf: 'tr' },
  { key: 'county', label: 'County', all: 'All counties', alpha: true },
];
// tile map of Ireland: [column, row]
const TILES = { Donegal: [2, 0], Mayo: [0, 1], Sligo: [1, 1], Leitrim: [2, 1], Cavan: [3, 1], Monaghan: [4, 1],
  Galway: [0, 2], Roscommon: [1, 2], Longford: [2, 2], Westmeath: [3, 2], Meath: [4, 2], Louth: [5, 2],
  Clare: [0, 3], Tipperary: [1, 3], Offaly: [2, 3], Laois: [3, 3], Kildare: [4, 3], Dublin: [5, 3],
  Limerick: [0, 4], Kilkenny: [2, 4], Carlow: [3, 4], Wicklow: [4, 4],
  Kerry: [0, 5], Cork: [1, 5], Waterford: [2, 5], Wexford: [3, 5] };

const fmt = n => n == null ? '–' : Math.round(n).toLocaleString('en-IE');
const pct = (a, b) => b ? (a / b * 100).toFixed(1) + '%' : '–';
const nice = s => s.split(' ').map(w => /\d/.test(w) || ['BMW', 'BYD', 'MG', 'DS', 'GWM', 'KGM', 'VW', 'GTI', 'SUV'].includes(w) ? w : w.charAt(0) + w.slice(1).toLowerCase()).join(' ');
const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;');
const VIEW = (window.EXPLORE || {}).view || 'monthly';
const RANKED = ['top_models', 'top_makes'];
const TOPDEF = () => VIEW === 'top_makes' ? 30 : 50;
const CMP = () => VIEW === 'top_models_year' ? 'mm' : VIEW === 'top_makes_year' ? 'make' : null;
const cmpLabel = k => nice(k.replace('|', ' '));
const cache = {};
let D, F, meta, chart, onClick = null, LOGOS = {};
// brand logos (white chips, 96 x 64) from site-assets/img/makes, see _tools/import_logos.py
const logoOf = make => LOGOS[make] ? `/site-assets/img/makes/${LOGOS[make]}.webp` : null;
const mmName = k => F.make ? nice(k.split('|')[1]) : nice(k.replace('|', ' '));
function setFilters(o) {
  // a second click on the same bar takes the filter off again
  const same = Object.entries(o).every(([k, v]) => F[k] === v);
  if (same) Object.keys(o).forEach(k => { F[k] = ''; if (k === 'make') F.model = ''; });
  else { Object.assign(F, o); if ('make' in o && !('model' in o)) F.model = ''; }
  chart.dispatchAction({ type: 'hideTip' });
  setTimeout(render, 0);
}

async function load(seg) {
  if (cache[seg]) return cache[seg];
  const buf = await (await fetch(`/site-assets/data/explore/${seg}.parquet?v=${meta[seg].rows}`)).arrayBuffer();
  const raw = {};
  await parquetRead({ file: buf, onChunk: c => { (raw[c.columnName] ||= []).push(c.columnData); } });
  const flat = k => raw[k] ? [].concat(...raw[k].map(a => Array.from(a))) : null;
  const ym = Int32Array.from(flat('ym')), n = Int32Array.from(flat('n'));
  const cols = {};
  for (const d of DIMS) {
    const v = flat(d.key);
    if (!v) continue;
    const dict = [], idx = new Map(), codes = new Uint16Array(v.length);
    v.forEach((s, i) => { let c = idx.get(s); if (c === undefined) { c = dict.length; dict.push(s); idx.set(s, c); } codes[i] = c; });
    cols[d.key] = { dict, idx, codes };
  }
  if (cols.make && cols.model) {
    const dict = [], idx = new Map(), codes = new Uint16Array(n.length);
    for (let i = 0; i < n.length; i++) {
      const k = cols.make.dict[cols.make.codes[i]] + '|' + cols.model.dict[cols.model.codes[i]];
      let c = idx.get(k); if (c === undefined) { c = dict.length; dict.push(k); idx.set(k, c); } codes[i] = c;
    }
    cols.mm = { dict, idx, codes };
  }
  return (cache[seg] = { ym, n, cols, len: n.length });
}

/* ---------- filters and URL ---------- */
function readUrl() {
  const p = new URLSearchParams(location.search);
  const f = { seg: SEGS[p.get('type')] ? p.get('type') : 'new', years: null, month: +p.get('month') || 0, top: [10, 30, 50, 100].includes(+p.get('top')) ? +p.get('top') : TOPDEF(), sel: TILES[p.get('sel')] ? p.get('sel') : '', by: ['month', 'quarter', 'year'].includes(p.get('by')) ? p.get('by') : 'month', cmp: p.get('cmp') === '-' ? [] : p.get('cmp') ? [...new Set(p.get('cmp').split(',').filter(Boolean))] : null,
    cmpModels: p.get('models') === '-' ? [] : p.get('models') ? [...new Set(p.get('models').split(',').filter(Boolean))] : null,
    xModels: p.get('xmodels') ? p.get('xmodels').split(',').filter(Boolean) : null,
    cmpMakes: p.get('makes') === '-' ? [] : p.get('makes') ? [...new Set(p.get('makes').split(',').filter(Boolean))] : null };
  for (const d of DIMS) f[d.key] = p.get(d.key === 'transmission' ? 'tr' : d.key) || '';
  if (p.get('years')) f.years = new Set(p.get('years').split(',').filter(Boolean));
  return f;
}
function writeUrl() {
  const u = new URL(location.href);
  u.search = '';
  if (F.seg !== 'new') u.searchParams.set('type', F.seg);
  for (const d of DIMS) if (F[d.key]) u.searchParams.set(d.key === 'transmission' ? 'tr' : d.key, F[d.key]);
  u.searchParams.set('years', [...F.years].sort().join(','));
  if (needsMonth()) u.searchParams.set('month', F.month);
  if (RANKED.includes(VIEW) && F.top !== TOPDEF()) u.searchParams.set('top', F.top);
  if (VIEW === 'map' && F.sel) u.searchParams.set('sel', F.sel);
  if (VIEW === 'over_time' && F.by !== 'month') u.searchParams.set('by', F.by);
  if (CMP() === 'mm' && F.cmpMakes) u.searchParams.set('makes', F.cmpMakes.length ? F.cmpMakes.join(',') : '-');
  if (CMP() && F.cmp) u.searchParams.set('cmp', F.cmp.length ? F.cmp.join(',') : '-');
  if (CMP() === 'make' && F.cmpModels) {
    const mk = new Set(cmpSelected('make')), all = ranking('mm').map(r => r[0]).filter(k => mk.has(k.split('|')[0]));
    const on = new Set(F.cmpModels), off = all.filter(k => !on.has(k));
    if (!F.cmpModels.length) u.searchParams.set('models', '-');
    else if (off.length <= F.cmpModels.length) u.searchParams.set('xmodels', off.join(','));
    else u.searchParams.set('models', F.cmpModels.join(','));
  }
  history.replaceState(null, '', u);
}
const needsMonth = () => VIEW === 'same_month' || VIEW === 'ytd_month';
const through = () => meta[F.seg].through;
const ty = () => (through() / 100) | 0, tm = () => through() % 100;

function matcher(except) {
  const ex = [].concat(except || []);
  const conds = DIMS.filter(d => D.cols[d.key] && F[d.key] && !ex.includes(d.key))
    .map(d => { const c = D.cols[d.key].idx.get(F[d.key]); return [D.cols[d.key].codes, c === undefined ? -1 : c]; });
  return i => { for (const [codes, c] of conds) if (codes[i] !== c) return false; return true; };
}
function yearOk() { const ys = new Set([...F.years].map(Number)); return i => ys.has((D.ym[i] / 100) | 0); }
function each(cb, except) { const m = matcher(except), y = yearOk(); for (let i = 0; i < D.len; i++) if (y(i) && m(i)) cb(i); }
const val = (k, i) => D.cols[k].dict[D.cols[k].codes[i]];

function options(d) {
  const col = D.cols[d.key], cnt = new Float64Array(col.dict.length);
  each(i => { cnt[col.codes[i]] += D.n[i]; }, d.key);
  let list = col.dict.map((s, c) => [s, cnt[c]]).filter(r => r[1] > 0);
  if (d.order) list.sort((a, b) => d.order.indexOf(a[0]) - d.order.indexOf(b[0]));
  else if (d.alpha) list.sort((a, b) => a[0].localeCompare(b[0]));
  else list.sort((a, b) => b[1] - a[1]);
  return d.key === 'model' ? list.filter(r => !/^UNIDENT/.test(r[0])) : list;
}

function renderFilters() {
  const dims = DIMS.filter(d => D.cols[d.key] && !(d.onlyIf && !SEGS[F.seg][d.onlyIf]) && !(CMP() && (d.key === 'make' || d.key === 'model')));
  let html = dims.map(d => {
    if (d.needs && !F[d.needs]) return `<label class="ex-f"><span>${d.label}</span><select disabled><option>Pick a make first</option></select></label>`;
    const opts = options(d);
    if (F[d.key] && !opts.some(o => o[0] === F[d.key])) opts.unshift([F[d.key], 0]);
    const show = s => d.key === 'make' || d.key === 'model' ? nice(s) : s;
    return `<label class="ex-f"><span>${d.label}</span><select data-k="${d.key}"><option value="">${d.all}</option>` +
      opts.map(([s, v]) => `<option value="${esc(s)}"${s === F[d.key] ? ' selected' : ''}>${esc(show(s))}${d.key === 'engine' || d.key === 'county' ? '' : ' (' + fmt(v) + ')'}</option>`).join('') +
      '</select></label>';
  }).join('');
  if (needsMonth()) {
    html = `<label class="ex-f"><span>Month</span><select data-k="month">${LONG.map((m, i) => `<option value="${i + 1}"${i + 1 === F.month ? ' selected' : ''}>${VIEW === 'ytd_month' ? 'January to ' + m : m}</option>`).join('')}</select></label>` + html;
  }
  if (VIEW === 'over_time') {
    html = `<label class="ex-f"><span>Group by</span><select data-k="by">${[['month', 'Month'], ['quarter', 'Quarter'], ['year', 'Year']].map(([k, l]) => `<option value="${k}"${k === F.by ? ' selected' : ''}>${l}</option>`).join('')}</select></label>` + html;
  }
  if (RANKED.includes(VIEW)) {
    html = `<label class="ex-f"><span>Show</span><select data-k="top">${[10, 30, 50, 100].map(n => `<option value="${n}"${n === F.top ? ' selected' : ''}>Top ${n}</option>`).join('')}</select></label>` + html;
  }
  const cc = compareControls();
  document.getElementById('ex-filters').innerHTML = cc.html + html + '<button type="button" class="ex-reset" id="ex-reset">Reset filters</button>';
  wireMultiSelects(cc.handlers);
  renderCompare();
}


function ranking(dim) {
  // top keys for the current filters (make or make|model), largest first
  const col = D.cols[dim], cnt = new Float64Array(col.dict.length);
  each(i => { cnt[col.codes[i]] += D.n[i]; });
  return col.dict.map((k, c) => [k, cnt[c]]).filter(r => r[1] > 0 && !/UNIDENT/.test(r[0])).sort((a, b) => b[1] - a[1]);
}
const byName = (a, b) => cmpLabel(a).localeCompare(cmpLabel(b));
function makesPicked() {
  return F.cmpMakes ? F.cmpMakes.slice() : [...new Set(ranking('mm').slice(0, 10).map(r => r[0].split('|')[0]))];
}
function rankIn(dim) {   // for models, only those of the picked makes
  const r = ranking(dim);
  if (dim !== 'mm') return r;
  const mk = new Set(makesPicked());
  return r.filter(x => mk.has(x[0].split('|')[0]));
}
function cmpOrder(dim) {
  if (dim === 'mm') { const mk = new Set(makesPicked()); if (F.cmp) return F.cmp.filter(k => mk.has(k.split('|')[0])); }
  return F.cmp ? F.cmp.slice() : rankIn(dim).slice(0, 10).map(r => r[0]);
}
function cmpSelected(dim) { return cmpOrder(dim).sort(byName); }                                              // order shown
// each picked make or model keeps its colour while it stays picked; a new pick takes the first free colour
const colourMap = new Map();
function colourOf(dim) {
  const order = cmpOrder(dim), keep = new Set(order);
  for (const k of [...colourMap.keys()]) if (!keep.has(k)) colourMap.delete(k);
  const used = new Set(colourMap.values());
  for (const k of order) {
    if (colourMap.has(k)) continue;
    let j = 0; while (used.has(j)) j++;
    colourMap.set(k, j); used.add(j);
  }
  return k => lineColour(colourMap.has(k) ? colourMap.get(k) : 99);
}

// multi-select dropdowns with checkboxes (Make, Model) for the comparison dashboards
let msOpen = null; const msQuery = {}; const msScroll = {};
function multiSelect(o) {
  // o: { id, label, all (keys), sel (keys), name(k), count(k), top (bool), toggle(k), act(a) }
  const selSet = new Set(o.sel);
  const sorted = o.sel.slice().sort(byName).concat(o.all.filter(k => !selSet.has(k)).sort(byName));
  const summary = !o.sel.length ? 'None' : o.sel.length === o.all.length && o.all.length > 1 ? 'All' :
    o.sel.slice().sort(byName).slice(0, 2).map(o.name).join(', ') + (o.sel.length > 2 ? ' +' + (o.sel.length - 2) : '');
  return `<div class="ex-f ex-ms" data-ms="${o.id}"><span>${o.label} (${o.sel.length})</span>
    <button type="button" class="ex-ms-btn" aria-expanded="${msOpen === o.id}">${esc(summary)}</button>
    <div class="ex-ms-pop"${msOpen === o.id ? '' : ' hidden'}>
      <input type="search" class="ex-ms-q" placeholder="Find…" value="${esc(msQuery[o.id] || '')}">
      <div class="ex-ms-act">${o.top ? '<button type="button" data-act="top">Top 10</button>' : ''}<button type="button" data-act="all">All</button><button type="button" data-act="none">Clear</button></div>
      <div class="ex-ms-list">${sorted.map(k => `<label${selSet.has(k) ? ' class="on"' : ''}><input type="checkbox" value="${esc(k)}"${selSet.has(k) ? ' checked' : ''}>${o.dot && selSet.has(k) ? `<i style="background:${o.dot(k)}"></i>` : ''}<span>${esc(o.name(k))}</span><em>${fmt(o.count(k))}</em></label>`).join('') || '<p>None</p>'}</div>
    </div></div>`;
}
function wireMultiSelects(handlers) {
  document.querySelectorAll('.ex-ms').forEach(el => {
    const id = el.dataset.ms, h = handlers[id]; if (!h) return;
    const pop = el.querySelector('.ex-ms-pop'), list = el.querySelector('.ex-ms-list'), q = el.querySelector('.ex-ms-q');
    el.querySelector('.ex-ms-btn').onclick = e => { e.stopPropagation(); msOpen = msOpen === id ? null : id; document.querySelectorAll('.ex-ms-pop').forEach(p => p.hidden = true); pop.hidden = msOpen !== id; if (!pop.hidden) q.focus(); };
    pop.onclick = e => e.stopPropagation();
    if (msScroll[id]) list.scrollTop = msScroll[id];
    list.onscroll = () => { msScroll[id] = list.scrollTop; };
    list.querySelectorAll('input').forEach(c => c.onchange = () => h.toggle(c.value));
    el.querySelectorAll('[data-act]').forEach(b => b.onclick = () => { msScroll[id] = 0; h.act(b.dataset.act); });
    const filter = () => { msQuery[id] = q.value.trim().toLowerCase(); list.querySelectorAll('label').forEach(l => { l.style.display = !msQuery[id] || l.textContent.toLowerCase().includes(msQuery[id]) ? '' : 'none'; }); };
    q.oninput = filter; filter();
    if (msOpen === id) { q.focus(); const v = q.value; q.value = ''; q.value = v; }
  });
}
document.addEventListener('click', () => { if (msOpen) { msOpen = null; document.querySelectorAll('.ex-ms-pop').forEach(p => p.hidden = true); document.querySelectorAll('.ex-ms-btn').forEach(b => b.setAttribute('aria-expanded', 'false')); } });

function compareControls() {
  const dim = CMP(); if (!dim || !D.cols[dim]) return { html: '', handlers: {} };
  const cnt = d => { const m = new Map(); ranking(d).forEach(([k, v]) => m.set(k, v)); return k => m.get(k) || 0; };
  const handlers = {};
  let html = '';
  if (dim === 'make') {
    const all = ranking('make').map(r => r[0]), c = cnt('make'), col = colourOf('make');
    html = multiSelect({ id: 'make', label: 'Makes', all, sel: cmpSelected('make'), name: cmpLabel, count: c, top: true, dot: col });
    handlers.make = {
      toggle: k => { const cur = cmpOrder('make'); F.cmp = cur.includes(k) ? cur.filter(x => x !== k) : cur.concat(k); render(); },
      act: a => { F.cmp = a === 'top' ? null : a === 'all' ? cmpOrder('make').concat(all.filter(k => !cmpOrder('make').includes(k))) : []; render(); } };
    const mk = new Set(cmpSelected('make')), cmm = cnt('mm');
    const models = ranking('mm').map(r => r[0]).filter(k => mk.has(k.split('|')[0]));
    if (F.xModels) { const x = new Set(F.xModels); F.cmpModels = models.filter(k => !x.has(k)); F.xModels = null; }
    const msel = F.cmpModels ? F.cmpModels.filter(k => mk.has(k.split('|')[0])) : models;
    html += multiSelect({ id: 'mmodels', label: 'Models', all: models, sel: msel, name: cmpLabel, count: cmm });
    handlers.mmodels = {
      toggle: k => { const cur = F.cmpModels ? F.cmpModels.slice() : models.slice(); F.cmpModels = cur.includes(k) ? cur.filter(x => x !== k) : cur.concat(k); render(); },
      act: a => { F.cmpModels = a === 'all' ? null : []; render(); } };
  } else {
    const allMakes = ranking('make').map(r => r[0]), cm = cnt('make');
    html = multiSelect({ id: 'makes', label: 'Makes', all: allMakes, sel: makesPicked(), name: cmpLabel, count: cm });
    handlers.makes = {
      toggle: k => { const cur = makesPicked(); F.cmpMakes = cur.includes(k) ? cur.filter(x => x !== k) : cur.concat(k); render(); },
      act: a => { F.cmpMakes = a === 'all' ? allMakes.slice() : []; render(); } };
    const all = rankIn('mm').map(r => r[0]), c = cnt('mm'), col = colourOf('mm'), many = makesPicked().length > 1;
    html += multiSelect({ id: 'models', label: 'Models', all, sel: cmpSelected('mm'), name: k => many ? cmpLabel(k) : nice(k.split('|')[1]), count: c, top: true, dot: col });
    handlers.models = {
      toggle: k => { const cur = cmpOrder('mm'); F.cmp = cur.includes(k) ? cur.filter(x => x !== k) : cur.concat(k); render(); },
      act: a => { F.cmp = a === 'top' ? null : a === 'all' ? cmpOrder('mm').concat(all.filter(k => !cmpOrder('mm').includes(k))) : []; render(); } };
  }
  return { html, handlers };
}
function renderCompare() { const box = document.getElementById('ex-compare'); if (box) box.innerHTML = ''; }

function yearColour() {
  const sel = [...F.years].sort().reverse();
  return y => { const i = sel.indexOf(String(y)); return i >= 0 && i < YEAR_COLORS.length ? YEAR_COLORS[i] : GREY; };
}
function renderChips(col) {
  const ys = [...new Set(Array.from(D.ym, v => (v / 100) | 0))].sort();
  document.getElementById('ex-years').innerHTML = ys.map(y => {
    const on = F.years.has(String(y)), c = col(y);
    return `<button type="button" data-y="${y}" class="${on ? 'on' : ''}" aria-pressed="${on}"${on ? ` style="border-color:${c}"` : ''}>${on ? `<i style="background:${c}"></i>` : ''}${y}</button>`;
  }).join('') + '<span class="cv-years-sep"></span><button type="button" data-act="all">Select all</button><button type="button" data-act="none">Clear</button>';
}

function describe() {
  const parts = [];
  if (F.make) parts.push(nice(F.make) + (F.model ? ' ' + nice(F.model) : ''));
  if (F.engine) parts.push(F.engine.toLowerCase());
  if (F.transmission) parts.push(F.transmission.toLowerCase());
  if (F.county) parts.push('in ' + F.county);
  return SEGS[F.seg].label + (parts.length ? ': ' + parts.join(', ') : ', all of Ireland');
}
function yearsLabel() {
  const ys = [...F.years].sort(), last = ys[ys.length - 1];
  const tail = +last === ty() && tm() !== 12 ? ` (${ty()} to ${LONG[tm() - 1]})` : '';
  const consecutive = +last - +ys[0] === ys.length - 1;
  return (ys.length === 1 ? ys[0] : consecutive && ys.length > 2 ? ys[0] + ' to ' + last : ys.join(', ')) + tail;
}

/* ---------- chart helpers ---------- */
const tip = extra => Object.assign({ confine: true, backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text } }, extra);
const axis = { axisLine: { lineStyle: { color: C.grid } }, axisTick: { show: false }, axisLabel: { color: C.muted, hideOverlap: true }, splitLine: { lineStyle: { color: C.grid } } };
const base = o => Object.assign({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300, legend: { show: false } }, o);
const shadow = { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } };
function legend(items) { document.getElementById('ex-legend').innerHTML = items.map(([n, c]) => `<span><i style="background:${c}"></i>${esc(n)}</span>`).join(''); }
function table(head, rows, cls = 'mk-years') {
  document.getElementById('ex-table').innerHTML = `<div class="mk-scroll"><table class="cv-table ${cls}"><thead><tr>${head.map(h => `<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(c => `<td>${c}</td>`).join('')}</tr>`).join('')}</tbody></table></div>`;
}
const dot = c => `<i class="ex-dot" style="background:${c}"></i>`;
function setHeight(px) { const el = document.getElementById('ex-chart'); if (el.style.height !== px + 'px') { el.style.height = px + 'px'; chart.resize(); } }
function byYearMonth() {
  const agg = {};
  each(i => { const yr = (D.ym[i] / 100) | 0; (agg[yr] ||= new Array(12).fill(0))[D.ym[i] % 100 - 1] += D.n[i]; });
  return agg;
}
const cut = (yr, arr) => arr.map((v, i) => (+yr === ty() && i + 1 > tm()) ? null : v);
const hbarTip = all => tip({ trigger: 'axis', axisPointer: shadow, formatter: ps => { const t = ps.reduce((a, p) => a + (p.value || 0), 0);
  return `<b>${ps[0].name}</b>: ${fmt(t)} (${pct(t, all)})<br>` + ps.filter(p => p.value).map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + pct(p.value, t) + ')').join('<br>'); } });

/* ---------- views ---------- */
const VIEWS = {
  monthly(col, cumulative = false) {
    const agg = byYearMonth(), ys = [...F.years].sort();
    setHeight(380);
    chart.setOption(base({
      grid: { left: 60, right: 24, top: 16, bottom: 28 },
      tooltip: tip({ trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: C.muted } }, valueFormatter: v => v == null ? '–' : fmt(v) }),
      xAxis: Object.assign({ type: 'category', data: MONTHS, boundaryGap: false }, axis, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axis),
      series: ys.map(yr => {
        let a = agg[yr] || new Array(12).fill(0);
        if (cumulative) { let s = 0; a = a.map(v => (s += v)); }
        return { name: yr, type: 'line', symbol: 'circle', symbolSize: 7, showSymbol: false, lineStyle: { width: col(yr) === GREY ? 1 : 2 },
          itemStyle: { color: col(yr) }, z: col(yr) === GREY ? 1 : 3, data: cut(yr, a) };
      })
    }), true);
    legend([]);
    table(['Year', 'Registrations', 'Busiest month'], ys.slice().reverse().map(yr => {
      const a = (agg[yr] || new Array(12).fill(0)).slice(0, +yr === ty() ? tm() : 12), t = a.reduce((x, y) => x + y, 0);
      return [dot(col(yr)) + yr + (+yr === ty() && tm() !== 12 ? ' (to ' + MONTHS[tm() - 1] + ')' : ''), fmt(t), t ? LONG[a.indexOf(Math.max(...a))] : '–'];
    }));
  },
  cumulative(col) { VIEWS.monthly(col, true); },

  same_month(col, ytd = false) {
    const M = F.month, ys = [...F.years].sort(), e = {};
    each(i => {
      const mo = D.ym[i] % 100;
      if (ytd ? mo > M : mo !== M) return;
      const yr = (D.ym[i] / 100) | 0, k = val('engine', i);
      (e[yr] ||= {})[k] = (e[yr][k] || 0) + D.n[i];
    });
    const show = ys.filter(yr => !(+yr === ty() && M > tm()));
    const tot = yr => ENGINES.reduce((a, k) => a + ((e[yr] || {})[k] || 0), 0);
    setHeight(380);
    chart.setOption(base({
      grid: { left: 60, right: 16, top: 24, bottom: 28 },
      tooltip: tip({ trigger: 'axis', axisPointer: shadow, formatter: ps => { const t = ps.reduce((a, p) => a + (p.value || 0), 0);
        return `<b>${ps[0].name}</b>: ${fmt(t)}<br>` + ps.filter(p => p.value).map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + pct(p.value, t) + ')').join('<br>'); } }),
      xAxis: Object.assign({ type: 'category', data: show }, axis, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axis),
      series: ENGINES.map((k, j) => ({ name: k, type: 'bar', stack: 's', barMaxWidth: 56, itemStyle: { color: ENGINE_COLORS[k], borderColor: C.surface, borderWidth: 1 },
        data: show.map(yr => (e[yr] || {})[k] || 0),
        label: j === ENGINES.length - 1 ? { show: show.length <= 12 && document.getElementById('ex-chart').clientWidth >= 600, position: 'top', color: C.muted, formatter: p => fmt(tot(show[p.dataIndex])) } : undefined }))
    }), true);
    legend(ENGINES.map(k => [k, ENGINE_COLORS[k]]));
    const rows = show.slice().reverse().map((yr, i, arr) => {
      const t = tot(yr), prev = arr[i + 1] ? tot(arr[i + 1]) : 0, ch = prev ? (t - prev) / prev * 100 : null;
      return [yr, fmt(t), ch === null ? '–' : (ch >= 0 ? '+' : '') + ch.toFixed(1) + '%', pct((e[yr] || {}).Electric || 0, t)];
    });
    table(['Year', 'Registrations', 'Change', 'Electric'], rows);
    onClick = p => { if (ENGINE_COLORS[p.seriesName]) setFilters({ engine: p.seriesName }); };
    if (show.length < ys.length) document.getElementById('ex-table').insertAdjacentHTML('beforeend', `<p class="sub">${ty()} is left out: detailed data ends in ${LONG[tm() - 1]} ${ty()}.</p>`);
  },
  ytd_month(col) { VIEWS.same_month(col, true); },

  top_models() {
    const m = {};
    let all = 0;
    each(i => {
      all += D.n[i];
      const model = val('model', i); if (/^UNIDENT/.test(model)) return;
      const k = val('make', i) + '|' + model, e = val('engine', i);
      (m[k] ||= {})[e] = (m[k][e] || 0) + D.n[i];
    }, F.model ? null : 'model');
    const tot = r => ENGINES.reduce((a, k) => a + (r[k] || 0), 0);
    const rows = Object.entries(m).map(([k, r]) => [k, r, tot(r)]).sort((a, b) => b[2] - a[2]).slice(0, F.top);
    const rev = rows.slice().reverse();
    const lw = document.getElementById('ex-chart').clientWidth < 500 ? 120 : 190;
    setHeight(Math.max(240, rows.length * 26 + 20));
    chart.setOption(base({
      grid: { left: lw + 14, right: 110, top: 4, bottom: 4 },
      tooltip: hbarTip(all),
      xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false }, axisLine: { show: false } },
      yAxis: Object.assign({ type: 'category', data: rev.map(r => mmName(r[0])) }, axis, { axisLabel: { color: C.text, width: lw, overflow: 'truncate', hideOverlap: false }, axisLine: { show: false } }),
      series: ENGINES.map((k, j) => ({ name: k, type: 'bar', stack: 't', barWidth: '64%', barMaxWidth: 34, itemStyle: { color: ENGINE_COLORS[k], borderColor: C.surface, borderWidth: 1 },
        data: rev.map(r => r[1][k] || 0),
        label: j === ENGINES.length - 1 ? { show: true, position: 'right', color: C.muted, formatter: p => fmt(rev[p.dataIndex][2]) + ' (' + pct(rev[p.dataIndex][2], all) + ')' } : undefined }))
    }), true);
    legend(ENGINES.map(k => [k, ENGINE_COLORS[k]]));
    table(['#', 'Model', 'Registrations', 'Share', 'Electric'], rows.map((r, i) => [i + 1, esc(mmName(r[0])), fmt(r[2]), pct(r[2], all), pct(r[1].Electric || 0, r[2])]), 'ex-rank');
    onClick = p => { const k = rev[p.dataIndex] && rev[p.dataIndex][0]; if (k) setFilters({ make: k.split('|')[0], model: k.split('|')[1] }); };
  },

  async map() {
    if (F.county && !F.sel) F.sel = F.county;
    if (!echarts.getMap('ireland')) {
      echarts.registerMap('ireland', await (await fetch('/site-assets/data/explore/ireland.geojson?v=1')).json());
    }
    const c = {}; let all = 0;
    each(i => { const k = val('county', i); c[k] = (c[k] || 0) + D.n[i]; all += D.n[i]; }, 'county');
    const max = Math.max(1, ...Object.values(c));
    const w = document.getElementById('ex-chart').clientWidth;
    setHeight(Math.min(640, Math.max(420, Math.round(w * 1.2))));
    const data = Object.keys(TILES).map(k => Object.assign({ name: k, value: Math.sqrt(c[k] || 0), n: c[k] || 0, label: { color: k === F.sel ? '#fff' : Math.sqrt(c[k] || 0) > 0.7 * Math.sqrt(max) ? '#0d1117' : '#e8eaed' } },
      k === F.sel ? { value: null, itemStyle: { areaColor: '#e76624' }, emphasis: { itemStyle: { areaColor: '#f08a4b' } }, label: { show: true, color: '#fff' } } : {}));
    data.push({ name: 'Northern Ireland', value: null, itemStyle: { areaColor: '#1f242c' }, emphasis: { disabled: true }, label: { show: false }, tooltip: { show: false } });
    chart.setOption(base({
      tooltip: tip({ trigger: 'item', formatter: p => !p.data || p.data.n == null ? '' : `<b>${p.name}</b>: ${fmt(p.data.n)} (${pct(p.data.n, all)})` }),
      visualMap: { show: true, type: 'continuous', min: 0, max: Math.sqrt(max), calculable: false, hoverLink: false, left: 8, bottom: 8, itemHeight: 120, itemWidth: 10,
        text: [fmt(max), '0'], textStyle: { color: C.muted, fontSize: 11 }, seriesIndex: 0,
        inRange: { color: ['#16263d', '#1d4f8f', '#338ced', '#a9d1ff'] } },
      series: [{ type: 'map', map: 'ireland', roam: false, showLegendSymbol: false, select: { disabled: true }, nameProperty: 'name', layoutCenter: ['50%', '50%'], layoutSize: '96%',
        itemStyle: { borderColor: '#0d1117', borderWidth: 1, areaColor: '#16263d' },
        emphasis: { label: { show: true, color: '#fff' }, itemStyle: { areaColor: '#e76624' } },
        label: { show: w >= 700, fontSize: 10, formatter: p => p.data && p.data.n ? p.name : '' },
        data }]
    }), true);
    legend([]);
    table(['#', 'County', 'Registrations', 'Share'], Object.entries(c).sort((a, b) => b[1] - a[1]).map(([k, v], i) => [i + 1, k, fmt(v), pct(v, all)]), 'ex-rank');
    if (!chart._exClick) {
      chart._exClick = true;
      chart.on('click', p => {
        if (!TILES[p.name]) return;
        F.sel = F.sel === p.name ? '' : p.name;
        render();
        if (F.sel && window.innerWidth <= 800) document.getElementById('ex-panel').scrollIntoView({ behavior: 'smooth', block: 'start' });
      });
    }
    panel(c, all);
  },

  // continuous monthly series over the chosen years, stacked by engine type
  over_time() {
    const ys = [...F.years].map(Number).sort((a, b) => a - b), e = {};
    const keyOf = ym => { const y = (ym / 100) | 0, m = ym % 100; return F.by === 'year' ? y : F.by === 'quarter' ? y * 10 + Math.ceil(m / 3) : ym; };
    each(i => { const k = keyOf(D.ym[i]), g = val('engine', i); (e[k] ||= {})[g] = (e[k][g] || 0) + D.n[i]; });
    const keys = [];
    for (const y of ys) {
      if (F.by === 'year') { keys.push(y); continue; }
      if (F.by === 'quarter') { for (let q = 1; q <= 4; q++) if (!(y === ty() && (q - 1) * 3 + 1 > tm())) keys.push(y * 10 + q); continue; }
      for (let m = 1; m <= 12; m++) if (!(y === ty() && m > tm())) keys.push(y * 100 + m);
    }
    const partial = k => (F.by === 'year' && k === ty() && tm() !== 12) || (F.by === 'quarter' && ((k / 10) | 0) === ty() && k % 10 === Math.ceil(tm() / 3) && tm() % 3 !== 0);
    const lab = keys.map(k => F.by === 'year' ? String(k) + (partial(k) ? ' YTD' : '') : F.by === 'quarter' ? 'Q' + (k % 10) + ' ' + String((k / 10) | 0).slice(2) + (partial(k) ? '*' : '') : MONTHS[k % 100 - 1] + ' ' + String((k / 100) | 0).slice(2));
    const tot = k => ENGINES.reduce((a, g) => a + ((e[k] || {})[g] || 0), 0);
    setHeight(400);
    chart.setOption(base({
      grid: { left: 60, right: 20, top: 24, bottom: keys.length > 48 ? 52 : 28 },
      tooltip: tip({ trigger: 'axis', axisPointer: shadow, formatter: ps => { const t = ps.reduce((a, p) => a + (p.value || 0), 0);
        return `<b>${ps[0].name}</b>: ${fmt(t)}<br>` + ps.filter(p => p.value).map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + pct(p.value, t) + ')').join('<br>'); } }),
      dataZoom: keys.length > 48 ? [{ type: 'slider', height: 18, bottom: 6, borderColor: C.grid, textStyle: { color: C.muted }, start: 0, end: 100 }] : [],
      xAxis: Object.assign({ type: 'category', data: lab }, axis, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axis),
      series: ENGINES.map((g, j) => ({ name: g, type: 'bar', stack: 's', barCategoryGap: '20%', barMaxWidth: 56, itemStyle: { color: ENGINE_COLORS[g], borderColor: C.surface, borderWidth: keys.length > 60 ? 0 : 1 },
        data: keys.map(k => (e[k] || {})[g] || 0),
        label: j === ENGINES.length - 1 ? { show: keys.length <= 20 && document.getElementById('ex-chart').clientWidth >= 600, position: 'top', color: C.muted, fontSize: 11, formatter: p => fmt(tot(keys[p.dataIndex])) } : undefined }))
    }), true);
    legend(ENGINES.map(g => [g, ENGINE_COLORS[g]]));
    const rows = keys.slice().reverse().map((k, i, arr) => {
      const t = tot(k), back = F.by === 'year' ? 1 : F.by === 'quarter' ? 4 : 12;
      const prevKey = keys[keys.length - 1 - i - back], prev = prevKey !== undefined ? tot(prevKey) : 0, ch = prev ? (t - prev) / prev * 100 : null;
      return [lab[keys.length - 1 - i], fmt(t), ch === null ? '–' : (ch >= 0 ? '+' : '') + ch.toFixed(1) + '%', pct((e[k] || {}).Electric || 0, t)];
    });
    table(['Period', 'Registrations', 'vs a year earlier', 'Electric'], rows);
    onClick = p => { if (ENGINE_COLORS[p.seriesName]) setFilters({ engine: p.seriesName }); };
    if (F.by !== 'month' && tm() !== 12 && ys.includes(ty())) document.getElementById('ex-table').insertAdjacentHTML('beforeend', `<p class="sub">${ty()} runs to ${LONG[tm() - 1]}.</p>`);
  },

  // ranking of makes (or of counties / engine types) by engine type
  top_makes() { rankBars(i => val('make', i), 'make', 'Make', nice); },
  county_rank() { rankBars(i => val('county', i), 'county', 'County', x => x, 26); },
  engine_rank() {
    const t = {}; let all = 0;
    each(i => { const g = val('engine', i); t[g] = (t[g] || 0) + D.n[i]; all += D.n[i]; }, F.engine ? null : 'engine');
    const rows = ENGINES.filter(g => t[g]).map(g => [g, t[g]]);
    const rev = rows.slice().reverse();
    setHeight(Math.max(220, rows.length * 46 + 20));
    chart.setOption(base({
      grid: { left: 120, right: 110, top: 8, bottom: 8 },
      tooltip: tip({ trigger: 'axis', axisPointer: shadow, formatter: ps => `<b>${ps[0].name}</b>: ${fmt(ps[0].value)} (${pct(ps[0].value, all)})` }),
      xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false }, axisLine: { show: false } },
      yAxis: Object.assign({ type: 'category', data: rev.map(r => r[0]) }, axis, { axisLabel: { color: C.text, hideOverlap: false }, axisLine: { show: false } }),
      series: [{ type: 'bar', barWidth: '58%', barMaxWidth: 34, data: rev.map(r => ({ value: r[1], itemStyle: { color: ENGINE_COLORS[r[0]], borderRadius: [0, 4, 4, 0] } })),
        label: { show: true, position: 'right', color: C.muted, formatter: p => fmt(p.value) + ' (' + pct(p.value, all) + ')' } }]
    }), true);
    legend([]);
    table(['Engine type', 'Registrations', 'Share'], rows.map(r => [dot(ENGINE_COLORS[r[0]]) + r[0], fmt(r[1]), pct(r[1], all)]));
    onClick = p => setFilters({ engine: rev[p.dataIndex][0] });
  },

  // share of each engine type, per year or per county
  engine_year() { shareBars(i => (D.ym[i] / 100) | 0, [...F.years].sort(), y => +y === ty() && tm() !== 12 ? y + ' YTD' : y, 'Year'); },
  engine_county() {
    const c = {}; each(i => { const k = val('county', i); c[k] = (c[k] || 0) + D.n[i]; }, 'county');
    const keys = F.county ? [F.county] : Object.keys(c).sort((a, b) => c[b] - c[a]);
    shareBars(i => val('county', i), keys, k => k, 'County', 'county');
  },

  // top 10 makes or models: one line each across the chosen years
  top_makes_year() {
    const ok = F.cmpModels ? new Set(F.cmpModels.map(k => D.cols.mm.idx.get(k)).filter(c => c !== undefined)) : null;
    linesByYear(i => val('make', i), null, 'make', cmpSelected('make'), ok ? i => ok.has(D.cols.mm.codes[i]) : null);
  },
  top_models_year() { linesByYear(i => D.cols.mm.dict[D.cols.mm.codes[i]], null, 'model', cmpSelected('mm')); },

  transmission() {
    const t = {}; let all = 0;
    each(i => { const k = val('transmission', i), e = val('engine', i); (t[k] ||= {})[e] = (t[k][e] || 0) + D.n[i]; all += D.n[i]; }, F.transmission ? null : 'transmission');
    const tot = r => ENGINES.reduce((a, k) => a + (r[k] || 0), 0);
    const rows = Object.entries(t).map(([k, r]) => [k, r, tot(r)]).sort((a, b) => b[2] - a[2]);
    const rev = rows.slice().reverse();
    setHeight(Math.max(200, rows.length * 60 + 20));
    chart.setOption(base({
      grid: { left: 8, right: 110, top: 8, bottom: 8, containLabel: true },
      tooltip: hbarTip(all),
      xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false }, axisLine: { show: false } },
      yAxis: Object.assign({ type: 'category', data: rev.map(r => r[0]) }, axis, { axisLabel: { color: C.text }, axisLine: { show: false } }),
      series: ENGINES.map((k, j) => ({ name: k, type: 'bar', stack: 't', barWidth: '52%', barMaxWidth: 34, itemStyle: { color: ENGINE_COLORS[k], borderColor: C.surface, borderWidth: 1 },
        data: rev.map(r => r[1][k] || 0),
        label: j === ENGINES.length - 1 ? { show: true, position: 'right', color: C.muted, formatter: p => fmt(rev[p.dataIndex][2]) + ' (' + pct(rev[p.dataIndex][2], all) + ')' } : undefined }))
    }), true);
    legend(ENGINES.map(k => [k, ENGINE_COLORS[k]]));
    table(['Transmission', 'Registrations', 'Share', 'Electric'], rows.map(r => [dot(TR_COLORS[r[0]] || GREY) + r[0], fmt(r[2]), pct(r[2], all), pct(r[1].Electric || 0, r[2])]));
    onClick = p => setFilters({ transmission: rev[p.dataIndex][0], engine: p.seriesName });
  },

  transmission_year() {
    const t = {}, ys = [...F.years].sort();
    each(i => { const yr = (D.ym[i] / 100) | 0, k = val('transmission', i); (t[yr] ||= {})[k] = (t[yr][k] || 0) + D.n[i]; }, F.transmission ? null : 'transmission');
    const kinds = Object.keys(TR_COLORS);
    const tot = yr => kinds.reduce((a, k) => a + ((t[yr] || {})[k] || 0), 0);
    const labels = ys.map(y => +y === ty() && tm() !== 12 ? y + ' YTD' : y);
    setHeight(Math.max(220, ys.length * 30 + 50));
    chart.setOption(base({
      grid: { left: 70, right: 16, top: 8, bottom: 28 },
      tooltip: tip({ trigger: 'axis', axisPointer: shadow, formatter: ps => { const yr = ys[ps[0].dataIndex];
        return `<b>${ps[0].name}</b>: ${fmt(tot(yr))}<br>` + ps.filter(p => p.value).map(p => p.marker + p.seriesName + ': ' + p.value.toFixed(1) + '% (' + fmt((t[yr] || {})[p.seriesName] || 0) + ')').join('<br>'); } }),
      xAxis: { type: 'value', max: 100, axisLabel: { color: C.muted, formatter: '{value}%' }, splitLine: { lineStyle: { color: C.grid } } },
      yAxis: Object.assign({ type: 'category', data: labels, inverse: true }, axis, { axisLine: { show: false } }),
      series: kinds.map(k => ({ name: k, type: 'bar', stack: 's', barWidth: '62%', itemStyle: { color: TR_COLORS[k], borderColor: C.surface, borderWidth: 1 },
        data: ys.map(yr => tot(yr) ? +(((t[yr] || {})[k] || 0) / tot(yr) * 100).toFixed(2) : 0) }))
    }), true);
    legend(kinds.map(k => [k, TR_COLORS[k]]));
    table(['Year', 'Registrations', 'Manual', 'Automatic'], ys.slice().reverse().map(yr => [yr, fmt(tot(yr)), pct((t[yr] || {}).Manual || 0, tot(yr)), pct((t[yr] || {}).Automatic || 0, tot(yr))]));
    onClick = p => setFilters({ transmission: p.seriesName });
  },
};


function rankBars(keyOf, except, head, show, n) {
  const m = {}; let all = 0;
  each(i => { all += D.n[i]; const k = keyOf(i), g = val('engine', i); (m[k] ||= {})[g] = (m[k][g] || 0) + D.n[i]; }, F[except] ? null : except);
  const tot = r => ENGINES.reduce((a, g) => a + (r[g] || 0), 0);
  const rows = Object.entries(m).map(([k, r]) => [k, r, tot(r)]).sort((a, b) => b[2] - a[2]).slice(0, n || F.top);
  const rev = rows.slice().reverse();
  const logos = except === 'make' && rows.length <= 50, lw = (document.getElementById('ex-chart').clientWidth < 500 ? 110 : 150) + (logos ? 34 : 0);
  const rich = {};
  if (logos) rev.forEach((r, j) => { const u = logoOf(r[0]); rich['l' + j] = u ? { width: 27, height: 18, backgroundColor: { image: u } } : { width: 27 }; });
  if (logos) rich.t = { color: C.text, fontSize: 12, padding: [0, 0, 0, 8] };
  setHeight(Math.max(240, rows.length * (logos ? 28 : 26) + 20));
  chart.setOption(base({
    grid: { left: lw + 14, right: 110, top: 4, bottom: 4 },
    tooltip: hbarTip(all),
    xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false }, axisLine: { show: false } },
    yAxis: Object.assign({ type: 'category', data: rev.map(r => show(r[0])) }, axis, { axisLabel: logos ? { color: C.text, hideOverlap: false, align: 'left', margin: lw + 8, formatter: (v, j) => `{l${j}|}{t|${v.length > 16 ? v.slice(0, 15) + '…' : v}}`, rich } : { color: C.text, width: lw, overflow: 'truncate', hideOverlap: false }, axisLine: { show: false } }),
    series: ENGINES.map((g, j) => ({ name: g, type: 'bar', stack: 't', barWidth: '64%', barMaxWidth: 34, itemStyle: { color: ENGINE_COLORS[g], borderColor: C.surface, borderWidth: 1 },
      data: rev.map(r => r[1][g] || 0),
      label: j === ENGINES.length - 1 ? { show: true, position: 'right', color: C.muted, formatter: p => fmt(rev[p.dataIndex][2]) + ' (' + pct(rev[p.dataIndex][2], all) + ')' } : undefined }))
  }), true);
  legend(ENGINES.map(g => [g, ENGINE_COLORS[g]]));
  table(['#', head, 'Registrations', 'Share', 'Electric'], rows.map((r, i) => [i + 1, esc(show(r[0])), fmt(r[2]), pct(r[2], all), pct(r[1].Electric || 0, r[2])]), 'ex-rank');
  onClick = p => { const k = rev[p.dataIndex] && rev[p.dataIndex][0]; if (k) setFilters({ [except]: k }); };
}

function shareBars(keyOf, keys, label, head, except) {
  const t = {};
  each(i => { const k = keyOf(i), g = val('engine', i); (t[k] ||= {})[g] = (t[k][g] || 0) + D.n[i]; }, [except && !F[except] ? except : null, F.engine ? null : 'engine'].filter(Boolean));
  const tot = k => ENGINES.reduce((a, g) => a + ((t[k] || {})[g] || 0), 0);
  setHeight(Math.max(220, keys.length * 28 + 50));
  chart.setOption(base({
    grid: { left: 92, right: 16, top: 8, bottom: 28 },
    tooltip: tip({ trigger: 'axis', axisPointer: shadow, formatter: ps => { const k = keys[ps[0].dataIndex];
      return `<b>${ps[0].name}</b>: ${fmt(tot(k))}<br>` + ps.filter(p => p.value).map(p => p.marker + p.seriesName + ': ' + p.value.toFixed(1) + '% (' + fmt((t[k] || {})[p.seriesName] || 0) + ')').join('<br>'); } }),
    xAxis: { type: 'value', max: 100, axisLabel: { color: C.muted, formatter: '{value}%' }, splitLine: { lineStyle: { color: C.grid } } },
    yAxis: Object.assign({ type: 'category', data: keys.map(label), inverse: true }, axis, { axisLabel: { color: C.text, hideOverlap: false }, axisLine: { show: false } }),
    series: ENGINES.map(g => ({ name: g, type: 'bar', stack: 's', barWidth: '64%', barMaxWidth: 34, itemStyle: { color: ENGINE_COLORS[g], borderColor: C.surface, borderWidth: 1 },
      data: keys.map(k => tot(k) ? +(((t[k] || {})[g] || 0) / tot(k) * 100).toFixed(2) : 0) }))
  }), true);
  legend(ENGINES.map(g => [g, ENGINE_COLORS[g]]));
  table([head, 'Registrations', 'Petrol', 'Diesel', 'Hybrid', 'Plug-in', 'Electric'],
    keys.map(k => [label(k), fmt(tot(k)), ...['Petrol', 'Diesel', 'Hybrid', 'Plug-in hybrid', 'Electric'].map(g => pct((t[k] || {})[g] || 0, tot(k)))]), 'ex-rank');
  onClick = p => { const o = { engine: p.seriesName }; if (except === 'county') o.county = keys[p.dataIndex]; setFilters(o); };
}

const LINE_COLORS = ['#338ced', '#e76624', '#00a888', '#e24d8b', '#d28e05', '#9d7bea', '#6fb7ff', '#f2a65a', '#62d2a2', '#c9a0ff',
  '#f85149', '#3fb950', '#ffd33d', '#56d4dd', '#ff9bce', '#b083f0', '#e8eaed', '#c69026', '#8ddb8c', '#ffa198'];
const lineColour = j => j < LINE_COLORS.length ? LINE_COLORS[j] : '#6e7681';
function linesByYear(keyOf, except, kind, pick, rowOk) {
  const colr = CMP() ? colourOf(CMP()) : null, cOf = (k, j) => colr ? colr(k) : lineColour(j);
  const ys = [...F.years].sort(), per = {}, sum = {}, want = pick ? new Set(pick) : null;
  each(i => {
    if (rowOk && !rowOk(i)) return;
    const k = keyOf(i); if (/UNIDENT/.test(k) || (want && !want.has(k))) return;
    const y = (D.ym[i] / 100) | 0;
    (per[k] ||= {})[y] = (per[k][y] || 0) + D.n[i]; sum[k] = (sum[k] || 0) + D.n[i];
  }, except);
  const top = pick ? pick.slice() : Object.keys(sum).sort((a, b) => sum[b] - sum[a]).slice(0, 10);
  const lbl = k => k.includes('|') ? cmpLabel(k) : nice(k);
  const labels = ys.map(y => +y === ty() && tm() !== 12 ? y + '*' : y);
  setHeight(400);
  chart.setOption(base({
    grid: { left: 60, right: 20, top: 16, bottom: 28 },
    tooltip: tip({ trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: C.muted } }, order: 'valueDesc', valueFormatter: v => v == null ? '–' : fmt(v) }),
    xAxis: Object.assign({ type: 'category', data: labels, boundaryGap: false }, axis, { splitLine: { show: false } }),
    yAxis: Object.assign({ type: 'value' }, axis),
    series: top.map((k, j) => ({ name: lbl(k), type: 'line', symbol: 'circle', symbolSize: 6, lineStyle: { width: cOf(k, j) === '#6e7681' ? 1 : 2 }, itemStyle: { color: cOf(k, j) },
      data: ys.map(y => (per[k] || {})[y] || 0) }))
  }), true);
  legend(top.map((k, j) => [lbl(k), cOf(k, j)]));
  table(['#', kind === 'make' ? 'Make' : 'Model', ...ys.slice().reverse().slice(0, 6).map(y => +y === ty() && tm() !== 12 ? y + '*' : y), 'Total'],
    top.map((k, j) => [j + 1, dot(cOf(k, j)) + esc(lbl(k)), ...ys.slice().reverse().slice(0, 6).map(y => fmt((per[k] || {})[y] || 0)), fmt(sum[k])]), 'ex-rank');
  if (ys.includes(String(ty())) && tm() !== 12) document.getElementById('ex-table').insertAdjacentHTML('beforeend', `<p class="sub">* ${ty()} to ${LONG[tm() - 1]}.</p>`);
}

/* county panel next to the map */
let pchart;
function panel(c, all) {
  const box = document.getElementById('ex-panel');
  if (!box) return;
  if (!F.sel) {
    if (pchart) { pchart.dispose(); pchart = null; }
    box.innerHTML = '<div class="ex-p-hint">Click a county on the map to see its numbers: share, rank, top ' + (F.make ? 'models' : 'makes') + ', engine mix and trend.</div>';
    return;
  }
  const k = F.sel, n = c[k] || 0;
  const rank = Object.entries(c).sort((a, b) => b[1] - a[1]).findIndex(r => r[0] === k) + 1;
  const cc = D.cols.county.idx.get(k), codes = D.cols.county.codes, m = matcher('county');
  const lastY = Math.max(...[...F.years].map(Number)), months = lastY === ty() ? tm() : 12;
  const byYear = {}, top = {}, eng = {};
  const ys = new Set([...F.years].map(Number));
  for (let i = 0; i < D.len; i++) {
    if (codes[i] !== cc || !m(i)) continue;
    const yr = (D.ym[i] / 100) | 0, mo = D.ym[i] % 100;
    byYear[yr] = (byYear[yr] || 0) + D.n[i];
    if (yr === lastY - 1 && mo <= months) byYear['prev'] = (byYear['prev'] || 0) + D.n[i];
    if (yr === lastY) byYear['last'] = (byYear['last'] || 0) + D.n[i];
    if (!ys.has(yr)) continue;
    const t = F.make ? val('model', i) : val('make', i);
    if (!/^UNIDENT/.test(t)) top[t] = (top[t] || 0) + D.n[i];
    const e = val('engine', i); eng[e] = (eng[e] || 0) + D.n[i];
  }
  const ch = byYear.prev ? (byYear.last - byYear.prev) / byYear.prev * 100 : null;
  const t5 = Object.entries(top).sort((a, b) => b[1] - a[1]).slice(0, 5);
  const etot = Object.values(eng).reduce((a, b) => a + b, 0);
  const keep = new URLSearchParams(location.search); keep.delete('sel'); keep.set('county', k);
  const slug = k.toLowerCase().replace(/[^a-z0-9]+/g, '-');
  box.innerHTML = `
    <div class="ex-p-head"><h3>${esc(k)}</h3><button type="button" class="ex-p-x" aria-label="Close">×</button></div>
    <div class="ex-p-sub">${esc(describe().replace(', all of Ireland', ''))}, ${esc(yearsLabel())}</div>
    <div class="ex-p-kpis">
      <div><span>Registrations</span><b>${fmt(n)}</b></div>
      <div><span>Share of Ireland</span><b>${pct(n, all)}</b></div>
      <div><span>Rank</span><b>${rank ? rank + ' of 26' : '–'}</b></div>
      <div><span>${lastY} vs ${lastY - 1}${months !== 12 ? ', Jan to ' + MONTHS[months - 1] : ''}</span><b class="${ch === null ? '' : ch >= 0 ? 'up' : 'down'}">${ch === null ? '–' : (ch >= 0 ? '+' : '') + ch.toFixed(1) + '%'}</b></div>
    </div>
    <h4>Top ${F.make ? esc(nice(F.make)) + ' models' : 'makes'}</h4>
    <ol class="ex-p-top">${t5.map(([t, v]) => `<li><span>${esc(nice(t))}</span><span>${fmt(v)} <em>${pct(v, n)}</em></span></li>`).join('') || '<li>–</li>'}</ol>
    <h4>Engine type</h4>
    <div class="ex-p-bar">${ENGINES.filter(e => eng[e]).map(e => `<i style="width:${(eng[e] / etot * 100).toFixed(2)}%;background:${ENGINE_COLORS[e]}" title="${e}: ${pct(eng[e], etot)}"></i>`).join('')}</div>
    <div class="ex-p-legend">${ENGINES.filter(e => eng[e]).map(e => `<span><i style="background:${ENGINE_COLORS[e]}"></i>${e} ${pct(eng[e], etot)}</span>`).join('')}</div>
    <h4>By year</h4>
    <div id="ex-pchart" style="height:150px"></div>
    <div class="ex-p-links"><a href="/explore/monthly-trends-by-year/?${keep.toString()}">Monthly trend for ${esc(k)} →</a><a href="/county/${slug}/">County ${esc(k)} page →</a></div>`;
  box.querySelector('.ex-p-x').onclick = () => { F.sel = ''; render(); };
  if (pchart) pchart.dispose();
  pchart = echarts.init(document.getElementById('ex-pchart'), null, { renderer: 'svg' });
  const years = Object.keys(byYear).filter(y => /^\d+$/.test(y)).sort();
  pchart.setOption({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 200, grid: { left: 40, right: 6, top: 8, bottom: 22 },
    tooltip: tip({ trigger: 'axis', axisPointer: shadow, valueFormatter: v => fmt(v) }),
    xAxis: Object.assign({ type: 'category', data: years.map(y => +y === ty() && tm() !== 12 ? y + '*' : y) }, axis, { splitLine: { show: false } }),
    yAxis: Object.assign({ type: 'value', splitNumber: 3 }, axis, { axisLabel: Object.assign({}, axis.axisLabel, { formatter: kfmt }) }),
    series: [{ type: 'bar', barMaxWidth: 18, name: k, data: years.map(y => ({ value: byYear[y], itemStyle: { color: ys.has(+y) ? '#e76624' : '#2f4a6e', borderRadius: [3, 3, 0, 0] } })) }] });
}


const kfmt = v => v >= 1e6 ? +(v / 1e6).toFixed(1) + 'M' : v >= 1e3 ? +(v / 1e3).toFixed(1) + 'k' : v;

/* details card for the make, model or county in the filters (all views but the map and the comparisons) */
let dchart;
function detail() {
  const box = document.getElementById('ex-detail'); if (!box) return;
  const kind = VIEW === 'map' || CMP() ? null : F.model && F.make ? 'model' : F.make ? 'make' : F.county ? 'county' : null;
  if (!kind) { box.innerHTML = ''; box.hidden = true; if (dchart) { dchart.dispose(); dchart = null; } return; }
  const cfg = {
    model: { dim: 'mm', key: F.make + '|' + F.model, except: ['make', 'model'], name: nice(F.make + ' ' + F.model), of: 'models', top: 'county', topTitle: 'Top counties' },
    make: { dim: 'make', key: F.make, except: ['make', 'model'], name: nice(F.make), of: 'makes', top: 'model', topTitle: 'Top models' },
    county: { dim: 'county', key: F.county, except: ['county'], name: 'County ' + F.county, of: 'counties', top: 'make', topTitle: 'Top makes' },
  }[kind];
  const col = D.cols[cfg.dim], code = col.idx.get(cfg.key), m = matcher(cfg.except), ys = new Set([...F.years].map(Number));
  const lastY = Math.max(...ys), months = lastY === ty() ? tm() : 12;
  const per = new Float64Array(col.dict.length), byYear = {}, top = {}, eng = {};
  let prev = 0, last = 0;
  for (let i = 0; i < D.len; i++) {
    if (!m(i)) continue;
    const yr = (D.ym[i] / 100) | 0, c = col.codes[i];
    if (ys.has(yr)) per[c] += D.n[i];
    if (c !== code) continue;
    byYear[yr] = (byYear[yr] || 0) + D.n[i];
    if (yr === lastY) last += D.n[i];
    if (yr === lastY - 1 && D.ym[i] % 100 <= months) prev += D.n[i];
    if (!ys.has(yr)) continue;
    const t = val(cfg.top, i); if (!/^UNIDENT/.test(t)) top[t] = (top[t] || 0) + D.n[i];
    const e = val('engine', i); eng[e] = (eng[e] || 0) + D.n[i];
  }
  const n = code === undefined ? 0 : per[code], all = per.reduce((a, b) => a + b, 0);
  const rank = n ? Array.from(per).filter(v => v > n).length + 1 : 0, of = Array.from(per).filter(v => v > 0).length;
  const ch = prev ? (last - prev) / prev * 100 : null;
  const t5 = Object.entries(top).sort((a, b) => b[1] - a[1]).slice(0, 5);
  const etot = Object.values(eng).reduce((a, b) => a + b, 0);
  const ctx = [F.engine && F.engine.toLowerCase(), F.transmission && F.transmission.toLowerCase(), kind !== 'county' && F.county && 'in ' + F.county].filter(Boolean).join(', ');
  const q = new URLSearchParams(location.search); ['years', 'top', 'month', 'by', 'sel', 'cmp', 'makes', 'models', 'xmodels'].forEach(k => q.delete(k));
  const slug = x => x.toLowerCase().replace(/&/g, ' and ').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
  const links = [`<a href="/explore/monthly-trends-by-year/?${q}">Monthly trend →</a>`];
  if (kind === 'make' || kind === 'model') links.push(`<a href="/make/${slug(nice(F.make))}/">${esc(nice(F.make))} page →</a>`);
  if (kind === 'county' || F.county) links.push(`<a href="/county/${slug(F.county)}/">County ${esc(F.county)} page →</a>`);
  box.hidden = false;
  box.innerHTML = `
    <div class="ex-d-main">
      <div class="ex-p-head">${kind !== 'county' && logoOf(F.make) ? `<img class="ex-logo" src="${logoOf(F.make)}" width="48" height="32" alt="">` : ''}<h3>${esc(cfg.name)}</h3></div>
      <div class="ex-p-sub">${esc(SEGS[F.seg].label)}${ctx ? ', ' + esc(ctx) : ''}, ${esc(yearsLabel())}</div>
      <div class="ex-p-kpis">
        <div><span>Registrations</span><b>${fmt(n)}</b></div>
        <div><span>Share of all ${cfg.of}</span><b>${pct(n, all)}</b></div>
        <div><span>Rank</span><b>${rank ? rank + ' of ' + of : '–'}</b></div>
        <div><span>${lastY} vs ${lastY - 1}${months !== 12 ? ', Jan to ' + MONTHS[months - 1] : ''}</span><b class="${ch === null ? '' : ch >= 0 ? 'up' : 'down'}">${ch === null ? '–' : (ch >= 0 ? '+' : '') + ch.toFixed(1) + '%'}</b></div>
      </div>
      <div class="ex-p-links">${links.join('')}</div>
    </div>
    <div><h4>${cfg.topTitle}</h4>
      <ol class="ex-p-top">${t5.map(([t, v]) => `<li><span>${esc(cfg.top === 'county' ? t : nice(t))}</span><span>${fmt(v)} <em>${pct(v, n)}</em></span></li>`).join('') || '<li>–</li>'}</ol>
      <h4>Engine type</h4>
      <div class="ex-p-bar">${ENGINES.filter(e => eng[e]).map(e => `<i style="width:${(eng[e] / etot * 100).toFixed(2)}%;background:${ENGINE_COLORS[e]}" title="${e}: ${pct(eng[e], etot)}"></i>`).join('')}</div>
      <div class="ex-p-legend">${ENGINES.filter(e => eng[e]).map(e => `<span><i style="background:${ENGINE_COLORS[e]}"></i>${e} ${pct(eng[e], etot)}</span>`).join('')}</div>
    </div>
    <div><h4>By year</h4><div id="ex-dchart" style="height:170px"></div></div>`;
  if (dchart) dchart.dispose();
  dchart = echarts.init(document.getElementById('ex-dchart'), null, { renderer: 'svg' });
  const years = Object.keys(byYear).sort();
  dchart.setOption({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 200, grid: { left: 44, right: 6, top: 8, bottom: 22 },
    tooltip: tip({ trigger: 'axis', axisPointer: shadow, valueFormatter: v => fmt(v) }),
    xAxis: Object.assign({ type: 'category', data: years.map(y => +y === ty() && tm() !== 12 ? y + '*' : y) }, axis, { splitLine: { show: false } }),
    yAxis: Object.assign({ type: 'value', splitNumber: 3 }, axis, { axisLabel: Object.assign({}, axis.axisLabel, { formatter: kfmt }) }),
    series: [{ type: 'bar', barMaxWidth: 18, data: years.map(y => ({ value: byYear[y], itemStyle: { color: ys.has(+y) ? '#e76624' : '#2f4a6e', borderRadius: [3, 3, 0, 0] } })) }] });
}

function renderActive() {
  const box = document.getElementById('ex-active'); if (!box) return;
  const items = DIMS.filter(d => D.cols[d.key] && F[d.key] && !(CMP() && (d.key === 'make' || d.key === 'model')))
    .map(d => `<span class="ex-af"><em>${d.label}</em> ${esc(d.key === 'make' || d.key === 'model' ? nice(F[d.key]) : F[d.key])}<button type="button" data-clear="${d.key}" aria-label="Remove ${d.label} filter">×</button></span>`);
  box.innerHTML = items.length
    ? '<span class="ex-af-label">Filters:</span>' + items.join('') + '<button type="button" class="ex-link" data-clear="*">Clear all</button>'
    : (VIEW === 'map' || CMP() || VIEW === 'monthly' || VIEW === 'cumulative' ? '' : '<span class="ex-af-hint">Tip: click a bar or a coloured part of it to filter by it, click again to undo.</span>');
  box.querySelectorAll('[data-clear]').forEach(b => b.onclick = () => {
    if (b.dataset.clear === '*') DIMS.forEach(d => { F[d.key] = ''; }); else { F[b.dataset.clear] = ''; if (b.dataset.clear === 'make') F.model = ''; }
    render();
  });
}

function render() {
  onClick = null;
  renderFilters();
  renderActive();
  const col = yearColour();
  renderChips(col);
  document.getElementById('ex-title').textContent = describe();
  document.getElementById('ex-period').textContent = F.years.size ? yearsLabel() : '';
  if (!F.years.size) { chart.clear(); document.getElementById('ex-table').innerHTML = '<p class="mk-empty">Pick at least one year.</p>'; return; }
  Promise.resolve(VIEWS[VIEW](col)).then(() => { writeUrl(); detail(); });
}

async function setSeg(seg) {
  F.seg = seg;
  document.querySelectorAll('#ex-seg button').forEach(b => { b.classList.toggle('on', b.dataset.seg === seg); b.setAttribute('aria-selected', b.dataset.seg === seg); });
  document.getElementById('ex-status').textContent = 'Loading data…';
  D = await load(seg);
  document.getElementById('ex-status').textContent = '';
  if (!SEGS[seg].tr) F.transmission = '';
  render();
}

async function init() {
  [meta, LOGOS] = await Promise.all([
    fetch('/site-assets/data/explore/meta.json').then(r => r.json()),
    fetch('/site-assets/data/make_logos.json').then(r => r.ok ? r.json() : {}).catch(() => ({}))]);
  F = readUrl();
  const cfg = window.EXPLORE || {};
  if (cfg.segs && !cfg.segs.includes(F.seg)) F.seg = cfg.segs[0];
  const y0 = (meta[F.seg].through / 100) | 0;
  if (!F.years) { const n = cfg.defaultYears || 3; F.years = new Set(Array.from({ length: n }, (_, i) => String(y0 - n + 1 + i))); }
  if (needsMonth() && !F.month) F.month = meta[F.seg].through % 100;
  if (CMP()) { F.make = ''; F.model = ''; }   // makes and models are picked in the list above the chart
  chart = echarts.init(document.getElementById('ex-chart'), null, { renderer: 'svg' });
  chart.on('click', p => { if (onClick) onClick(p); });
  window.addEventListener('resize', () => { chart.resize(); if (dchart) dchart.resize(); });
  document.getElementById('ex-seg').addEventListener('click', e => { const b = e.target.closest('button'); if (b && b.dataset.seg !== F.seg) setSeg(b.dataset.seg); });
  document.getElementById('ex-filters').addEventListener('change', e => {
    const k = e.target.dataset.k; if (!k) return;
    if (k === 'month' || k === 'top') F[k] = +e.target.value; else F[k] = e.target.value;
    if (k === 'make') F.model = '';
    render();
  });
  document.getElementById('ex-filters').addEventListener('click', e => {
    if (e.target.id !== 'ex-reset') return;
    for (const d of DIMS) F[d.key] = '';
    if (CMP()) { F.cmp = null; F.cmpMakes = null; F.cmpModels = null; }
    render();
  });
  document.getElementById('ex-years').addEventListener('click', e => {
    const b = e.target.closest('button'); if (!b) return;
    const ys = [...new Set(Array.from(D.ym, v => String((v / 100) | 0)))];
    if (b.dataset.act === 'all') F.years = new Set(ys);
    else if (b.dataset.act === 'none') F.years = new Set([String((meta[F.seg].through / 100) | 0)]);
    else if (F.years.has(b.dataset.y)) { if (F.years.size > 1) F.years.delete(b.dataset.y); }
    else F.years.add(b.dataset.y);
    render();
  });
  await setSeg(F.seg);
}
init();
