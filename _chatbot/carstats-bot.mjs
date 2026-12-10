// CarStats.ie | "Ask the data" chatbot (prototype)
//
// The model (Claude, through the Anthropic Messages API) never sees the raw data files.
// It calls small tools that read the same JSON files the dashboards use and return
// compact numbers; the answer is written from those numbers only, with a link to the
// dashboard where the reader can check them.
//
// Runs unchanged in Node 18+ (local tests) and in a Cloudflare Worker (export default).
// Needs the secret ANTHROPIC_API_KEY. The data base URL defaults to https://carstats.ie.

const MODEL = 'claude-haiku-5-5';
const MAX_TURNS = 6;            // tool rounds per question
const MAX_TOKENS = 700;

const MONTHS = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const slug = s => String(s).toLowerCase().replace(/&/g, 'and').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '');
const sum = a => a.reduce((x, y) => x + y, 0);
const rowSum = r => sum(r.slice(1));
const pct = (a, b) => b ? Math.round(a / b * 1000) / 10 : null;

// ---------- data access ----------
function makeData(base) {
  const cache = new Map();
  return async path => {
    if (!cache.has(path)) cache.set(path, fetch(base + '/site-assets/data/' + path).then(r => { if (!r.ok) throw new Error('not found: ' + path); return r.json(); }));
    return cache.get(path);
  };
}

// totals of a monthly table [[ym, n1, n2...]] for a year, up to a month
function ytd(monthly, year, upto = 12) {
  return sum(monthly.filter(r => r[0].slice(0, 4) === String(year) && +r[0].slice(5) <= upto).map(rowSum));
}

// ---------- tools ----------
const TOOLS = [
  { name: 'market_summary', description: 'Passenger cars in Ireland (SIMI registrations): total for a year (year to date for the current year), change on the same months a year earlier, electric share, top 10 makes and top counties. segment "new" = new cars, "used" = used imports.',
    input_schema: { type: 'object', properties: { segment: { type: 'string', enum: ['new', 'used'] }, year: { type: 'integer', description: '2010 to the current year; omit for the latest' } }, required: ['segment'] } },
  { name: 'make_info', description: 'One car make (e.g. Toyota, Volkswagen, Tesla): registrations per year, rank and market share, electric share, top counties and top models (CSO data for recent years).',
    input_schema: { type: 'object', properties: { make: { type: 'string' }, segment: { type: 'string', enum: ['new', 'used'] } }, required: ['make'] } },
  { name: 'county_info', description: 'One Irish county (e.g. Cork, Wexford): registrations per year, rank among counties, electric share, top makes.',
    input_schema: { type: 'object', properties: { county: { type: 'string' }, segment: { type: 'string', enum: ['new', 'used'] } }, required: ['county'] } },
  { name: 'top_models', description: 'Best-selling new car models (CSO data, monthly since 2014). Filter by year, a single month (1-12), fuel (Electric, Hybrid, Plug-in hybrid, Petrol, Diesel; fuel only from 2024) and make.',
    input_schema: { type: 'object', properties: { year: { type: 'integer' }, month: { type: 'integer' }, fuel: { type: 'string' }, make: { type: 'string' }, limit: { type: 'integer' } } } },
  { name: 'electric', description: 'Electric cars: fully electric share of new cars and used imports by year, top electric makes, and electric share by county.',
    input_schema: { type: 'object', properties: { year: { type: 'integer' } } } },
  { name: 'commercial', description: 'Vans (lcv), trucks (hcv) and buses (bus), new or used imports: total per year, top makes, top counties.',
    input_schema: { type: 'object', properties: { type: { type: 'string', enum: ['lcv', 'hcv', 'bus'] }, used: { type: 'boolean' }, year: { type: 'integer' } }, required: ['type'] } },
  { name: 'all_vehicle_types', description: 'CSO first licensing of every vehicle type (cars, goods vehicles, motorcycles, tractors, other), new and used, per year since 2010 and per month for the current year, with top makes.',
    input_schema: { type: 'object', properties: { type: { type: 'string', enum: ['cars', 'goods', 'motorcycles', 'tractors', 'other'] }, year: { type: 'integer' } }, required: ['type'] } },
  { name: 'new_vs_used', description: 'All cars added to Irish roads: new vs used imports per year, import share, the most imported makes and the counties with the highest import share.',
    input_schema: { type: 'object', properties: { year: { type: 'integer' } } } },
];

