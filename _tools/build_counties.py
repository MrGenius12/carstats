"""
CarStats.ie | County pages: /county/ and /county/<slug>/

One page per county with new registrations and used imports: totals by year
and month, engine mix, share of Ireland and rank among the 26 counties, top
makes and top models (makes and models come from the detailed archive, which
ends in September 2026). /county/ lists every county.

Charts are drawn by the shared /site-assets/js/make-page.js from one JSON
file per county in /site-assets/data/counties/.

Usage (from the repo root, after build_makes.py):
    python _tools/build_counties.py <dir with the CSVs from export_site_data.py>
"""

import os
import sys
import json
import hashlib
from html import escape
from collections import defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_commercial import ENGINES, group_engine  # noqa: E402
from build_makes import (TEMPLATE, SITE, SEGS, SEG_LABEL, EV, slugify, rows, ordinal,  # noqa: E402
                         kpi_html, page_head, set_heading, set_body)
import static_figures as sf
import page_extras as px  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(BASE, "county")
DATA_DIR = os.path.join(BASE, "site-assets", "data", "counties")
MAKE_DIR = os.path.join(BASE, "make")
# Census 2022 population (CSO), cities included in their counties
POP = dict(Carlow=61968, Cavan=81704, Clare=127938, Cork=584156, Donegal=167084, Dublin=1458154, Galway=277737, Kerry=156458,
           Kildare=247774, Kilkenny=104160, Laois=91877, Leitrim=35199, Limerick=209536, Longford=46751, Louth=139703, Mayo=137970,
           Meath=220826, Monaghan=65288, Offaly=83150, Roscommon=70259, Sligo=70198, Tipperary=167895, Waterford=127363,
           Westmeath=96221, Wexford=163919, Wicklow=155851)
POP_TOTAL = sum(POP.values())


def norm(c):
    return " ".join(w.capitalize() for w in c.strip().split())


def load(src):
    counties = defaultdict(lambda: {s: {"monthly": {}, "makes": defaultdict(dict), "models": defaultdict(dict)} for s in SEGS})
    through = {}
    for seg in SEGS:
        for r in rows(src, f"{seg}_county_monthly.csv"):
            c = norm(r["county"])
            m = counties[c][seg]["monthly"].setdefault(r["date"][:7], [0] * len(ENGINES))
            m[ENGINES.index(group_engine(r["engine_type"]))] += int(r["registrations"])
        for r in rows(src, f"{seg}_make_county_year.csv"):
            d = counties[norm(r["county"])][seg]["makes"][r["year"]]
            mk = sf.nice(r["make"])
            d[mk] = d.get(mk, 0) + int(r["registrations"])
        for r in rows(src, f"{seg}_county_model_year.csv"):
            d = counties[norm(r["county"])][seg]["models"][r["year"]]
            d[r["model"]] = d.get(r["model"], 0) + int(r["registrations"])
        for r in rows(src, f"{seg}_make_model_year.csv"):
            through[seg] = r["data_through"][:7]
    return counties, through


def year_rank(counties, seg, year, last_m):
    tot = {c: sum(sum(v) for ym, v in d[seg]["monthly"].items() if ym[:4] == str(year) and int(ym[5:]) <= last_m)
           for c, d in counties.items()}
    order = sorted((c for c in tot if tot[c] > 0), key=lambda c: -tot[c])
    all_ = sum(tot.values()) or 1
    return {c: (i + 1, tot[c] / all_ * 100) for i, c in enumerate(order)}


