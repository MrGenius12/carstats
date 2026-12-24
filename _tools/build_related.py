"""
CarStats.ie | "Related on CarStats.ie" block on every page

Most visitors arrive from Google with a practical question (is my car taxed, what does
a 261 plate mean, where to buy a car). This block answers "what next?": each page gets
three or four links with a live fact from the data, so a guide leads into the statistics
and a dashboard leads into the guides and buying tools.

The block sits between <!-- related:start --> and <!-- related:end -->, before the
feedback section or the footer, and is replaced on every run. Run after all builders:
    python _tools/build_related.py
"""

import glob
import json
import os
import re
import sys
from html import escape

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "_tools"))
import static_figures as sf  # noqa: E402

DATA = os.path.join(BASE, "site-assets", "data")
START, END = "<!-- related:start -->", "<!-- related:end -->"
NSTART, NEND = "<!-- next-step:start -->", "<!-- next-step:end -->"


def load(n):
    p = os.path.join(DATA, n)
    return json.load(open(p, encoding="utf-8")) if os.path.exists(p) else None


def facts():
    """Short live facts used in the link descriptions."""
    f = {}
    new = load("new_cars.json")
    y, lm = int(new["latest_month"][:4]), int(new["latest_month"][5:])
    per = sf.period_short(y, lm)
    tot = sum(sum(r[1:]) for r in new["monthly"] if r[0][:4] == str(y))
    f["new"] = f"{sf.fmt(tot)} new cars registered, {per}"
    h1 = sum(sum(r[1:]) for r in new["monthly"] if r[0][:4] == str(y) and int(r[0][5:]) <= 6)
    yy = str(y)[2:]
    f["plates"] = (f"{sf.fmt(h1)} new cars got a {yy}1 plate and {sf.fmt(tot - h1)} a {yy}2 plate" if lm > 6
                   else f"{sf.fmt(tot)} new cars got a {yy}1 plate so far")
    f["season"] = "Why registrations peak in January and July"
    M = load("models.json")
    if M:
        ids = [str(i) for i, m in enumerate(M["months"]) if m[:4] == M["months"][-1][:4]]
        top = sorted(M["models"], key=lambda md: -sum(md["m"].get(i, 0) for i in ids))[:3]
        f["models"] = "Best sellers: " + ", ".join(md["n"] for md in top)
    E = load("electric.json")
    if E:
        ey = E["years"][-1]
        rows = [r for r in E["new_m"] if r[0][:4] == ey]
        f["electric"] = f"{sum(r[2] for r in rows) / sum(r[1] for r in rows) * 100:.1f}% of new cars are electric, {per}"
    N = load("new_vs_used.json")
    if N:
        rows = [r for r in N["monthly"] if r[0][:4] == N["years"][-1]]
        n, u = sum(r[1] for r in rows), sum(r[2] for r in rows)
        f["imports"] = f"{u / (n + u) * 100:.0f}% of cars added this year are used imports"
    C = load("commercial.json")
    if C:
        seg = {s["id"]: s for s in C["segments"]}
        yy = max(seg["lcv"]["years"])
        f["vans"] = f"{sf.fmt(sum(sum(r[1:]) for r in seg['lcv']['years'][yy].get('Make', [])))} new vans, {per}"
    return f


