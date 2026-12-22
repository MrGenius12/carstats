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
  const tip = () => ({ confine: true, backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text } });
  const base = () => ({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300, tooltip: tip() });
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
      [(D.labels || {}).share || 'Market share', rk ? rk[1].toFixed(1) + '%' : '–', null, rk ? ord(rk[0]) + ' ' + ((D.labels || {}).rank_of || 'of all makes') : ''],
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
      xAxis: Object.assign({ type: 'category', data: ys.map(y => y === latestY() && lastM() !== 12 ? y + ' YTD' : y) }, axis, { splitLine: { show: false }, axisLabel: { color: C.muted, hideOverlap: true } }),
      yAxis: Object.assign({ type: 'value' }, axis),
      series: D.engines.map((e, i) => ({ name: e, type: 'bar', stack: 'y', barWidth: '62%', barMaxWidth: 56, data: data[i],
        itemStyle: { color: ENGINE_COLORS[e], borderColor: C.surface, borderWidth: 1 },
        label: i === D.engines.length - 1 ? { show: ys.length <= 18 && document.getElementById('ch-years').clientWidth >= 640, position: 'top', color: C.muted, fontSize: 11, formatter: p => fmt(totals[p.dataIndex]) } : undefined }))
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

  // ranked lists (archive): rows with engine columns are stacked by engine, [name, n] rows are one bar
  function list(slot, cfg) {
    const S = D.segs[seg], card = document.getElementById('card-' + slot);
    let obj = S[cfg.key] || {};
    if (!card) return;
    // new car models: the CSO monthly data (to the latest month, with fuel) replaces the SIMI archive from 2024
    const CF = (D.cso_models || {}).fuel || {};
    const cso = cfg.key === 'models' && seg === 'new' && CF[year];
    if (cso) obj = CF;
    const y = cso ? year : archiveYear(obj);
    if (!y || !obj[y] || !obj[y].length) { card.style.display = 'none'; return; }
    card.style.display = '';
    const clat = cso ? D.cso_models.latest : '', clm = cso ? +clat.slice(5) : 12, cpart = cso && String(y) === clat.slice(0, 4) && clm !== 12;
    const lab = cso ? { m: cpart ? clm : 12, text: (cpart ? 'Jan to ' + MONTHS[clm - 1] + ' ' : 'Full year ') + y } : archiveLabel(y), stacked = obj[y][0].length > 2;
    const t = cfg.share_of === 'self' ? obj[y].reduce((a, r) => a + sum(r), 0) : total(y, lab.m);
    const badge = document.getElementById('badge-' + slot);
    const noBadge = !!cso || !(lab.m !== 12 || y !== year);
    badge.hidden = noBadge; badge.style.display = noBadge ? 'none' : ''; badge.textContent = 'data to ' + LONG[lab.m - 1] + ' ' + y;
    document.getElementById('sub-' + slot).textContent = lab.text + (cfg.sub ? ', ' + cfg.sub : '') + (cso ? ', new cars licensed, CSO data' : '');
    const rows = obj[y].slice(0, cfg.n || 10).reverse();
    const pct = v => t ? ' (' + (v / t * 100).toFixed(1) + '%)' : '';
    const series = stacked
      ? D.engines.map((e, i) => ({ name: e, type: 'bar', stack: 't', barWidth: '62%', itemStyle: { color: ENGINE_COLORS[e], borderColor: C.surface, borderWidth: 1 },
          data: rows.map(r => r[i + 1]),
          label: i === D.engines.length - 1 ? { show: true, position: 'right', color: C.muted, formatter: p => fmt(sum(rows[p.dataIndex])) + pct(sum(rows[p.dataIndex])) } : undefined }))
      : [{ name: 'Registrations', type: 'bar', barWidth: '62%', data: rows.map(r => r[1]), itemStyle: { color: '#338ced', borderRadius: [0, 4, 4, 0] },
          label: { show: true, position: 'right', color: C.muted, formatter: p => fmt(p.value) + pct(p.value) } }];
    chart('ch-' + slot).setOption(Object.assign(base(), {
      grid: { left: 8, right: 100, top: 4, bottom: 4, containLabel: true },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: shadow,
        formatter: ps => { const s = ps.reduce((a, p) => a + (p.value || 0), 0); return '<b>' + ps[0].name + '</b>: ' + fmt(s) + (t ? ' (' + (s / t * 100).toFixed(1) + '% ' + (cfg.share_label || '') + ')' : '') +
          (stacked ? '<br>' + ps.filter(p => p.value).map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + (p.value / s * 100).toFixed(1) + '%)').join('<br>') : ''); } }),
      xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false }, axisLine: { show: false } },
      yAxis: Object.assign({ type: 'category', data: rows.map(r => cso ? r[0].replace(new RegExp('^' + D.name.replace(/[-]/g, '.') + ' ', 'i'), '') : r[0]) }, axis, { axisLabel: { color: C.text, width: 170, overflow: 'truncate' }, axisLine: { show: false } }),
      series
    }), true);
  }

  const show = (id, on) => { const el = document.getElementById(id); if (el) el.style.display = on ? '' : 'none'; return on; };
  const ysOf = s => [...new Set(D.segs[s].monthly.map(r => r[0].slice(0, 4)))].sort();
  const ylab = y => y === latestY() && lastM() !== 12 ? y + ' YTD' : y;
  const legendTop = { top: 0, textStyle: { color: C.text }, icon: 'roundRect', itemWidth: 12, itemHeight: 8, itemGap: 18 };

  // share of each engine type per year, 100% stacked
  function mix() {
    if (!show('card-mix', !!document.getElementById('ch-mix'))) return;
    const ys = ysOf(seg).slice(-12);
    const rows = ys.map(y => { const t = D.engines.map((e, i) => rowsOf(y, 12).reduce((a, r) => a + r[i + 1], 0)); const s = t.reduce((a, b) => a + b, 0) || 1; return t.map(v => v / s * 100); });
    document.getElementById('sub-mix').textContent = SEG[seg] + ', share of each engine type';
    chart('ch-mix').setOption(Object.assign(base(), {
      grid: { left: 8, right: 16, top: 4, bottom: 4, containLabel: true },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: shadow, formatter: ps => '<b>' + ps[0].name + '</b><br>' + ps.filter(p => p.value > 0).map(p => p.marker + p.seriesName + ': ' + p.value.toFixed(1) + '%').join('<br>') }),
      xAxis: { type: 'value', max: 100, axisLabel: { color: C.muted, formatter: '{value}%' }, splitLine: { lineStyle: { color: C.grid } } },
      yAxis: Object.assign({ type: 'category', data: ys.map(ylab), inverse: true }, axis, { axisLabel: { color: C.text }, axisLine: { show: false } }),
      series: D.engines.map((e, i) => ({ name: e, type: 'bar', stack: 'm', barWidth: '60%', itemStyle: { color: ENGINE_COLORS[e], borderColor: C.surface, borderWidth: 1 }, data: rows.map(r => +r[i].toFixed(2)) }))
    }), true);
  }

  // place among all makes / counties per year
  function rank() {
    const R = (D.ranks || {})[seg] || {}, ys = Object.keys(R).sort();
    if (!show('card-rank', ys.length > 1)) return;
    const of = ((D.labels || {}).rank_of || '');
    document.getElementById('sub-rank').textContent = SEG[seg] + ', place ' + of + ' each year. Hover for the share';
    const mx = Math.max(...ys.map(y => R[y][0]));
    chart('ch-rank').setOption(Object.assign(base(), {
      grid: { left: 36, right: 36, top: 30, bottom: 28 },
      tooltip: Object.assign(tip(), { trigger: 'axis', formatter: ps => '<b>' + ps[0].name + '</b>: ' + ord(ps[0].value) + ' ' + of + '<br>' + ((D.labels || {}).share || 'Share') + ': ' + R[ys[ps[0].dataIndex]][1].toFixed(1) + '%' }),
      xAxis: Object.assign({ type: 'category', data: ys.map(ylab), boundaryGap: false }, axis, { splitLine: { show: false }, axisLabel: { color: C.muted, hideOverlap: true } }),
      yAxis: Object.assign({ type: 'value', inverse: true, min: 1, max: Math.max(5, mx + 1), minInterval: 1 }, axis),
      series: [{ type: 'line', data: ys.map(y => R[y][0]), symbol: 'circle', symbolSize: 8, lineStyle: { width: 2 }, itemStyle: { color: '#338ced' },
        label: { show: ys.length <= 18, position: 'top', color: C.muted, fontSize: 11 } }]
    }), true);
  }

  // new cars and used imports side by side
  function newUsed() {
    if (!show('card-nu', !!(D.segs.new && D.segs.used))) return;
    const ys = [...new Set(ysOf('new').concat(ysOf('used')))].sort();
    const t = (s, y) => D.segs[s].monthly.filter(r => r[0].slice(0, 4) === y).reduce((a, r) => a + sum(r), 0);
    const nv = ys.map(y => t('new', y)), uv = ys.map(y => t('used', y));
    const i = ys.indexOf(String(year)), sh = i >= 0 && nv[i] + uv[i] ? uv[i] / (nv[i] + uv[i]) * 100 : null;
    document.getElementById('sub-nu').textContent = 'Registrations each year' + (sh !== null ? '. Used imports were ' + sh.toFixed(1) + '% in ' + year : '');
    chart('ch-nu').setOption(Object.assign(base(), {
      legend: Object.assign({ data: ['New cars', 'Used imports'] }, legendTop),
      grid: { left: 52, right: 12, top: 36, bottom: 28 },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: shadow, formatter: ps => { const a = ps.reduce((s, p) => s + p.value, 0);
        return '<b>' + ps[0].name + '</b>: ' + fmt(a) + '<br>' + ps.map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + ' (' + (a ? (p.value / a * 100).toFixed(1) : 0) + '%)').join('<br>'); } }),
      xAxis: Object.assign({ type: 'category', data: ys.map(ylab) }, axis, { splitLine: { show: false }, axisLabel: { color: C.muted, hideOverlap: true } }),
      yAxis: Object.assign({ type: 'value' }, axis),
      series: [['New cars', nv, '#338ced'], ['Used imports', uv, '#d28e05']].map(([n, v, col]) => ({ name: n, type: 'bar', stack: 'n', barWidth: '60%', itemStyle: { color: col, borderColor: C.surface, borderWidth: 1 }, data: v }))
    }), true);
  }

  // electric share of this make / county against the whole market
  function evCompare() {
    const M = (D.market || {})[seg] || {};
    const ys = ysOf(seg).filter(y => +y >= 2015 && M[y]);
    if (!show('card-ev', ys.length > 1)) return;
    const ei = D.engines.indexOf('Electric') + 1;
    const own = ys.map(y => { const rs = rowsOf(y, 12), t = rs.reduce((a, r) => a + sum(r), 0); return t ? +(rs.reduce((a, r) => a + r[ei], 0) / t * 100).toFixed(2) : null; });
    const all = ys.map(y => M[y][1] ? +(M[y][0] / M[y][1] * 100).toFixed(2) : null);
    document.getElementById('sub-ev').textContent = SEG[seg] + ', fully electric share each year';
    chart('ch-ev').setOption(Object.assign(base(), {
      legend: Object.assign({ data: [D.name, 'All of Ireland'] }, legendTop),
      grid: { left: 44, right: 36, top: 36, bottom: 28 },
      tooltip: Object.assign(tip(), { trigger: 'axis', valueFormatter: v => v == null ? '–' : v.toFixed(1) + '%' }),
      xAxis: Object.assign({ type: 'category', data: ys.map(ylab), boundaryGap: false }, axis, { splitLine: { show: false }, axisLabel: { color: C.muted, hideOverlap: true } }),
      yAxis: Object.assign({ type: 'value' }, axis, { axisLabel: { color: C.muted, formatter: '{value}%' } }),
      series: [{ name: D.name, type: 'line', data: own, symbol: 'circle', symbolSize: 7, lineStyle: { width: 3 }, itemStyle: { color: '#00a888' } },
               { name: 'All of Ireland', type: 'line', data: all, symbol: 'none', lineStyle: { width: 2, type: 'dashed' }, itemStyle: { color: '#8b949e' } }]
    }), true);
  }

  // new vans, trucks and buses of the same make / county
  function commercial() {
    const K = D.commercial || {}, keys = ['lcv', 'hcv', 'bus'].filter(k => K[k]);
    const comTot = keys.reduce((a, k) => a + Object.values(K[k]).reduce((x, y) => x + y, 0), 0);
    if (!show('card-com', comTot >= 100)) return;   // skip a few stray vans
    const ys = [...new Set(keys.flatMap(k => Object.keys(K[k])))].sort();
    const lab = { lcv: 'Vans', hcv: 'Trucks', bus: 'Buses' }, col = { lcv: '#d28e05', hcv: '#e76624', bus: '#338ced' };
    const th = K.through || {};
    const yl = y => th[y] && th[y].slice(5) !== '12' ? y + ' YTD' : y;
    const last = ys[ys.length - 1], tl = keys.map(k => lab[k].toLowerCase() + ' ' + fmt(K[k][last] || 0)).join(', ');
    document.getElementById('sub-com').textContent = 'New commercial vehicles registered each year' + (D.lists && D.lists[0].key === 'models' ? ' under this make' : ' in this county') + '. ' + yl(last) + ': ' + tl + '. More on the commercial vehicles page';
    chart('ch-com').setOption(Object.assign(base(), {
      legend: Object.assign({ data: keys.map(k => lab[k]) }, legendTop),
      grid: { left: 52, right: 12, top: 36, bottom: 28 },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: shadow, valueFormatter: v => fmt(v || 0) }),
      xAxis: Object.assign({ type: 'category', data: ys.map(yl) }, axis, { splitLine: { show: false }, axisLabel: { color: C.muted, hideOverlap: true } }),
      yAxis: Object.assign({ type: 'value' }, axis),
      series: keys.map(k => ({ name: lab[k], type: 'bar', stack: 'c', barWidth: '60%', itemStyle: { color: col[k], borderColor: C.surface, borderWidth: 1 }, data: ys.map(y => K[k][y] || 0) }))
    }), true);
    chart('ch-com').off('click'); chart('ch-com').on('click', () => { location.href = '/commercial/'; });
  }

  // models from the CSO monthly data (SIMI stopped publishing models in October 2026)
  function csoModels() {
    const K = D.cso_models || {}, Y = K.years || {}, ys = Object.keys(Y).sort();
    if (!show('card-cso', ys.length > 0 && seg === 'new' && !((K.fuel || {})[year]))) return;
    const y = Y[year] ? String(year) : ys[ys.length - 1], rows = Y[y].slice().reverse();
    const lm = +K.latest.slice(5), part = y === K.latest.slice(0, 4) && lm !== 12;
    document.getElementById('sub-cso').innerHTML = 'New cars licensed, ' + (part ? 'January to ' + LONG[lm - 1] + ' ' : '') + y + ', CSO data. <a href="/models/?make=' + encodeURIComponent(D.name) + '" style="color:#4f8cff">All models →</a>';
    chart('ch-cso').setOption(Object.assign(base(), {
      grid: { left: 8, right: 60, top: 4, bottom: 4, containLabel: true },
      tooltip: Object.assign(tip(), { trigger: 'axis', axisPointer: shadow, valueFormatter: v => fmt(v) }),
      xAxis: { type: 'value', axisLabel: { show: false }, splitLine: { show: false } },
      yAxis: Object.assign({ type: 'category', data: rows.map(r => r[0].replace(new RegExp('^' + D.name.replace(/[-]/g, '.') + ' ', 'i'), '')) }, axis, { axisLabel: { color: C.text, width: 150, overflow: 'truncate' }, axisLine: { show: false } }),
      series: [{ type: 'bar', barWidth: '60%', data: rows.map(r => r[1]), itemStyle: { color: '#338ced', borderRadius: [0, 3, 3, 0] },
        label: { show: true, position: 'right', color: C.muted, formatter: p => fmt(p.value) } }]
    }), true);
  }

  function render() { kpis(); years(); monthly(); (D.lists || []).forEach((c, i) => list('l' + (i + 1), c)); mix(); rank(); newUsed(); evCompare(); commercial(); csoModels(); }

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
