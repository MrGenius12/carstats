"""
CarStats.ie | Annual market reports (/reports/YYYY/)

One page per year: the year in numbers for new cars, used imports, the fuel mix,
makes, models, counties, vans, trucks and buses, with a month-by-month table and a
ten-year view. Called from build_reports.py, which also lists the full years on /reports/.

A year without December data yet is built as a preview: noindex, left out of the
/reports/ list and the sitemap, compared with the same months of the year before.
When the December figures arrive the next workflow run turns it into the full report.
"""

import os
from html import escape

import static_figures as sf

MONTHS = sf.MONTHS
FIRST_YEAR = 2025
HIST_FROM = 2016
MOVER_MIN = 500
EV_COUNTY_MIN = 1000


def _sum(rows, y, m, col=None):
    out = 0
    for r in rows:
        if r[0][:4] == str(y) and int(r[0][5:]) <= m:
            out += r[col] if col is not None else sum(r[1:])
    return out


def _eng(rows, y, m, n):
    tot = [0] * n
    for r in rows:
        if r[0][:4] == str(y) and int(r[0][5:]) <= m:
            for i in range(n):
                tot[i] += r[i + 1]
    return tot


def _pct(a, b):
    return (a - b) / b * 100 if b else None


def _ch(a, b):
    d = _pct(a, b)
    return "" if d is None else f"{'up' if d >= 0 else 'down'} {abs(d):.1f}%"


def _chip(a, b):
    d = _pct(a, b)
    if d is None:
        return ""
    return f'<span class="rp-d {"up" if d >= 0 else "down"}">{"▲" if d >= 0 else "▼"} {abs(d):.1f}%</span>'


def _pts(a, b):
    d = a - b
    return f'<span class="rp-d {"up" if d >= 0 else "down"}">{"▲" if d >= 0 else "▼"} {abs(d):.1f} pts</span>'


