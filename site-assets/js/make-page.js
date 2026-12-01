/* CarStats.ie | charts on /make/<slug>/ pages. Data: window.MAKE_DATA (JSON url). */
(function () {
  const C = { text: '#e8eaed', muted: '#8b949e', grid: '#232a33', surface: '#161b22' };
  const ENGINE_COLORS = { 'Petrol': '#e76624', 'Diesel': '#338ced', 'Gas and other': '#6e7681',
    'Hybrid': '#e24d8b', 'Plug-in hybrid': '#d28e05', 'Electric': '#00a888' };
  const YEAR_COLORS = ['#338ced', '#e76624', '#00a888'];
  const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const LONG = ['January','February','March','April','May','June','July','August','September','October','November','December'];
  const SEG = { new: 'New cars', used: 'Used imports' };
  const fmt = n => n == null ? '–' : n.toLocaleString('en-IE');
  const sum = r => { let s = 0; for (let i = 1; i < r.length; i++) s += r[i]; return s; };
  const ord = n => n + ((n % 100 >= 11 && n % 100 <= 13) ? 'th' : ({ 1: 'st', 2: 'nd', 3: 'rd' }[n % 10] || 'th'));
  const tip = () => ({ backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text } });
  const base = () => ({ textStyle: { color: C.text, fontFamily: 'inherit' }, animationDuration: 300, tooltip: tip() });
  const axis = { axisLine: { lineStyle: { color: C.grid } }, axisTick: { show: false }, axisLabel: { color: C.muted }, splitLine: { lineStyle: { color: C.grid } } };
  const shadow = { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } };
  const charts = {};
  const chart = id => charts[id] || (charts[id] = echarts.init(document.getElementById(id), null, { renderer: 'svg' }));
  let D, seg, year;
  const lastM = () => +D.latest_month.slice(5);
  const latestY = () => D.latest_month.slice(0, 4);

  function rowsOf(y, upto) { return D.segs[seg].monthly.filter(r => r[0].slice(0, 4) === String(y) && +r[0].slice(5) <= upto); }
  function total(y, upto) { return rowsOf(y, upto).reduce((a, r) => a + sum(r), 0); }

  function kpis() {
    const upto = year === latestY() ? lastM() : 12;
    const cur = total(year, upto), prev = total(+year - 1, upto);
    const rs = rowsOf(year, upto);
    const ev = rs.reduce((a, r) => a + r[D.engines.indexOf('Electric') + 1], 0);
    const rk = (D.ranks[seg] || {})[year];
    const last = rs.length ? rs[rs.length - 1] : null;
    const partial = upto !== 12;
    const cards = [
      [SEG[seg] + (partial ? ' YTD' : ' ' + year), fmt(cur), prev ? (cur - prev) / prev * 100 : null, 'vs ' + (partial ? 'same months ' : '') + (year - 1)],
      ['Market share', rk ? rk[1].toFixed(1) + '%' : '–', null, rk ? ord(rk[0]) + ' of all makes' : ''],
      ['Electric share', cur ? (ev / cur * 100).toFixed(1) + '%' : '–', null, partial ? 'Jan to ' + MONTHS[upto - 1] + ' ' + year : 'Full year ' + year],
      ['Latest month', last ? fmt(sum(last)) : '–', null, last ? MONTHS[+last[0].slice(5) - 1] + ' ' + last[0].slice(0, 4) : '']
    ];
    document.getElementById('cv-kpis').innerHTML = cards.map(([l, v, d, n]) => {
      let dd = '<div class="d">' + n + '</div>';
      if (d !== null && isFinite(d) && prev >= 20) dd = '<div class="d ' + (d >= 0 ? 'up' : 'down') + '">' + (d >= 0 ? '▲ ' : '▼ ') + Math.abs(d).toFixed(1) + '% ' + n + '</div>';
      return '<div class="cv-kpi"><div class="l">' + l + '</div><div class="v">' + v + '</div>' + dd + '</div>';
    }).join('');
  }

  function years() {
    const ys = [...new Set(D.segs[seg].monthly.map(r => r[0].slice(0, 4)))].sort();
    const data = D.engines.map((e, i) => ys.map(y => rowsOf(y, 12).reduce((a, r) => a + r[i + 1], 0)));
    const totals = ys.map(y => total(y, 12));
    document.getElementById('sub-years').textContent = SEG[seg] + ' each year by engine type' + (lastM() !== 12 ? ', ' + latestY() + ' to ' + LONG[lastM() - 1] : '');
    chart('ch-years').setOption(Object.assign(base(), {
      grid: { left: 56, right: 16, top: 12, bottom: 28 },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: shadow,
        formatter: ps => { const t = ps.reduce((a, p) => a + (p.value || 0), 0); return '<b>' + ps[0].name + '</b>: ' + fmt(t) + '<br>' +
          ps.filter(p => p.value).map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + (p.value / t * 100).toFixed(1) + '%)').join('<br>'); } }),
      xAxis: Object.assign({ type: 'category', data: ys.map(y => y === latestY() && lastM() !== 12 ? y + ' YTD' : y) }, axis, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axis),
      series: D.engines.map((e, i) => ({ name: e, type: 'bar', stack: 'y', barWidth: '62%', barMaxWidth: 56, data: data[i],
        itemStyle: { color: ENGINE_COLORS[e], borderColor: C.surface, borderWidth: 1 },
        label: i === D.engines.length - 1 ? { show: ys.length <= 18, position: 'top', color: C.muted, fontSize: 11, formatter: p => fmt(totals[p.dataIndex]) } : undefined }))
    }), true);
  }

  function monthly() {
    const ys = [String(+year - 2), String(+year - 1), String(year)].filter(y => rowsOf(y, 12).length);
    document.getElementById('sub-month').textContent = SEG[seg] + ' each month, ' + ys.join(', ');
    document.getElementById('lg-month').innerHTML = ys.map((y, i) => '<span><i style="background:' + YEAR_COLORS[YEAR_COLORS.length - ys.length + i] + '"></i>' + y + '</span>').join('');
    chart('ch-month').setOption(Object.assign(base(), {
      grid: { left: 48, right: 24, top: 12, bottom: 28 },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: C.muted } }, valueFormatter: v => v == null ? '–' : fmt(v) }),
      xAxis: Object.assign({ type: 'category', data: MONTHS, boundaryGap: false }, axis, { splitLine: { show: false } }),
      yAxis: Object.assign({ type: 'value' }, axis),
      series: ys.map((y, i) => ({ name: y, type: 'line', symbol: 'circle', symbolSize: 8, showSymbol: y === String(year),
        lineStyle: { width: y === String(year) ? 3 : 2 }, itemStyle: { color: YEAR_COLORS[YEAR_COLORS.length - ys.length + i] },
        data: MONTHS.map((m, mi) => { const r = D.segs[seg].monthly.find(r => r[0] === y + '-' + String(mi + 1).padStart(2, '0')); return r ? sum(r) : null; }) }))
    }), true);
  }

  // models and counties come from the archive: use the selected year, or the last archive year
  function archiveYear(obj) {
    const at = D.segs[seg].archive_through;
    if (obj[year]) return year;
    const ks = Object.keys(obj).sort();
    return ks.length && (!at || +year > +at.slice(0, 4)) ? ks[ks.length - 1] : null;
  }
  function archiveLabel(y) {
    const at = D.segs[seg].archive_through;
    const m = at && at.slice(0, 4) === String(y) ? +at.slice(5, 7) : 12;
    return { m, text: m === 12 ? 'Full year ' + y : 'Jan to ' + MONTHS[m - 1] + ' ' + y };
  }

  function models() {
    const S = D.segs[seg], y = archiveYear(S.models), card = document.getElementById('card-models');
    if (!y || !S.models[y].length) { card.style.display = 'none'; return; }
    card.style.display = '';
    const lab = archiveLabel(y), t = total(y, lab.m);
    const badge = document.getElementById('badge-models');
    badge.hidden = !(lab.m !== 12 || y !== year); badge.textContent = 'data to ' + LONG[lab.m - 1] + ' ' + y;
    document.getElementById('sub-models').textContent = lab.text + ', by engine type';
    const rows = S.models[y].slice(0, 10).reverse();
    chart('ch-models').setOption(Object.assign(base(), {
      grid: { left: 8, right: 100, top: 4, bottom: 4, containLabel: true },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: shadow,
        formatter: ps => { const s = ps.reduce((a, p) => a + (p.value || 0), 0); return '<b>' + ps[0].name + '</b>: ' + fmt(s) + (t ? ' (' + (s / t * 100).toFixed(1) + '% of the make)' : '') + '<br>' +
          ps.filter(p => p.value).map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + (p.value / s * 100).toFixed(1) + '%)').join('<br>'); } }),
      xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false }, axisLine: { show: false } },
      yAxis: Object.assign({ type: 'category', data: rows.map(r => r[0]) }, axis, { axisLabel: { color: C.text, width: 150, overflow: 'truncate' }, axisLine: { show: false } }),
      series: D.engines.map((e, i) => ({ name: e, type: 'bar', stack: 't', barWidth: '62%', itemStyle: { color: ENGINE_COLORS[e], borderColor: C.surface, borderWidth: 1 },
        data: rows.map(r => r[i + 1]),
        label: i === D.engines.length - 1 ? { show: true, position: 'right', color: C.muted, formatter: p => { const v = sum(rows[p.dataIndex]); return fmt(v) + (t ? ' (' + (v / t * 100).toFixed(1) + '%)' : ''); } } : undefined }))
    }), true);
  }

  function counties() {
    const S = D.segs[seg], y = archiveYear(S.counties), card = document.getElementById('card-counties');
    if (!y || !S.counties[y].length) { card.style.display = 'none'; return; }
    card.style.display = '';
    const lab = archiveLabel(y), all = S.counties[y], t = all.reduce((a, r) => a + r[1], 0);
    const badge = document.getElementById('badge-counties');
    badge.hidden = !(lab.m !== 12 || y !== year); badge.textContent = 'data to ' + LONG[lab.m - 1] + ' ' + y;
    document.getElementById('sub-counties').textContent = lab.text + ', share of the make in Ireland';
    const rows = all.slice(0, 12).reverse();
    chart('ch-counties').setOption(Object.assign(base(), {
      grid: { left: 8, right: 100, top: 4, bottom: 4, containLabel: true },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: shadow, formatter: ps => '<b>' + ps[0].name + '</b>: ' + fmt(ps[0].value) + ' (' + (ps[0].value / t * 100).toFixed(1) + '%)' }),
      xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false }, axisLine: { show: false } },
      yAxis: Object.assign({ type: 'category', data: rows.map(r => r[0]) }, axis, { axisLabel: { color: C.text }, axisLine: { show: false } }),
      series: [{ name: 'Registrations', type: 'bar', barWidth: '62%', data: rows.map(r => r[1]), itemStyle: { color: '#338ced', borderRadius: [0, 4, 4, 0] },
        label: { show: true, position: 'right', color: C.muted, formatter: p => fmt(p.value) + ' (' + (p.value / t * 100).toFixed(1) + '%)' } }]
    }), true);
  }

  function render() { kpis(); years(); monthly(); models(); counties(); }

  function sync() {
    document.querySelectorAll('#cv-seg button').forEach(b => { b.classList.toggle('on', b.dataset.seg === seg); b.setAttribute('aria-selected', b.dataset.seg === seg); });
    const ys = [...new Set(D.segs[seg].monthly.map(r => r[0].slice(0, 4)))].sort().reverse();
    if (!ys.includes(year)) year = ys[0];
    document.getElementById('cv-year').innerHTML = ys.map(y => '<option value="' + y + '"' + (y === year ? ' selected' : '') + '>' + y + (y === latestY() && lastM() !== 12 ? ' (YTD)' : '') + '</option>').join('');
    const u = new URL(location); if (seg === window.MAKE_DEFAULT) u.searchParams.delete('type'); else u.searchParams.set('type', seg); history.replaceState(null, '', u);
    render();
  }

  function setup() {
    const lg = D.engines.map(e => '<span><i style="background:' + ENGINE_COLORS[e] + '"></i>' + e + '</span>').join('');
    document.querySelectorAll('.cv-mini-legend:not(#lg-month)').forEach(el => el.innerHTML = lg);
    const p = new URLSearchParams(location.search);
    seg = D.segs[p.get('type')] ? p.get('type') : (window.MAKE_DEFAULT || Object.keys(D.segs)[0]);
    year = latestY();
    document.getElementById('cv-seg').addEventListener('click', e => { const b = e.target.closest('button'); if (b && D.segs[b.dataset.seg]) { seg = b.dataset.seg; sync(); } });
    document.getElementById('cv-year').addEventListener('change', e => { year = e.target.value; render(); });
    sync();
    window.addEventListener('resize', () => Object.values(charts).forEach(c => c.resize()));
  }
  fetch(window.MAKE_DATA).then(r => r.json()).then(d => { D = d; setup(); });
})();
