/* CarStats.ie | Explore dashboards: the SIMI archive (Parquet) filtered in the browser.
   Page config: window.EXPLORE = { view: 'monthly' } */
import { parquetRead } from '/site-assets/js/hyparquet.min.js';

const C = { text: '#e8eaed', muted: '#8b949e', grid: '#232a33', surface: '#161b22' };
const YEAR_COLORS = ['#338ced', '#e76624', '#00a888', '#e24d8b', '#d28e05', '#9d7bea'];
const GREY = '#4b535e';
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const LONG = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const ENGINES = ['Petrol', 'Diesel', 'Gas and other', 'Hybrid', 'Plug-in hybrid', 'Electric'];
const SEGS = { new: { label: 'New cars', tr: true }, used: { label: 'Used imports', tr: false } };
const DIMS = [
  { key: 'make', label: 'Make', all: 'All makes', alpha: true },
  { key: 'model', label: 'Model', all: 'All models', needs: 'make' },
  { key: 'engine', label: 'Engine type', all: 'All engine types', order: ENGINES },
  { key: 'transmission', label: 'Transmission', all: 'All transmissions', onlyIf: 'tr' },
  { key: 'county', label: 'County', all: 'All counties', alpha: true },
];
const fmt = n => n == null ? '–' : Math.round(n).toLocaleString('en-IE');
const nice = s => s.split(' ').map(w => /\d/.test(w) || ['BMW', 'BYD', 'MG', 'DS', 'GWM', 'KGM', 'VW'].includes(w) ? w : w.charAt(0) + w.slice(1).toLowerCase()).join(' ');
const cache = {};
let D, F, meta, chart;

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
  return (cache[seg] = { ym, n, cols, len: n.length });
}

/* filters */
function readUrl() {
  const p = new URLSearchParams(location.search);
  const f = { seg: SEGS[p.get('type')] ? p.get('type') : 'new', years: null };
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
  history.replaceState(null, '', u);
}
const active = () => DIMS.filter(d => D.cols[d.key] && F[d.key]).map(d => [d.key, D.cols[d.key].idx.get(F[d.key])]);

function matcher(except) {
  const conds = active().filter(([k]) => k !== except).map(([k, c]) => [D.cols[k].codes, c === undefined ? -1 : c]);
  return i => { for (const [codes, c] of conds) if (codes[i] !== c) return false; return true; };
}
function yearOk() { const ys = new Set([...F.years].map(Number)); return i => ys.has((D.ym[i] / 100) | 0); }

/* options for each filter: what the other filters leave, sorted by registrations */
function options(d) {
  const col = D.cols[d.key], m = matcher(d.key), y = yearOk(), cnt = new Float64Array(col.dict.length);
  for (let i = 0; i < D.len; i++) if (y(i) && m(i)) cnt[col.codes[i]] += D.n[i];
  let list = col.dict.map((s, c) => [s, cnt[c]]).filter(r => r[1] > 0);
  if (d.order) list.sort((a, b) => d.order.indexOf(a[0]) - d.order.indexOf(b[0]));
  else if (d.alpha) list.sort((a, b) => a[0].localeCompare(b[0]));
  else list.sort((a, b) => b[1] - a[1]);
  return list.filter(r => !/^UNIDENT/.test(r[0]) || d.key !== 'model');
}

function renderFilters() {
  const box = document.getElementById('ex-filters');
  box.innerHTML = DIMS.filter(d => D.cols[d.key] && !(d.onlyIf && !SEGS[F.seg][d.onlyIf])).map(d => {
    if (d.needs && !F[d.needs]) return `<label class="ex-f"><span>${d.label}</span><select disabled><option>Pick a make first</option></select></label>`;
    const opts = options(d);
    if (F[d.key] && !opts.some(o => o[0] === F[d.key])) opts.unshift([F[d.key], 0]);
    const show = s => d.key === 'make' || d.key === 'model' ? nice(s) : s;
    return `<label class="ex-f"><span>${d.label}</span><select data-k="${d.key}"><option value="">${d.all}</option>` +
      opts.map(([s, v]) => `<option value="${s.replace(/"/g, '&quot;')}"${s === F[d.key] ? ' selected' : ''}>${show(s)}${d.key === 'engine' || d.key === 'county' ? '' : ' (' + fmt(v) + ')'}</option>`).join('') +
      '</select></label>';
  }).join('') + '<button type="button" class="ex-reset" id="ex-reset">Reset filters</button>';
}

