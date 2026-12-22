"""
CarStats.ie | Homepage overview (native charts, no Looker Studio)

Builds the market overview on the homepage from the JSON files that
build_passenger.py and build_commercial.py write: one card per section
(new cars, used imports, commercial vehicles), registrations by month for
the last 24 months, the electric share by month and a summary in words.
Every number on the cards and in the summary is in the HTML.

Run after build_commercial.py and build_passenger.py:
    python _tools/build_home.py
"""

import os
import re
import sys
import hashlib
import json
from html import escape

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_commercial import PAGE_CSS  # noqa: E402
import static_figures as sf  # noqa: E402
import build_answers  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(BASE, "site-assets", "data")
HOME = os.path.join(BASE, "index.html")
START, END = "<!-- home:start -->", "<!-- home:end -->"
COLOURS = {"new": "#338ced", "used": "#e76624", "commercial": "#d28e05", "electric": "#00a888", "allcars": "#9d7bea", "licensing": "#9d7bea", "explore": "#2F6FED", "models": "#e24d8b", "places": "#6e7681"}
H1 = "Ireland's car market in numbers"
LEAD = ("Every new car registered and every used car imported in Ireland, plus vans, trucks, buses and more. Updated every month. "
        '<a href="/about-the-data/" style="color:#4f8cff;text-decoration:none;white-space:nowrap">What counts as a registration?</a>')