def _table(head, rows, cls="cv-table"):
    return (f'<table class="{cls}"><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>")


def _highest_since(series, y, val):
    """'the highest since 2019' / 'the highest on record (since 2010)' for full years before y."""
    higher = [yy for yy, v in series.items() if yy < y and v >= val]
    if not higher:
        return f"the highest since records began in {min(series)}"
    last = max(higher)
    return f"the highest since {last}" if last < y - 1 else ""


def _lowest_since(series, y, val):
    lower = [yy for yy, v in series.items() if yy < y and v <= val]
    if not lower:
        return f"the lowest since records began in {min(series)}"
    last = max(lower)
    return f"the lowest since {last}" if last < y - 1 else ""


def years_available(new):
    last = new["monthly"][-1][0]
    ly, lm = int(last[:4]), int(last[5:])
    return [(y, 12 if y < ly else lm) for y in range(FIRST_YEAR, ly + 1)]


def build_year(y, lm, ctx):
    """Returns (title, h1, lead, body, desc, kpis, full)."""
    new, used, com, mod, lic = ctx["new"], ctx["used"], ctx["com"], ctx["mod"], ctx["lic"]
    full = lm == 12
    E = new["engines"]
    nE = len(E)
    evi = E.index("Electric")
    per = "the year" if full else f"January to {MONTHS[lm - 1]}"
    per_s = str(y) if full else f"January to {MONTHS[lm - 1]} {y}"
    vs = str(y - 1) if full else f"the same months of {y - 1}"

    n, n_p = _sum(new["monthly"], y, lm), _sum(new["monthly"], y - 1, lm)
    u, u_p = _sum(used["monthly"], y, lm), _sum(used["monthly"], y - 1, lm)
    en, en_p = _eng(new["monthly"], y, lm, nE), _eng(new["monthly"], y - 1, lm, nE)
    sh = [v / n * 100 if n else 0 for v in en]
    sh_p = [v / n_p * 100 if n_p else 0 for v in en_p]
    ue = _eng(used["monthly"], y, lm, nE)
    u_ev = ue[evi] / u * 100 if u else 0

    # yearly history for "highest since" (full years only, compared like with like)
    first_y = int(new["monthly"][0][0][:4])
    hist_n = {yy: _sum(new["monthly"], yy, lm) for yy in range(first_y, y)}
    hist_u = {yy: _sum(used["monthly"], yy, lm) for yy in range(first_y, y)}

    # fuel ranking: is electric the most registered type, and for the first time?
    order = sorted(range(nE), key=lambda i: -en[i])
    ev_first = order[0] == evi
    ev_first_ever = ev_first and all(max(range(nE), key=lambda i: _eng(new["monthly"], yy, 12, nE)[i]) != evi for yy in range(first_y, y))

    # makes (new cars)
    mk = []
    for d in ctx["makes"]:
        mon = d["segs"].get("new", {}).get("monthly", [])
        a, b = _sum(mon, y, lm), _sum(mon, y - 1, lm)
        if a or b:
            mk.append((d["name"], a, b, ctx["slugs"][d["name"]], _sum(mon, y, lm, 1 + evi)))
    top = sorted(mk, key=lambda r: -r[1])[:10]
    movers = sorted([r for r in mk if r[2] >= MOVER_MIN], key=lambda r: -(r[1] - r[2]) / r[2])
    ev_makes = sorted([r for r in mk if r[4]], key=lambda r: -r[4])[:10]

    # counties (new cars)
    cc = []
    for d in ctx["counties"]:
        mon = d["segs"]["new"]["monthly"]
        a, b = _sum(mon, y, lm), _sum(mon, y - 1, lm)
        cc.append((d["name"], a, b, ctx["cslugs"][d["name"]], _sum(mon, y, lm, 1 + evi)))
    cc_top = sorted(cc, key=lambda r: -r[1])[:10]
    cc_ev = sorted([r for r in cc if r[1] >= EV_COUNTY_MIN], key=lambda r: -r[4] / r[1])

    # models (CSO), months of this year present in the CSO file
    models, ev_models, mod_last = [], [], None
    if mod:
        idx = [(i, mm) for i, mm in enumerate(mod["months"]) if mm[:4] == str(y) and int(mm[5:]) <= lm]
        idx = [(i, mm) for i, mm in idx if sum(md["m"].get(str(i), 0) for md in mod["models"])]
        if idx:
            mod_last = int(idx[-1][1][5:])
            fe = str(mod["fuels"].index("Electric"))
            tot = lambda md, key=None: sum((md["m"] if key is None else md.get("f", {}).get(key, {})).get(str(i), 0) for i, _ in idx)
            models = sorted(((md["n"], tot(md)) for md in mod["models"]), key=lambda r: -r[1])[:10]
            ev_models = sorted(((md["n"], tot(md, fe)) for md in mod["models"]), key=lambda r: -r[1])[:10]
            ev_models = [r for r in ev_models if r[1]]
    mod_per = None if mod_last is None else ("full year" if mod_last == 12 else f"January to {MONTHS[mod_last - 1]}")

    # commercial (new and used imports)
    seg = {s["id"]: s for s in com["segments"]}
    cm = {k: (_sum(seg[k]["monthly"], y, lm), _sum(seg[k]["monthly"], y - 1, lm)) for k in seg}

    # CSO: motorcycles and tractors licensed for the first time
    cls = {}
    if lic and lic.get("monthly"):
        for k in ("motorcycles", "tractors"):
            M = lic["monthly"].get(k, {}).get("all", {})
            a = sum(v for ym, v in M.items() if ym[:4] == str(y) and int(ym[5:]) <= lm)
            b = sum(v for ym, v in M.items() if ym[:4] == str(y - 1) and int(ym[5:]) <= lm)
            if a and any(ym[:4] == str(y) and int(ym[5:]) == lm for ym in M):
                cls[k] = (a, b)

    # month by month
    mrows, busiest = [], None
    for m in range(1, lm + 1):
        ym, pym = f"{y}-{m:02d}", f"{y - 1}-{m:02d}"
        r = next((r for r in new["monthly"] if r[0] == ym), None)
        if not r:
            continue
        a = sum(r[1:])
        b = sum(next((r2 for r2 in new["monthly"] if r2[0] == pym), [0])[1:])
        uu = sum(next((r2 for r2 in used["monthly"] if r2[0] == ym), [0])[1:])
        mrows.append([f'<a href="/reports/{ym}/">{MONTHS[m - 1]}</a>', sf.fmt(a), _chip(a, b), sf.fmt(uu), f"{r[1 + evi] / a * 100:.1f}%" if a else "–"])
        if busiest is None or a > busiest[1]:
            busiest = (MONTHS[m - 1], a)

    # ten-year view
    hrows = []
    for yy in range(max(HIST_FROM, first_y), y + 1):
        a, uu = _sum(new["monthly"], yy, 12 if yy < y else lm), _sum(used["monthly"], yy, 12 if yy < y else lm)
        ev = _sum(new["monthly"], yy, 12 if yy < y else lm, 1 + evi)
        lab = str(yy) if (yy < y or full) else f"{yy} (Jan to {MONTHS[lm - 1][:3]})"
        hrows.append([f"<b>{lab}</b>" if yy == y else lab, sf.fmt(a), sf.fmt(uu), f"{uu / (a + uu) * 100:.0f}%" if a + uu else "–", f"{ev / a * 100:.1f}%" if a else "–"])

    # ---- words ----
    hs_n = _highest_since(hist_n, y, n) if n >= n_p else _lowest_since(hist_n, y, n)
    hs_u = _highest_since(hist_u, y, u) if u >= u_p else _lowest_since(hist_u, y, u)
    when = f"in {y}" if full else f"from January to {MONTHS[lm - 1]} {y}"
    lines = [
        f'<li><b>{sf.fmt(n)} new cars</b> were registered {when}, {_ch(n, n_p)} on {vs}'
        + (f", {hs_n}" if hs_n else "") + '. <a href="/new-cars/">New cars →</a></li>',
        f'<li><b>{sf.fmt(u)} used cars were imported</b>, {_ch(u, u_p)}' + (f", {hs_u}" if hs_u else "")
        + f'. Used imports were {u / (n + u) * 100:.0f}% of all {sf.fmt(n + u)} cars added to Irish roads. <a href="/used-imports/">Used imports →</a></li>',
        f'<li><b>{sh[evi]:.1f}% of new cars were fully electric</b> ({sf.fmt(en[evi])} cars), against {sh_p[evi]:.1f}% in {vs}.'
        + (" Electric was the most registered fuel type for the first time." if ev_first_ever else
           (" Electric was the most registered fuel type." if ev_first else ""))
        + f' Among used imports the electric share was {u_ev:.1f}%. <a href="/electric/">Electric cars →</a></li>',
    ]
    mix = ", ".join(f"{E[i].lower()} {sh[i]:.1f}%" for i in order if sh[i] >= 0.5)
    lines.append(f"<li>The fuel mix of new cars: {mix}.</li>")
    if len(top) >= 3:
        t0 = top[0]
        lines.append(f'<li><b>{escape(sf.nice(t0[0]))}</b> was the top make with {sf.fmt(t0[1])} new cars ({t0[1] / n * 100:.1f}% of the market), '
                     f'ahead of {escape(sf.nice(top[1][0]))} and {escape(sf.nice(top[2][0]))}. <a href="/make/">All makes →</a></li>')
    if models and models[0][1]:
        lines.append(f'<li>The best-selling model was the <b>{escape(models[0][0])}</b> ({sf.fmt(models[0][1])} cars'
                     + ("" if mod_per == "full year" else f", CSO data for {mod_per}") + ")"
                     + (f", and the best-selling electric model was the <b>{escape(ev_models[0][0])}</b> ({sf.fmt(ev_models[0][1])})" if ev_models else "")
                     + '. <a href="/models/">Models →</a></li>')
    if busiest and lm >= 2:
        lines.append(f"<li>The busiest month was <b>{busiest[0]}</b>, with {sf.fmt(busiest[1])} new cars.</li>")
    if "lcv" in cm:
        lines.append(f'<li><b>{sf.fmt(cm["lcv"][0])} new vans</b> were registered ({_ch(*cm["lcv"])}), along with {sf.fmt(cm.get("hcv", (0, 0))[0])} new trucks '
                     f'({_ch(*cm.get("hcv", (0, 0)))}) and {sf.fmt(cm.get("bus", (0, 0))[0])} buses. <a href="/commercial/">Vans, trucks and buses →</a></li>')
    if cls:
        lines.append("<li>" + " and ".join(f"<b>{sf.fmt(a)} {k}</b> ({_ch(a, b)})" for k, (a, b) in cls.items())
                     + ' were licensed for the first time (CSO). <a href="/licensing/">All vehicle types →</a></li>')

    # ---- tables ----
    t_fuel = _table(["Fuel type", "New cars", "Share", f"vs {vs if full else y - 1}"],
                    [[E[i], sf.fmt(en[i]), f"{sh[i]:.1f}%", _pts(sh[i], sh_p[i])] for i in order if en[i] or en_p[i]])
    t_makes = _table(["#", "Make", "New cars", "Share", "Change"],
                     [[i + 1, f'<a href="/make/{s}/">{escape(sf.nice(nm))}</a>', sf.fmt(a), f"{a / n * 100:.1f}%", _chip(a, b)] for i, (nm, a, b, s, _) in enumerate(top)])
    t_move = (_table(["Make", str(y), str(y - 1), "Change"],
                     [[f'<a href="/make/{s}/">{escape(sf.nice(nm))}</a>', sf.fmt(a), sf.fmt(b), _chip(a, b)] for nm, a, b, s, _ in movers[:5] + movers[-5:]])
              if len(movers) >= 10 else "")
    t_evm = _table(["#", "Make", "Electric cars", "Electric share"],
                   [[i + 1, f'<a href="/make/{s}/">{escape(sf.nice(nm))}</a>', sf.fmt(e), f"{e / a * 100:.0f}%"] for i, (nm, a, b, s, e) in enumerate(ev_makes)])
    t_models = _table(["#", "Model", "Cars"], [[i + 1, escape(nm), sf.fmt(v)] for i, (nm, v) in enumerate(models) if v]) if models else ""
    t_evmod = _table(["#", "Electric model", "Cars"], [[i + 1, escape(nm), sf.fmt(v)] for i, (nm, v) in enumerate(ev_models)]) if ev_models else ""
    t_cc = _table(["#", "County", "New cars", "Change"],
                  [[i + 1, f'<a href="/county/{s}/">{escape(nm)}</a>', sf.fmt(a), _chip(a, b)] for i, (nm, a, b, s, _) in enumerate(cc_top)])
    t_ccev = _table(["County", "Electric share", "Electric cars"],
                    [[f'<a href="/county/{s}/">{escape(nm)}</a>', f"{e / a * 100:.1f}%", sf.fmt(e)] for nm, a, b, s, e in cc_ev[:5] + cc_ev[-3:]])
    t_com = _table(["", "New", "Change", "Used imports"],
                   [[lab, sf.fmt(cm[k][0]), _chip(*cm[k]), sf.fmt(cm.get(k + "_used", (0, 0))[0])] for k, lab in (("lcv", "Vans"), ("hcv", "Trucks"), ("bus", "Buses")) if k in cm])
    t_month = _table(["Month", "New cars", f"vs {y - 1}", "Used imports", "Electric share"], mrows)
    t_hist = _table(["Year", "New cars", "Used imports", "Import share", "Electric share, new"], hrows)

    mod_sub = f'<p class="sub">CSO, {mod_per}, all new cars licensed</p>' if mod_per else ""
    figs = ('<div class="cv-figs rp-figs">'
            f'<div><h3>New cars by fuel type</h3>{t_fuel}</div>'
            f'<div><h3>Top 10 makes, new cars</h3>{t_makes}</div>'
            + (f'<div><h3>Top 10 models</h3>{mod_sub}{t_models}</div>' if t_models else "")
            + (f'<div><h3>Top 10 electric models</h3>{mod_sub}{t_evmod}</div>' if t_evmod else "")
            + f'<div><h3>Top 10 makes for electric cars</h3>{t_evm}</div>'
            + (f'<div><h3>Biggest movers among makes</h3><p class="sub">Makes with at least {MOVER_MIN} new cars in {vs}</p>{t_move}</div>' if t_move else "")
            + f'<div><h3>Top 10 counties, new cars</h3>{t_cc}</div>'
            + f'<div><h3>Electric share by county, highest and lowest</h3><p class="sub">Counties with at least {sf.fmt(EV_COUNTY_MIN)} new cars</p>{t_ccev}</div>'
            + f'<div><h3>Vans, trucks and buses</h3>{t_com}</div>'
            + f'<div><h3>Month by month</h3>{t_month}</div>'
            + f'<div><h3>{y - max(HIST_FROM, first_y) + 1} years of the Irish car market</h3>{t_hist}</div>'
            + "</div>")

    ev_line = (f"Electric cars were {sh[evi]:.1f}% of new cars" + (", the most of any fuel type for the first time." if ev_first_ever else "."))
    if full:
        h1 = f"Ireland's car market in {y}: the year in review"
        title = f"Irish Car Market {y}: Annual Report, Sales, Electric Share, Top Makes | CarStats.ie"
        lead = (f"{sf.fmt(n)} new cars were registered in Ireland in {y}, {_ch(n, n_p)} on {y - 1}, and {sf.fmt(u)} used cars were imported, {_ch(u, u_p)}. " + ev_line)
    else:
        h1 = f"Ireland's car market in {y} so far"
        title = f"Irish Car Market {y} So Far: {per_s} | CarStats.ie"
        lead = (f"{sf.fmt(n)} new cars were registered in Ireland from January to {MONTHS[lm - 1]} {y}, {_ch(n, n_p)} on the same months of {y - 1}, "
                f"and {sf.fmt(u)} used cars were imported, {_ch(u, u_p)}. " + ev_line)
    kpis = {"n": n, "u": u, "ev": sh[evi]}
    body = f'<ul class="rp-list">{"".join(lines)}</ul>{figs}'
    return title, h1, lead, body, lead, kpis, full


def build_all(ctx, page):
    """Builds every annual page; returns [(year, h1, kpis)] for the full years, newest first."""
    out = []
    years = years_available(ctx["new"])
    for y, lm in years:
        title, h1, lead, body, desc, kp, full = build_year(y, lm, ctx)
        others = [yy for yy, mm in years if mm == 12 and yy != y]
        links = " · ".join(f'<a href="/reports/{yy}/">{yy}</a>' for yy in others)
        nav = (f'<div class="rp-nav"><a href="/reports/">All reports</a>'
               + (f"<span>Other years: {links}</span>" if links else "<span></span>")
               + f'<a href="/reports/{y}-{lm:02d}/">{MONTHS[lm - 1]} {y} report →</a></div>')
        note = ("" if full else
                f'<p class="rp-src"><b>Preview.</b> December figures are published in early January; this page then becomes the full {y} report.</p>')
        src = ('<p class="rp-src">Sources: SIMI registration statistics (new cars, used imports, vans, trucks and buses, makes and counties) and the CSO '
               '(car models, motorcycles and tractors, vehicles licensed for the first time). Recent months can be revised slightly when the sources update. '
               'Registrations include cars registered by dealers before they are sold: see <a href="/about-the-data/">about the data</a> and '
               '<a href="/registrations-vs-licensing/">registrations vs licensing</a>. '
               + sf.cite_line(h1, f"https://carstats.ie/reports/{y}/", y))
        page(f"/reports/{y}/", title, h1, escape(lead), nav + note + body + src + nav, desc,
             f'<a href="/">CarStats.ie</a> / <a href="/reports/">Reports</a> / {y}',
             article=f"{y + 1}-01-03" if full else None, noindex=not full)
        if full:
            out.append((y, h1, kp))
    return sorted(out, reverse=True)
