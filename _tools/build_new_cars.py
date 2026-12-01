"""
CarStats.ie | /new-cars/ overview page

Builds /new-cars/ as a standalone overview of the new-car dashboards (same
embed as the homepage dashboard), and points "New Cars" links at it:
  * the header "Dashboards" dropdown on every page
  * the "Overview" tab on the new-car dashboard pages
  * the "New cars" side of the New cars / Used imports switch

The homepage and the existing new-car page URLs stay as they are.
Idempotent. Run from the repo root:
    python _tools/build_new_cars.py
    python update_sitemap.py
"""

import os
import re
import json
import html

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://carstats.ie"
SECTION = "new-cars"
TITLE = "New Car Registrations in Ireland: Dashboard"
H1 = "New Cars"
DESC = ("Overview of new cars registered in Ireland by make, model, engine type and county, "
        "based on SIMI data from 2010.")
NEW_CAR_PAGES = ["registrations-over-time", "monthly-trends-by-year", "cumulative-trends-by-year",
                 "same-month-by-year", "cumulative-month-by-year", "by-make", "top-30-models",
                 "top-10-makes-by-year", "top-10-models-by-year", "by-engine-type", "engine-type-by-year",
                 "engine-type-by-county", "by-transmission", "transmission-type-by-year", "by-county",
                 "map-view"]


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def relink(s):
    s = s.replace('<a href="/#dashboard">New Cars</a>', f'<a href="/{SECTION}/">New Cars</a>')
    # New cars side of the section switch on the used-imports overview
    s = re.sub(r'(<div class="section-switch"[^\n]*?<a href=")/#dashboard(")', rf"\1/{SECTION}/\2", s)
    return s


def build_page():
    s = read(os.path.join(BASE, "by-make", "index.html"))
    home = read(os.path.join(BASE, "index.html"))
    home_src = re.search(r'embed/reporting/[^"]+', home).group(0)
    s = re.sub(r'embed/reporting/[^"]+', home_src, s, count=1)
    url = f"{SITE}/{SECTION}/"
    full_title = f"{TITLE} | CarStats.ie"
    s = re.sub(r"<title>.*?</title>", f"<title>{html.escape(full_title, quote=False)}</title>", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + html.escape(DESC) + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + html.escape(full_title) + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\g<2>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\g<2>", s, count=1)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList",
          "itemListElement": [{"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": SITE + "/"},
                              {"@type": "ListItem", "position": 2, "name": H1, "item": url}]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    s = re.sub(r'<div class="breadcrumb">.*?</div>', f'<div class="breadcrumb"><a href="/">CarStats.ie</a> / {H1}</div>',
               s, count=1, flags=re.S)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)',
               lambda m: m.group(1) + html.escape(H1) + m.group(2) + html.escape(DESC) + m.group(3), s, count=1, flags=re.S)
    # tabs: Overview active, nothing else active
    s = re.sub(r'<a class="group-btn[^"]*" href="(/|/new-cars/)">', f'<a class="group-btn active-group" href="/{SECTION}/">', s, count=1)
    s = s.replace('<button class="group-btn active-group" type="button">', '<button class="group-btn" type="button">')
    s = s.replace('<a class="tab-btn active" href="/by-make/">', '<a class="tab-btn" href="/by-make/">')
    # switch: New cars active here
    s = re.sub(r'<div class="section-switch"[^\n]*</div>',
               f'<div class="section-switch" aria-label="Data set"><a href="/{SECTION}/" class="active">New cars</a>'
               f'<a href="/used-imports/">Used imports</a></div>', s, count=1)
    return relink(s)


def main():
    # /new-cars/ itself is built by build_passenger.py (native charts)
    for slug in NEW_CAR_PAGES:
        p = os.path.join(BASE, slug, "index.html")
        if os.path.exists(p):
            s = read(p)
            write(p, s.replace('<a class="group-btn" href="/">', f'<a class="group-btn" href="/{SECTION}/">'))
    changed = 0
    for root, dirs, files in os.walk(BASE):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {"_tools", "content", "site-assets", "node_modules"}]
        for f in files:
            if f.endswith(".html"):
                p = os.path.join(root, f)
                s = read(p)
                s2 = relink(s)
                if s2 != s:
                    write(p, s2)
                    changed += 1
    print(f"built /{SECTION}/; relinked {changed} files")


if __name__ == "__main__":
    main()
