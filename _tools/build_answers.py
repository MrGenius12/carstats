"""
CarStats.ie | Short answers with live figures, for people and for AI assistants.

answers()  -> list of (question, answer_html) used by build_home.py for the
              "Quick answers" card and its FAQPage structured data.
main()     -> writes /llms.txt: what the site is, the key pages, and the latest figures,
              so AI tools can find and cite the right page.
Run after the other builders:  python _tools/build_answers.py
"""

import datetime as dt
import glob
import json
import os
import re
import sys

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "_tools"))
import static_figures as sf  # noqa: E402

DATA = os.path.join(BASE, "site-assets", "data")
MONTHS = sf.MONTHS


def load(n):
    return json.load(open(os.path.join(DATA, n), encoding="utf-8"))


def plate_text(today=None):
    d = today or dt.date.today()
    yy = d.year % 100
    half = 1 if d.month <= 6 else 2
    cur = f"{yy}{half}"
    nxt = f"{yy}2" if half == 1 else f"{(yy + 1) % 100}1"
    start = f"1 July {d.year}" if half == 1 else f"1 January {d.year + 1}"
    span = f"1 January to 30 June {d.year}" if half == 1 else f"1 July to 31 December {d.year}"
    return cur, nxt, start, span


def figures():
    new, used, com = load("new_cars.json"), load("used_cars.json"), load("commercial.json")
    E = new["engines"]
    year = max(new["years"])
    fn, fu = sf.facts(new["monthly"], E, year), sf.facts(used["monthly"], E, year)
    lcv = next(s for s in com["segments"] if s["id"] == "lcv")
    fl = sf.facts(lcv["monthly"], E, year)
    mk = new["years"][year]["Make"]
    cty = new["years"][year]["County"]
    # best-selling model so far this year (CSO)
    mod = load("models.json")
    idx = [str(i) for i, m in enumerate(mod["months"]) if m[:4] == str(year)]
    tops = sorted(((m["n"], sum(m["m"].get(i, 0) for i in idx)) for m in mod["models"]), key=lambda r: -r[1])
    last_cso = mod["months"][-1]
    reports = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(BASE, "reports", "20*", "index.html")))
    return dict(year=int(year), fn=fn, fu=fu, fl=fl, makes=mk, counties=cty, models=tops[:3], cso_to=last_cso,
                last_new=sf.total_row(new["monthly"][-1]), last_used=sf.total_row(used["monthly"][-1]),
                last_ev=new["monthly"][-1][E.index("Electric") + 1] / max(1, sf.total_row(new["monthly"][-1])) * 100,
                report=reports[-1] if reports else None, latest=new["latest_month"])


def _period(f):
    return sf.period_words(f["year"], f["last_m"])


def answers():
    F = figures()
    fn, fu, fl, y = F["fn"], F["fu"], F["fl"], F["year"]
    chg = lambda f: (f", {abs(f['change']):.1f}% {'more' if f['change'] >= 0 else 'fewer'} than in the same months of {f['year'] - 1}"  # noqa: E731
                     if f["change"] is not None else "")
    m1, m2, m3 = (sf.nice(r[0]) for r in F["makes"][:3])
    cur, nxt, start, span = plate_text()
    cso_m = f"{MONTHS[int(F['cso_to'][5:]) - 1]} {F['cso_to'][:4]}"
    rep = F["report"]
    rep_name = f"{MONTHS[int(rep[5:]) - 1]} {rep[:4]}" if rep else ""
    a = [
        (f"How many new cars have been registered in Ireland in {y}?",
         f"{_period(fn)[0].upper() + _period(fn)[1:]}, {sf.fmt(fn['cur'])} new cars were registered in Ireland{chg(fn)}. "
         f'See <a href="/new-cars/">new car registrations</a> for every month, make and county.'),
        (f"What share of new cars in Ireland are electric?",
         f"{fn['ev_share']:.1f}% of new cars registered {_period(fn)} were fully electric"
         + (f", against {fn['ev_share_prev']:.1f}% a year earlier" if fn["ev_share_prev"] is not None else "")
         + '. See <a href="/electric/">electric cars in Ireland</a>.'),
        (f"What is the best-selling car brand in Ireland in {y}?",
         f"{m1} is the top make for new cars {_period(fn)}, with {sf.fmt(sf.total_row(F['makes'][0]))} registrations, "
         f'followed by {m2} and {m3}. See <a href="/make/">registrations by make</a>.'),
        (f"What is the best-selling car model in Ireland in {y}?",
         f"The {F['models'][0][0]} is the best-selling model from January to {cso_m}, with {sf.fmt(F['models'][0][1])} cars, "
         f"then the {F['models'][1][0]} and the {F['models'][2][0]} (CSO data). "
         f'See <a href="/models/">car models</a>.'),
        (f"How many used cars are imported into Ireland?",
         f"{_period(fu)[0].upper() + _period(fu)[1:]}, {sf.fmt(fu['cur'])} used cars were imported and registered in Ireland{chg(fu)}. "
         f'See <a href="/used-imports/">used imports</a> and <a href="/new-vs-used/">new vs used</a>.'),
        (f"How many new vans are registered in Ireland?",
         f"{_period(fl)[0].upper() + _period(fl)[1:]}, {sf.fmt(fl['cur'])} new vans were registered{chg(fl)}. "
         f'See <a href="/commercial/">vans, trucks and buses</a>.'),
        (f"When does the {nxt} reg plate start?",
         f"Cars first registered from {span} carry the {cur} plate. The {nxt} plate starts on {start}. "
         f'See <a href="/guides/registration-plates-explained/">Irish registration plates explained</a>.'),
        ("How much is motor tax on a car in Ireland?",
         "It depends on when the car was first registered: by CO2 band for cars from July 2008 (from €120 to €2,400 a year) and by engine size "
         "for older cars (from €199 to €1,809). Electric cars pay €120. "
         'Work it out with the <a href="/motor-tax-calculator/">motor tax calculator</a>.'),
        ("How can I check if a car is taxed or has a valid NCT?",
         'Motor tax and NCT status can be checked for free with the registration number. '
         'See <a href="/guides/check-motor-tax-and-nct/">how to check motor tax and NCT</a> and '
         '<a href="/car-check-comparison/">car history check services compared</a>.'),
    ]
    if rep:
        a.insert(1, (f"How many cars were sold in Ireland last month?",
                     f"In {rep_name}, {sf.fmt(F['last_new'])} new cars were registered in Ireland and {sf.fmt(F['last_used'])} used cars "
                     f"were imported. {F['last_ev']:.1f}% of the new cars were fully electric. "
                     f'The <a href="/reports/{rep}/">{rep_name} market report</a> has the top makes, models and counties. '
                     'Registrations are the usual measure of car sales, but they include cars registered by dealers before they are sold '
                     '(<a href="/about-the-data/">about the data</a>).'))
    return a