HOME_CSS = """
  /* home overview */
  .hm-cards { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 12px; margin-bottom: 12px; }
  @media (max-width: 1200px) { .hm-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .hm-card { display: flex; flex-direction: column; gap: 4px; background: #161b22; border: 1px solid #2a2f38; border-top: 3px solid var(--c); border-radius: 12px; padding: 16px 18px; color: inherit; text-decoration: none; transition: border-color .15s, transform .15s; }
  .hm-card { position: relative; }
  .hm-spark { position: absolute; right: 18px; bottom: 16px; width: 42%; max-width: 150px; height: 44px; }
  @media (max-width: 900px) { .hm-spark { position: static; width: 100%; max-width: none; height: 26px; margin-top: 6px; } }
  .hm-card:hover { border-color: #444c56; border-top-color: var(--c); transform: translateY(-2px); }
  .hm-label { font-size: 13px; font-weight: 600; color: #e8eaed; }
  .hm-period { font-size: 12px; color: #8b949e; }
  .hm-v { font-size: 28px; font-weight: 600; color: #e8eaed; margin-top: 4px; font-variant-numeric: tabular-nums; }
  .hm-d { font-size: 13px; color: #8b949e; } .hm-d.up { color: #3fb950; } .hm-d.down { color: #f85149; }
  .hm-meta { font-size: 13px; color: #c9d1d9; margin-top: 6px; line-height: 1.5; }
  .hm-go { font-size: 13px; color: #4f8cff; margin-top: auto; padding-top: 8px; }
  .hm-note { font-size: 13px; color: #8b949e; margin: 0 0 12px; }
  .hm-arrow { float: right; color: #8b949e; transition: transform .15s; }
  .hm-card:hover .hm-arrow { transform: translateX(3px); color: #e8eaed; }
  .hm-links { display: grid; grid-template-columns: repeat(6, minmax(0, 1fr)); gap: 10px; margin-bottom: 4px; }
  .hm-more { grid-column: 1 / -1; }
  .hm-more h2 { font-size: 16px; font-weight: 600; color: #e8eaed; margin: 6px 0 10px; }
  .hm-link { display: flex; flex-direction: column; gap: 2px; padding: 10px 14px; border: 1px solid #2a2f38; border-radius: 10px; background: #0f1419; text-decoration: none; transition: border-color .15s; }
  .hm-link:hover { border-color: #2F6FED; }
  .hm-thumb { display: block; width: calc(100% + 28px); height: auto; aspect-ratio: 16 / 9; object-fit: cover; margin: -10px -14px 8px; border-radius: 9px 9px 0 0; border-bottom: 1px solid #2a2f38; }
  .hm-link b { font-size: 13px; color: #e8eaed; font-weight: 600; }
  .hm-link span { font-size: 12px; color: #8b949e; line-height: 1.4; }
  @media (max-width: 1100px) { .hm-links { grid-template-columns: repeat(3, minmax(0, 1fr)); } }
  .hm-com { display: block; font-size: 13px; color: #8b949e; text-decoration: none; margin: -2px 0 12px; }
  .hm-com b.hm-d { font-weight: 400; }
  .hm-com span { color: #4f8cff; white-space: nowrap; margin-left: 4px; }
  .hm-com:hover span { text-decoration: underline; }
  .hm-sum-cols { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 28px; }
  #key-figures h2 { margin-bottom: 12px; }
  @media (max-width: 900px) { .hf-col + .hf-col { margin-top: 18px; } }
  .hf-col h3 { font-size: 14px; color: #e8eaed; margin: 0; padding-left: 10px; border-left: 3px solid; }
  .hf-p { font-size: 12px; color: #8b949e; margin: 2px 0 6px 13px; }
  .hf-col ul { list-style: none; margin: 0; padding: 0; }
  .hf-col li { display: grid; grid-template-columns: 130px 1fr; gap: 12px; padding: 8px 0; border-bottom: 1px solid #1f242c; font-size: 14px; line-height: 1.45; }
  .hf-l { color: #8b949e; }
  .hf-v { color: #e8eaed; font-variant-numeric: tabular-nums; }
  @media (max-width: 560px) { .hf-col li { grid-template-columns: 1fr; gap: 2px; } }
  @media (max-width: 900px) { .hm-sum-cols { grid-template-columns: minmax(0, 1fr); gap: 4px; } }
  .hm-period { font-size: 13px; color: #8b949e; margin: 0 0 10px; }
  .hm-doors { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1.4fr); gap: 12px; margin: 0 0 12px; }
  .hm-door { background: #161b22; border: 1px solid #2a2f38; border-radius: 12px; padding: 12px 14px; min-width: 0; }
  .hm-door-t { display: block; font-size: 13px; font-weight: 600; color: #e8eaed; margin: 0 0 8px; }
  .hm-lg { font: inherit; font-size: 13px; color: #c9d1d9; background: #0f1419; border: 1px solid #2a2f38; border-radius: 999px;
    padding: 4px 10px; margin: 0 6px 4px 0; cursor: pointer; display: inline-flex; align-items: center; gap: 6px; }
  .hm-lg i { width: 10px; height: 10px; border-radius: 2px; display: inline-block; }
  .hm-lg:hover { border-color: #2F6FED; }
  .hm-lg[aria-pressed="false"] { opacity: .45; text-decoration: line-through; }
  .hm-h-link { color: inherit; text-decoration: none; }
  .hm-h-link span { color: #8b949e; font-weight: 400; margin-left: 4px; transition: color .15s; }
  .hm-h-link:hover, .hm-h-link:hover span { color: #4f8cff; }
  .hm-door-link { text-decoration: none; }
  .hm-door-link span { color: #8b949e; margin-left: 4px; transition: color .15s; }
  .hm-door-link:hover, .hm-door-link:hover span { color: #4f8cff; }
  .hm-find { display: flex; gap: 8px; }
  .hm-find input { flex: 1; min-width: 0; font: inherit; font-size: 15px; padding: 8px 12px; background: #0f1419; color: #e8eaed; border: 1px solid #2a2f38; border-radius: 8px; }
  .hm-find input:focus { outline: none; border-color: #2F6FED; }
  .hm-find button { font: inherit; font-size: 14px; padding: 8px 14px; border-radius: 8px; border: 0; background: #2F6FED; color: #fff; cursor: pointer; }
  @media (max-width: 900px) { .hm-doors { grid-template-columns: minmax(0, 1fr); gap: 8px; } }
  .hm-door .hm-ask { margin: 0; }
  .mv-more { display: none; }
  @media (max-width: 560px) {
    .mv-grid:not(.open) .mv-col li:nth-child(n+4) { display: none; }
    .mv-more { display: block; width: 100%; font: inherit; font-size: 13px; padding: 9px; margin-top: 6px; background: #0f1419; color: #c9d1d9; border: 1px solid #2a2f38; border-radius: 8px; cursor: pointer; }
  }
  .hm-ask { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 0 0 14px; }
  .hm-ask > span { font-size: 13px; color: #8b949e; margin-right: 2px; }
  .hm-ask a { font-size: 13px; color: #c9d1d9; text-decoration: none; padding: 6px 12px; border: 1px solid #2a2f38; border-radius: 999px; background: #0f1419; }
  @media (max-width: 560px) { .hm-ask { flex-wrap: nowrap; overflow-x: auto; scrollbar-width: none; padding-bottom: 2px; } .hm-ask a, .hm-ask > span { white-space: nowrap; flex: none; } }
  .hm-ask a:hover { border-color: #2F6FED; color: #e8eaed; }
  .hm-faq details { border-top: 1px solid #2a2f38; padding: 10px 0; }
  .hm-faq details:first-of-type { border-top: 0; }
  .hm-faq summary { cursor: pointer; font-size: 15px; color: #e8eaed; font-weight: 600; }
  .hm-faq p { margin: 8px 0 2px; font-size: 14px; line-height: 1.6; color: #c9d1d9; }
  .hm-faq a { color: #4f8cff; }
  @media (max-width: 560px) { .hm-links { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .mv-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 18px; margin: 8px 0 10px; }
  .mv-col h3 { font-size: 13px; font-weight: 600; color: #e8eaed; margin: 0; }
  .mv-note { font-size: 12px; color: #8b949e; margin: 2px 0 8px; }
  .mv-col ul { list-style: none; margin: 0; padding: 0; }
  .mv-r { color: #6e7681; font-size: 12px; text-align: right; }
  .mv-col li { display: grid; grid-template-columns: 22px 1fr auto 82px; gap: 8px; align-items: baseline; padding: 6px 0; border-bottom: 1px solid #1f242c; font-size: 13px; font-variant-numeric: tabular-nums; }
  .mv-n a { color: #c9d1d9; text-decoration: none; border-bottom: 1px dotted #444c56; }
  .mv-n a:hover { color: #fff; }
  .mv-v { color: #8b949e; }
  .mv-col .hm-d { text-align: right; }
  @media (max-width: 900px) { .mv-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  @media (max-width: 560px) { .mv-grid { grid-template-columns: minmax(0, 1fr); } }
  .hm-month b { color: #c9d1d9; font-weight: 600; }
  .hm-img { display: block; width: 100%; height: 150px; object-fit: cover; object-position: top; border-radius: 8px; border: 1px solid #232a33; margin: 6px 0 2px; }
  @media (max-width: 900px) { .hm-cards { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; } .hm-card { padding: 12px 12px; } .hm-v { font-size: 22px; } .hm-label { font-size: 12px; } .hm-meta, .hm-d { font-size: 12px; } }
"""


