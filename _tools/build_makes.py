"""
CarStats.ie | Make pages: /make/ and /make/<slug>/

One page per car make with new registrations and used imports: totals by
year and month, engine mix, market share and rank, top models and top
counties (models and counties come from the detailed archive, which ends in
September 2026). /make/ lists every make with its year-to-date figures.

Every page carries its key figures in the HTML (summary, KPI cards, tables);
the charts are drawn by /site-assets/js/make-page.js from a small JSON file
per make in /site-assets/data/makes/.

Usage (from the repo root):
    python _tools/build_makes.py <dir with the CSVs from export_site_data.py>
"""

import os
import re
import csv
import sys
import json
import hashlib
from html import escape
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_commercial import ENGINES, group_engine, PAGE_CSS  # noqa: E402
import static_figures as sf
import page_extras as px  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(BASE, "_tools", "page_template.html")
OUT_DIR = os.path.join(BASE, "make")
DATA_DIR = os.path.join(BASE, "site-assets", "data", "makes")
SITE = "https://carstats.ie"
SEGS = ("new", "used")
SEG_LABEL = {"new": "New cars", "used": "Used imports"}
MIN_RECENT = 50           # registrations over the last three years (new + used) to get a page
SKIP_MAKES = {"UNKNOWN", "PRIVATE IMPORT", "OTHER", "OTHERS"}
EV = ENGINES.index("Electric") + 1

MAKE_CSS = """
  .mk-intro { font-size: 15px; line-height: 1.6; color: #c9d1d9; max-width: 900px; margin: 0 0 16px; }
  .mk-chip { width: 27px; height: 18px; border-radius: 4px; vertical-align: middle; margin-right: 8px; flex: none; }
  .mk-name { display: inline-flex; align-items: center; }
  .page-heading h1 .mk-logo { width: 54px; height: 36px; border-radius: 8px; vertical-align: middle; margin: -4px 14px 0 0; }
  .mk-others { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
  .mk-others a { display: inline-flex; align-items: center; font-size: 13px; padding: 5px 11px; border: 1px solid #2a2f38; border-radius: 8px; color: #c9d1d9; text-decoration: none; background: #0f1419; }
  .mk-others a:hover { border-color: #2F6FED; color: #fff; }
  .mk-badge { display: inline-block; font-size: 11px; font-weight: 500; padding: 1px 7px; border-radius: 4px; background: rgba(210,153,34,.15); color: #d29922; margin-left: 6px; vertical-align: 1px; }
  .mk-back { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; padding: 6px 12px; margin: 2px 0 14px; border: 1px solid #2a2f38; border-radius: 8px; background: #161b22; color: #c9d1d9; text-decoration: none; }
  .mk-back:hover { border-color: #2F6FED; color: #fff; }
  .mk-nav { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 2px 0 14px; }
  .mk-nav a, .mk-nav select { font: inherit; font-size: 13px; height: 32px; padding: 0 12px; border: 1px solid #2a2f38; border-radius: 8px; background: #161b22; color: #c9d1d9; }
  .mk-nav a { display: inline-flex; align-items: center; color: #4f8cff; text-decoration: none; }
  .mk-nav a:hover, .mk-nav select:hover { border-color: #2F6FED; color: #fff; }
  .mk-nav select { cursor: pointer; padding-right: 8px; }
  .mk-empty { color: #8b949e; font-size: 14px; padding: 24px 0; }
  .cv-table.mk-all th, .cv-table.mk-all td { white-space: nowrap; }
  .mk-scroll { overflow-x: auto; }
  @media (max-width: 600px) {
    .cv-table.mk-all th:nth-child(n+6), .cv-table.mk-all td:nth-child(n+6) { display: none; }
    .cv-table.mk-all th, .cv-table.mk-all td { padding: 4px 3px; font-size: 12px; }
  }
  .cv-table.mk-years th:nth-child(2), .cv-table.mk-years td:nth-child(2) { text-align: right; }
  .cv-table.mk-years td:first-child { color: #c9d1d9; width: auto; }
"""


def slugify(name):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower().replace("&", " and ")).strip("-")
    return s or "make"


def rows(src, name):
    return list(csv.DictReader(open(os.path.join(src, name), encoding="utf-8")))


