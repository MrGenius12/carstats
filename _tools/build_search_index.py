"""
CarStats.ie | Site search index

Walks every indexable page of the site and writes site-assets/data/search.json,
read by site-assets/js/search.js (the search button in the header):
    {"v": "<build>", "p": [[title, url, group, description, keywords, logo], ...]}

Pages marked noindex (redirects, previews) are left out. Keywords add the words people
type that a page does not spell out, such as "tax" for the motor tax calculator.
Runs in the workflow after the page builders.
"""
import html
import json
import os
import re
import time

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(BASE, "site-assets", "data", "search.json")
SKIP = {".git", ".github", "_tools", "_chatbot", "content", "site-assets", "node_modules", "__pycache__"}
LOGOS = os.path.join(BASE, "site-assets", "img", "makes")

# group by path, first match wins
GROUPS = [
    (r"^/make/[^/]+/$", "Makes"),
    (r"^/county/[^/]+/$", "Counties"),
    (r"^/reports/\d{4}/$", "Reports"),
    (r"^/reports/", "Reports"),
    (r"^/guides/", "Guides"),
    (r"^/insights/", "Insights"),
    (r"^/(buying-tools|car-check-comparison|where-to-buy-a-car|car-insurance|motor-tax-calculator)/", "Buying tools"),
    (r"^/(about|about-the-data|registrations-vs-licensing|privacy)/", "About"),
    (r".*", "Dashboards"),
]

# extra words people search for, by url
KEYWORDS = {
    "/": "home overview market ireland",
    "/new-cars/": "new car sales registrations brand new",
    "/used-imports/": "used imports second hand uk japan imported",
    "/electric/": "ev evs electric battery bev plug in charging zero emission",
    "/new-vs-used/": "import share new versus used",
    "/commercial/": "vans lcv trucks hgv buses lorries commercial vehicles",
    "/engine-size/": "engine size capacity cc litre displacement 1.0 1.6 2.0 small big engine cso",
    "/licensing/": "motorcycles motorbikes tractors cso first licensing all vehicle types",
    "/models/": "best selling model models cso",
    "/make/": "brands makes manufacturers all makes ranking",
    "/county/": "counties regions all counties ranking",
    "/explore/": "filters explore custom",
    "/motor-tax-calculator/": "tax road tax motor tax calculator co2 emissions band wltp nedc cost",
    "/car-check-comparison/": "reg check history check car check cartell motorcheck carvertical vin finance outstanding",
    "/where-to-buy-a-car/": "buy dealer donedeal carzone where to buy",
    "/car-insurance/": "insurance quote cover premium",
    "/guides/registration-plates-explained/": "plate plates number plate reg registration 261 262 251 252 year letters county code",
    "/guides/check-motor-tax-and-nct/": "nct test motor tax disc check expiry",
    "/reports/": "monthly report annual report review",
    "/about-the-data/": "source sources simi cso methodology data definitions registration",
    "/registrations-vs-licensing/": "pre registration pre-registered dealer gap licensing registrations",
    "/about/": "contact who yes analytics",
}


def strip_tags(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def page_info(path, url):
    s = open(path, encoding="utf-8", errors="ignore").read()
    head = s[:6000]
    if 'content="noindex"' in head or "http-equiv=\"refresh\"" in head:
        return None
    m = re.search(r"<title>(.*?)</title>", s, re.S)
    title = strip_tags(m.group(1)) if m else ""
    title = re.sub(r"\s*\|\s*CarStats\.ie\s*$", "", title)
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", s, re.S)
    h1 = strip_tags(h1.group(1)) if h1 else ""
    d = re.search(r'<meta name="description" content="([^"]*)"', s)
    desc = html.unescape(d.group(1)) if d else ""
    name = h1 or title
    if url == "/":
        name = "Home: Ireland's car market in numbers"
    return name, title, desc


def main():
    pages = []
    for root, dirs, files in os.walk(BASE):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith("."))
        if "index.html" not in files:
            continue
        rel = os.path.relpath(root, BASE).replace(os.sep, "/")
        url = "/" if rel == "." else f"/{rel}/"
        info = page_info(os.path.join(root, "index.html"), url)
        if not info:
            continue
        name, title, desc = info
        group = next(g for rx, g in GROUPS if re.match(rx, url))
        kw = KEYWORDS.get(url, "")
        logo = ""
        if group == "Makes":
            slug = url.split("/")[2]
            name = re.sub(r"\s+registrations in Ireland$", "", name)
            logo = slug if os.path.exists(os.path.join(LOGOS, slug + ".webp")) else ""
            kw += " make brand"
        elif group == "Counties":
            name = re.sub(r"^Car registrations in\s+", "", name)
            kw += " county co " + url.split("/")[2].replace("-", " ")
        elif group == "Reports":
            kw += " report"
        if title and title.lower() not in name.lower():
            kw += " " + title
        pages.append([name, url, group, desc[:160], kw.strip().lower(), logo])
    order = {g: i for i, (_, g) in enumerate(GROUPS)}
    pages.sort(key=lambda p: (order.get(p[2], 99), p[1]))
    json.dump({"v": time.strftime("%Y%m%d%H%M"), "p": pages}, open(OUT, "w", encoding="utf-8"),
              ensure_ascii=False, separators=(",", ":"))
    print("search index:", len(pages), "pages,", os.path.getsize(OUT) // 1024, "KB")


if __name__ == "__main__":
    main()
