/* CarStats.ie | Site search
   A search button in the header of every page (also "/" or Ctrl+K). The index,
   site-assets/data/search.json, is built by _tools/build_search_index.py and loaded on first open.
   Results appear as you type, grouped (makes, counties, dashboards, tools, guides, reports),
   with small typos forgiven. Each search is sent to Google Analytics as a "search" event. */
(function () {
  'use strict';
  if (window.__csSearch) return; window.__csSearch = true;
  const GROUPS = ['Makes', 'Counties', 'Dashboards', 'Buying tools', 'Guides', 'Reports', 'Insights', 'About'];
  const PER = { Makes: 6, Counties: 5, Reports: 4 };
  const POPULAR = ['/new-cars/', '/used-imports/', '/electric/', '/motor-tax-calculator/', '/guides/registration-plates-explained/', '/car-check-comparison/', '/make/', '/reports/'];
  let IDX = null, loading = null, box, input, list, sel = 0, items = [], lastSent = '', sendT = null;

  const css = `
  header nav{align-items:center}  /* plain links and dropdowns on one line on every page */
  .cs-btn{display:inline-flex;align-items:center;gap:6px;background:none;border:1px solid #2a2f38;color:#8b949e;border-radius:8px;padding:5px 9px;font:inherit;font-size:13px;cursor:pointer;margin-left:4px}
  .cs-btn:hover{color:#e8eaed;border-color:#58a6ff}.cs-btn svg{width:15px;height:15px}
  .cs-btn kbd{font:inherit;font-size:11px;border:1px solid #2a2f38;border-radius:4px;padding:0 5px;color:#6e7681}
  @media (max-width:900px){.cs-btn kbd,.cs-btn .cs-t{display:none}.cs-btn{padding:6px}}
  .cs-ov[hidden]{display:none}
  .cs-ov{position:fixed;inset:0;background:rgba(1,4,9,.72);z-index:10001;display:flex;justify-content:center;align-items:flex-start;padding:8vh 12px 12px}
  .cs-box{width:min(640px,100%);background:#161b22;border:1px solid #30363d;border-radius:14px;box-shadow:0 20px 60px rgba(0,0,0,.5);overflow:hidden;display:flex;flex-direction:column;max-height:80vh}
  .cs-in{display:flex;align-items:center;gap:10px;padding:12px 14px;border-bottom:1px solid #2a2f38}
  .cs-in svg{width:18px;height:18px;color:#8b949e;flex:none}
  .cs-in input{flex:1;background:none;border:0;outline:0;color:#e8eaed;font:inherit;font-size:16px}
  .cs-in button{background:none;border:1px solid #2a2f38;color:#8b949e;border-radius:6px;font:inherit;font-size:11px;padding:2px 7px;cursor:pointer}
  .cs-list{overflow-y:auto;padding:6px 0 8px}
  .cs-g{font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:#6e7681;padding:10px 16px 4px}
  .cs-i{display:flex;align-items:center;gap:10px;padding:8px 16px;color:#c9d1d9;text-decoration:none;cursor:pointer}
  .cs-i.on{background:rgba(88,166,255,.12);color:#fff}
  .cs-i img,.cs-i .cs-dot{width:27px;height:18px;border-radius:4px;flex:none}
  .cs-i .cs-dot{background:#21262d;display:inline-flex;align-items:center;justify-content:center;color:#8b949e;font-size:11px}
  .cs-i b{font-weight:600;color:#e8eaed}.cs-i .cs-d{display:block;font-size:12px;color:#8b949e;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .cs-i .cs-txt{min-width:0}
  .cs-empty{padding:14px 16px 4px;color:#8b949e;font-size:14px}.cs-empty a{color:#58a6ff}
  .cs-foot{border-top:1px solid #2a2f38;padding:7px 14px;font-size:11px;color:#6e7681;display:flex;gap:14px}
  @media (max-width:600px){.cs-foot{display:none}.cs-ov{padding-top:12px}}`;

  const icon = '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><circle cx="9" cy="9" r="6"/><path d="m13.5 13.5 4 4" stroke-linecap="round"/></svg>';
  const norm = s => (s || '').toLowerCase().normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/[^a-z0-9 ]+/g, ' ').replace(/\s+/g, ' ').trim();
  const esc = s => String(s).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

  function lev(a, b, max) {
    if (Math.abs(a.length - b.length) > max) return max + 1;
    let prev = Array.from({ length: b.length + 1 }, (_, i) => i);
    for (let i = 1; i <= a.length; i++) {
      const cur = [i]; let best = i;
      for (let j = 1; j <= b.length; j++) {
        cur[j] = Math.min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
        best = Math.min(best, cur[j]);
      }
      if (best > max) return max + 1;
      prev = cur;
    }
    return prev[b.length];
  }

  function prepare(d) {
    return d.p.map(p => { const name = norm(p[0]), kw = norm(p[4]), desc = norm(p[3]);
      return { n: p[0], u: p[1], g: p[2], d: p[3], logo: p[5], name, kw, desc,
        words: [...new Set((name + ' ' + kw).split(' ').filter(w => w.length > 1))] }; });
  }

  // score one page for the query tokens; every token must match somewhere
  function score(p, toks) {
    let s = 0;
    for (const t of toks) {
      let best = 0;
      if (p.name.startsWith(t)) best = 100;
      else if ((' ' + p.name).includes(' ' + t)) best = 80;
      else if (p.name.includes(t)) best = 55;
      else if ((' ' + p.kw).includes(' ' + t)) best = 45;
      else if (t.length >= 3 && p.desc.includes(t)) best = 20;
      else if (t.length >= 4) {
        const max = t.length >= 7 ? 2 : 1;
        for (const w of p.words) { const cut = w.slice(0, t.length + 1);
          if (lev(t, w, max) <= max || lev(t, cut, max) <= max) { best = 30; break; } }
      }
      if (!best) return 0;
      if (p.name.split(' ').includes(t)) best += 10;                 // whole word in the name
      else if (best === 45 && p.kw.split(' ').includes(t)) best = 85; // a curated keyword ("tax", "ev", "plates")
      if (p.g === 'Reports' && p.u === '/reports/' + t + '/') best += 30;   // "2025" -> the 2025 annual report
      s += best;
    }
    if (p.g === 'Makes' || p.g === 'Counties') s += 4;            // a named make or county is usually what people want
    if (p.g === 'Insights') s -= 15;                                  // older one-off articles rank under the dashboards
    if (p.g === 'Reports' && !toks.some(t => /^\d{4}$|report|jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec/.test(t))) s -= 25;
    return s;
  }

  function search(q) {
    const toks = norm(q).split(' ').filter(Boolean);
    if (!toks.length) return POPULAR.map(u => IDX.find(p => p.u === u)).filter(Boolean).map(p => ({ p, g: 'Popular' }));
    const hits = IDX.map(p => ({ p, s: score(p, toks) })).filter(h => h.s > 0)
      .sort((a, b) => b.s - a.s || (a.p.g === 'Reports' && b.p.g === 'Reports' ? b.p.u.localeCompare(a.p.u) : 0));   // newest report first
    const out = [], count = {};
    const top = hits.length ? hits[0].p.g : null;
    const order = top ? [top].concat(GROUPS.filter(g => g !== top)) : GROUPS;
    for (const g of order) for (const h of hits) if (h.p.g === g && (count[g] = (count[g] || 0) + 1) <= (PER[g] || 4)) out.push({ p: h.p, g });
    return out;
  }

  function draw() {
    const q = input.value;
    items = search(q); sel = 0;
    let html = '', g = null;
    if (q.trim() && !items.length) {
      html = '<div class="cs-empty">Nothing found for “' + esc(q) + '”. Try a make, a county or a topic such as “tax” or “plates”, or <a href="#" data-fb>tell us what you were looking for</a>.</div>';
      items = search('');
    }
    items.forEach((it, i) => {
      if (it.g !== g) { g = it.g; html += '<div class="cs-g">' + esc(g) + '</div>'; }
      const p = it.p;
      const pic = p.logo ? '<img src="/site-assets/img/makes/' + p.logo + '.webp" alt="" loading="lazy">' : '<span class="cs-dot">' + esc(p.g === 'Counties' ? 'Co.' : p.n[0]) + '</span>';
      html += '<a class="cs-i' + (i === 0 ? ' on' : '') + '" href="' + p.u + '" data-i="' + i + '">' + pic + '<span class="cs-txt"><b>' + esc(p.n) + '</b>' +
        (p.d && p.g !== 'Makes' && p.g !== 'Counties' ? '<span class="cs-d">' + esc(p.d) + '</span>' : '') + '</span></a>';
    });
    list.innerHTML = html;
    clearTimeout(sendT); sendT = setTimeout(track, 1500);
  }

  function track() {
    const q = input && input.value.trim();
    if (!q || q === lastSent || q.length < 2) return;
    lastSent = q;
    try { if (window.gtag) window.gtag('event', 'search', { search_term: q.slice(0, 100), results: items.length && list.querySelector('.cs-empty') ? 0 : items.length }); } catch (e) {}
  }

  function move(d) {
    const els = list.querySelectorAll('.cs-i'); if (!els.length) return;
    els[sel] && els[sel].classList.remove('on');
    sel = (sel + d + els.length) % els.length;
    els[sel].classList.add('on'); els[sel].scrollIntoView({ block: 'nearest' });
  }

  function load() {
    if (IDX) return Promise.resolve();
    return loading || (loading = fetch('/site-assets/data/search.json?d=' + new Date().toISOString().slice(0, 10)).then(r => r.json()).then(d => { IDX = prepare(d); }));
  }

  function open() {
    if (box) { box.hidden = false; input.focus(); input.select(); return; }
    box = document.createElement('div'); box.className = 'cs-ov'; box.setAttribute('role', 'dialog'); box.setAttribute('aria-label', 'Search CarStats.ie');
    box.innerHTML = '<div class="cs-box"><div class="cs-in">' + icon + '<input type="search" placeholder="Search makes, counties, tools, guides…" aria-label="Search" autocomplete="off" spellcheck="false"><button type="button">Esc</button></div>' +
      '<div class="cs-list" role="listbox"><div class="cs-empty">Loading…</div></div><div class="cs-foot"><span>↑ ↓ to move</span><span>Enter to open</span><span>Esc to close</span></div></div>';
    document.body.appendChild(box);
    input = box.querySelector('input'); list = box.querySelector('.cs-list');
    box.addEventListener('click', e => { if (e.target === box) close(); });
    box.querySelector('.cs-in button').addEventListener('click', close);
    input.addEventListener('input', () => IDX && draw());
    input.addEventListener('keydown', e => {
      if (e.key === 'ArrowDown') { e.preventDefault(); move(1); }
      else if (e.key === 'ArrowUp') { e.preventDefault(); move(-1); }
      else if (e.key === 'Enter') { const a = list.querySelectorAll('.cs-i')[sel]; if (a) { e.preventDefault(); track(); location.href = a.getAttribute('href'); } }
      else if (e.key === 'Escape') close();
    });
    list.addEventListener('click', e => {
      if (e.target.closest('[data-fb]')) { e.preventDefault(); close(); const fb = document.querySelector('.feedback-section textarea');
        if (fb) { fb.scrollIntoView({ behavior: 'smooth', block: 'center' }); fb.value = 'I was looking for: ' + lastQuery(); fb.focus(); } else location.href = '/about/'; return; }
      if (e.target.closest('.cs-i')) track();
    });
    list.addEventListener('mousemove', e => { const a = e.target.closest('.cs-i'); if (!a) return;
      const i = +a.dataset.i; if (i !== sel) { const els = list.querySelectorAll('.cs-i'); els[sel] && els[sel].classList.remove('on'); sel = i; a.classList.add('on'); } });
    input.focus();
    load().then(draw).catch(() => { list.innerHTML = '<div class="cs-empty">Search is not available right now.</div>'; });
  }
  const lastQuery = () => (input ? input.value.trim() : '');
  function close() { if (!box) return; track(); box.hidden = true; }

  // Phones: menu behind a button, search beside it; header hides on scroll down, returns on scroll up
  function mobileNav(nav) {
    const hd = document.querySelector('header');
    if (!hd || !nav || hd.querySelector('.mnav-actions')) return;
    const wrap = document.createElement('div'); wrap.className = 'mnav-actions';
    const sb = document.createElement('button'); sb.type = 'button'; sb.className = 'mnav-btn'; sb.setAttribute('aria-label', 'Search the site'); sb.innerHTML = icon;
    sb.addEventListener('click', () => { setOpen(false); open(); });
    const mb = document.createElement('button'); mb.type = 'button'; mb.className = 'mnav-btn'; mb.setAttribute('aria-label', 'Menu'); mb.setAttribute('aria-expanded', 'false');
    const ICON_MENU = '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M3 5.5h14M3 10h14M3 14.5h14"/></svg>';
    const ICON_X = '<svg viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M5 5l10 10M15 5L5 15"/></svg>';
    mb.innerHTML = ICON_MENU;
    function setOpen(v) {
      hd.classList.toggle('mnav-open', v); mb.setAttribute('aria-expanded', String(v)); mb.innerHTML = v ? ICON_X : ICON_MENU;
      mb.setAttribute('aria-label', v ? 'Close menu' : 'Menu');
    }
    mb.addEventListener('click', e => { e.stopPropagation(); setOpen(!hd.classList.contains('mnav-open')); hd.classList.remove('mnav-hide'); });
    wrap.appendChild(sb); wrap.appendChild(mb); hd.appendChild(wrap);
    nav.addEventListener('click', e => { const a = e.target.closest('a'); if (a && !a.classList.contains('nav-dd-toggle')) setOpen(false); });
    document.addEventListener('click', e => { if (hd.classList.contains('mnav-open') && !hd.contains(e.target)) setOpen(false); });
    document.addEventListener('keydown', e => { if (e.key === 'Escape') setOpen(false); });
    let lastY = window.scrollY;
    window.addEventListener('scroll', () => {
      const y = window.scrollY;
      if (hd.classList.contains('mnav-open')) { lastY = y; return; }
      if (y > lastY + 6 && y > 80) hd.classList.add('mnav-hide');
      else if (y < lastY - 6 || y < 80) hd.classList.remove('mnav-hide');
      lastY = y;
    }, { passive: true });
  }

  function init() {
    const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
    const nav = document.querySelector('header nav') || document.querySelector('nav');
    if (nav && !nav.querySelector('.cs-btn')) {
      const b = document.createElement('button'); b.type = 'button'; b.className = 'cs-btn'; b.setAttribute('aria-label', 'Search the site');
      b.innerHTML = icon + '<span class="cs-t">Search</span><kbd>/</kbd>';
      b.addEventListener('click', open); b.addEventListener('mouseenter', load, { once: true });
      nav.appendChild(b);
    }
    mobileNav(nav);
    document.addEventListener('keydown', e => {
      const t = e.target, typing = t && (t.tagName === 'INPUT' || t.tagName === 'TEXTAREA' || t.tagName === 'SELECT' || t.isContentEditable);
      if ((e.key === '/' && !typing) || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k')) { e.preventDefault(); open(); }
    });
  }
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
