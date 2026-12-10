/* CarStats.ie | "Copy link" and "CSV" buttons for every native dashboard.
   Copy link: copies the page address with the current filters (they live in the URL).
   CSV: downloads the data behind a chart, read from its ECharts instance, so it always
   matches what is on screen. Loaded on every page; does nothing where there are no charts. */
(function () {
  const css = `
    .st-btn { font: inherit; font-size: 12px; line-height: 1; padding: 5px 9px; border-radius: 999px; border: 1px solid #2a2f38;
      background: #0f1419; color: #8b949e; cursor: pointer; display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }
    .st-btn:hover { color: #e8eaed; border-color: #444c56; }
    .st-btn svg { width: 12px; height: 12px; }
    .st-csv { float: right; margin: -2px 0 0 8px; }
    .st-link { margin-left: auto; }
    .st-csv.st-side { float: none; margin: 0 0 0 auto; }
    .cv-bar .cv-note + .st-link { margin-left: 8px; }
    .st-toast { position: fixed; left: 50%; bottom: 24px; transform: translateX(-50%); background: #161b22; color: #e8eaed; border: 1px solid #2F6FED;
      border-radius: 8px; padding: 9px 14px; font-size: 13px; z-index: 9999; opacity: 0; transition: opacity .2s; pointer-events: none; }
    .st-toast.on { opacity: 1; }`;
  const ICON_LINK = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M6.5 9.5l3-3"/><path d="M7 4.5l1.2-1.2a2.6 2.6 0 013.6 3.6L10.6 8"/><path d="M9 11.5l-1.2 1.2a2.6 2.6 0 01-3.6-3.6L5.4 8"/></svg>';
  const ICON_DL = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M8 2.5v7.5"/><path d="M4.8 7l3.2 3.2L11.2 7"/><path d="M3 13.5h10"/></svg>';

  function toast(msg) {
    let t = document.querySelector('.st-toast');
    if (!t) { t = document.createElement('div'); t.className = 'st-toast'; document.body.appendChild(t); }
    t.textContent = msg; t.classList.add('on');
    clearTimeout(t._h); t._h = setTimeout(() => t.classList.remove('on'), 1800);
  }

  async function copyLink() {
    const url = location.href;
    try { await navigator.clipboard.writeText(url); toast('Link copied, with the filters you chose'); }
    catch (e) { window.prompt('Copy this link:', url); }
  }

  // value of a data point: number, {value}, or [x, y]
  const val = d => d == null ? '' : (typeof d === 'object' ? (Array.isArray(d) ? d[d.length - 1] : (d.n != null ? d.n : d.value)) : d);
  const cell = v => { if (v == null || v === '' || (typeof v === 'number' && !isFinite(v))) return ''; const s = String(v); return /[",\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s; };
  const clean = s => String(s).replace(/\{[a-z0-9]+\|([^}]*)\}/gi, '$1').trim();

  function toCsv(inst) {
    const o = inst.getOption();
    const series = (o.series || []).filter(s => s.data && s.data.length);
    if (!series.length) return null;
    const rows = [];
    if (series[0].type === 'map') {           // county maps: name and the numbers behind the colour
      const d = series[0].data.filter(x => x && x.name && x.value != null);
      const NAMES = { n: 'registrations', e: 'electric', t: 'total', a: 'new', b: 'used imports' };
      const extra = Object.keys(d[0] || {}).filter(k => NAMES[k]);
      const showValue = !extra.includes('n');      // count maps colour by a square root, so only the count is exported
      rows.push(['County'].concat(showValue ? ['share %'] : [], extra.map(k => NAMES[k])));
      d.forEach(x => rows.push([x.name].concat(showValue ? [+(+x.value).toFixed(2)] : [], extra.map(k => x[k]))));
      return rows;
    }
    const axes = [].concat(o.xAxis || [], o.yAxis || []);
    const cat = axes.find(a => a.type === 'category' && a.data);
    const cats = cat ? cat.data.map(c => clean(typeof c === 'object' ? c.value : c)) : series[0].data.map((_, i) => i + 1);
    const body = cats.map((c, i) => [c].concat(series.map(s => val(s.data[i]))));
    // horizontal rankings list the top item last on the axis: put it first in the file
    if (cat && [].concat(o.yAxis || []).includes(cat) && !cat.inverse) body.reverse();
    return [[''].concat(series.map(s => s.name || 'value'))].concat(body);
  }

  function download(card, chartEl) {
    const inst = window.echarts && echarts.getInstanceByDom(chartEl);
    const rows = inst && toCsv(inst);
    if (!rows) { toast('No data to download yet'); return; }
    const h = card.querySelector('h2');
    const title = h ? h.childNodes[0].textContent.trim() : 'chart';
    const sub = card.querySelector('.sub');
    const page = location.pathname.replace(/^\/|\/$/g, '').replace(/\//g, '-') || 'home';
    const head = [['CarStats.ie: ' + title + (sub && sub.textContent.trim() ? ' (' + sub.textContent.trim() + ')' : '')], ['Source: ' + location.href], []];
    const csv = head.concat(rows).map(r => r.map(cell).join(',')).join('\r\n');
    const a = document.createElement('a');
    a.href = URL.createObjectURL(new Blob(['﻿' + csv], { type: 'text/csv;charset=utf-8' }));
    a.download = ('carstats-' + page + '-' + title).toLowerCase().replace(/[^a-z0-9]+/g, '-').replace(/-+$/, '') + '.csv';
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
  }

  function init() {
    const charts = document.querySelectorAll('.cv-chart, #ex-chart');
    if (!charts.length) return;
    const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
    charts.forEach(el => {
      let card = el.closest('.cv-card');
      if (!card) { card = el.parentElement; while (card && card !== document.body && !card.querySelector('h2')) card = card.parentElement; }
      const h = card && card.querySelector('h2');
      if (!h || card.querySelector('.st-csv')) return;
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'st-btn st-csv'; b.innerHTML = ICON_DL + 'CSV'; b.title = 'Download the data behind this chart';
      b.addEventListener('click', e => { e.preventDefault(); download(card, el); });
      // a heading the page rewrites (Explore's title has an id) would drop the button, so it goes next to it
      if (h.id) { b.classList.add('st-side'); h.insertAdjacentElement('afterend', b); } else h.appendChild(b);
    });
    const bar = document.querySelector('.cv-bar') || document.querySelector('.ex-card-head');
    if (bar && !bar.querySelector('.st-link')) {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'st-btn st-link'; b.innerHTML = ICON_LINK + 'Copy link'; b.title = 'Copy a link to this view, with the filters you chose';
      b.addEventListener('click', copyLink);
      bar.appendChild(b);
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