function toolImpl(get) {
  async function latest() { const n = await get('new_cars.json'); return { y: +n.latest_month.slice(0, 4), m: +n.latest_month.slice(5) }; }
  const period = (y, L) => y === L.y && L.m !== 12 ? `January to ${MONTHS[L.m - 1]} ${y}` : `full year ${y}`;
  return {
    async market_summary({ segment, year }) {
      const d = await get(segment === 'used' ? 'used_cars.json' : 'new_cars.json'), L = await latest();
      year = year || L.y; const Y = d.years[year]; if (!Y) return { error: 'no data for ' + year };
      const upto = year === L.y ? L.m : 12, cur = ytd(d.monthly, year, upto), prev = ytd(d.monthly, year - 1, upto);
      const ev = d.engines.indexOf('Electric') + 1;
      const evN = sum(d.monthly.filter(r => r[0].slice(0, 4) === String(year) && +r[0].slice(5) <= upto).map(r => r[ev]));
      return { period: period(year, L), registrations: cur, change_pct: pct(cur - prev, prev), electric_share_pct: pct(evN, cur),
        top_makes: (Y.Make || []).slice(0, 10).map(r => [r[0], rowSum(r)]), top_counties: (Y.County || []).slice(0, 8).map(r => [r[0], rowSum(r)]),
        link: segment === 'used' ? 'https://carstats.ie/used-imports/' : 'https://carstats.ie/new-cars/' };
    },
    async make_info({ make, segment = 'new' }) {
      let d; try { d = await get('makes/' + slug(make) + '.json'); } catch (e) { return { error: 'unknown make ' + make }; }
      const L = await latest(), S = d.segs[segment]; if (!S) return { error: 'no ' + segment + ' data for ' + make };
      const ev = d.engines.indexOf('Electric') + 1;
      const years = [...new Set(S.monthly.map(r => r[0].slice(0, 4)))].slice(-6).map(y => {
        const rows = S.monthly.filter(r => r[0].slice(0, 4) === y), t = sum(rows.map(rowSum)), rk = (d.ranks[segment] || {})[y];
        return { year: +y, registrations: t, rank: rk && rk[0], share_pct: rk && rk[1], electric_share_pct: pct(sum(rows.map(r => r[ev])), t) };
      });
      const cso = d.cso_models && d.cso_models.years ? Object.fromEntries(Object.entries(d.cso_models.years).slice(-2).map(([y, r]) => [y, r.slice(0, 5)])) : null;
      return { make: d.name, segment, latest_month: `${MONTHS[L.m - 1]} ${L.y}`, by_year: years, top_models_cso: cso,
        link: 'https://carstats.ie/make/' + slug(make) + '/' };
    },
    async county_info({ county, segment = 'new' }) {
      let d; try { d = await get('counties/' + slug(county) + '.json'); } catch (e) { return { error: 'unknown county ' + county }; }
      const S = d.segs[segment], ev = d.engines.indexOf('Electric') + 1;
      const years = [...new Set(S.monthly.map(r => r[0].slice(0, 4)))].slice(-6).map(y => {
        const rows = S.monthly.filter(r => r[0].slice(0, 4) === y), t = sum(rows.map(rowSum)), rk = (d.ranks[segment] || {})[y];
        return { year: +y, registrations: t, rank: rk && rk[0], share_of_ireland_pct: rk && rk[1], electric_share_pct: pct(sum(rows.map(r => r[ev])), t) };
      });
      const mk = S.makes || {}, ly = Object.keys(mk).sort().pop();
      return { county: d.name, segment, by_year: years, top_makes: ly ? { year: ly, makes: mk[ly].slice(0, 8) } : null, link: 'https://carstats.ie/county/' + slug(county) + '/' };
    },
    async top_models({ year, month, fuel, make, limit = 10 }) {
      const D = await get('models.json'), last = D.months[D.months.length - 1];
      year = year || +last.slice(0, 4);
      const ids = D.months.map((m, i) => [m, i]).filter(([m]) => +m.slice(0, 4) === year && (!month || +m.slice(5) === month)).map(([, i]) => String(i));
      if (!ids.length) return { error: 'no CSO model data for that period' };
      const fi = fuel ? D.fuels.findIndex(f => f.toLowerCase() === fuel.toLowerCase()) : -1;
      if (fuel && fi < 0) return { error: 'fuel must be one of ' + D.fuels.join(', ') };
      const rows = D.models.filter(m => !make || m.mk.toLowerCase() === make.toLowerCase())
        .map(m => [m.n, ids.reduce((a, i) => a + ((fi < 0 ? m.m : (m.f[fi] || {}))[i] || 0), 0)]).filter(r => r[1] > 0).sort((a, b) => b[1] - a[1]);
      const lm = +last.slice(5);
      return { source: 'CSO, new private cars licensed for the first time', period: month ? `${MONTHS[month - 1]} ${year}` : (year === +last.slice(0, 4) && lm !== 12 ? `January to ${MONTHS[lm - 1]} ${year}` : `full year ${year}`),
        fuel: fuel || 'all', make: make || 'all', models: rows.slice(0, Math.min(limit, 30)), link: 'https://carstats.ie/models/' };
    },
    async electric({ year }) {
      const E = await get('electric.json'); year = String(year || E.years[E.years.length - 1]);
      const share = seg => { const r = E[seg + '_m'].filter(x => x[0].slice(0, 4) === year); return { electric: sum(r.map(x => x[2])), total: sum(r.map(x => x[1])), share_pct: pct(sum(r.map(x => x[2])), sum(r.map(x => x[1]))) }; };
      const cc = Object.entries(E.new.county[year] || {}).map(([c, v]) => [c, pct(v[0], v[1])]).sort((a, b) => b[1] - a[1]);
      return { year: +year, through: E.new.through[year], new_cars: share('new'), used_imports: share('used'),
        top_electric_makes: (E.new.makes[year] || []).slice(0, 8).map(r => [r[0], r[1]]), county_share_highest: cc.slice(0, 3), county_share_lowest: cc.slice(-3),
        link: 'https://carstats.ie/electric/' };
    },
    async commercial({ type, used, year }) {
      const C = await get('commercial.json'), S = C.segments.find(s => s.id === type + (used ? '_used' : '')); if (!S) return { error: 'no data' };
      year = String(year || Object.keys(S.years).sort().pop()); const Y = S.years[year]; if (!Y) return { error: 'no data for ' + year };
      return { type, used: !!used, year: +year, through: Y.through, total: sum((Y.Make || []).map(rowSum)),
        top_makes: (Y.Make || []).slice(0, 8).map(r => [r[0], rowSum(r)]), top_counties: (Y.County || []).slice(0, 6).map(r => [r[0], rowSum(r)]),
        per_year: Object.fromEntries(Object.entries(S.years).slice(-6).map(([y, v]) => [y, sum((v.Make || []).map(rowSum))])),
        link: `https://carstats.ie/commercial/?type=${type}${used ? '&reg=used' : ''}` };
    },
    async all_vehicle_types({ type, year }) {
      const L = await get('licensing.json'), K = L.classes.find(c => c.id === type); if (!K) return { error: 'unknown type' };
      const i = year ? L.years.indexOf(String(year)) : L.years.length - 1;
      const out = { source: 'CSO, vehicles licensed for the first time', type: K.label };
      if (i >= 0) Object.assign(out, { year: +L.years[i], new: K.total.new[i], used: K.total.used[i], top_makes: (K.makes.all[L.years[i]] || []).slice(0, 8) });
      if (L.monthly && L.monthly[type]) {
        const ly = L.monthly_latest.slice(0, 4), lm = +L.monthly_latest.slice(5), M = L.monthly[type];
        const t = (s, y) => sum(Object.entries(M[s]).filter(([k]) => k.startsWith(y + '-') && +k.slice(5) <= lm).map(([, v]) => v));
        out.current_year = { period: `January to ${MONTHS[lm - 1]} ${ly}`, new: t('new', ly), used: t('used', ly), new_same_months_last_year: t('new', String(+ly - 1)), used_same_months_last_year: t('used', String(+ly - 1)) };
      }
      out.link = 'https://carstats.ie/licensing/?type=' + type;
      return out;
    },
    async new_vs_used({ year }) {
      const N = await get('new_vs_used.json'); year = String(year || N.years[N.years.length - 1]); const Y = N.y[year]; if (!Y) return { error: 'no data' };
      const rows = N.monthly.filter(r => r[0].slice(0, 4) === year), n = sum(rows.map(r => r[1])), u = sum(rows.map(r => r[2]));
      const imp = Y.makes.filter(r => r[1] + r[2] >= 1000).map(r => [r[0], pct(r[2], r[1] + r[2])]).sort((a, b) => b[1] - a[1]);
      const cc = Object.entries(Y.county).filter(([, v]) => v[0] + v[1] >= 500).map(([c, v]) => [c, pct(v[1], v[0] + v[1])]).sort((a, b) => b[1] - a[1]);
      return { year: +year, through: Y.through, new: n, used_imports: u, used_share_pct: pct(u, n + u), most_imported_makes_pct_used: imp.slice(0, 5),
        most_new_makes_pct_used: imp.slice(-3), counties_highest_import_share: cc.slice(0, 3), counties_lowest_import_share: cc.slice(-3), link: 'https://carstats.ie/new-vs-used/' };
    },
  };
}

