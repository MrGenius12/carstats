/* CarStats.ie | "Copy link", "CSV" and "Embed" buttons for every native dashboard.
   Copy link: copies the page address with the current filters (they live in the URL).
   CSV: downloads the data behind a chart, read from its ECharts instance, so it always
   matches what is on screen.
   Embed: gives an iframe code for one chart plus a plain "Source: CarStats.ie" link. The iframe opens
   the same page with ?embed=<chart id>, which shows only that chart's card and a source line.
   Loaded on every page; does nothing where there are no charts. */
(function () {
  const css = `
    .st-btn { font: inherit; font-size: 12px; line-height: 1; padding: 5px 9px; border-radius: 999px; border: 1px solid #2a2f38;
      background: #0f1419; color: #8b949e; cursor: pointer; display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }
    .st-btn:hover { color: #e8eaed; border-color: #444c56; }
    .st-btn svg { width: 12px; height: 12px; }
    .st-csv { float: right; margin: -2px 0 0 8px; }
    .st-acts { float: right; display: inline-flex; gap: 6px; margin: -2px 0 4px 10px; }
    .st-acts .st-csv { float: none; margin: 0; }
    @media (max-width: 600px) {
      .cv-card p.sub.st-clip { display: -webkit-box; -webkit-line-clamp: 1; -webkit-box-orient: vertical; overflow: hidden; cursor: pointer; }
      .cv-card p.sub.st-clip.st-more::before { content: 'ⓘ'; color: #4f8cff; margin-right: 5px; font-size: 13px; }
      .cv-card p.sub.st-clip.st-open { display: block; -webkit-line-clamp: unset; overflow: visible; }
    }
    @media (max-width: 600px) { .st-acts .st-t { display: none; } .st-acts .st-btn { padding: 7px; } .st-acts .st-btn svg { width: 14px; height: 14px; } }
    .st-link { margin-left: auto; }
    .cv-bar .st-link + .st-link, .ex-card-head .st-link + .st-link { margin-left: 0; }
    .st-box p a { color: #4f8cff; }
    .st-csv.st-side { float: none; margin: 0 0 0 auto; }
    .cv-bar .cv-note + .st-link { margin-left: 8px; }
    @media (max-width: 900px) {
      .cv-bar { gap: 10px; }
      .cv-bar .cv-note { width: auto; flex: 1 1 110px; min-width: 0; margin-left: 0; font-size: 12px; line-height: 1.35; }
      .cv-bar .cv-note + .st-link, .cv-bar .st-link { margin-left: 0; flex: none; }
    }
    @media (max-width: 520px) {
      .st-link .st-t { display: none; }
      .st-link { padding: 7px; }
      .st-link svg { width: 15px; height: 15px; }
    }
    .st-toast { position: fixed; left: 50%; bottom: 24px; transform: translateX(-50%); background: #161b22; color: #e8eaed; border: 1px solid #2F6FED;
      border-radius: 8px; padding: 9px 14px; font-size: 13px; z-index: 9999; opacity: 0; transition: opacity .2s; pointer-events: none; }
    .st-toast.on { opacity: 1; }
    .cv-mini-legend > span { cursor: pointer; user-select: none; border-radius: 4px; }
    .cv-mini-legend > span:hover { color: #e8eaed; }
    .cv-mini-legend > span.st-off { opacity: .4; text-decoration: line-through; }
    .st-modal { position: fixed; inset: 0; background: rgba(0,0,0,.6); display: flex; align-items: center; justify-content: center; z-index: 10000; padding: 16px; }
    .st-box { background: #161b22; border: 1px solid #2a2f38; border-radius: 12px; padding: 18px; width: min(560px, 100%); color: #e8eaed; }
    .st-box h3 { margin: 0 0 4px; font-size: 16px; }
    .st-box p { margin: 0 0 10px; font-size: 13px; color: #8b949e; line-height: 1.5; }
    .st-box textarea { width: 100%; height: 120px; box-sizing: border-box; background: #0f1419; color: #c9d1d9; border: 1px solid #2a2f38;
      border-radius: 8px; padding: 10px; font: 12px/1.5 ui-monospace, Menlo, Consolas, monospace; resize: vertical; }
    .st-row { display: flex; gap: 8px; justify-content: flex-end; margin-top: 10px; flex-wrap: wrap; }
    .st-row a, .st-row button { font: inherit; font-size: 13px; padding: 7px 12px; border-radius: 8px; border: 1px solid #2a2f38; background: #0f1419; color: #c9d1d9; cursor: pointer; text-decoration: none; }
    .st-row .st-primary { background: #2F6FED; border-color: #2F6FED; color: #fff; }
    html.st-embedded, html.st-embedded body { background: #0f1419; margin: 0; padding: 0; }
    html.st-embedded body > *:not(.st-embed-wrap) { display: none !important; }
    .st-embed-wrap { padding: 8px; }
    .st-embed-wrap .cv-card { margin: 0; }
    .st-embed-wrap .st-btn { display: none; }
    .st-src { font-size: 12px; color: #8b949e; padding: 8px 4px 0; display: flex; justify-content: space-between; gap: 8px; }
    .st-src a { color: #4f8cff; text-decoration: none; }`;
  const ICON_LINK = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round"><path d="M6.5 9.5l3-3"/><path d="M7 4.5l1.2-1.2a2.6 2.6 0 013.6 3.6L10.6 8"/><path d="M9 11.5l-1.2 1.2a2.6 2.6 0 01-3.6-3.6L5.4 8"/></svg>';
  const ICON_CODE = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M5.5 4.5L2 8l3.5 3.5"/><path d="M10.5 4.5L14 8l-3.5 3.5"/></svg>';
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

  const esc = t => String(t).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  const cardTitle = card => { const h = card.querySelector('h2'); return h ? h.childNodes[0].textContent.trim() : 'Chart'; };
  const subject = () => { const h = document.querySelector('.page-heading h1'); return h ? h.textContent.trim() : ''; };
  const fullTitle = card => { const t = cardTitle(card), p = subject(); return p && p !== t ? p + ': ' + t : t; };
  const chartKey = (el, i) => el.id || 'chart-' + (i + 1);
  const pageUrl = () => 'https://carstats.ie' + location.pathname;

  function embedCode(card, key) {
    const q = new URLSearchParams(location.search); q.delete('embed'); q.set('embed', key);
    const src = pageUrl() + '?' + q.toString();
    const title = fullTitle(card) + ', CarStats.ie';
    const height = Math.max(320, Math.min(900, Math.round(card.getBoundingClientRect().height) + 56));
    return '<iframe src="' + esc(src) + '" title="' + esc(title) + '" width="100%" height="' + height + '" style="border:0;max-width:100%" loading="lazy"></iframe>\n'
      + '<p style="font-size:13px;margin:4px 0 0">Source: <a href="' + esc(pageUrl()) + '">' + esc(fullTitle(card)) + ', CarStats.ie</a></p>';
  }

  function openEmbed(card, key) {
    const code = embedCode(card, key);
    const m = document.createElement('div'); m.className = 'st-modal';
    m.innerHTML = '<div class="st-box" role="dialog" aria-label="Embed this chart"><h3>Embed this chart</h3>'
      + '<p>Paste this code into your article or blog. The chart stays up to date every month. Please keep the source link.</p>'
      + '<textarea readonly></textarea><div class="st-row"><a target="_blank" rel="noopener">Preview</a><button type="button" class="st-close">Close</button>'
      + '<button type="button" class="st-primary">Copy code</button></div></div>';
    m.querySelector('textarea').value = code;
    m.querySelector('a').href = code.match(/src="([^"]+)"/)[1].replace(/&amp;/g, '&');
    const close = () => { m.remove(); document.removeEventListener('keydown', onKey); };
    const onKey = e => { if (e.key === 'Escape') close(); };
    m.addEventListener('click', e => { if (e.target === m) close(); });
    m.querySelector('.st-close').addEventListener('click', close);
    m.querySelector('.st-primary').addEventListener('click', async () => {
      const ta = m.querySelector('textarea');
      try { await navigator.clipboard.writeText(code); } catch (e) { ta.select(); document.execCommand('copy'); }
      toast('Embed code copied'); close();
    });
    document.addEventListener('keydown', onKey);
    document.body.appendChild(m);
    m.querySelector('textarea').select();
  }

  function embedMode(charts) {
    const key = new URLSearchParams(location.search).get('embed');
    if (!key) return false;
    const i = [].findIndex.call(charts, (el, j) => chartKey(el, j) === key);
    const el = charts[i];
    let card = el && (el.closest('.cv-card') || el.closest('.ex-card'));
    if (!card && el) { card = el.parentElement; while (card && card !== document.body && !card.querySelector('h2')) card = card.parentElement; }
    if (!card) return false;
    const wrap = document.createElement('div'); wrap.className = 'st-embed-wrap';
    document.body.appendChild(wrap); wrap.appendChild(card);
    const h = card.querySelector('h2');
    if (h && h.childNodes[0] && subject()) h.childNodes[0].textContent = fullTitle(card);
    const src = document.createElement('div'); src.className = 'st-src';
    src.innerHTML = '<span>Source: <a href="' + esc(pageUrl()) + '" target="_blank" rel="noopener">CarStats.ie</a>, Irish vehicle registration statistics</span>'
      + '<a href="' + esc(pageUrl()) + '" target="_blank" rel="noopener">More charts →</a>';
    wrap.appendChild(src);
    document.documentElement.classList.add('st-embedded');
    const fit = () => card.querySelectorAll('.cv-chart, #ex-chart').forEach(c => { const x = window.echarts && echarts.getInstanceByDom(c); if (x) x.resize(); });
    fit(); setTimeout(fit, 300); setTimeout(fit, 1200);
    return true;
  }

  // Legend chips above a chart switch its series on and off (engine types, new and used...).
  // The hidden set lives on the card, so it survives the page re-drawing the chart or the legend.
  function chartsIn(card) {
    return [].map.call(card.querySelectorAll('.cv-chart, #ex-chart'), el => window.echarts && echarts.getInstanceByDom(el)).filter(Boolean);
  }
  function seriesNames(inst) { return ((inst.getOption() || {}).series || []).map(x => x.name).filter(Boolean); }
  function applyHidden(card, inst) {
    const names = seriesNames(inst); if (!names.length) return;
    const sel = {}; names.forEach(n => sel[n] = !card._stHidden.has(n));
    const lg = (inst.getOption() || {}).legend;
    inst._stOrigSet.call(inst, { legend: (lg && lg.length) ? { selected: sel } : { show: false, selected: sel } });
  }
  function hook(card, inst) {
    if (inst._stOrigSet) return;
    inst._stOrigSet = inst.setOption;
    inst.setOption = function () {
      const r = inst._stOrigSet.apply(inst, arguments);
      if (card._stHidden && card._stHidden.size) applyHidden(card, inst);
      return r;
    };
  }
  function syncChips(card) {
    card.querySelectorAll('.cv-mini-legend > span').forEach(sp => sp.classList.toggle('st-off', !!card._stHidden && card._stHidden.has(sp.textContent.trim())));
  }
  function legendToggle() {
    document.addEventListener('click', e => {
      const sp = e.target.closest && e.target.closest('.cv-mini-legend > span'); if (!sp) return;
      const card = sp.closest('.cv-card, .ex-card') || sp.parentElement.parentElement;
      const name = sp.textContent.trim(), charts = chartsIn(card);
      if (!charts.some(c => seriesNames(c).includes(name))) return;
      card._stHidden = card._stHidden || new Set();
      if (card._stHidden.has(name)) card._stHidden.delete(name); else card._stHidden.add(name);
      charts.forEach(c => { hook(card, c); applyHidden(card, c); });
      syncChips(card);
      if (!card._stObs) {   // the page may rebuild the legend chips: keep their on/off look
        card._stObs = new MutationObserver(() => syncChips(card));
        card.querySelectorAll('.cv-mini-legend').forEach(lg => card._stObs.observe(lg, { childList: true }));
      }
    });
  }

  const ICON_QUOTE = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M3 9.5h3.5V13H3zM3 9.5C3 6.5 4 4.5 6.5 3.5M9.5 9.5H13V13H9.5zM9.5 9.5c0-3 1-5 3.5-6"/></svg>';
  function citation() {
    const q = new URLSearchParams(location.search); q.delete('embed');
    const url = pageUrl() + (q.toString() ? '?' + q.toString() : '');
    const now = new Date();
    const day = now.toLocaleDateString('en-IE', { day: 'numeric', month: 'long', year: 'numeric' });
    let t = (subject() || document.title.replace(/\s*\|.*$/, '')).replace(/\.$/, '');
    if (!/Ireland|Irish/i.test(t)) t += ' in Ireland';
    return 'CarStats.ie (' + now.getFullYear() + '). ' + t + '. ' + url + ' (accessed ' + day + '). Licence: CC BY 4.0.';
  }
  function openCite() {
    const text = citation();
    const m = document.createElement('div'); m.className = 'st-modal';
    m.innerHTML = '<div class="st-box" role="dialog" aria-label="Cite this page"><h3>Cite this page</h3>'
      + '<p>Use this reference in an article, report or study. Our charts and analysis are free to reuse under CC BY 4.0, with credit to CarStats.ie. '
      + 'The source figures come from SIMI and the CSO. <a href="/about/#using-the-figures">More about using the figures</a></p>'
      + '<textarea readonly></textarea><div class="st-row"><span></span><button type="button" class="st-close">Close</button>'
      + '<button type="button" class="st-primary">Copy reference</button></div></div>';
    const ta = m.querySelector('textarea'); ta.value = text; ta.style.height = '88px';
    const close = () => { m.remove(); document.removeEventListener('keydown', onKey); };
    const onKey = e => { if (e.key === 'Escape') close(); };
    m.addEventListener('click', e => { if (e.target === m) close(); });
    m.querySelector('.st-close').addEventListener('click', close);
    m.querySelector('.st-primary').addEventListener('click', async () => {
      try { await navigator.clipboard.writeText(text); } catch (e) { ta.select(); document.execCommand('copy'); }
      toast('Reference copied'); close();
      if (window.gtag) gtag('event', 'cite', { page_path: location.pathname });
    });
    document.addEventListener('keydown', onKey);
    document.body.appendChild(m); ta.select();
  }

  // Phones: a chart's subtitle shows one line; a tap opens the rest and a second tap closes it
  function clipSubs() {
    const subs = document.querySelectorAll('.cv-card > p.sub');
    const mq = window.matchMedia('(max-width: 600px)');
    const check = () => subs.forEach(p => {
      if (p.classList.contains('st-open')) return;
      p.classList.remove('st-more');
      p.classList.toggle('st-more', mq.matches && p.scrollHeight > p.clientHeight + 2);
    });
    subs.forEach(p => {
      p.classList.add('st-clip');
      p.addEventListener('click', e => {
        if (!mq.matches || e.target.closest('a')) return;
        if (!p.classList.contains('st-more') && !p.classList.contains('st-open')) return;
        p.classList.toggle('st-open');
      });
      if (window.MutationObserver) new MutationObserver(() => requestAnimationFrame(check)).observe(p, { childList: true, characterData: true, subtree: true });
    });
    let t = null;
    window.addEventListener('resize', () => { clearTimeout(t); t = setTimeout(check, 150); });
    requestAnimationFrame(check); setTimeout(check, 800);
  }

  function init() {
    legendToggle();
    const charts = document.querySelectorAll('.cv-chart, #ex-chart');
    if (!charts.length) return;
    const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
    if (embedMode(charts)) return;
    clipSubs();
    charts.forEach((el, i) => {
      let card = el.closest('.cv-card');
      if (!card) { card = el.parentElement; while (card && card !== document.body && !card.querySelector('h2')) card = card.parentElement; }
      const h = card && card.querySelector('h2');
      if (!h || card.querySelector('.st-csv')) return;
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'st-btn st-csv'; b.innerHTML = ICON_DL + '<span class="st-t">CSV</span>'; b.title = 'Download the data behind this chart'; b.setAttribute('aria-label', 'Download CSV');
      b.addEventListener('click', e => { e.preventDefault(); download(card, el); });
      // a heading the page rewrites (Explore's title has an id) would drop the button, so it goes next to it
      const e = document.createElement('button');
      e.type = 'button'; e.className = 'st-btn st-csv'; e.innerHTML = ICON_CODE + '<span class="st-t">Embed</span>'; e.title = 'Put this chart on your website'; e.setAttribute('aria-label', 'Embed this chart');
      e.addEventListener('click', ev => { ev.preventDefault(); openEmbed(card, chartKey(el, i)); });
      if (h.id) { b.classList.add('st-side'); e.classList.add('st-side'); h.insertAdjacentElement('afterend', b); b.insertAdjacentElement('afterend', e); }
      else { const w = document.createElement('span'); w.className = 'st-acts'; w.appendChild(e); w.appendChild(b); h.appendChild(w); }
    });
    const bar = document.querySelector('.cv-bar') || document.querySelector('.ex-card-head');
    if (bar && !bar.querySelector('.st-link')) {
      const b = document.createElement('button');
      b.type = 'button'; b.className = 'st-btn st-link'; b.innerHTML = ICON_LINK + '<span class="st-t">Copy link</span>'; b.setAttribute('aria-label', 'Copy link'); b.title = 'Copy a link to this view, with the filters you chose';
      b.addEventListener('click', copyLink);
      bar.appendChild(b);
      const c = document.createElement('button');
      c.type = 'button'; c.className = 'st-btn st-link'; c.innerHTML = ICON_QUOTE + '<span class="st-t">Cite</span>'; c.setAttribute('aria-label', 'Cite this page'); c.title = 'Copy a ready-made reference to this page';
      c.addEventListener('click', openCite);
      bar.appendChild(c);
    }
  }
  // Index tables (table.mk-all on /make/ and /county/): a year picker and CSV export (data in #idx-data),
  // and sorting: click a heading to sort, click again to reverse. Numbers sort high to low first, names A to Z,
  // '–' always goes last. The # column is the rank by new cars in the chosen year.
  (function rowHover() {
    const st = document.createElement('style');
    st.textContent = '.cv-table tr:hover > td{background:rgba(88,166,255,.09)}.cv-table td{transition:background .08s}';
    document.head.appendChild(st);
  })();
  function sortable() {
    const t = document.querySelector('table.mk-all'); if (!t || !t.tBodies[0]) return;
    const tb = t.tBodies[0], ths = [...t.tHead.rows[0].cells];
    const SH = ['', 'Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
    let D = null; try { D = JSON.parse(document.getElementById('idx-data').textContent); } catch (e) {}
    let col = 2, dir = -1, year = D ? String(D.cur) : null;
    const fmtN = n => n.toLocaleString('en-IE');
    const val = (tr, i) => { if (i === 0) return +tr.dataset.rank || [...tb.rows].indexOf(tr);
      const s = tr.cells[i] ? tr.cells[i].textContent.trim() : '';
      const n = parseFloat(s.replace(/[,%+\s]/g, '').replace('−', '-'));
      return isNaN(n) ? (/[a-z]/i.test(s) ? s.toLowerCase() : null) : n; };
    const apply = () => {
      const rows = [...tb.rows].sort((a, b) => { const x = val(a, col), y = val(b, col);
        if (x === null && y === null) return 0; if (x === null) return 1; if (y === null) return -1;
        return (x > y ? 1 : x < y ? -1 : 0) * dir; });
      rows.forEach(r => tb.appendChild(r));
      ths.forEach(h => { h.classList.remove('st-asc', 'st-desc'); h.removeAttribute('aria-sort'); });
      ths[col].classList.add(dir === 1 ? 'st-asc' : 'st-desc'); ths[col].setAttribute('aria-sort', dir === 1 ? 'ascending' : 'descending');
    };
    [...tb.rows].forEach((r, i) => { r.dataset.rank = i + 1; });
    ths.forEach((th, i) => {
      th.classList.add('st-sort'); th.tabIndex = 0; th.setAttribute('role', 'button'); th.title = 'Sort by ' + th.textContent.trim();
      const go = () => { const numeric = i !== 1; dir = col === i ? -dir : (numeric && i !== 0 ? -1 : 1); col = i; apply(); };
      th.addEventListener('click', go);
      th.addEventListener('keydown', e => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); go(); } });
    });
    ths[2] && ths[2].classList.add('st-desc');

    const render = () => {
      const rows = D.years[year].slice().sort((a, b) => b[1] - a[1] || b[4] - a[4]);
      const total = rows.reduce((s, r) => s + r[1], 0) || 1;
      tb.innerHTML = rows.map((r, k) => { const [i, a, b, e, u] = r, it = D.items[i];
        const ch = b >= Math.max(1, D.minPrev) && a ? (a - b) / b * 100 : null;
        const chs = ch === null ? '–' : '<span style="color:' + (ch >= 0 ? '#3fb950' : '#f85149') + '">' + (ch >= 0 ? '+' : '') + ch.toFixed(1) + '%</span>';
        const lg = D.logos && it[2] ? '<img class="mk-chip" src="/site-assets/img/makes/' + it[1] + '.webp" width="27" height="18" alt="" loading="lazy">' : '';
        return '<tr data-rank="' + (k + 1) + '"><td>' + (k + 1) + '</td><td><a' + (D.logos ? ' class="mk-name"' : '') + ' href="' + D.base + it[1] + '/">' + lg + it[0] + '</a></td><td>' + fmtN(a) + '</td>' + (D.pop ? '<td>' + (D.pop[i] && a ? (a / D.pop[i] * 1000).toFixed(1) : '–') + '</td>' : '') + '<td>' + chs +
          '</td><td>' + (a ? (a / total * 100).toFixed(1) + '%' : '–') + '</td><td>' + (a ? (e / a * 100).toFixed(1) + '%' : '–') + '</td><td>' + fmtN(u) + '</td></tr>'; }).join('');
      const per = document.getElementById('idx-period');
      if (per) per.textContent = +year === D.cur && D.lastM < 12 ? 'Jan' + (D.lastM > 1 ? ' to ' + SH[D.lastM] : '') + ' ' + year : year;
      apply();
    };

    // toolbar: year picker (when there is data) and CSV of the table as shown
    const bar = document.createElement('div'); bar.className = 'idx-tools';
    if (D) {
      const sel = document.createElement('select'); sel.setAttribute('aria-label', 'Year'); sel.className = 'idx-year';
      sel.innerHTML = Object.keys(D.years).sort().reverse().map(y => '<option value="' + y + '">' + y + (+y === D.cur && D.lastM < 12 ? ' (Jan to ' + SH[D.lastM] + ')' : '') + '</option>').join('');
      sel.value = year; sel.addEventListener('change', () => { year = sel.value; render(); });
      bar.appendChild(sel);
    }
    const csv = document.createElement('button'); csv.type = 'button'; csv.className = 'st-btn';
    csv.innerHTML = '<svg viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.6"><path d="M8 2v8m0 0L5 7m3 3 3-3M3 13h10"/></svg> CSV';
    csv.addEventListener('click', () => {
      const q = v => /[",\n]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v;
      const head = ths.map(h => h.textContent.trim());
      const lines = [head.map(q).join(',')].concat([...tb.rows].map(r => [...r.cells].map(c => q(c.textContent.trim().replace(/,(?=\d{3}\b)/g, ''))).join(',')));
      const kind = location.pathname.indexOf('/county') === 0 ? 'counties' : 'makes';
      const blob = new Blob(['﻿' + lines.join('\n') + '\nSource: CarStats.ie (SIMI data)\n'], { type: 'text/csv' });
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = 'carstats-' + kind + '-' + (year || 'latest') + '.csv';
      document.body.appendChild(a); a.click(); a.remove();
    });
    bar.appendChild(csv);
    const wrap = t.closest('.mk-scroll') || t; wrap.parentNode.insertBefore(bar, wrap);

    if (!document.getElementById('st-sort-css')) {
      const st = document.createElement('style'); st.id = 'st-sort-css';
      st.textContent = 'th.st-sort{cursor:pointer;user-select:none;white-space:nowrap}th.st-sort:hover{color:#58a6ff}' +
        'th.st-sort::after{content:"\\2195";opacity:.35;margin-left:4px;font-size:11px}' +
        'th.st-asc::after{content:"\\25B2";opacity:1;color:#58a6ff}th.st-desc::after{content:"\\25BC";opacity:1;color:#58a6ff}' +
        '.idx-tools{display:flex;gap:8px;align-items:center;justify-content:flex-end;margin:0 0 10px}' +
        '.idx-year{background:#0f1419;color:#e8eaed;border:1px solid #2a2f38;border-radius:8px;padding:5px 8px;font:inherit;font-size:13px}' +
        '.idx-tools .st-btn{display:inline-flex;align-items:center;gap:5px;font:inherit;font-size:12px;line-height:1;padding:6px 11px;border-radius:999px;border:1px solid #2a2f38;background:transparent;color:#8b949e;cursor:pointer}' +
        '.idx-tools .st-btn:hover{color:#e8eaed;border-color:#444c56}.idx-tools .st-btn svg{width:12px;height:12px}';
      document.head.appendChild(st);
    }
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', sortable); else sortable();
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