def ordinal(n):
    return f"{n}{'th' if 11 <= n % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def load(src):
    """make -> seg -> {monthly, models, model_through, counties}; plus market monthly per seg."""
    makes = defaultdict(lambda: {s: {"monthly": {}, "models": defaultdict(dict), "counties": defaultdict(dict)} for s in SEGS})
    names = {}
    market = {s: defaultdict(lambda: [0] * len(ENGINES)) for s in SEGS}
    through = {}
    for seg in SEGS:
        for r in rows(src, f"{seg}_make_monthly.csv"):
            key = r["make"].strip().upper()
            names.setdefault(key, r["make"].strip())
            ym = r["date"][:7]
            m = makes[key][seg]["monthly"].setdefault(ym, [0] * len(ENGINES))
            i = ENGINES.index(group_engine(r["engine_type"]))
            n = int(r["registrations"])
            m[i] += n
            market[seg][ym][i] += n
        for r in rows(src, f"{seg}_make_model_year.csv"):
            mod = makes[r["make"]][seg]["models"][r["year"]].setdefault(r["model"], [0] * len(ENGINES))
            mod[ENGINES.index(group_engine(r["engine_type"]))] += int(r["registrations"])
            through[seg] = r["data_through"][:7]
        for r in rows(src, f"{seg}_make_county_year.csv"):
            c = makes[r["make"]][seg]["counties"][r["year"]]
            c[r["county"]] = c.get(r["county"], 0) + int(r["registrations"])
    return makes, names, market, through


def seg_payload(d, archive_through):
    monthly = [[ym] + v for ym, v in sorted(d["monthly"].items())]
    models = {y: sorted(([k] + v for k, v in it.items()), key=lambda r: -sum(r[1:]))[:10] for y, it in d["models"].items()}
    counties = {y: sorted(([k, v] for k, v in it.items()), key=lambda r: -r[1]) for y, it in d["counties"].items()}
    return {"monthly": monthly, "models": models, "counties": counties, "archive_through": archive_through}


def year_stats(makes, market, seg, year, last_m):
    """Rank and share of every make for one year to last_m."""
    tot = {}
    for k, v in makes.items():
        tot[k] = sum(sum(r) for ym, r in v[seg]["monthly"].items() if ym[:4] == str(year) and int(ym[5:]) <= last_m)
    order = sorted((k for k in tot if tot[k] > 0), key=lambda k: -tot[k])
    all_ = sum(tot.values()) or 1
    return {k: (i + 1, tot[k] / all_ * 100, tot[k]) for i, k in enumerate(order)}


def kpi_html(cards):
    out = []
    for label, value, note, d in cards:
        if d is None:
            dd = f'<div class="d">{note}</div>'
        else:
            dd = f'<div class="d {"up" if d >= 0 else "down"}">{"▲" if d >= 0 else "▼"} {abs(d):.1f}% {note}</div>'
        out.append(f'<div class="cv-kpi"><div class="l">{label}</div><div class="v">{value}</div>{dd}</div>')
    return "".join(out)


def page_head(s, title, desc, url, crumbs):
    s = re.sub(r"<title>.*?</title>", f"<title>{escape(title, quote=False)}</title>", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(desc) + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(title) + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', lambda m: m.group(1) + url + m.group(2), s, count=1)
    items = [{"@type": "ListItem", "position": i + 1, "name": n, "item": SITE + h} for i, (n, h) in enumerate(crumbs)]
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": items}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    trail = " / ".join(f'<a href="{h}">{escape(n)}</a>' for n, h in crumbs[:-1]) + " / " + escape(crumbs[-1][0])
    s = re.sub(r'<div class="breadcrumb">.*?</div>', lambda m: f'<div class="breadcrumb">{trail}</div>', s, count=1, flags=re.S)
    s = s.replace("</style>", PAGE_CSS + sf.CSS + MAKE_CSS + "</style>", 1)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', "", s)
    s = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>", "", s, count=1, flags=re.S)
    return s


def set_heading(s, h1, lead, logo=""):
    return re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)',
                  lambda m: m.group(1) + logo + escape(h1) + m.group(2) + lead + m.group(3), s, count=1, flags=re.S)