def load(name):
    return json.load(open(os.path.join(DATA, name), encoding="utf-8"))


def combine_commercial(c):
    """Monthly rows summed over vans, trucks and buses."""
    acc = {}
    for S in c["segments"]:
        if S["id"].endswith("_used"):        # new vehicles only, as on the card and in the chart
            continue
        for r in S["monthly"]:
            row = acc.setdefault(r[0], [0] * (len(r) - 1))
            for i, v in enumerate(r[1:]):
                row[i] += v
    return [[ym] + acc[ym] for ym in sorted(acc)]


def month_line(rows):
    """'Nov 2026: 9,123 (▲ 4.1% vs Nov 2025)' from monthly rows [ym, n1, n2, ...]."""
    by = {r[0]: sf.total_row(r) for r in rows}
    ym = max(by)
    cur, prev = by[ym], by.get(f"{int(ym[:4]) - 1}{ym[4:]}")
    lab = sf.SHORT[int(ym[5:]) - 1]
    d = ""
    if prev:
        ch = (cur - prev) / prev * 100
        d = f' <span class="hm-d {"up" if ch >= 0 else "down"}">{"▲" if ch >= 0 else "▼"} {abs(ch):.1f}% vs {lab} {int(ym[:4]) - 1}</span>'
    return f'<span class="hm-month">{lab} {ym[:4]}: <b>{sf.fmt(cur)}</b>{d}</span>'


SPARK_YEARS = 8


def spark(rows, f, key, col=None):
    """Mini bar chart for a KPI card: the same months (January to the latest month) in each of the
    last SPARK_YEARS years, so the last bar is the number on the card. rows: [ym, n1, n2, ...];
    col: index of one column to count instead of the row total (electric)."""
    y1, lm = f["year"], f["last_m"]
    ys = list(range(y1 - SPARK_YEARS + 1, y1 + 1))
    val = lambda r: r[col] if col else sf.total_row(r)  # noqa: E731
    v = [sum(val(r) for r in rows if r[0][:4] == str(y) and int(r[0][5:]) <= lm) for y in ys]
    if not any(v[:-1]):
        return ""
    W, H, gap = 120, 40, 3
    bw = (W - gap * (len(v) - 1)) / len(v)
    mx = max(v) or 1
    per = sf.period_short(y1, lm).split(" 20")[0]
    bars = []
    for i, (y, x) in enumerate(zip(ys, v)):
        h = max(2, x / mx * (H - 2))
        last = i == len(v) - 1
        bars.append(f'<rect x="{i * (bw + gap):.1f}" y="{H - h:.1f}" width="{bw:.1f}" height="{h:.1f}" rx="1.5" '
                    f'fill="{COLOURS[key]}" opacity="{1 if last else 0.38}"><title>{y}, {per}: {sf.fmt(x)}</title></rect>')
    return (f'<svg class="hm-spark" viewBox="0 0 {W} {H}" preserveAspectRatio="none" role="img" '
            f'aria-label="{ys[0]} to {ys[-1]}, {per} each year">{"".join(bars)}</svg>')