def links(f):
    """Every link the block can use: key -> (href, title, description)."""
    return {
        "data": ("/about-the-data/", "About the data", "Registrations, licensing and why they differ"),
        "gap": ("/registrations-vs-licensing/", "Registered vs taxed", "New cars registered but not on the road, by make"),
        "calc": ("/motor-tax-calculator/", "Motor tax calculator", "Annual, half-year and quarterly tax by CO2 or engine size"),
        "check": ("/car-check-comparison/", "Check a car before you buy", "Free motor tax, NCT and history checks compared"),
        "tax": ("/guides/check-motor-tax-and-nct/", "Is a car taxed and tested?", "How to check motor tax and NCT by reg"),
        "plates": ("/guides/registration-plates-explained/", "Irish reg plates explained", "What 261, 262 and the county letters mean"),
        "buy": ("/where-to-buy-a-car/", "Where to buy a car", "Marketplaces and dealers compared"),
        "insurance": ("/car-insurance/", "Car insurance", "Where to compare and buy cover"),
        "models": ("/models/", "Best-selling models", f.get("models", "Every model, month by month")),
        "new": ("/new-cars/", "New car sales", f.get("new", "New car registrations")),
        "plates_stats": ("/new-cars/", "Cars on the new plates", f.get("plates", "New car registrations")),
        "season": ("/new-cars/", "When cars are bought", f["season"]),
        "electric": ("/electric/", "Electric cars", f.get("electric", "Electric car sales in Ireland")),
        "imports": ("/new-vs-used/", "New or imported?", f.get("imports", "New cars and used imports compared")),
        "vans": ("/commercial/", "Vans, trucks and buses", f.get("vans", "Commercial vehicles")),
        "makes": ("/make/", "Sales by make", "A page for every brand"),
        "counties": ("/county/", "Sales by county", "A page for every county"),
        "explore": ("/explore/", "Explore the data", "Filter by make, model, fuel and county"),
        "report": ("/reports/", "Monthly market report", "The latest month in numbers"),
    }


# page path prefix -> keys, most specific first
RULES = [
    ("/guides/registration-plates-explained/", ["plates_stats", "season", "models", "check"]),
    ("/about-the-data/", ["gap", "report", "models", "electric"]),
    ("/registrations-vs-licensing/", ["data", "models", "report", "electric"]),
    ("/motor-tax-calculator/", ["check", "buy", "imports", "electric"]),
    ("/guides/check-motor-tax-and-nct/", ["calc", "check", "imports", "models"]),
    ("/guides/", ["check", "models", "electric", "imports"]),
    ("/car-check-comparison/", ["imports", "models", "tax", "buy"]),
    ("/where-to-buy-a-car/", ["calc", "models", "imports", "check"]),
    ("/car-insurance/", ["calc", "models", "check", "buy"]),
    ("/buying-tools/", ["models", "imports", "electric", "plates"]),
    ("/insights/", ["report", "models", "electric", "imports"]),
    ("/reports/", ["models", "electric", "imports", "check"]),
    ("/electric/", ["models", "check", "buy", "makes"]),
    ("/models/", ["electric", "check", "buy", "makes"]),
    ("/new-vs-used/", ["check", "calc", "models", "counties"]),
    ("/commercial/", ["makes", "counties", "check", "electric"]),
    ("/engine-size/", ["calc", "models", "electric", "check"]),
    ("/licensing/", ["electric", "models", "vans", "check"]),
    ("/make/", ["models", "check", "buy", "electric"]),
    ("/county/", ["electric", "imports", "check", "buy"]),
    ("/new-cars/", ["report", "models", "electric", "check"]),
    ("/used-imports/", ["check", "imports", "calc", "buy"]),
    ("/explore/", ["models", "electric", "check", "buy"]),
]
DEFAULT = ["models", "electric", "check", "buy"]
SKIP = ("/", "/privacy/", "/404.html")

CSS = ('<style>.rel{max-width:1400px;margin:28px auto 8px;padding:0 4px}.rel h2{font-size:15px;font-weight:600;color:#e8eaed;margin:0 0 10px}'
       '.rel-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px}'
       '.rel a{display:flex;flex-direction:column;gap:3px;padding:12px 14px;border:1px solid #2a2f38;border-radius:10px;background:#161b22;text-decoration:none;transition:border-color .15s}'
       '.rel a:hover{border-color:#2F6FED}.rel b{font-size:14px;color:#e8eaed;font-weight:600}.rel span{font-size:13px;color:#8b949e;line-height:1.45}'
       '@media(max-width:900px){.rel-grid{grid-template-columns:repeat(2,minmax(0,1fr))}}</style>')


