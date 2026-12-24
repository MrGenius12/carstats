"""
CarStats.ie | About the data (/about-the-data/)

What the numbers on the site count: registrations (SIMI) and first licensing (CSO), why
they differ (dealer pre-registration, timing), used imports, year to date, plate periods.
The SIMI vs CSO table is computed from the site's own data files, so it stays current.
    python _tools/build_about_data.py
"""

import json
import os
import re
import sys
from html import escape

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(BASE, "_tools"))
from build_commercial import PAGE_CSS, TEMPLATE  # noqa: E402
import static_figures as sf  # noqa: E402

PATH = "/about-the-data/"
DATA = os.path.join(BASE, "site-assets", "data")


def load(n):
    return json.load(open(os.path.join(DATA, n), encoding="utf-8"))


def compare_rows():
    """Full years: SIMI registrations against CSO first licensing, new and used private cars."""
    new, used, lic = load("new_cars.json"), load("used_cars.json"), load("licensing.json")
    cars = next(c for c in lic["classes"] if c["id"] == "cars")
    years = [str(y) for y in lic["years"]]
    out = []
    for y in years[-4:]:
        if not any(r[0] == f"{y}-12" for r in new["monthly"]):
            continue
        sn = sum(sum(r[1:]) for r in new["monthly"] if r[0][:4] == y)
        su = sum(sum(r[1:]) for r in used["monthly"] if r[0][:4] == y)
        i = years.index(y)
        cn, cu = cars["total"]["new"][i], cars["total"]["used"][i]
        out.append((y, sn, cn, su, cu))
    return out


FAQ = [
    ("Are car registrations the same as car sales?",
     "Not quite. A new car is registered when it gets its Irish number plate, and a dealer can register a car before it is sold. "
     "This is called pre-registration. The car then waits on the forecourt and is later sold as an ex-demo or nearly new car. "
     "Registrations are the figure the motor industry and the media usually report as sales, but they include these cars."),
    ("What does 'licensed for the first time' mean?",
     "It is the first time motor tax is paid on a vehicle in Ireland, which allows it to be used on public roads. "
     "The Central Statistics Office (CSO) publishes these figures each month, for every type of vehicle."),
    ("Which figure is closer to real demand?",
     "First licensing is closer to cars actually going on the road, because a car registered by a dealer but not yet sold is usually not taxed. "
     "It is still not an exact count of sales: a dealer can tax a demonstrator, and a buyer may tax a car some time after buying it."),
    ("What is a used import?",
     "A second-hand car brought into Ireland, mostly from the UK, and registered here for the first time after Vehicle Registration Tax (VRT) is paid. "
     "It gets an Irish plate with the year it was first registered anywhere, not the year it arrived."),
    ("What does YTD mean?",
     "Year to date: from January to the latest month with data. Changes are compared with the same months of the year before."),
]


CSS = """
  .dt-wrap { max-width: 900px; }
  .dt-wrap h2 { font-size: 19px; margin: 0 0 10px; color: #e8eaed; }
  .dt-wrap p, .dt-wrap li { font-size: 15px; line-height: 1.65; color: #c9d1d9; }
  .dt-wrap a { color: #4f8cff; }
  .dt-flow { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 10px; margin: 6px 0 4px; }
  .dt-step { background: #0f1419; border: 1px solid #2a2f38; border-radius: 10px; padding: 12px; position: relative; }
  .dt-step b { display: block; color: #e8eaed; font-size: 14px; margin-bottom: 4px; }
  .dt-step span { font-size: 13px; color: #8b949e; line-height: 1.45; display: block; }
  .dt-step .tag { display: inline-block; margin-top: 8px; font-size: 11px; font-weight: 600; letter-spacing: .03em; padding: 3px 8px; border-radius: 999px; }
  .tag.simi { background: rgba(51,140,237,.18); color: #79b4ff; }
  .tag.cso { background: rgba(0,168,136,.18); color: #3fd4b4; }
  .dt-two { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .dt-two > div { background: #0f1419; border: 1px solid #2a2f38; border-radius: 10px; padding: 14px 16px; }
  .dt-two h3 { margin: 0 0 6px; font-size: 15px; color: #e8eaed; }
  .dt-two ul { margin: 0; padding-left: 18px; }
  .dt-two li { font-size: 14px; }
  .dt-note { font-size: 13px; color: #8b949e; }
  .dt-wrap > .cv-card > ul { padding-left: 20px; margin: 0 0 8px; }
  .dt-wrap .cv-table td, .dt-wrap .cv-table th { white-space: nowrap; }
  @media (max-width: 700px) { .dt-flow { grid-template-columns: 1fr 1fr; } .dt-two { grid-template-columns: 1fr; } }
"""