def card(key, label, href, f, lines, rows=None, col=None):
    """Compact KPI card: label, number, change on the same months last year, one fact, mini chart."""
    d = ""
    if f["change"] is not None:
        up = f["change"] >= 0
        d = f'<span class="hm-d {"up" if up else "down"}">{"▲" if up else "▼"} {abs(f["change"]):.1f}% vs {f["year"] - 1}</span>'
    return (f'<a class="hm-card" href="{href}" style="--c:{COLOURS[key]}"><span class="hm-label">{label}<span class="hm-arrow">→</span></span>'
            f'<span class="hm-v">{sf.fmt(f["cur"])}</span>{d}<span class="hm-meta">{lines[0]}</span>'
            f'{spark(rows, f, key, col) if rows else ""}</a>')


def extra_cards():
    """The electric KPI card (fourth in the row)."""
    el = json.load(open(os.path.join(DATA, "electric.json"), encoding="utf-8"))
    y = el["years"][-1]
    lm = int(el["new"]["through"][y][5:])
    rows = [r for r in el["new_m"] if r[0][:4] == y]
    prev = [r for r in el["new_m"] if r[0][:4] == str(int(y) - 1) and int(r[0][5:]) <= lm]
    e, t, ep = sum(r[2] for r in rows), sum(r[1] for r in rows), sum(r[2] for r in prev)
    f = {"cur": e, "change": (e - ep) / ep * 100 if ep else None, "year": int(y), "last_m": lm}
    return card("electric", "Electric cars", "/electric/", f, [f"{e / t * 100:.1f}% of new cars"], el["new_m"], 2)


def section_links():
    """One slim row of links to the other sections, one short line each."""
    best = "every model, month by month"
    mp = os.path.join(DATA, "models.json")
    if os.path.exists(mp):
        M = json.load(open(mp, encoding="utf-8"))
        ids = [str(i) for i, m in enumerate(M["months"]) if m[:4] == M["months"][-1][:4]]
        top = max(M["models"], key=lambda md: sum(md["m"].get(i, 0) for i in ids))
        best = f"No. 1 this year: {top['n']}"
    nv = "new cars and used imports compared"
    np_ = os.path.join(DATA, "new_vs_used.json")
    if os.path.exists(np_):
        N = json.load(open(np_, encoding="utf-8"))
        rows = [r for r in N["monthly"] if r[0][:4] == N["years"][-1]]
        n, u = sum(r[1] for r in rows), sum(r[2] for r in rows)
        if n + u:
            nv = f"{u / (n + u) * 100:.0f}% of cars added this year are imports"
    items = [("/models/", "Car models", best, "models"), ("/new-vs-used/", "New vs used", nv, "new-vs-used"),
             ("/licensing/", "Motorcycles, tractors and more", "Every vehicle type on the road", "licensing"),
             ("/explore/", "Explore", "Filter by make, model, fuel, county", "explore"),
             ("/make/", "Makes and counties", "A page for every brand and county", "makes")]
    latest = sorted(d for d in os.listdir(os.path.join(BASE, "reports")) if d[:2] == "20") if os.path.isdir(os.path.join(BASE, "reports")) else []
    if latest:
        ym = latest[-1]
        items.insert(0, (f"/reports/{ym}/", f"{sf.MONTHS[int(ym[5:]) - 1]} {ym[:4]} report", "The month in numbers", "report"))
    def img(key):
        p = os.path.join(BASE, "site-assets", "img", "sections", key + ".webp")
        if not os.path.exists(p):
            return ""
        v = hashlib.md5(open(p, "rb").read()).hexdigest()[:8]
        return f'<img class="hm-thumb" src="/site-assets/img/sections/{key}.webp?v={v}" alt="" width="480" height="270" loading="lazy">'
    return "".join(f'<a class="hm-link" href="{h}">{img(k)}<b>{t}</b><span>{escape(d)}</span></a>' for h, t, d, k in items)


