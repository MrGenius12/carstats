"""
CarStats.ie | Build /car-insurance/ page (idempotent)

Uses /where-to-buy-a-car/index.html as the template (head, styles,
header, footer, cookie banner) and swaps in the car insurance content.
Also adds the page to the Buying Tools dropdown on every page and a
card on the /buying-tools/ hub. Safe to run more than once.

Usage:
    python _tools/build_car_insurance_page.py
"""
import os
import re

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SLUG = "car-insurance"
TITLE = "Car Insurance in Ireland: Where to Compare and Buy"
DESC = ("Independent guide to buying car insurance in Ireland: comparison sites, "
        "brokers and direct insurers compared, plus average premiums from Central Bank NCID data.")
OG_DESC = "Comparison sites, brokers and direct insurers in Ireland compared, with average premium data 2011 to 2025."
REVIEWED = "30 November 2026"

# NCID Private Motor Insurance Report 8 (Central Bank of Ireland, Oct 2026), Table 1:
# gross written premium (EUR m) / written policies (000s)
NCID = [
    (2011, 1852, 889), (2012, 1891, 843), (2013, 1871, 807), (2014, 1865, 852),
    (2015, 1832, 960), (2016, 1835, 1203), (2017, 1859, 1340), (2018, 1895, 1321),
    (2019, 2045, 1362), (2020, 2133, 1326), (2021, 2194, 1299), (2022, 2226, 1241),
    (2023, 2268, 1292), (2024, 2327, 1465), (2025, 2410, 1579),
]
NCID_URL = ("https://www.centralbank.ie/statistics/data-and-analysis/"
            "national-claims-information-database/ncid-private-motor-insurance")


def avg_series():
    return [(y, round(p * 1_000_000 / (n * 1000))) for y, n, p in NCID]


def chart_svg(W=760, H=280, L=52, R=20, T=24, B=36, fs=11, lfs=12, r=3.5, years=None, cls="chart-desktop"):
    s = avg_series()
    lo, hi = 400, 750
    years = years or [y for y, _ in s if y % 2 == 1 or y == 2025]
    xs = lambda i: L + i * (W - L - R) / (len(s) - 1)
    ys = lambda v: T + (hi - v) * (H - T - B) / (hi - lo)
    grid = []
    step = 50 if cls == "chart-desktop" else 100
    for v in range(400, 751, step):
        y = ys(v)
        grid.append(f'<line x1="{L}" x2="{W-R}" y1="{y:.1f}" y2="{y:.1f}" stroke="#2a2f38" stroke-width="1"/>'
                    f'<text x="{L-6}" y="{y+fs/3:.1f}" text-anchor="end" font-size="{fs}" fill="#8b949e">&#8364;{v}</text>')
    xl = []
    for i, (yr, _) in enumerate(s):
        if yr in years:
            xl.append(f'<text x="{xs(i):.1f}" y="{H-10}" text-anchor="middle" font-size="{fs}" fill="#8b949e">{yr}</text>')
    pts = " ".join(f"{xs(i):.1f},{ys(v):.1f}" for i, (_, v) in enumerate(s))
    dots = [f'<circle cx="{xs(i):.1f}" cy="{ys(v):.1f}" r="{r}" fill="#4f8cff"><title>{yr}: &#8364;{v}</title></circle>'
            for i, (yr, v) in enumerate(s)]
    labels = []
    for yr, anchor, dy in ((2013, "middle", lfs + 6), (2017, "middle", -lfs + 2), (2022, "middle", lfs + 6), (2025, "end", -lfs + 2)):
        i = yr - 2011
        v = s[i][1]
        labels.append(f'<text x="{xs(i):.1f}" y="{ys(v)+dy:.1f}" text-anchor="{anchor}" font-size="{lfs}" '
                      f'font-weight="600" fill="#e8eaed">&#8364;{v}</text>')
    return (f'<svg class="{cls}" viewBox="0 0 {W} {H}" role="img" aria-label="Average private motor insurance premium per policy in Ireland, 2011 to 2025" '
            f'xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto">'
            + "".join(grid) + "".join(xl)
            + f'<polyline points="{pts}" fill="none" stroke="#4f8cff" stroke-width="2.5" stroke-linejoin="round"/>'
            + "".join(dots) + "".join(labels) + "</svg>")