def faq_ld(items):
    strip = lambda h: re.sub(r"<[^>]+>", "", h)  # noqa: E731
    return {"@context": "https://schema.org", "@type": "FAQPage",
            "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": strip(a)}} for q, a in items]}


PAGES = [
    ("/new-cars/", "New car registrations", "monthly and yearly totals by make, model, fuel type, transmission and county"),
    ("/used-imports/", "Used car imports", "used cars imported into Ireland and registered here"),
    ("/electric/", "Electric cars", "EV share, electric makes and models, counties"),
    ("/models/", "Car models", "best-selling models by month and fuel type (CSO data)"),
    ("/engine-size/", "Engine size", "new cars and used imports by cc range, make, county and month (CSO data)"),
    ("/new-vs-used/", "New vs used", "new registrations against used imports by make and county"),
    ("/commercial/", "Vans, trucks and buses", "new and used commercial vehicles"),
    ("/licensing/", "All vehicle types", "every vehicle licensed for the first time: cars, goods vehicles, motorcycles, tractors (CSO)"),
    ("/make/", "Makes", "one page per car brand"),
    ("/county/", "Counties", "one page per county"),
    ("/reports/", "Monthly reports", "the market month by month in plain words"),
    ("/explore/", "Explore", "filter registrations by make, model, fuel and county"),
    ("/guides/registration-plates-explained/", "Irish registration plates explained", "what 261, 262 and county codes mean"),
    ("/guides/check-motor-tax-and-nct/", "Check motor tax and NCT", "free official checks by registration number"),
    ("/about-the-data/", "About the data", "registrations (SIMI) vs first licensing (CSO), pre-registration"),
    ("/registrations-vs-licensing/", "Registered vs taxed", "new cars registered but not taxed, every year since 2010 and by make"),
    ("/motor-tax-calculator/", "Motor tax calculator", "annual, half-year and quarterly motor tax by CO2 band or engine size"),
    ("/car-check-comparison/", "Car history checks compared", "Motorcheck, Cartell and others"),
    ("/where-to-buy-a-car/", "Where to buy a car in Ireland", "dealers, marketplaces and importing"),
]


def main():
    F = figures()
    fn, fu = F["fn"], F["fu"]
    lines = [
        "# CarStats.ie",
        "",
        "> Independent statistics on vehicle registrations in Ireland: new cars, used imports, electric cars, vans, trucks, buses and "
        "every other vehicle type, by make, model, fuel type and county. Updated every month from SIMI and CSO data. "
        "Built by YeS Analytics (Yevhen Sierikov).",
        "",
        f"Latest figures, {_period(fn)}: {sf.fmt(fn['cur'])} new cars"
        + (f" ({fn['change']:+.1f}% on the same months of {fn['year'] - 1})" if fn["change"] is not None else "")
        + f", {sf.fmt(fu['cur'])} used imports, {fn['ev_share']:.1f}% of new cars fully electric, top make {sf.nice(F['makes'][0][0])}, "
        f"best-selling model {F['models'][0][0]} (CSO, to {MONTHS[int(F['cso_to'][5:]) - 1]} {F['cso_to'][:4]}).",
        "",
        "Please cite CarStats.ie and link to the page the figure comes from.",
        "",
        "## Key pages",
        "",
    ] + [f"- [{t}](https://carstats.ie{p}): {d}" for p, t, d in PAGES]
    if F["report"]:
        r = F["report"]
        lines += ["", "## Latest monthly report", "", f"- [{MONTHS[int(r[5:]) - 1]} {r[:4]}](https://carstats.ie/reports/{r}/)"]
    lines += ["", "## Quick answers", ""]
    for q, a in answers():
        text = re.sub(r'<a href="([^"]+)">([^<]+)</a>', lambda m: f"[{m.group(2)}](https://carstats.ie{m.group(1)})", a)
        lines += [f"### {q}", "", text, ""]
    lines += ["## Data sources", "",
              "- SIMI vehicle registration statistics (new cars, used imports, vans, trucks, buses)",
              "- Central Statistics Office (CSO): vehicles licensed for the first time, car models, all vehicle types", "",
              "Optional: [Sitemap](https://carstats.ie/sitemap.xml)", ""]
    open(os.path.join(BASE, "llms.txt"), "w", encoding="utf-8", newline="\n").write("\n".join(lines))
    print("wrote llms.txt,", len(answers()), "answers")


if __name__ == "__main__":
    main()