def movers():
    """Who grew and who fell this year: makes, counties and engine types, same months as last year.
    Reads the per-make and per-county JSON files (full lists, unlike the top 10 in new_cars.json)."""
    import glob
    new = load("new_cars.json")
    lm, year = int(new["latest_month"][5:]), int(new["latest_month"][:4])
    eng = new["engines"]

    def ytd(monthly, y):
        return sum(sum(r[1:]) for r in monthly if r[0][:4] == str(y) and int(r[0][5:]) <= lm)

    def ranked(folder, min_prev, link):
        out = []
        for f in glob.glob(os.path.join(DATA, folder, "*.json")):
            d = json.load(open(f, encoding="utf-8"))
            mon = d["segs"].get("new", {}).get("monthly", [])
            cur, prev = ytd(mon, year), ytd(mon, year - 1)
            if prev >= min_prev:
                out.append((d["name"], cur, prev, (cur - prev) / prev * 100, link + os.path.basename(f)[:-5] + "/"))
        return sorted(out, key=lambda r: -r[3])

    mk = ranked("makes", 500, "/make/")
    cc = ranked("counties", 300, "/county/")
    en = []
    for i, e in enumerate(eng):
        cur = sum(r[i + 1] for r in new["monthly"] if r[0][:4] == str(year) and int(r[0][5:]) <= lm)
        prev = sum(r[i + 1] for r in new["monthly"] if r[0][:4] == str(year - 1) and int(r[0][5:]) <= lm)
        if prev >= 200:
            en.append((e, cur, prev, (cur - prev) / prev * 100, None))
    en.sort(key=lambda r: -r[3])

    def li(r, pos):
        name = f'<a href="{r[4]}">{escape(r[0])}</a>' if r[4] else escape(r[0])
        cls = "up" if r[3] >= 0 else "down"
        return (f'<li><span class="mv-r">{pos}</span><span class="mv-n">{name}</span><span class="mv-v">{sf.fmt(r[1])}</span>'
                f'<span class="hm-d {cls}">{"▲" if r[3] >= 0 else "▼"} {abs(r[3]):.1f}%</span></li>')

    def col(title, rows, note, ranks):
        return (f'<div class="mv-col"><h3>{title}</h3><p class="mv-note">{note}</p><ul>'
                f'{"".join(li(r, p) for r, p in zip(rows, ranks))}</ul></div>')

    per = sf.period_short(year, lm)
    n_mk, n_cc = len(mk), len(cc)
    cols = (col("Makes growing fastest", mk[:5], f"Of {n_mk} makes with 500+ cars a year earlier", range(1, 6))
            + col("Makes falling most", mk[::-1][:5], f"Of the same {n_mk} makes, ranked by growth", range(n_mk, n_mk - 5, -1))
            + col("Counties", cc[:3] + cc[-3:], f"Top 3 and bottom 3 of {n_cc}, ranked by growth", [1, 2, 3, n_cc - 2, n_cc - 1, n_cc])
            + col("Engine types", en, "All new cars, ranked by growth", range(1, len(en) + 1)))
    return (f'<div class="cv-card wide"><h2><a class="hm-h-link" href="/make/">Movers in {year} <span>→</span></a></h2><p class="sub">New car registrations, {per} compared with the same months of {year - 1}</p>'
            f'<div class="mv-grid" id="mv-grid">{cols}</div>'
            '<button type="button" class="mv-more" onclick="var g=document.getElementById(\'mv-grid\');g.classList.toggle(\'open\');'
            'this.textContent=g.classList.contains(\'open\')?\'Show fewer\':\'Show all movers\'">Show all movers</button></div>')


MAKES_LINK = ('<p class="hm-note" style="margin-top:-2px">Looking for one brand? '
              '<a href="/make/" style="color:#4f8cff">Registrations by make</a>. Or one county? '
              '<a href="/county/" style="color:#4f8cff">Registrations by county</a>.</p>')


ASK = [("/car-check-comparison/", "Check a car's history"), ("/guides/check-motor-tax-and-nct/", "Check tax and NCT"),
       ("/motor-tax-calculator/", "Work out motor tax"),
       ("/guides/registration-plates-explained/", "Read a reg plate"), ("/where-to-buy-a-car/", "Where to buy")]


def ask_row():
    """Door 2: people buying or owning a car, who came for a tool rather than statistics."""
    return ('<div class="hm-door"><a class="hm-door-t hm-door-link" href="/buying-tools/" title="All buying tools">Buying a car? <span>→</span></a>'
            '<nav class="hm-ask" aria-label="Tools for car buyers">'
            + "".join(f'<a href="{h}">{t}</a>' for h, t in ASK) + "</nav></div>")


def find_box():
    """Door 3: one brand or one county. A search field with suggestions for every make and county page."""
    import glob
    opts = []
    for folder, kind in (("makes", "make"), ("counties", "county")):
        for f in sorted(glob.glob(os.path.join(DATA, folder, "*.json"))):
            d = json.load(open(f, encoding="utf-8"))
            if os.path.exists(os.path.join(BASE, kind, os.path.basename(f)[:-5], "index.html")):
                opts.append((d["name"] if kind == "make" else "Co. " + d["name"], f"/{kind}/{os.path.basename(f)[:-5]}/"))
    data = json.dumps({n.lower(): u for n, u in opts})
    lst = "".join(f'<option value="{escape(n)}"></option>' for n, _ in opts)
    return f"""<div class="hm-door"><label class="hm-door-t" for="hm-find">Find a brand or county</label>
      <form class="hm-find" id="hm-find-form" role="search"><input id="hm-find" list="hm-find-list" autocomplete="off" placeholder="e.g. Toyota or Cork" aria-label="Find a brand or county">
      <button type="submit" aria-label="Go">Go</button><datalist id="hm-find-list">{lst}</datalist></form></div>
      <script>(function () {{
        var M = {data}, f = document.getElementById('hm-find-form'), i = document.getElementById('hm-find');
        function go(v, strict) {{
          v = (v || '').trim().toLowerCase().replace(/^co\\.?\\s+|^county\\s+/, '');
          if (!v) return false;
          var keys = Object.keys(M), k = keys.find(function (x) {{ return x === v || x === 'co. ' + v; }});
          if (!k && !strict) k = keys.find(function (x) {{ return x.indexOf(v) === 0 || x.indexOf('co. ' + v) === 0; }}) || keys.find(function (x) {{ return x.indexOf(v) >= 0; }});
          if (k) {{ location.href = M[k]; return true; }}
          return false;
        }}
        i.addEventListener('change', function () {{ go(i.value, true); }});
        f.addEventListener('submit', function (e) {{ e.preventDefault(); if (!go(i.value, false)) location.href = '/make/'; }});
      }})();</script>"""


