"""
CarStats.ie | Monthly market reports (/reports/YYYY-MM/)

One plain page per month with the key numbers in words and tables: new cars, used
imports, electric share, best-selling makes and models, biggest movers, counties, vans,
trucks and buses, motorcycles and tractors. Easy to find in search, to quote and to
share. Built from the JSON files the dashboards use; run after the other builders:
    python _tools/build_reports.py
Writes /reports/ (index) and one page per month from January 2025 to the latest month.
"""

import glob
import json
import os
import re
import sys
from html import escape

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "_tools"))
from build_commercial import PAGE_CSS, TEMPLATE  # noqa: E402
import static_figures as sf  # noqa: E402

DATA = os.path.join(BASE, "site-assets", "data")
FIRST = "2025-01"
MONTHS = sf.MONTHS


def load(n):
    p = os.path.join(DATA, n)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def row_total(rows, ym):
    r = next((r for r in rows if r[0] == ym), None)
    return sum(r[1:]) if r else 0


def ytd(rows, y, m):
    return sum(sum(r[1:]) for r in rows if r[0][:4] == str(y) and int(r[0][5:]) <= m)


def ch(cur, prev):
    if not prev:
        return ""
    d = (cur - prev) / prev * 100
    return f"{'up' if d >= 0 else 'down'} {abs(d):.1f}%"


def chip(cur, prev):
    if not prev:
        return ""
    d = (cur - prev) / prev * 100
    return f'<span class="rp-d {"up" if d >= 0 else "down"}">{"▲" if d >= 0 else "▼"} {abs(d):.1f}%</span>'