function renderChips() {
  const ys = [...new Set(Array.from(D.ym, v => (v / 100) | 0))].sort();
  const sel = [...F.years].sort().reverse();
  const col = y => { const i = sel.indexOf(String(y)); return i >= 0 && i < YEAR_COLORS.length ? YEAR_COLORS[i] : GREY; };
  document.getElementById('ex-years').innerHTML = ys.map(y => {
    const on = F.years.has(String(y));
    return `<button type="button" data-y="${y}" class="${on ? 'on' : ''}" aria-pressed="${on}"${on ? ` style="border-color:${col(y)}"` : ''}>${on ? `<i style="background:${col(y)}"></i>` : ''}${y}</button>`;
  }).join('') + '<span class="cv-years-sep"></span><button type="button" data-act="all">Select all</button><button type="button" data-act="none">Clear</button>';
  return col;
}

function describe() {
  const parts = [];
  if (F.make) parts.push(nice(F.make) + (F.model ? ' ' + nice(F.model) : ''));
  if (F.engine) parts.push(F.engine.toLowerCase());
  if (F.transmission) parts.push(F.transmission.toLowerCase());
  if (F.county) parts.push('in ' + F.county);
  return (SEGS[F.seg].label + (parts.length ? ': ' + parts.join(', ') : ', all of Ireland'));
}

/* the monthly view */
function viewMonthly(col) {
  const m = matcher(null), y = yearOk(), agg = {};
  for (let i = 0; i < D.len; i++) {
    if (!y(i) || !m(i)) continue;
    const yr = (D.ym[i] / 100) | 0, mo = D.ym[i] % 100;
    (agg[yr] ||= new Array(12).fill(0))[mo - 1] += D.n[i];
  }
  const through = meta[F.seg].through, ty = (through / 100) | 0, tm = through % 100;
  const ys = [...F.years].sort();
  chart.setOption({
    textStyle: { color: C.text, fontFamily: 'inherit' }, animationDuration: 300, legend: { show: false },
    grid: { left: 52, right: 24, top: 16, bottom: 28 },
    tooltip: { trigger: 'axis', backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text },
      axisPointer: { type: 'line', lineStyle: { color: C.muted } }, valueFormatter: v => v == null ? '–' : fmt(v) },
    xAxis: { type: 'category', data: MONTHS, boundaryGap: false, axisLine: { lineStyle: { color: C.grid } }, axisTick: { show: false }, axisLabel: { color: C.muted } },
    yAxis: { type: 'value', axisLabel: { color: C.muted }, splitLine: { lineStyle: { color: C.grid } } },
    series: ys.map(yr => ({ name: yr, type: 'line', symbol: 'circle', symbolSize: 7, showSymbol: false,
      lineStyle: { width: col(yr) === GREY ? 1 : 2 }, itemStyle: { color: col(yr) }, z: col(yr) === GREY ? 1 : 3,
      data: MONTHS.map((_, i) => (+yr === ty && i + 1 > tm) ? null : (agg[yr] ? agg[yr][i] : 0)) }))
  }, true);
  // totals table and KPI
  const rows = ys.slice().reverse().map(yr => {
    const months = +yr === ty ? tm : 12, t = agg[yr] ? agg[yr].slice(0, months).reduce((a, b) => a + b, 0) : 0;
    const peak = agg[yr] ? agg[yr].indexOf(Math.max(...agg[yr].slice(0, months))) : -1;
    return `<tr><td><i class="ex-dot" style="background:${col(yr)}"></i>${yr}${+yr === ty ? ' (to ' + MONTHS[tm - 1] + ')' : ''}</td><td>${fmt(t)}</td><td>${peak >= 0 && t ? LONG[peak] : '–'}</td></tr>`;
  }).join('');
  document.getElementById('ex-table').innerHTML = `<table class="cv-table mk-years"><thead><tr><th>Year</th><th>Registrations</th><th>Busiest month</th></tr></thead><tbody>${rows}</tbody></table>`;
  document.getElementById('ex-title').textContent = describe();
}

function render() {
  renderFilters();
  const col = renderChips();
  if (!F.years.size) { chart.clear(); document.getElementById('ex-table').innerHTML = '<p class="mk-empty">Pick at least one year.</p>'; return; }
  viewMonthly(col);
  writeUrl();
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
  meta = await (await fetch('/site-assets/data/explore/meta.json')).json();
  F = readUrl();
  if (!F.years) { const ty = (meta[F.seg].through / 100) | 0; F.years = new Set([String(ty - 2), String(ty - 1), String(ty)]); }
  chart = echarts.init(document.getElementById('ex-chart'), null, { renderer: 'svg' });
  window.addEventListener('resize', () => chart.resize());
  document.getElementById('ex-seg').addEventListener('click', e => { const b = e.target.closest('button'); if (b && b.dataset.seg !== F.seg) setSeg(b.dataset.seg); });
  document.getElementById('ex-filters').addEventListener('change', e => {
    const k = e.target.dataset.k; if (!k) return;
    F[k] = e.target.value;
    if (k === 'make') F.model = '';
    render();
  });
  document.getElementById('ex-filters').addEventListener('click', e => {
    if (e.target.id !== 'ex-reset') return;
    for (const d of DIMS) F[d.key] = '';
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