def faq_card(items):
    return ('<div class="cv-card wide hm-faq" id="quick-answers"><h2>Quick answers</h2>'
            + "".join(f"<details><summary>{escape(q)}</summary><p>{a}</p></details>" for q, a in items) + "</div>")


def build():
    new, used, com = load("new_cars.json"), load("used_cars.json"), load("commercial.json")
    engines = new["engines"]
    year = max(new["years"])
    fn = sf.facts(new["monthly"], engines, year)
    fu = sf.facts(used["monthly"], engines, year)
    com_monthly = combine_commercial(com)
    fc = sf.facts(com_monthly, engines, year)
    # passenger cars, new and used together (rows aligned by month)
    by_m = {}
    for rows in (new["monthly"], used["monthly"]):
        for r in rows:
            acc = by_m.setdefault(r[0], [0] * (len(r) - 1))
            for i, v in enumerate(r[1:]):
                acc[i] += v
    all_monthly = [[m] + by_m[m] for m in sorted(by_m)]
    fa = sf.facts(all_monthly, engines, year)
    seg = {S["id"]: S for S in com["segments"]}
    seg_f = {k: sf.facts(S["monthly"], engines, year) for k, S in seg.items()}
    top = lambda Y: sf.nice(Y["Make"][0][0]) if Y.get("Make") else "–"  # noqa: E731

    cards = "".join([
        card("new", "New cars", "/new-cars/", fn, [f"Top make {escape(top(new['years'][year]))}"], new["monthly"]),
        card("used", "Used imports", "/used-imports/", fu, [f"Top make {escape(top(used['years'][year]))}"], used["monthly"]),
        card("allcars", "All cars added", "/new-vs-used/", fa, [f"{fu['cur'] / fa['cur'] * 100:.0f}% are used imports"], all_monthly),
    ]) + extra_cards()
    lcv = seg_f["lcv"]
    com_line = (f'<a class="hm-com" href="/commercial/">Vans, trucks and buses have their own section: {sf.fmt(fc["cur"])} new '
                f'{sf.period_short(fc["year"], fc["last_m"])}'
                + (f' (<b class="hm-d {"up" if fc["change"] >= 0 else "down"}">{"▲" if fc["change"] >= 0 else "▼"} {abs(fc["change"]):.1f}%</b>)'
                   if fc["change"] is not None else "")
                + ', plus used imports <span>Commercial vehicles →</span></a>')

    def fact_col(title, key, f, makes, counties, verb, noun):
        """One column of short labelled facts (easier to scan than a paragraph, still plain text for search)."""
        ch = ""
        if f["change"] is not None:
            cls = "up" if f["change"] >= 0 else "down"
            ch = f' <span class="hm-d {cls}">{"▲" if f["change"] >= 0 else "▼"} {abs(f["change"]):.1f}% on {f["year"] - 1}</span>'
        rows = [(verb, f'{sf.fmt(f["cur"])} {noun}{ch}')]
        if len(makes) > 2:
            m0 = makes[0]
            rows.append(("Top makes", f'{escape(sf.nice(m0[0]))} {sf.fmt(sf.total_row(m0))} ({sf.total_row(m0) / f["cur"] * 100:.1f}%), '
                                      f'then {escape(sf.nice(makes[1][0]))} and {escape(sf.nice(makes[2][0]))}'))
        ev = f'{f["ev_share"]:.1f}%' + (f' (a year earlier {f["ev_share_prev"]:.1f}%)' if f["ev_share_prev"] is not None else "")
        rows.append(("Electric share", ev))
        if counties:
            c0 = counties[0]
            rows.append(("Top county", f'{escape(c0[0])}, {sf.total_row(c0) / f["cur"] * 100:.1f}% of {noun}'))
        lis = "".join(f'<li><span class="hf-l">{l}</span><span class="hf-v">{v}</span></li>' for l, v in rows)
        return (f'<div class="hf-col"><h3 style="border-color:{COLOURS[key]}">{title}</h3>'
                f'<p class="hf-p">{sf.period_short(f["year"], f["last_m"])}</p><ul>{lis}</ul></div>')

    paras = (fact_col("New cars", "new", fn, new["years"][year]["Make"], new["years"][year]["County"], "Registered", "new cars")
             + fact_col("Used imports", "used", fu, used["years"][year]["Make"], used["years"][year]["County"], "Imported", "used cars"))
    summary = sf.card(f"{year} in numbers", "", []).replace('<div class="cv-figs">', f'<div class="hm-sum-cols">{paras}</div><div class="cv-figs">', 1)

    # last 24 months for the charts
    months = sorted({r[0] for r in new["monthly"]})[-24:]
    ev = engines.index("Electric") + 1

    def series(rows):
        by = {r[0]: r for r in rows}
        return ([sf.total_row(by[m]) if m in by else None for m in months],
                [round(by[m][ev] / sf.total_row(by[m]) * 100, 2) if m in by and sf.total_row(by[m]) else None for m in months])

    chart_data = {"months": months, "series": []}
    for key, label, rows in (("new", "New cars", new["monthly"]), ("used", "Used imports", used["monthly"])):
        tot, share = series(rows)
        chart_data["series"].append({"name": label, "color": COLOURS[key], "total": tot, "ev": share})

    faq = build_answers.answers()
    latest = sf.SHORT[int(new["latest_month"][5:7]) - 1] + " " + new["latest_month"][:4]
    legend = "".join(f'<button type="button" class="hm-lg" data-s="{escape(s["name"])}" aria-pressed="true" title="Show or hide {escape(s["name"]).lower()}">'
                     f'<i style="background:{s["color"]}"></i>{s["name"]}</button>' for s in chart_data["series"])
    body = f"""{START}
  <div class="cv-wrap" id="dashboard">
    <p class="hm-period">{sf.period_short(fn['year'], fn['last_m'])}, compared with the same months of {fn['year'] - 1}</p>
    <div class="hm-cards">{cards}</div>
    {com_line}
    <div class="hm-doors">{find_box()}{ask_row()}</div>
    <div class="cv-grid">
      <div class="cv-card wide"><h2><a class="hm-h-link" href="/new-vs-used/">Cars registered by month <span>→</span></a></h2><p class="sub">Last 24 months, passenger cars: new and used imports stacked. Click New cars or Used imports to show one</p><div class="cv-mini-legend">{legend}</div><div class="cv-chart" id="ch-market"></div></div>
      <div class="cv-card wide"><h2><a class="hm-h-link" href="/electric/">Electric share by month <span>→</span></a></h2><p class="sub">Fully electric cars as a share of each month&#39;s new cars and used imports. December peaks are real but small: few cars are registered that month, as buyers wait for the new January plate</p><div class="cv-mini-legend">{legend}</div><div class="cv-chart" id="ch-ev"></div></div>
      {movers()}
      <div class="hm-more"><h2>More on CarStats.ie</h2><div class="hm-links">{section_links()}</div></div>
      {summary}
      {faq_card(faq)}
    </div>
  </div>
{END}"""

    script = """
<script src="/site-assets/js/echarts-5.5.1.min.js"></script>
<script>
(function () {
  const D = __DATA__;
  const C = { text: '#e8eaed', muted: '#8b949e', grid: '#232a33', surface: '#161b22' };
  const MONTHS = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const lab = D.months.map(m => MONTHS[+m.slice(5) - 1] + ' ' + m.slice(2, 4));
  const fmt = n => n == null ? '–' : n.toLocaleString('en-IE');
  const tip = { confine: true, backgroundColor: '#0f1419', borderColor: '#2a2f38', textStyle: { color: C.text } };
  const axis = { axisLine: { lineStyle: { color: C.grid } }, axisTick: { show: false }, axisLabel: { color: C.muted }, splitLine: { lineStyle: { color: C.grid } } };
  const init = id => echarts.init(document.getElementById(id), null, { renderer: 'svg' });
  const a = init('ch-market'), b = init('ch-ev');
  a.setOption({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300,
    grid: { left: 56, right: 28, top: 12, bottom: 28 },
    tooltip: Object.assign({ trigger: 'axis', axisPointer: { type: 'shadow', shadowStyle: { color: 'rgba(255,255,255,0.04)' } },
      formatter: ps => { const t = ps.reduce((s, p) => s + (p.value || 0), 0);
        return '<b>' + ps[0].name + '</b>: ' + fmt(t) + '<br>' + ps.map(p => p.marker + p.seriesName + ': ' + fmt(p.value) + (t ? ' (' + (p.value / t * 100).toFixed(1) + '%)' : '')).join('<br>'); } }, tip),
    xAxis: Object.assign({ type: 'category', data: lab }, axis, { splitLine: { show: false } }),
    yAxis: Object.assign({ type: 'value' }, axis),
    series: D.series.map(s => ({ name: s.name, type: 'bar', stack: 'm', barWidth: '62%', data: s.total,
      itemStyle: { color: s.color, borderColor: C.surface, borderWidth: 1 } })) });
  b.setOption({ textStyle: { color: C.text, fontFamily: getComputedStyle(document.body).fontFamily }, animationDuration: 300,
    grid: { left: 48, right: 28, top: 12, bottom: 28 },
    tooltip: Object.assign({ trigger: 'axis', axisPointer: { type: 'line', lineStyle: { color: C.muted } }, valueFormatter: v => v == null ? '–' : v.toFixed(1) + '%' }, tip),
    xAxis: Object.assign({ type: 'category', data: lab, boundaryGap: false }, axis, { splitLine: { show: false } }),
    yAxis: Object.assign({ type: 'value', axisLabel: { color: C.muted, formatter: '{value}%' } }, axis, { axisLabel: { color: C.muted, formatter: '{value}%' } }),
    series: D.series.map(s => ({ name: s.name, type: 'line', data: s.ev, symbol: 'circle', symbolSize: 8, showSymbol: false,
      lineStyle: { width: 2 }, itemStyle: { color: s.color } })) });
  // legend chips switch new cars and used imports on and off, per chart
  [a, b].forEach(c => c.setOption({ legend: { show: false } }));
  document.querySelectorAll('.cv-mini-legend').forEach((lg, i) => {
    const c = [a, b][i]; if (!c) return;
    lg.querySelectorAll('.hm-lg').forEach(btn => btn.addEventListener('click', () => {
      const on = btn.getAttribute('aria-pressed') !== 'true';
      btn.setAttribute('aria-pressed', on ? 'true' : 'false');
      c.dispatchAction({ type: on ? 'legendSelect' : 'legendUnSelect', name: btn.dataset.s });
    }));
  });
  window.addEventListener('resize', () => { a.resize(); b.resize(); });
})();
</script>
""".replace("__DATA__", json.dumps(chart_data, separators=(",", ":")))

    s = open(HOME, encoding="utf-8").read()
    if START in s:
        s = s[:s.index(START)] + body + s[s.index(END) + len(END):]
    else:
        a, b = s.index('<div class="dashboard-wrapper" id="dashboard">'), s.index('<section class="popular-links">')
        s = s[:a] + body + "\n\n  " + s[b:]
    # heading: new lead, no New/Used switch (the cards lead to the sections)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', "", s)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)', lambda m: m.group(1) + H1 + m.group(2) + LEAD + m.group(3),
               s, count=1, flags=re.S)
    # the status sheet only fed the old "Data current through" line
    s = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>\s*", "", s, count=1, flags=re.S)
    css = PAGE_CSS + sf.CSS + HOME_CSS
    s = re.sub(r"\n  /\* home-native:start \*/.*?/\* home-native:end \*/", "", s, flags=re.S)
    s = s.replace("</style>", "\n  /* home-native:start */" + css + "  /* home-native:end */</style>", 1)
    s = re.sub(r'\n<script src="/site-assets/js/echarts-5\.5\.1\.min\.js"></script>\n<script>\n\(function \(\) \{\n  const D = .*?</script>\n', "", s, flags=re.S)
    s = s.replace("</body>", script + "</body>", 1)
    # Copy link / CSV buttons, same tag as in page_template.html
    tpl_tag = re.search(r'<script src="/site-assets/js/share-tools\.js[^"]*" defer></script>\n', open(os.path.join(BASE, "_tools", "page_template.html"), encoding="utf-8").read())
    s = re.sub(r'<script src="/site-assets/js/share-tools\.js[^"]*" defer></script>\n', "", s)
    if tpl_tag:
        s = s.replace("</body>", tpl_tag.group(0) + "</body>", 1)
    desc = (f"{sf.fmt(fn['cur'])} new cars and {sf.fmt(fu['cur'])} used imports registered in Ireland "
            f"{sf.period_words(fn['year'], fn['last_m'])}. Monthly statistics by make, model, fuel type and county.")
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + desc + m.group(2), s, count=1)
    s = re.sub(r'<script type="application/ld\+json" id="faq-ld">.*?</script>\n', "", s, flags=re.S)
    s = s.replace("</head>", '<script type="application/ld+json" id="faq-ld">' + json.dumps(build_answers.faq_ld(faq))
                  + "</script>\n</head>", 1)
    open(HOME, "w", encoding="utf-8", newline="\n").write(s)
    print("built", HOME, "|", desc)


if __name__ == "__main__":
    build()