def table(head, rows):
    return ('<table class="cv-table"><tr>' + "".join(f"<th>{h}</th>" for h in head) + "</tr>"
            + "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows) + "</table>")


def build_month(ym, ctx):
    new, used, el, com, mod, lic = ctx["new"], ctx["used"], ctx["el"], ctx["com"], ctx["mod"], ctx["lic"]
    y, m = int(ym[:4]), int(ym[5:])
    py = f"{y - 1}-{m:02d}"
    name = f"{MONTHS[m - 1]} {y}"
    E = new["engines"]
    evi = E.index("Electric") + 1
    n_m, n_p = row_total(new["monthly"], ym), row_total(new["monthly"], py)
    u_m, u_p = row_total(used["monthly"], ym), row_total(used["monthly"], py)
    n_y, n_yp = ytd(new["monthly"], y, m), ytd(new["monthly"], y - 1, m)
    u_y, u_yp = ytd(used["monthly"], y, m), ytd(used["monthly"], y - 1, m)
    nr = next(r for r in new["monthly"] if r[0] == ym)
    ev_m = nr[evi] / n_m * 100 if n_m else 0
    ev_y = sum(r[evi] for r in new["monthly"] if r[0][:4] == str(y) and int(r[0][5:]) <= m) / n_y * 100 if n_y else 0

    # makes in the month (new cars), from the per-make files
    mk = []
    for d in ctx["makes"]:
        mon = d["segs"].get("new", {}).get("monthly", [])
        a, b = row_total(mon, ym), row_total(mon, py)
        if a or b:
            mk.append((d["name"], a, b, ctx["slugs"][d["name"]]))
    top = sorted(mk, key=lambda r: -r[1])[:10]
    movers = sorted([r for r in mk if r[2] >= 100], key=lambda r: -(r[1] - r[2]) / r[2])
    # counties in the month
    cc = sorted(((d["name"], row_total(d["segs"]["new"]["monthly"], ym), row_total(d["segs"]["new"]["monthly"], py), ctx["cslugs"][d["name"]])
                 for d in ctx["counties"]), key=lambda r: -r[1])
    # models (CSO) in the month
    models = []
    if mod and ym in mod["months"]:
        i = str(mod["months"].index(ym))
        models = sorted(((md["n"], md["m"].get(i, 0)) for md in mod["models"]), key=lambda r: -r[1])[:10]
        ev_models = sorted(((md["n"], md.get("f", {}).get(4, md.get("f", {}).get("4", {})).get(i, 0)) for md in mod["models"]), key=lambda r: -r[1])[:5]
    else:
        ev_models = []
    # commercial (new) in the month
    seg = {s["id"]: s for s in com["segments"]}
    cm = {k: (row_total(seg[k]["monthly"], ym), row_total(seg[k]["monthly"], py)) for k in ("lcv", "hcv", "bus", "lcv_used", "hcv_used", "bus_used") if k in seg}
    # CSO all vehicle types in the month
    cls = {}
    if lic and lic.get("monthly"):
        for k in ("motorcycles", "tractors"):
            M = lic["monthly"].get(k, {}).get("all", {})
            if ym in M:
                cls[k] = (M[ym], M.get(py, 0))

    lines = [
        f'<li><b>{sf.fmt(n_m)} new cars</b> were registered in {name}, {ch(n_m, n_p)} on {MONTHS[m - 1]} {y - 1}. '
        f'From January to {MONTHS[m - 1]}: {sf.fmt(n_y)}, {ch(n_y, n_yp)}. <a href="/new-cars/">New cars →</a></li>',
        f'<li><b>{sf.fmt(u_m)} used cars were imported</b>, {ch(u_m, u_p)} on a year earlier; {sf.fmt(u_y)} so far this year. <a href="/used-imports/">Used imports →</a></li>',
        f'<li><b>{ev_m:.1f}% of new cars were fully electric</b> ({sf.fmt(nr[evi])} cars); {ev_y:.1f}% for the year so far. <a href="/electric/">Electric cars →</a></li>',
    ]
    if top:
        lines.append(f'<li>The top make was <b>{escape(top[0][0])}</b> with {sf.fmt(top[0][1])} new cars, then {escape(top[1][0])} and {escape(top[2][0])}. <a href="/make/{top[0][3]}/">{escape(top[0][0])} →</a></li>')
    if models and models[0][1]:
        lines.append(f'<li>The best-selling model was the <b>{escape(models[0][0])}</b> ({sf.fmt(models[0][1])}, CSO data). <a href="/models/?year={y}&month={m}">Models →</a></li>')
    if "lcv" in cm:
        lines.append(f'<li><b>{sf.fmt(cm["lcv"][0])} new vans</b>, {sf.fmt(cm.get("hcv", (0, 0))[0])} trucks and {sf.fmt(cm.get("bus", (0, 0))[0])} buses were registered. <a href="/commercial/">Commercial vehicles →</a></li>')
    if cls:
        lines.append("<li>" + " and ".join(f'<b>{sf.fmt(v[0])} {k}</b>' for k, v in cls.items()) + ' were licensed for the first time (CSO). <a href="/licensing/">All vehicle types →</a></li>')

    t_makes = table(["#", "Make", "New cars", "vs a year ago"],
                    [[i + 1, f'<a href="/make/{s}/">{escape(n)}</a>', sf.fmt(a), chip(a, b)] for i, (n, a, b, s) in enumerate(top)])
    t_move = table(["Make", name, f"{MONTHS[m - 1]} {y - 1}", "Change"],
                   [[f'<a href="/make/{s}/">{escape(n)}</a>', sf.fmt(a), sf.fmt(b), chip(a, b)] for n, a, b, s in movers[:5] + movers[-3:]]) if len(movers) >= 8 else ""
    t_models = table(["#", "Model", "Cars"], [[i + 1, escape(n), sf.fmt(v)] for i, (n, v) in enumerate(models) if v]) if models else ""
    t_ev = table(["#", "Electric model", "Cars"], [[i + 1, escape(n), sf.fmt(v)] for i, (n, v) in enumerate(ev_models) if v]) if ev_models and ev_models[0][1] else ""
    t_cc = table(["#", "County", "New cars", "vs a year ago"],
                 [[i + 1, f'<a href="/county/{s}/">{escape(n)}</a>', sf.fmt(a), chip(a, b)] for i, (n, a, b, s) in enumerate(cc[:10])])
    t_com = table(["", "New", "Used imports"], [[lab, sf.fmt(cm.get(k, (0, 0))[0]), sf.fmt(cm.get(k + "_used", (0, 0))[0])] for k, lab in (("lcv", "Vans"), ("hcv", "Trucks"), ("bus", "Buses")) if k in cm])

    figs = (f'<div class="cv-figs"><div><h3>Top 10 makes, new cars</h3>{t_makes}</div>'
            + (f'<div><h3>Top 10 models (CSO)</h3>{t_models}</div>' if t_models else "")
            + f'<div><h3>Top 10 counties, new cars</h3>{t_cc}</div>'
            + (f'<div><h3>Biggest movers among makes</h3><p class="sub">Makes with at least 100 cars a year earlier</p>{t_move}</div>' if t_move else "")
            + (f'<div><h3>Top electric models (CSO)</h3>{t_ev}</div>' if t_ev else "")
            + f'<div><h3>Vans, trucks and buses</h3>{t_com}</div></div>')
    lead = (f"{sf.fmt(n_m)} new cars and {sf.fmt(u_m)} used imports were registered in Ireland in {name}. "
            f"{ev_m:.1f}% of new cars were electric" + (f", and the best-selling model was the {models[0][0]}." if models and models[0][1] else "."))
    return name, lead, f'<ul class="rp-list">{"".join(lines)}</ul>{figs}', {"n": n_m, "u": u_m, "ev": ev_m}


CSS = """
  .rp-wrap { max-width: 1100px; }
  .rp-list { list-style: none; padding: 0; margin: 0 0 18px; display: grid; gap: 10px; }
  .rp-list li { background: #161b22; border: 1px solid #2a2f38; border-radius: 10px; padding: 12px 16px; font-size: 15px; line-height: 1.55; color: #c9d1d9; }
  .rp-list b { color: #e8eaed; }
  .rp-list a { color: #4f8cff; text-decoration: none; white-space: nowrap; margin-left: 4px; }
  .rp-d { font-size: 12px; } .rp-d.up { color: #3fb950; } .rp-d.down { color: #f85149; }
  .rp-nav { display: flex; justify-content: space-between; gap: 10px; margin: 18px 0 4px; font-size: 14px; }
  .rp-nav a { color: #4f8cff; text-decoration: none; }
  .rp-src { font-size: 13px; color: #8b949e; margin-top: 14px; line-height: 1.5; }
  .rp-wrap .sub { font-size: 12px; color: #8b949e; margin: -4px 0 8px; line-height: 1.4; }
  .rp-figs { grid-template-columns: repeat(auto-fill, minmax(440px, 1fr)) !important; gap: 22px 28px; }
  .rp-figs > div { overflow-x: auto; min-width: 0; }
  .rp-figs td, .rp-figs th { white-space: nowrap; }
  .rp-d { white-space: nowrap; }
  @media (max-width: 520px) { .rp-figs { grid-template-columns: 1fr !important; } }
  .rp-h { font-size: 18px; color: #e8eaed; margin: 22px 0 10px; }
  .rp-index { list-style: none; padding: 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 10px; }
  .rp-index a { display: block; background: #161b22; border: 1px solid #2a2f38; border-radius: 10px; padding: 12px 14px; text-decoration: none; color: #e8eaed; }
  .rp-index a:hover { border-color: #2F6FED; }
  .rp-index span { display: block; font-size: 13px; color: #8b949e; margin-top: 3px; }
"""


def page(path, title, h1, lead_html, body, desc, crumb, article=None, noindex=False):
    s = open(TEMPLATE, encoding="utf-8").read()
    url = "https://carstats.ie" + path
    s = re.sub(r"<title>.*?</title>", f"<title>{escape(title)}</title>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(desc) + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(title) + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    items = [{"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": "https://carstats.ie/"},
             {"@type": "ListItem", "position": 2, "name": "Reports", "item": "https://carstats.ie/reports/"}]
    if article:
        items.append({"@type": "ListItem", "position": 3, "name": h1, "item": url})
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    if article:
        art = {"@context": "https://schema.org", "@type": "Article", "headline": h1, "description": desc, "datePublished": article,
               "dateModified": article, "author": {"@type": "Organization", "name": "CarStats.ie"}, "publisher": {"@type": "Organization", "name": "YeS Analytics"},
               "mainEntityOfPage": url}
        s = s.replace("</head>", '<script type="application/ld+json">' + json.dumps(art) + "</script>\n</head>", 1)
    if noindex:
        s = s.replace("<head>", '<head>\n<meta name="robots" content="noindex">', 1)
    s = s.replace("</style>", PAGE_CSS + sf.CSS + CSS + "</style>", 1)
    s = re.sub(r'<div class="breadcrumb">.*?</div>', f'<div class="breadcrumb">{crumb}</div>', s, count=1, flags=re.S)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)', lambda m: m.group(1) + escape(h1) + m.group(2) + lead_html + m.group(3), s, count=1, flags=re.S)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', '', s)
    start = s.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s.index('<section class="feedback-section">')
    s = s[:start] + f'<div class="cv-wrap rp-wrap">{body}</div>' + "\n\n  " + s[end:]
    s = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>", "", s, count=1, flags=re.S)
    out = os.path.join(BASE, path.strip("/"), "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\n").write(s)