def block(path, L):
    keys = next((k for p, k in RULES if path.startswith(p)), DEFAULT)
    items = "".join(f'<a href="{L[k][0]}"><b>{escape(L[k][1])}</b><span>{escape(L[k][2])}</span></a>' for k in keys if L[k][0] != path)
    return f'{START}\n<section class="rel" aria-label="Related on CarStats.ie">{CSS}<h2>Related on CarStats.ie</h2><div class="rel-grid">{items}</div></section>\n{END}'


# "See the numbers" strip near the top of the pages where most Google visitors land.
# page -> (keys, text it goes after or before, "after" | "before")
NEXT = {
    "/guides/registration-plates-explained/": (["plates_stats", "models"], "</p>\n", "after"),
    "/guides/check-motor-tax-and-nct/": (["imports", "models"], "</p>\n", "after"),
    "/car-check-comparison/": (["imports", "models"], '  <div class="disclaimer">', "before"),
    "/where-to-buy-a-car/": (["models", "imports"], '  <div class="disclaimer">', "before"),
    "/car-insurance/": (["models", "electric"], '  <div class="disclaimer">', "before"),
}
NCSS = ('<style>.next-step{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;width:100%;margin:16px 0}'
        '.next-step a,.post-article .next-step a{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:11px 14px;border:1px solid #2F6FED;'
        'border-radius:10px;background:#161b22;text-decoration:none}.next-step a:hover{background:#1c222c}'
        '.next-step b{display:block;font-size:14px;color:#e8eaed;font-weight:600}.next-step span{font-size:13px;color:#8b949e;line-height:1.4}'
        '.next-step i{font-style:normal;color:#4f8cff;font-size:18px}@media(max-width:600px){.next-step{grid-template-columns:1fr}}</style>')


def next_step(path, s, L):
    s = re.sub(re.escape(NSTART) + r".*?" + re.escape(NEND) + r"\n?", "", s, flags=re.S)
    if path not in NEXT:
        return s
    keys, anchor, side = NEXT[path]
    items = "".join(f'<a href="{L[k][0]}"><span><b>{escape(L[k][1])}</b>{escape(L[k][2])}</span><i aria-hidden="true">→</i></a>' for k in keys)
    b = f'{NSTART}\n<div class="next-step">{NCSS}{items}</div>\n{NEND}\n'
    i = s.find(anchor, max(s.find('<div class="post-article">'), 0) if side == "after" else s.index("<main"))
    if i < 0:
        print("next step: no place on", path)
        return s
    i += len(anchor) if side == "after" else 0
    return s[:i] + b + s[i:]


def main():
    L = links(facts())
    n = 0
    for f in glob.glob(os.path.join(BASE, "**", "index.html"), recursive=True):
        rel = os.path.relpath(f, BASE)
        if rel.startswith(("_", ".")) or "/_" in rel:
            continue
        path = "/" + os.path.dirname(rel).replace(os.sep, "/") + "/" if os.path.dirname(rel) else "/"
        if path in SKIP:
            continue
        s = open(f, encoding="utf-8").read()
        if 'name="carstats-redirect"' in s or "http-equiv=\"refresh\"" in s:
            continue
        s = re.sub(re.escape(START) + r".*?" + re.escape(END) + r"\n?", "", s, flags=re.S)
        s = next_step(path, s, L)
        b = block(path, L) + "\n"
        if '<section class="feedback-section">' in s:
            s = s.replace('<section class="feedback-section">', b + '<section class="feedback-section">', 1)
        elif "<footer" in s:
            i = s.index("<footer")
            s = s[:i] + b + s[i:]
        else:
            continue
        open(f, "w", encoding="utf-8", newline="\n").write(s)
        n += 1
    print("related block on", n, "pages")


if __name__ == "__main__":
    main()