const SYSTEM = `You are the CarStats.ie assistant. You answer questions about vehicle registrations in Ireland using ONLY the numbers returned by your tools.
Rules:
- Always call a tool before giving a number. Never estimate, never use outside knowledge for figures.
- If the tools have no answer, say so plainly and suggest the closest dashboard.
- Say the period (e.g. "January to November 2026") and the source when it is the CSO.
- SIMI counts registrations; the CSO counts vehicles licensed for the first time, so the two differ slightly.
- Keep answers short: 2 to 5 sentences, British English, no em dashes. End with the most relevant link from the tool result.
- Only answer questions about Irish vehicle statistics and this site. Politely decline anything else.`;

// ---------- the question loop ----------
export async function ask(question, { apiKey, base = 'https://carstats.ie', history = [] } = {}) {
  const get = makeData(base), impl = toolImpl(get);
  const messages = history.concat([{ role: 'user', content: String(question).slice(0, 500) }]);
  const used = [];
  for (let turn = 0; turn < MAX_TURNS; turn++) {
    const r = await fetch('https://api.anthropic.com/v1/messages', {
      method: 'POST',
      headers: { 'content-type': 'application/json', 'x-api-key': apiKey, 'anthropic-version': '2023-06-01' },
      body: JSON.stringify({ model: MODEL, max_tokens: MAX_TOKENS, system: SYSTEM, tools: TOOLS, messages }),
    });
    if (!r.ok) throw new Error('Anthropic API ' + r.status + ': ' + (await r.text()).slice(0, 300));
    const res = await r.json();
    messages.push({ role: 'assistant', content: res.content });
    const calls = res.content.filter(c => c.type === 'tool_use');
    if (!calls.length) {
      return { answer: res.content.filter(c => c.type === 'text').map(c => c.text).join('\n').trim(), tools: used, usage: res.usage };
    }
    const results = [];
    for (const c of calls) {
      let out;
      try { out = impl[c.name] ? await impl[c.name](c.input || {}) : { error: 'unknown tool' }; } catch (e) { out = { error: String(e.message || e) }; }
      used.push({ tool: c.name, input: c.input });
      results.push({ type: 'tool_result', tool_use_id: c.id, content: JSON.stringify(out) });
    }
    messages.push({ role: 'user', content: results });
  }
  return { answer: 'Sorry, I could not find that in the CarStats.ie data. Try the dashboards at https://carstats.ie/', tools: used };
}