LOGO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "site-assets", "img", "makes")


def logo(slug, cls, w, h):
    """Brand logo chip from site-assets/img/makes (see _tools/import_logos.py), or "" when there is none."""
    if not os.path.exists(os.path.join(LOGO_DIR, slug + ".webp")):
        return ""
    return f'<img class="{cls}" src="/site-assets/img/makes/{slug}.webp" width="{w}" height="{h}" alt="" loading="lazy">'


def set_body(s, body):
    start = s.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s.index('<section class="feedback-section">')
    return s[:start] + body + "\n\n  " + s[end:]


def main():
    src = sys.argv[1]
    market_ev, com_for, cso_for = px.market_ev(src), px.commercial_lookup(), px.cso_models_lookup()
    makes, names, market, through = load(src)
    latest = max(ym for seg in SEGS for ym in market[seg])
    year, last_m = int(latest[:4]), int(latest[5:])
    period = sf.period_short(year, last_m)
    words = sf.period_words(year, last_m)

    # which makes get a page
    recent = {k: sum(sum(r) for seg in SEGS for ym, r in v[seg]["monthly"].items() if int(ym[:4]) >= year - 2)
              for k, v in makes.items() if k in names and k not in SKIP_MAKES}
    keep = sorted((k for k, n in recent.items() if n >= MIN_RECENT), key=lambda k: -recent[k])
    slugs = {k: slugify(names[k]) for k in keep}
    stats = {seg: year_stats({k: makes[k] for k in keep}, market, seg, year, last_m) for seg in SEGS}
    stats_prev = {seg: year_stats({k: makes[k] for k in keep}, market, seg, year - 1, last_m) for seg in SEGS}

    os.makedirs(DATA_DIR, exist_ok=True)
    tpl = open(TEMPLATE, encoding="utf-8").read()
    def nav(me):
        opts = "".join(f'<option value="/make/{slugs[k]}/"{" selected" if k == me else ""}>{escape(sf.nice(names[k]))}</option>' for k in sorted(keep, key=lambda k: sf.nice(names[k]).lower()))
        return ('<nav class="mk-nav" aria-label="Makes"><a href="/make/">← All makes</a>'
                f'<select aria-label="Switch make" onchange="location.href=this.value">{opts}</select></nav>')

    def others(me):
        return "".join(f'<a href="/make/{slugs[k]}/">{logo(slugs[k], "mk-chip", 27, 18)}{escape(sf.nice(names[k]))}</a>' for k in keep if k != me)
    index_rows = []
    idx_mon = {}

    for k in keep:
        name, slug = sf.nice(names[k]), slugs[k]
        payload = {"name": name, "latest_month": latest, "engines": ENGINES,
                   "labels": {"share": "Market share", "rank_of": "of all makes"},
                   "lists": [{"key": "models", "sub": "by engine type", "share_label": "of the make"},
                             {"key": "counties", "sub": "share of the make in Ireland", "share_of": "self", "n": 12}],
                   "segs": {seg: seg_payload(makes[k][seg], through.get(seg)) for seg in SEGS if makes[k][seg]["monthly"]}}
        # ranks for KPIs: per seg, per year to the same month
        payload["ranks"] = {}
        for seg in payload["segs"]:
            payload["ranks"][seg] = {}
            for y in sorted({ym[:4] for ym in makes[k][seg]["monthly"]}):
                lm = last_m if int(y) == year else 12
                st = year_stats({kk: makes[kk] for kk in keep}, market, seg, int(y), lm)
                if k in st:
                    payload["ranks"][seg][y] = [st[k][0], round(st[k][1], 2)]
        payload["market"] = market_ev
        payload["commercial"] = com_for("Make", names[k])
        payload["cso_models"] = cso_for(sf.nice(names[k]))
        blob = json.dumps(payload, separators=(",", ":"))
        with open(os.path.join(DATA_DIR, f"{slug}.json"), "w", encoding="utf-8") as f:
            f.write(blob)
        ver = hashlib.md5(blob.encode()).hexdigest()[:8]

        # static figures, default view: new cars if the make sells new cars this year, else used imports
        fig = {}
        for seg in payload["segs"]:
            mon = payload["segs"][seg]["monthly"]
            if any(r[0][:4] == str(year) for r in mon):
                fig[seg] = sf.facts(mon, ENGINES, year, last_m)
        default = "new" if "new" in fig and fig["new"]["cur"] > 0 else ("used" if "used" in fig else next(iter(payload["segs"])))

        sentences = []
        if "new" in fig and fig["new"]["cur"]:
            f = fig["new"]
            s1 = f"{words[0].upper() + words[1:]}, {sf.fmt(f['cur'])} new {name} cars were registered in Ireland"
            if f["change"] is not None:
                s1 += f", {abs(f['change']):.1f}% {'more' if f['change'] >= 0 else 'fewer'} than in the same months of {year - 1}"
            sentences.append(s1 + ".")
            if k in stats["new"]:
                r, sh, _ = stats["new"][k]
                sentences.append(f"{name} ranked {ordinal(r)} among new car makes with a {sh:.1f}% market share.")
            sentences.append(f"Electric vehicles made up {f['ev_share']:.1f}% of new {name} registrations.")
        if "used" in fig and fig["used"]["cur"]:
            f = fig["used"]
            s2 = f"In the same period, {sf.fmt(f['cur'])} used {name} cars were imported and registered"
            if k in stats["used"]:
                s2 += f", {ordinal(stats['used'][k][0])} among used import makes"
            sentences.append(s2 + ".")
        mods = payload["segs"].get("new", {}).get("models", {})
        ay = str(year) if str(year) in mods else (max(mods) if mods else None)
        at = payload["segs"].get("new", {}).get("archive_through")
        # CSO monthly models (to the latest CSO month) replace the SIMI archive where they exist
        cf, clat = payload["cso_models"].get("fuel", {}), payload["cso_models"].get("latest")
        if str(year) in cf and cf[str(year)]:
            ay, at, src_word = str(year), clat, "licensed"
            pre = re.compile("^" + re.escape(name) + " ", re.I)
            mods = {ay: [[pre.sub("", r[0])] + r[1:] for r in cf[ay]]}
        else:
            src_word = "registered"
        if ay and mods.get(ay):
            mlast = int(at[5:7]) if at and int(at[:4]) == int(ay) else 12
            top = mods[ay][0]
            sentences.append(f"The most {src_word} new {name} model {sf.period_words(int(ay), mlast)} was the "
                             f"{escape(sf.nice(top[0]))} ({sf.fmt(sf.total_row(top))}).")
        summary = " ".join(sentences) or f"Registrations of {name} cars in Ireland, new and imported."

        # tables: by year (last 10), top models (archive)
        def yearly(seg):
            out = {}
            for r in payload["segs"].get(seg, {}).get("monthly", []):
                y = int(r[0][:4])
                acc = out.setdefault(y, [0, 0])
                acc[0] += sf.total_row(r)
                acc[1] += r[EV]
            return out
        yn, yu = yearly("new"), yearly("used")
        ys = sorted(set(yn) | set(yu))[-10:][::-1]
        trs = "".join(
            f"<tr><td>{y}{' YTD' if y == year and last_m != 12 else ''}</td><td>{sf.fmt(yn.get(y, [0])[0])}</td>"
            f"<td>{sf.pct(yn.get(y, [0, 0])[1], yn.get(y, [0])[0]):.1f}%</td><td>{sf.fmt(yu.get(y, [0])[0])}</td></tr>" for y in ys)
        t_years = ('<div><h3>Registrations by year</h3><table class="cv-table mk-years"><thead><tr><th>Year</th><th>New cars</th>'
                   f'<th>Electric, new</th><th>Used imports</th></tr></thead><tbody>{trs}</tbody></table></div>')
        tables = [t_years]
        if ay and mods.get(ay):
            mlast = int(at[5:7]) if at and int(at[:4]) == int(ay) else 12
            m_total = sum(sf.total_row(r) for r in payload["segs"]["new"]["monthly"]
                          if r[0][:4] == ay and int(r[0][5:7]) <= mlast)
            tables.append(sf.table(f"Top new {name} models, {sf.period_short(int(ay), mlast)}", mods[ay], m_total, 10, EV))
        figures = sf.card(f"{name} in numbers", summary, tables)

        # KPI cards for the default view
        f = fig.get(default)
        if f:
            r = stats[default].get(k)
            kp = kpi_html([
                (f"{SEG_LABEL[default]} YTD" if last_m != 12 else f"{SEG_LABEL[default]} {year}", sf.fmt(f["cur"]),
                 f"vs same months {year - 1}", f["change"]),
                ("Market share", f"{r[1]:.1f}%" if r else "–", f"{ordinal(r[0])} of all makes" if r else "", None),
                ("Electric share", f"{f['ev_share']:.1f}%", period, None),
                ("Latest month", sf.fmt(f["latest"]), f"{sf.SHORT[int(f['latest_ym'][5:7]) - 1]} {f['latest_ym'][:4]}", None),
            ])
        else:
            kp = ""

        segbtn = "".join(f'<button role="tab" data-seg="{s_}"{" class=\"on\"" if s_ == default else ""}>{SEG_LABEL[s_]}</button>'
                         for s_ in SEGS if s_ in payload["segs"])
        body = f"""<div class="cv-wrap" id="dashboard">
    {nav(k)}
    <p class="mk-intro">{sentences[0] if sentences else summary}</p>
    <div class="cv-bar">
      <div class="cv-seg" id="cv-seg" role="tablist" aria-label="Data set">{segbtn}</div>
      <select id="cv-year" aria-label="Year"></select>
      <div class="cv-note">Data current through {sf.SHORT[last_m - 1]} {year}</div>
    </div>
    <div class="cv-kpis" id="cv-kpis">{kp}</div>
    <div class="cv-grid">
      <div class="cv-card wide"><h2>Registrations by year</h2><p class="sub" id="sub-years"></p><div class="cv-mini-legend"></div><div class="cv-chart" id="ch-years"></div></div>
      <div class="cv-card wide"><h2>Registrations by month</h2><p class="sub" id="sub-month"></p><div class="cv-mini-legend" id="lg-month"></div><div class="cv-chart" id="ch-month"></div></div>
      <div class="cv-card" id="card-l1"><h2>Top 10 models <span class="mk-badge" id="badge-l1" hidden></span></h2><p class="sub" id="sub-l1"></p><div class="cv-mini-legend"></div><div class="cv-chart" id="ch-l1"></div></div>
      <div class="cv-card" id="card-l2"><h2>Top 12 counties <span class="mk-badge" id="badge-l2" hidden></span></h2><p class="sub" id="sub-l2"></p><div class="cv-chart" id="ch-l2"></div></div>
      {px.CARDS.strip()}
      {figures}
      <div class="cv-card wide"><h2>Other makes</h2><p class="sub"><a href="/make/" style="color:#4f8cff">← Back to all makes</a></p><div class="mk-others">{others(k)}</div><div style="height:10px"></div></div>
    </div>
  </div>"""
        title = f"{name} Sales in Ireland: New Car Registrations and Imports by Model | CarStats.ie"
        desc = (sf.meta_lead(fig["new"], f"new {name} cars", "were registered in Ireland") if "new" in fig and fig["new"]["cur"]
                else f"Used {name} cars imported into Ireland.") + f" {name} sales by year and month, models, electric share and counties."
        url = f"{SITE}/make/{slug}/"
        s = page_head(tpl, title, desc, url, [("CarStats.ie", "/"), ("Makes", "/make/"), (name, f"/make/{slug}/")])
        s = set_heading(s, f"{name} sales in Ireland",
                        f"New {escape(name)} cars registered and used {escape(name)} cars imported into Ireland, updated every month.",
                        logo(slug, "mk-logo", 54, 36))
        s = set_body(s, body)
        s = s.replace("</body>", f'<script src="/site-assets/js/echarts-5.5.1.min.js"></script>\n'
                                 f'<script>window.MAKE_DATA = "/site-assets/data/makes/{slug}.json?v={ver}"; window.MAKE_DEFAULT = "{default}";</script>\n'
                                 f'<script src="/site-assets/js/make-page.js?v=__JSV__"></script>\n</body>', 1)
        os.makedirs(os.path.join(OUT_DIR, slug), exist_ok=True)
        open(os.path.join(OUT_DIR, slug, "index.html"), "w", encoding="utf-8", newline="\n").write(s)

        fn, fu = fig.get("new"), fig.get("used")
        index_rows.append((k, name, slug, fn, fu))
        idx_mon[k] = (payload["segs"].get("new", {}).get("monthly", []), payload["segs"].get("used", {}).get("monthly", []))

    # /make/ index, sorted by new cars this year, then used imports
    index_rows.sort(key=lambda r: (-(r[3]["cur"] if r[3] else 0), -(r[4]["cur"] if r[4] else 0)))
    trs = []
    for i, (k, name, slug, fn, fu) in enumerate(index_rows, 1):
        rn = stats["new"].get(k)
        ch = sf.chg(fn["change"]) if fn and fn["change"] is not None and fn["prev"] >= 20 else "–"
        trs.append(f'<tr><td>{i}</td><td><a class="mk-name" href="/make/{slug}/">{logo(slug, "mk-chip", 27, 18)}{escape(name)}</a></td>'
                   f'<td>{sf.fmt(fn["cur"]) if fn else "0"}</td><td>{ch}</td><td>{f"{rn[1]:.1f}%" if rn else "–"}</td>'
                   f'<td>{f"{fn["ev_share"]:.1f}%" if fn and fn["cur"] else "–"}</td><td>{sf.fmt(fu["cur"]) if fu else "0"}</td></tr>')
    idx_json = sf.index_years_json([(name, slug, idx_mon[k][0], idx_mon[k][1], bool(logo(slug, '', 1, 1))) for k, name, slug, fn, fu in index_rows],
                                   year, last_m, "/make/", min_prev=20, logos=True, ev_col=EV)
    table = (f'<div class="mk-scroll"><table class="cv-table mk-all"><thead><tr><th>#</th><th>Make</th><th>New cars</th>'
             f'<th>Change</th><th>Share</th><th>Electric</th><th>Used imports</th></tr></thead><tbody>{"".join(trs)}</tbody></table></div>')
    # short lead (one line); the columns are named in the table itself, the long version stays in the meta description
    lead_txt = f"{len(index_rows)} car makes registered in Ireland {words}. Pick a make for its models, counties and monthly trend."
    body = f"""<div class="cv-wrap" id="dashboard">
    <div class="cv-card wide"><h2>All makes, <span id="idx-period">{period}</span></h2><p class="sub">Sorted by new car registrations: click a column heading to sort by it. Change is shown where the make had at least 20 registrations a year earlier.</p>{table}{idx_json}<div style="height:8px"></div></div>
  </div>"""
    s = page_head(tpl, "Best-Selling Car Brands in Ireland: Sales by Make | CarStats.ie",
                  f"New car registrations and used imports in Ireland by make, {words}: market share, change on {year - 1} and electric share.",
                  f"{SITE}/make/", [("CarStats.ie", "/"), ("Makes", "/make/")])
    s = set_heading(s, "Best-selling car brands in Ireland", escape(lead_txt))
    s = set_body(s, body)
    open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8", newline="\n").write(s)

    # cache-bust the shared script by its content
    js = os.path.join(BASE, "site-assets", "js", "make-page.js")
    jsv = hashlib.md5(open(js, "rb").read()).hexdigest()[:8]
    for k in keep:
        p = os.path.join(OUT_DIR, slugs[k], "index.html")
        t = open(p, encoding="utf-8").read().replace("__JSV__", jsv)
        open(p, "w", encoding="utf-8", newline="\n").write(t)
    # drop pages of makes that no longer qualify
    for d in os.listdir(OUT_DIR):
        if os.path.isdir(os.path.join(OUT_DIR, d)) and d not in slugs.values():
            for f in os.listdir(os.path.join(OUT_DIR, d)):
                os.remove(os.path.join(OUT_DIR, d, f))
            os.rmdir(os.path.join(OUT_DIR, d))
    for f in os.listdir(DATA_DIR):
        if f[:-5] not in slugs.values():
            os.remove(os.path.join(DATA_DIR, f))
    print(f"built {len(keep)} make pages and /make/")


if __name__ == "__main__":
    main()