def chart_both():
    mobile = chart_svg(W=360, H=250, L=44, R=14, T=22, B=30, fs=12, lfs=13, r=3,
                       years=[2011, 2015, 2019, 2025], cls="chart-mobile")
    return chart_svg() + mobile


def ext(url, text):
    return f'<a href="{url}" target="_blank" rel="noopener">{text}</a>'


EXTRA_CSS = """
  .content-block { width: 100%; max-width: 1200px; margin-bottom: 24px; }
  .stat-row { width: 100%; max-width: 1200px; display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-bottom: 22px; }
  .stat-card { background: #161b22; border: 1px solid #2a2f38; border-radius: 12px; padding: 16px 18px; }
  .stat-card .stat-value { font-size: 24px; font-weight: 700; color: #fff; font-variant-numeric: tabular-nums; }
  .stat-card .stat-label { font-size: 13px; color: #8b949e; margin-top: 4px; line-height: 1.5; }
  .chart-card { width: 100%; max-width: 1200px; background: #161b22; border: 1px solid #2a2f38; border-radius: 12px; padding: 18px 20px 12px; margin-bottom: 28px; }
  .chart-card h2 { font-size: 16px; font-weight: 600; color: #fff; margin-bottom: 2px; }
  .chart-card .chart-sub { font-size: 13px; color: #8b949e; margin-bottom: 10px; }
  .chart-card .chart-note { font-size: 12px; color: #6e7681; margin-top: 6px; }
  .section-title { width: 100%; max-width: 1200px; font-size: 17px; font-weight: 600; color: #fff; margin: 4px 0 10px; }
  .section-intro { width: 100%; max-width: 1200px; font-size: 14px; color: #8b949e; margin-bottom: 12px; line-height: 1.6; }
  .sources { font-size: 13px; color: #8b949e; line-height: 1.8; }
  .sources a { color: #4f8cff; }
  .chart-mobile { display: none; }
  .chart-desktop { display: block; }
  @media (max-width: 600px) { .chart-desktop { display: none; } .chart-mobile { display: block; } }
  @media (max-width: 900px) { .stat-row { grid-template-columns: repeat(2, 1fr); } }
"""