export { TOOLS, toolImpl, makeData };

// ---------- Cloudflare Worker ----------
// Secrets: ANTHROPIC_API_KEY. Optional KV binding RATE for a per-IP daily limit.
const DAILY_LIMIT = 20;
export default {
  async fetch(request, env) {
    const origin = request.headers.get('Origin') || '';
    const cors = { 'Access-Control-Allow-Origin': /^https:\/\/(www\.)?carstats\.ie$/.test(origin) ? origin : 'https://carstats.ie',
      'Access-Control-Allow-Methods': 'POST, OPTIONS', 'Access-Control-Allow-Headers': 'content-type' };
    if (request.method === 'OPTIONS') return new Response(null, { headers: cors });
    if (request.method !== 'POST') return new Response('POST a JSON body {"question": "..."}', { status: 405, headers: cors });
    if (env.RATE) {
      const key = (request.headers.get('CF-Connecting-IP') || 'x') + ':' + new Date().toISOString().slice(0, 10);
      const n = +(await env.RATE.get(key) || 0);
      if (n >= DAILY_LIMIT) return Response.json({ answer: 'You have reached today\'s limit of questions. Please come back tomorrow.' }, { headers: cors });
      await env.RATE.put(key, String(n + 1), { expirationTtl: 90000 });
    }
    try {
      const body = await request.json();
      const out = await ask(body.question || '', { apiKey: env.ANTHROPIC_API_KEY, history: (body.history || []).slice(-6) });
      return Response.json({ answer: out.answer }, { headers: cors });
    } catch (e) {
      return Response.json({ answer: 'Sorry, something went wrong. Please try again later.' }, { status: 500, headers: cors });
    }
  },
};