def build():
    rows = compare_rows()
    trs = "".join(
        f"<tr><td>{y}</td><td>{sf.fmt(sn)}</td><td>{sf.fmt(cn)}</td><td>{sf.fmt(sn - cn)} ({(sn - cn) / sn * 100:.1f}%)</td>"
        f"<td>{sf.fmt(su)}</td><td>{sf.fmt(cu)}</td></tr>" for y, sn, cn, su, cu in rows)
    last = rows[-1] if rows else None
    gap_text = (f"In {last[0]}, {sf.fmt(last[1])} new cars were registered but {sf.fmt(last[2])} were licensed for the first time: "
                f"{sf.fmt(last[1] - last[2])} fewer, or {(last[1] - last[2]) / last[1] * 100:.1f}%. ") if last else ""
    body = f"""
<div class="cv-wrap dt-wrap">
  <div class="cv-card wide">
    <h2>In short</h2>
    <p>CarStats.ie shows how many vehicles are added to Irish roads each month: new cars, used imports, vans, trucks, buses and every other vehicle type. The figures come from two official sources that count slightly different moments in a vehicle's life.</p>
    <div class="dt-flow">
      <div class="dt-step"><b>1. Arrives</b><span>A new car reaches the dealer, or a used car is imported.</span></div>
      <div class="dt-step"><b>2. Registered</b><span>It gets its Irish number plate. A dealer can do this before the car is sold.</span><span class="tag simi">Counted by SIMI</span></div>
      <div class="dt-step"><b>3. Sold</b><span>A buyer takes it. For a pre-registered car this can be weeks or months later.</span></div>
      <div class="dt-step"><b>4. Taxed</b><span>Motor tax is paid for the first time and the car goes on the road.</span><span class="tag cso">Counted by the CSO</span></div>
    </div>
  </div>

  <div class="cv-card wide">
    <h2>Where the data comes from</h2>
    <p>Two official sources, each counting a different moment in a vehicle's life. CarStats.ie collects both automatically every month.</p>
    <div class="dt-two">
      <div><h3>Registrations: <a href="https://stats.simi.ie/" target="_blank" rel="noopener">SIMI</a></h3>
        <p class="dt-note">Society of the Irish Motor Industry, the trade body of the Irish motor industry. It publishes registrations of new and used imported vehicles each month.</p>
        <ul>
          <li>Vehicles getting an Irish registration for the first time, new and used imports.</li>
          <li>The figure the industry and the media report as "car sales".</li>
          <li>Includes cars registered by dealers before they are sold.</li>
          <li>Monthly, by make, engine type and county, out within days of the month end.</li>
        </ul>
        <p class="dt-note">Used on: <a href="/new-cars/">New Cars</a>, <a href="/used-imports/">Used Imports</a>, <a href="/electric/">Electric</a>, <a href="/commercial/">Vans, trucks and buses</a>, <a href="/new-vs-used/">New vs used</a>, make and county pages.</p></div>
      <div><h3>First licensing: <a href="https://www.cso.ie/en/methods/transport/vehiclelicensing" target="_blank" rel="noopener">CSO</a></h3>
        <p class="dt-note">Central Statistics Office, Ireland's national statistics office. Its figures come from the national vehicle register kept by the Department of Transport.</p>
        <ul>
          <li>Vehicles taxed for use on public roads for the first time.</li>
          <li>Closer to cars actually going on the road.</li>
          <li>Covers every vehicle type, including motorcycles and tractors, and gives car models month by month.</li>
          <li>Published by the Central Statistics Office a few weeks after the month ends.</li>
        </ul>
        <p class="dt-note">Used on: <a href="/licensing/">All vehicle types</a>, <a href="/models/">Car models</a>, <a href="/engine-size/">Engine size</a>.</p></div>
    </div>
  </div>
    <p class="dt-note" style="margin-top:12px">Brand logos come from the open <a href="https://github.com/filippofilip95/car-logos-dataset" rel="nofollow noopener">car-logos-dataset</a>. They are trademarks of their owners and are shown only to identify each make. Makes without a logo there are shown with their name.</p>

  <div class="cv-card wide">
    <h2>How far apart are they?</h2>
    <p>{gap_text}Part of the difference is dealer pre-registration, part is timing: a car registered in December may be taxed in January. For used imports the two figures are much closer.</p>
    <div style="overflow-x:auto"><table class="cv-table"><tr><th>Year</th><th>New cars registered (SIMI)</th><th>New cars licensed (CSO)</th><th>Difference</th><th>Used imports registered (SIMI)</th><th>Used imports licensed (CSO)</th></tr>{trs}</table></div>
    <p class="dt-note">Private cars, full years. The two sources also classify some vehicles differently, so small differences are normal. <a href="/registrations-vs-licensing/">See the gap every year since 2010 and by make</a>.</p>
  </div>

  <div class="cv-card wide">
    <h2>What is pre-registration?</h2>
    <p>Dealers and importers sometimes register new cars themselves, often at the end of a month or a year, to reach sales targets or gain market share. Those cars are then sold as ex-demo or nearly new cars, usually at a discount. Some pre-registration is ordinary business: demonstrators, press cars and company cars all need a plate. Because registration figures include these cars, they can show a busier market than the number of cars actually bought by drivers.</p>
  </div>

  <div class="cv-card wide hm-faq">
    <h2>Questions</h2>
    {''.join(f"<details><summary>{escape(q)}</summary><p>{a}</p></details>" for q, a in FAQ)}
  </div>

  <div class="cv-card wide">
    <h2>Other terms on the site</h2>
    <ul>
      <li><b>Used import:</b> a second-hand vehicle registered in Ireland for the first time, mostly from the UK.</li>
      <li><b>YTD (year to date):</b> January to the latest month with data, compared with the same months a year earlier.</li>
      <li><b>Plate periods:</b> cars registered from January to June carry a "1" plate (for example 261), from July to December a "2" plate (262). New car registrations peak in January and July. See <a href="/guides/registration-plates-explained/">Irish registration plates explained</a>.</li>
      <li><b>Engine types:</b> electric means fully battery electric. Plug-in hybrids and hybrids are counted separately.</li>
    </ul>
    <p class="dt-note">CarStats.ie is independent and not affiliated with SIMI or the CSO.</p>
  </div>
</div>
"""
    s = open(TEMPLATE, encoding="utf-8").read()
    title = "About the Data: Car Registrations vs Licensing in Ireland | CarStats.ie"
    h1 = "About the data"
    desc = ("What CarStats.ie counts: new car registrations from SIMI and vehicles licensed for the first time from the CSO, "
            "why they differ, and what pre-registration means.")
    url = "https://carstats.ie" + PATH
    s = re.sub(r"<title>.*?</title>", f"<title>{escape(title)}</title>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(desc) + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(title) + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": "https://carstats.ie/"},
        {"@type": "ListItem", "position": 2, "name": "About the data", "item": url}]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    faq_ld = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in FAQ]}
    s = s.replace("</head>", '<script type="application/ld+json">' + json.dumps(faq_ld) + "</script>\n</head>", 1)
    faq_css = re.search(r"  \.hm-faq details \{.*?\.hm-faq a \{[^}]*\}\n", open(os.path.join(BASE, "_tools", "build_home.py"), encoding="utf-8").read(), re.S)
    s = s.replace("</style>", PAGE_CSS + sf.CSS + CSS + (faq_css.group(0) if faq_css else "") + "</style>", 1)
    s = re.sub(r'<div class="breadcrumb">.*?</div>', '<div class="breadcrumb"><a href="/">CarStats.ie</a> / About the data</div>', s, count=1, flags=re.S)
    lead = "What the numbers on CarStats.ie count, where they come from, and why registrations are not quite the same as sales."
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)', lambda m: m.group(1) + h1 + m.group(2) + lead + m.group(3), s, count=1, flags=re.S)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', '', s)
    start = s.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s.index('<section class="feedback-section">')
    s = s[:start] + body + "\n  " + s[end:]
    s = re.sub(r"<script>\s*// Load the data date.*?</script>", "", s, count=1, flags=re.S)
    out = os.path.join(BASE, PATH.strip("/"), "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    print("built", PATH, rows)


if __name__ == "__main__":
    build()