def main_html():
    s = dict(avg_series())
    aggregators = [
        (ext("https://www.bonkers.ie/compare-car-insurance/", "bonkers.ie"), "Comparison site",
         "AIG, Aviva, Fastnet Underwriting, Zurich", "Compares direct-insurer quotes side by side and sells online, no broker fee"),
        (ext("https://www.chill.ie/car-insurance/", "Chill Insurance"), "Broker",
         "Panel of 14 insurers", "Online quote form, one quote per insurer on the panel"),
        (ext("https://www.theaa.ie/car-insurance.aspx", "AA Insurance"), "Broker",
         "13 insurance schemes", "Member perks such as breakdown and fuel discounts"),
        (ext("https://www.quotedevil.ie/car-insurance", "Quote Devil"), "Broker",
         "Panel of Irish insurers", "Young drivers, high-performance cars and other non-standard cover"),
        (ext("https://www.anpostinsurance.ie/car-insurance", "An Post Insurance"), "Broker",
         "Aviva, FBD, AIG, Allianz", "Compares its own panel and shows the best price online"),
    ]
    direct = [
        (ext("https://www.aviva.ie/insurance/car-insurance/", "Aviva"), "Insurer", "Aviva", "Online discount for new policies"),
        (ext("https://www.axa.ie/", "AXA"), "Insurer", "AXA", "Also underwrites AIB Car Insurance"),
        (ext("https://www.allianz.ie/", "Allianz"), "Insurer", "Allianz", "Also on several broker panels"),
        (ext("https://www.fbd.ie/", "FBD"), "Insurer", "FBD", "Irish-owned, branch network nationwide"),
        (ext("https://www.zurich.ie/", "Zurich"), "Insurer", "Zurich", "Also quoted on bonkers.ie"),
        (ext("https://www.libertyinsurance.ie/", "Liberty Insurance"), "Insurer", "Liberty", "Formerly Quinn Insurance"),
        (ext("https://www.123.ie/", "123.ie"), "Direct brand", "RSA (Intact)", "Online since 2002, black box option for young drivers"),
        (ext("https://www.revolut.com/en-IE/car-insurance/", "Revolut"), "App-based", "AIG", "Quote and manage the policy in the Revolut app"),
        (ext("https://aib.ie/our-products/insurance/car-insurance", "AIB Car Insurance"), "Bank-branded", "AXA", "Quote runs on an AXA-managed website"),
    ]

    def rows(data):
        out = []
        for name, typ, under, note in data:
            out.append(f'        <tr>\n          <td class="field-col">{name}</td>\n          <td>{typ}</td>\n'
                       f'          <td class="wrap">{under}</td>\n          <td class="wrap">{note}</td>\n        </tr>')
        return "\n".join(out)

    def table(data, h3):
        return f"""  <div class="table-wrapper wide">
    <table class="compare-table">
      <thead>
        <tr>
          <th class="field-col">Provider</th>
          <th>Type</th>
          <th>{h3}</th>
          <th>Notes</th>
        </tr>
      </thead>
      <tbody>
{rows(data)}
      </tbody>
    </table>
  </div>"""

    return f"""<main>
  <div class="breadcrumb"><a href="/">CarStats.ie</a> / <a href="/buying-tools/">Buying Tools</a> / Car Insurance</div>

  <div class="page-heading">
    <h1>Car Insurance in Ireland: Where to Compare and Buy</h1>
    <p>What car insurance costs on average, and the comparison sites, brokers and insurers that sell it, side by side.</p>
  </div>

  <div class="disclaimer">
    <strong>Independent comparison.</strong> This page was compiled by CarStats.ie from each provider's public pages and from Central Bank of Ireland statistics. CarStats.ie does not sell or arrange insurance, does not give quotes or advice, and is not affiliated with any provider below. Prices, panels and features change often, so confirm details with the provider. <strong>Last reviewed: {REVIEWED}.</strong>
  </div>

  <div class="stat-row">
    <div class="stat-card"><div class="stat-value">&#8364;{s[2025]}</div><div class="stat-label">Average premium per policy, 2025, up 4% on 2024</div></div>
    <div class="stat-card"><div class="stat-value">2.41m</div><div class="stat-label">Private motor policies written in 2025</div></div>
    <div class="stat-card"><div class="stat-value">&#8364;{s[2017]}</div><div class="stat-label">Peak average premium, reached in 2017</div></div>
    <div class="stat-card"><div class="stat-value">60%</div><div class="stat-label">Share of 2025 premium spent on claims</div></div>
  </div>

  <div class="chart-card">
    <h2>Average car insurance premium in Ireland, 2011 to 2025</h2>
    <div class="chart-sub">Average written premium per private motor policy, euro</div>
    {chart_both()}
    <div class="chart-note">Source: Central Bank of Ireland, NCID Private Motor Insurance Report 8 (October 2026), Table 1. Calculated as gross written premium divided by written policies.</div>
  </div>

  <h2 class="section-title">Comparison sites and brokers</h2>
  <p class="section-intro">These get quotes from several insurers in one go. A broker arranges the policy with the insurer, a comparison site lists quotes from the insurers it works with. Third-party intermediaries handled <strong>46%</strong> of private motor premium over 2011 to 2025.</p>
{table(aggregators, "Insurers compared")}

  <h2 class="section-title">Insurers and direct brands</h2>
  <p class="section-intro">These sell their own policies, online or by phone. Some are also available through the brokers above, so it is worth checking the same insurer both ways.</p>
{table(direct, "Underwritten by")}

  <section class="content-block">
    <h2>Why there is no price estimate by car model</h2>
    <p>In Ireland the price of a policy depends mostly on the driver, not the car. Age, driving experience, no claims bonus, penalty points, address and annual mileage all weigh heavily, and every insurer prices that risk its own way. The same car can be quoted very differently for two drivers, or by two insurers for the same driver. A single "average price for a Hyundai i20" would mislead more than it helps, so the only reliable figure is a real quote.</p>
  </section>

  <section class="content-block">
    <h2>Types of cover</h2>
    <ul>
      <li><strong>Third party.</strong> The legal minimum. Covers damage or injury caused to other people.</li>
      <li><strong>Third party, fire and theft.</strong> Adds cover if the car is stolen or damaged by fire.</li>
      <li><strong>Comprehensive.</strong> Adds damage to the car itself. It is not always dearer than third party, so compare both.</li>
    </ul>
  </section>

  <section class="content-block">
    <h2>What to look for</h2>
    <ul>
      <li>Compare at renewal instead of accepting the renewal notice, and get both a broker quote and a direct quote.</li>
      <li>Compare the excess, windscreen cover, courtesy car and driving other cars, not just the price.</li>
      <li>Check the total cost of paying monthly. Instalments often carry interest.</li>
      <li>Ask about no claims bonus protection and what it actually covers.</li>
      <li>Check that the provider is on the {ext("https://registers.centralbank.ie/", "Central Bank of Ireland register")} before paying.</li>
      <li>Before buying a used car, run the registration on the <a href="/car-check-comparison/">Car Check Tools</a> page. Some insurers ask about imports and previous write-offs.</li>
    </ul>
  </section>

  <section class="content-block">
    <h2>Sources</h2>
    <p class="sources">
      {ext(NCID_URL, "Central Bank of Ireland, NCID Private Motor Insurance reports")}<br>
      {ext("https://www.ccpc.ie/consumers/cars/car-insurance/", "CCPC, car insurance consumer guide")}<br>
      Provider details: each provider's own website, linked in the tables above.
    </p>
  </section>
</main>"""