def main():
    src = sys.argv[1]
    market_ev, com_for = px.market_ev(src), px.commercial_lookup()
    counties, through = load(src)
    # keep the 26 counties: those with registrations in the latest year
    latest = max(ym for d in counties.values() for seg in SEGS for ym in d[seg]["monthly"])
    year, last_m = int(latest[:4]), int(latest[5:])
    keep = sorted(c for c, d in counties.items()
                  if sum(sum(v) for seg in SEGS for ym, v in d[seg]["monthly"].items() if int(ym[:4]) >= year - 1) > 0
                  and c.lower() not in ("unknown", "other", ""))
    slugs = {c: slugify(c) for c in keep}
    words, period = sf.period_words(year, last_m), sf.period_short(year, last_m)
    rank = {seg: year_rank({c: counties[c] for c in keep}, seg, year, last_m) for seg in SEGS}
    os.makedirs(DATA_DIR, exist_ok=True)
    tpl = open(TEMPLATE, encoding="utf-8").read()
    # Ireland as a whole (sum of the counties), to compare each county with
    nat = {}
    for seg in SEGS:
        acc = {}
        for c in keep:
            for ym, v in counties[c][seg]["monthly"].items():
                row = acc.setdefault(ym, [0] * len(v))
                for i, x in enumerate(v):
                    row[i] += x
        rows = [[ym] + v for ym, v in sorted(acc.items())]
        if any(r[0][:4] == str(year) for r in rows):
            nat[seg] = sf.facts(rows, ENGINES, year, last_m)
    sign = lambda v: "–" if v is None else (f"+{v:.1f}%" if v >= 0 else f"−{abs(v):.1f}%")
    imp_share = lambda n, u: (u["cur"] / (n["cur"] + u["cur"]) * 100) if n and u and (n["cur"] + u["cur"]) else None

    def nav(me):
        opts = "".join(f'<option value="/county/{slugs[c]}/"{" selected" if c == me else ""}>{escape(c)}</option>' for c in keep)
        return ('<nav class="mk-nav" aria-label="Counties"><a href="/county/">← All counties</a>'
                f'<select aria-label="Switch county" onchange="location.href=this.value">{opts}</select></nav>')

    def make_link(name):
        slug = slugify(name)
        return f"/make/{slug}/" if os.path.isdir(os.path.join(MAKE_DIR, slug)) else None

    index_rows = []
    idx_mon = {}
    for c in keep:
        slug, d = slugs[c], counties[c]
        segs = {}
        for seg in SEGS:
            if not d[seg]["monthly"]:
                continue
            segs[seg] = {
                "monthly": [[ym] + v for ym, v in sorted(d[seg]["monthly"].items())],
                "makes": {y: sorted(([k, n] for k, n in it.items()), key=lambda r: -r[1])[:10] for y, it in d[seg]["makes"].items()},
                "models": {y: sorted(([k, n] for k, n in it.items()), key=lambda r: -r[1])[:10] for y, it in d[seg]["models"].items()},
                "archive_through": through.get(seg),
            }
        ranks = {}
        for seg in segs:
            ranks[seg] = {}
            for y in sorted({r[0][:4] for r in segs[seg]["monthly"]}):
                st = year_rank({cc: counties[cc] for cc in keep}, seg, int(y), last_m if int(y) == year else 12)
                if c in st:
                    ranks[seg][y] = [st[c][0], round(st[c][1], 2)]
        payload = {"name": c, "latest_month": latest, "engines": ENGINES, "segs": segs, "ranks": ranks,
                   "labels": {"share": "Share of Ireland", "rank_of": f"of {len(keep)} counties"},
                   "lists": [{"key": "makes", "sub": "share of the county", "share_label": "of the county"},
                             {"key": "models", "sub": "share of the county", "share_label": "of the county"}]}
        payload["market"] = market_ev
        payload["commercial"] = com_for("County", c)
        blob = json.dumps(payload, separators=(",", ":"))
        open(os.path.join(DATA_DIR, f"{slug}.json"), "w", encoding="utf-8").write(blob)
        ver = hashlib.md5(blob.encode()).hexdigest()[:8]

        fig = {seg: sf.facts(segs[seg]["monthly"], ENGINES, year, last_m) for seg in segs
               if any(r[0][:4] == str(year) for r in segs[seg]["monthly"])}
        default = "new" if "new" in fig and fig["new"]["cur"] else "used"

        sentences = []
        if "new" in fig:
            f = fig["new"]
            s1 = f"{words[0].upper() + words[1:]}, {sf.fmt(f['cur'])} new cars were registered in County {c}"
            if f["change"] is not None:
                s1 += f", {abs(f['change']):.1f}% {'more' if f['change'] >= 0 else 'fewer'} than in the same months of {year - 1}"
                if nat.get("new") and nat["new"]["change"] is not None:
                    s1 += f" (Ireland: {sign(nat['new']['change'])})"
            sentences.append(s1 + ".")
            if c in rank["new"]:
                r, sh = rank["new"][c]
                sentences.append(f"That is {sh:.1f}% of new cars in Ireland, {ordinal(r)} of {len(keep)} counties.")
            sentences.append(f"Electric vehicles made up {f['ev_share']:.1f}% of new registrations in {c}"
                             + (f", against {f['ev_share_prev']:.1f}% a year earlier." if f["ev_share_prev"] is not None else "."))
        if "used" in fig:
            f = fig["used"]
            s2 = f"In the same period, {sf.fmt(f['cur'])} used cars were imported and registered in {c}"
            if c in rank["used"]:
                s2 += f", {ordinal(rank['used'][c][0])} among counties"
            sentences.append(s2 + ".")
        mk = segs.get("new", {}).get("makes", {})
        ay = str(year) if str(year) in mk else (max(mk) if mk else None)
        if ay and mk[ay]:
            at = through.get("new")
            ml = int(at[5:7]) if at and at[:4] == ay else 12
            sentences.append(f"The most registered new make {sf.period_words(int(ay), ml)} was {escape(mk[ay][0][0])}"
                             + (f", followed by {escape(mk[ay][1][0])} and {escape(mk[ay][2][0])}." if len(mk[ay]) > 2 else "."))
        summary = " ".join(sentences)

        # tables: by year, top makes (archive)
        def yearly(seg):
            out = {}
            for r in segs.get(seg, {}).get("monthly", []):
                acc = out.setdefault(int(r[0][:4]), [0, 0])
                acc[0] += sf.total_row(r)
                acc[1] += r[EV]
            return out
        yn, yu = yearly("new"), yearly("used")
        ys = sorted(set(yn) | set(yu))[-10:][::-1]
        trs = "".join(
            f"<tr><td>{y}{' YTD' if y == year and last_m != 12 else ''}</td><td>{sf.fmt(yn.get(y, [0])[0])}</td>"
            f"<td>{sf.pct(yn.get(y, [0, 0])[1], yn.get(y, [0])[0]):.1f}%</td><td>{sf.fmt(yu.get(y, [0])[0])}</td></tr>" for y in ys)
        cmp_rows = []
        fn, fu, nn, nu = fig.get("new"), fig.get("used"), nat.get("new"), nat.get("used")
        if fn and nn:
            cmp_rows.append((f"New cars vs {year - 1}", sign(fn["change"]), sign(nn["change"])))
            if POP.get(c):
                cmp_rows.append(("New cars per 1,000 people", f"{fn['cur'] / POP[c] * 1000:.1f}", f"{nn['cur'] / POP_TOTAL * 1000:.1f}"))
            cmp_rows.append(("Electric share, new", f"{fn['ev_share']:.1f}%", f"{nn['ev_share']:.1f}%"))
        if fu and nu:
            cmp_rows.append((f"Used imports vs {year - 1}", sign(fu["change"]), sign(nu["change"])))
        ci, ni = imp_share(fn, fu), imp_share(nn, nu)
        if ci is not None and ni is not None:
            cmp_rows.append(("Used imports, share", f"{ci:.1f}%", f"{ni:.1f}%"))
        cmp_table = ""
        if cmp_rows:
            cmp_table = (f'<div><h3>{escape(c)} and Ireland, {period}</h3><table class="cv-table"><thead><tr><th></th>'
                         f'<th style="text-align:right">{escape(c)}</th><th style="text-align:right">Ireland</th></tr></thead><tbody>'
                         + "".join(f'<tr><td style="white-space:nowrap">{l}</td><td style="text-align:right">{a_}</td><td style="text-align:right">{b_}</td></tr>' for l, a_, b_ in cmp_rows) + "</tbody></table><p class=\"dt-note\" style=\"font-size:12px;color:#8b949e;margin:6px 0 0\">Per 1,000 people: Census 2022 population. Share: used imports out of all cars registered, new and used.</p></div>")
        tables = ([cmp_table] if cmp_table else []) + ['<div><h3>Registrations by year</h3><table class="cv-table mk-years"><thead><tr><th>Year</th><th>New cars</th>'
                  f'<th>Electric, new</th><th>Used imports</th></tr></thead><tbody>{trs}</tbody></table></div>']
        if ay and mk[ay]:
            at = through.get("new")
            ml = int(at[5:7]) if at and at[:4] == ay else 12
            tot = sum(n for _, n in counties[c]["new"]["makes"][ay].items())
            body = "".join(
                f'<tr><td>{i}</td><td>{("<a href=" + chr(34) + make_link(n) + chr(34) + ">" + escape(n) + "</a>") if make_link(n) else escape(n)}</td>'
                f'<td>{sf.fmt(v)}</td><td>{sf.pct(v, tot):.1f}%</td></tr>' for i, (n, v) in enumerate(mk[ay][:10], 1))
            tables.append(f'<div><h3>Top new car makes in {escape(c)}, {sf.period_short(int(ay), ml)}</h3><table class="cv-table">'
                          f'<thead><tr><th>#</th><th>Make</th><th>Registrations</th><th>Share</th></tr></thead><tbody>{body}</tbody></table></div>')
        figures = sf.card(f"County {c} in numbers", summary, tables)

        f = fig.get(default)
        kp = ""
        if f:
            r = rank[default].get(c)
            kp = kpi_html([
                (f"{SEG_LABEL[default]} YTD" if last_m != 12 else f"{SEG_LABEL[default]} {year}", sf.fmt(f["cur"]), f"vs same months {year - 1}", f["change"]),
                ("Share of Ireland", f"{r[1]:.1f}%" if r else "–", f"{ordinal(r[0])} of {len(keep)} counties" if r else "", None),
                ("Electric share", f"{f['ev_share']:.1f}%", period, None),
                ("Latest month", sf.fmt(f["latest"]), f"{sf.SHORT[int(f['latest_ym'][5:7]) - 1]} {f['latest_ym'][:4]}", None),
            ])
        segbtn = "".join(f'<button role="tab" data-seg="{s_}"{" class=\"on\"" if s_ == default else ""}>{SEG_LABEL[s_]}</button>'
                         for s_ in SEGS if s_ in segs)
        others = "".join(f'<a href="/county/{slugs[o]}/">{escape(o)}</a>' for o in keep if o != c)
        body = f"""<div class="cv-wrap" id="dashboard">
    {nav(c)}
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
      <div class="cv-card" id="card-l1"><h2>Top 10 makes <span class="mk-badge" id="badge-l1" hidden></span></h2><p class="sub" id="sub-l1"></p><div class="cv-chart" id="ch-l1"></div></div>
      <div class="cv-card" id="card-l2"><h2>Top 10 models <span class="mk-badge" id="badge-l2" hidden></span></h2><p class="sub" id="sub-l2"></p><div class="cv-chart" id="ch-l2"></div></div>
      {px.CARDS.strip()}
      {figures}
      <div class="cv-card wide"><h2>Other counties</h2><p class="sub"><a href="/county/" style="color:#4f8cff">← Back to all counties</a></p><div class="mk-others">{others}</div><div style="height:10px"></div></div>
    </div>
  </div>"""
        title = f"Car Registrations in County {c}: New and Imported | CarStats.ie"
        desc = (sf.meta_lead(fig["new"], "new cars", f"were registered in County {c}") if "new" in fig else f"Car registrations in County {c}.") \
            + " Trends by year and month, electric share, top makes and models."
        s = page_head(tpl, title, desc, f"{SITE}/county/{slug}/", [("CarStats.ie", "/"), ("Counties", "/county/"), (c, f"/county/{slug}/")])
        s = set_heading(s, f"Car registrations in County {c}",
                        f"New cars registered and used cars imported in County {escape(c)}, updated every month.")
        s = set_body(s, body)
        js = os.path.join(BASE, "site-assets", "js", "make-page.js")
        jsv = hashlib.md5(open(js, "rb").read()).hexdigest()[:8]
        s = s.replace("</body>", f'<script src="/site-assets/js/echarts-5.5.1.min.js"></script>\n'
                                 f'<script>window.MAKE_DATA = "/site-assets/data/counties/{slug}.json?v={ver}"; window.MAKE_DEFAULT = "{default}";</script>\n'
                                 f'<script src="/site-assets/js/make-page.js?v={jsv}"></script>\n</body>', 1)
        os.makedirs(os.path.join(OUT_DIR, slug), exist_ok=True)
        open(os.path.join(OUT_DIR, slug, "index.html"), "w", encoding="utf-8", newline="\n").write(s)
        index_rows.append((c, slug, fig.get("new"), fig.get("used")))
        idx_mon[c] = (payload["segs"]["new"]["monthly"], payload["segs"].get("used", {}).get("monthly", []))

    # /county/ index
    index_rows.sort(key=lambda r: -(r[2]["cur"] if r[2] else 0))
    trs = []
    for i, (c, slug, fn, fu) in enumerate(index_rows, 1):
        rn = rank["new"].get(c)
        ch = sf.chg(fn["change"]) if fn and fn["change"] is not None else "–"
        trs.append(f'<tr><td>{i}</td><td><a href="/county/{slug}/">{escape(c)}</a></td><td>{sf.fmt(fn["cur"]) if fn else "0"}</td>'
                   f'<td>{f"{fn["cur"] / POP[c] * 1000:.1f}" if fn and POP.get(c) else "–"}</td>'
                   f'<td>{ch}</td><td>{f"{rn[1]:.1f}%" if rn else "–"}</td><td>{f"{fn["ev_share"]:.1f}%" if fn else "–"}</td>'
                   f'<td>{sf.fmt(fu["cur"]) if fu else "0"}</td></tr>')
    idx_json = sf.index_years_json([(c, slug, idx_mon[c][0], idx_mon[c][1], False) for c, slug, fn, fu in index_rows], year, last_m, "/county/", pop=POP)
    table = (f'<div class="mk-scroll"><table class="cv-table mk-all"><thead><tr><th>#</th><th>County</th><th>New cars</th><th>Per 1,000 people</th>'
             f'<th>Change</th><th>Share</th><th>Electric</th><th>Used imports</th></tr></thead><tbody>{"".join(trs)}</tbody></table></div>')
    body = f"""<div class="cv-wrap" id="dashboard">
    <div class="cv-card wide"><h2>All counties, <span id="idx-period">{period}</span></h2><p class="sub">Sorted by new car registrations: click a column heading to sort by it. Change is on the same months of {year - 1}. Per 1,000 people uses Census 2022 population. Dublin's figure is higher partly because rental companies and dealers often register cars there.</p>{table}{idx_json}<div style="height:8px"></div></div>
  </div>"""
    s = page_head(tpl, "Car Registrations by County in Ireland | CarStats.ie",
                  f"New car registrations and used imports in each Irish county, {words}: share, change on {year - 1} and electric share.",
                  f"{SITE}/county/", [("CarStats.ie", "/"), ("Counties", "/county/")])
    s = set_heading(s, "Car registrations by county",
                    escape(f"New cars and used imports in all {len(keep)} counties {words}. Pick a county for its trend, top makes and models."))
    s = set_body(s, body)
    open(os.path.join(OUT_DIR, "index.html"), "w", encoding="utf-8", newline="\n").write(s)
    print(f"built {len(keep)} county pages and /county/")


if __name__ == "__main__":
    main()