def main():
    from build_makes import slugify
    ctx = {"new": load("new_cars.json"), "used": load("used_cars.json"), "el": load("electric.json"), "com": load("commercial.json"),
           "mod": load("models.json"), "lic": load("licensing.json")}
    ctx["makes"] = [json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(DATA, "makes", "*.json")))]
    ctx["slugs"] = {d["name"]: os.path.basename(f)[:-5] for d, f in zip(ctx["makes"], sorted(glob.glob(os.path.join(DATA, "makes", "*.json"))))}
    ctx["counties"] = [json.load(open(f, encoding="utf-8")) for f in sorted(glob.glob(os.path.join(DATA, "counties", "*.json")))]
    ctx["cslugs"] = {d["name"]: os.path.basename(f)[:-5] for d, f in zip(ctx["counties"], sorted(glob.glob(os.path.join(DATA, "counties", "*.json"))))}
    months = [r[0] for r in ctx["new"]["monthly"] if r[0] >= FIRST]
    index = []
    for k, ym in enumerate(months):
        name, lead, body, kp = build_month(ym, ctx)
        y, m = int(ym[:4]), int(ym[5:])
        prev_l = f'<a href="/reports/{months[k - 1]}/">← {MONTHS[int(months[k - 1][5:]) - 1]} {months[k - 1][:4]}</a>' if k else "<span></span>"
        next_l = f'<a href="/reports/{months[k + 1]}/">{MONTHS[int(months[k + 1][5:]) - 1]} {months[k + 1][:4]} →</a>' if k + 1 < len(months) else "<span></span>"
        nav = f'<div class="rp-nav">{prev_l}<a href="/reports/">All reports</a>{next_l}</div>'
        src = ('<p class="rp-src">Sources: SIMI registration statistics (new cars, used imports, vans, trucks and buses) and the CSO '
               '(car models, motorcycles and tractors, vehicles licensed for the first time). Figures for the latest months can be revised slightly '
               'when the sources update. Registrations include cars registered by dealers before they are sold: '
               'see <a href="/about-the-data/">about the data</a>. '
               + sf.cite_line(f"Ireland's car market in {name}", f"https://carstats.ie/reports/{ym}/", y))
        pub = f"{y + (m == 12)}-{(m % 12) + 1:02d}-10"
        page(f"/reports/{ym}/", f"Irish Car Market, {name}: Sales, Electric Share, Top Models | CarStats.ie",
             f"Ireland's car market in {name}", escape(lead), nav + body + src + nav, lead,
             f'<a href="/">CarStats.ie</a> / <a href="/reports/">Reports</a> / {name}', article=pub)
        index.append((ym, name, kp))
    import build_annual
    years = build_annual.build_all(ctx, page)
    ann = ("<h2 class=\"rp-h\">Annual reports</h2><ul class=\"rp-index\">" + "".join(
        f'<li><a href="/reports/{y}/">{y}: the year in review<span>{sf.fmt(kp["n"])} new cars, {sf.fmt(kp["u"])} used imports, {kp["ev"]:.1f}% electric</span></a></li>'
        for y, h1, kp in years) + "</ul><h2 class=\"rp-h\">Monthly reports</h2>") if years else ""
    lst = "".join(f'<li><a href="/reports/{ym}/">{name}<span>{sf.fmt(kp["n"])} new cars, {sf.fmt(kp["u"])} used imports, {kp["ev"]:.1f}% electric</span></a></li>'
                  for ym, name, kp in reversed(index))
    latest = index[-1]
    page("/reports/", "Monthly Irish Car Market Reports | CarStats.ie", "Monthly market reports",
         "The Irish car market year by year and month by month: new cars, used imports, electric share, top makes and models.",
         f'{ann}<ul class="rp-index">{lst}</ul>',
         f"Monthly reports on the Irish car market. Latest: {latest[1]}, {sf.fmt(latest[2]['n'])} new cars and {latest[2]['ev']:.1f}% electric.",
         '<a href="/">CarStats.ie</a> / Reports')
    print("built", len(index), "monthly reports,", len(years), "annual reports and /reports/, latest", latest[1])


if __name__ == "__main__":
    main()