def build_page():
    tpl = open(os.path.join(BASE, "where-to-buy-a-car", "index.html"), encoding="utf-8").read()
    old_title = re.search(r"<title>(.*?)</title>", tpl).group(1)
    html = tpl.replace(old_title, TITLE)
    html = re.sub(r'(<meta name="description" content=")[^"]*', lambda m: m.group(1) + DESC, html)
    html = re.sub(r'(<meta (?:property="og|name="twitter):description" content=")[^"]*', lambda m: m.group(1) + OG_DESC, html)
    html = html.replace("/where-to-buy-a-car/", f"/{SLUG}/")
    # breadcrumb JSON-LD name
    html = html.replace('"name": "Where to Buy a Car", "item": "https://carstats.ie/car-insurance/"',
                        '"name": "Car Insurance", "item": "https://carstats.ie/car-insurance/"')
    html = re.sub(r"<main>.*?</main>", lambda m: main_html(), html, flags=re.S)
    html = html.replace("</style>", EXTRA_CSS + "</style>", 1)
    # the global replace above also rewrote the nav link; restore it
    html = html.replace(f'<a href="/{SLUG}/">Where to Buy a Car</a>', '<a href="/where-to-buy-a-car/">Where to Buy a Car</a>')
    os.makedirs(os.path.join(BASE, SLUG), exist_ok=True)
    open(os.path.join(BASE, SLUG, "index.html"), "w", encoding="utf-8").write(html)


NAV_OLD = '        <a href="/car-check-comparison/">Car Check Tools</a>\n      </div>'
NAV_NEW = ('        <a href="/car-check-comparison/">Car Check Tools</a>\n'
           f'        <a href="/{SLUG}/">Car Insurance</a>\n      </div>')


def patch_nav():
    n = 0
    for root, dirs, files in os.walk(BASE):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {"_tools", "content", "site-assets"}]
        if "index.html" in files:
            p = os.path.join(root, "index.html")
            h = open(p, encoding="utf-8").read()
            if f'href="/{SLUG}/">Car Insurance</a>' in h or NAV_OLD not in h:
                continue
            open(p, "w", encoding="utf-8").write(h.replace(NAV_OLD, NAV_NEW, 1))
            n += 1
    return n


CARD = f"""    <a class="tool-card" href="/{SLUG}/">
      <h2>Car Insurance</h2>
      <p>Comparison sites, brokers and direct insurers side by side, with average premium data from the Central Bank.</p>
      <span>Compare insurance options &rarr;</span>
    </a>
  </div>
</main>"""


def patch_hub():
    p = os.path.join(BASE, "buying-tools", "index.html")
    h = open(p, encoding="utf-8").read()
    if f'class="tool-card" href="/{SLUG}/"' in h:
        return False
    h = h.replace("  </div>\n</main>", CARD, 1)
    open(p, "w", encoding="utf-8").write(h)
    return True


if __name__ == "__main__":
    build_page()
    print("nav patched on", patch_nav(), "pages")
    print("hub card added:", patch_hub())
