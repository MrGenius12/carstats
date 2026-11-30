"""
CarStats.ie | "Registrations by vehicle type" section builder

Builds /vehicle-types/ (Overview) and /vehicle-types/breakdowns/ from a standard
dashboard page, embedding the "Irish Vehicle Registrations by Type" Looker
Studio report (new passenger cars, LCV, HCV, buses and used imports, monthly
from SIMI year-to-date snapshots).

Also adds, idempotently, a "By Vehicle Type" entry to the header
"Dashboards" dropdown on every page.

Run from the repo root:
    python _tools/build_vehicle_types.py
    python update_sitemap.py
"""

import os
import re
import json
import html

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://carstats.ie"
REPORT = "d09197b1-83c4-40bb-a859-fe4959a2e249"
SECTION = "vehicle-types"
TEMPLATE = os.path.join(BASE, "used-imports", "by-make", "index.html")

# slug -> (looker page id, tab label, title, h1, description)
PAGES = {
    "": ("p_fgmz0w2g5d", "Overview",
         "Vehicle Registrations by Type in Ireland",
         "Registrations by Vehicle Type",
         "New passenger cars, light and heavy commercial vehicles, buses and used imports registered "
         "in Ireland, month by month, based on SIMI data."),
    "registrations-over-time": ("tEnnC", "Registrations Over Time",
         "Vehicle Registrations Over Time by Type", "Registrations Over Time",
         "Monthly registrations in Ireland for each vehicle type."),
    "monthly-trends-by-year": ("p_snryk1994d", "Monthly Trends by Year",
         "Monthly Vehicle Registration Trends by Year", "Monthly Trends by Year",
         "Registrations month by month compared across years, for each vehicle type."),
    "by-make": ("p_uldlljlb5d", "By Make",
         "Vehicle Registrations by Make and Type", "Registrations by Make",
         "Year-to-date registrations by make for each vehicle type in Ireland."),
    "by-weight": ("p_vhbpbvps9d", "By Weight Class",
         "Commercial Vehicle Registrations by Weight Class", "Registrations by Weight Class",
         "Year-to-date light and heavy commercial vehicle registrations by weight class."),
    "by-engine-type": ("p_y3woqqub5d", "By Engine Type",
         "Vehicle Registrations by Engine Type", "Registrations by Engine Type",
         "Petrol, diesel, hybrid and electric shares of registrations for each vehicle type."),
    "engine-type-by-year": ("p_z7c3q8um5d", "Engine Type by Year",
         "Engine Type Mix by Year and Vehicle Type", "Engine Type by Year",
         "How the engine type mix of each vehicle type has changed year by year."),
    "engine-type-by-county": ("p_7bwife7g6d", "Engine Type by County",
         "Engine Type by County and Vehicle Type", "Engine Type by County",
         "Engine type of registrations in each Irish county, for each vehicle type."),
    "by-county": ("p_rawfqsub5d", "By County",
         "Vehicle Registrations by County and Type", "Registrations by County",
         "Year-to-date registrations in each Irish county for each vehicle type."),
    "map-view": ("p_o8ym4tub5d", "Map View",
         "Vehicle Registrations Map of Ireland by Type", "Registrations Map",
         "Map of year-to-date registrations by county for each vehicle type."),
}
GROUPS = [
    ("Trends Over Time", ["registrations-over-time", "monthly-trends-by-year"]),
    ("Makes &amp; Weight", ["by-make", "by-weight"]),
    ("Engine Type", ["by-engine-type", "engine-type-by-year", "engine-type-by-county"]),
    ("Geography", ["by-county", "map-view"]),
]
CARET = ('<svg class="caret" viewBox="0 0 10 10" fill="none"><path d="M2 3.5L5 6.5L8 3.5" stroke="currentColor" '
         'stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round"/></svg>')

NAV_ITEM = '<a href="/vehicle-types/">By Vehicle Type</a>'


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def add_nav_item(s):
    if '<a href="/used-imports/">Used Imports</a>\n        ' + NAV_ITEM in s:
        return s
    return s.replace('<a href="/used-imports/">Used Imports</a>',
                     '<a href="/used-imports/">Used Imports</a>\n        ' + NAV_ITEM, 1)


def tabs_html(active_slug):
    href = lambda slug: f"/{SECTION}/" + (f"{slug}/" if slug else "")
    out = ['    <div class="dashboard-tabs">', "",
           '      <div class="tab-group-dropdown">',
           f'        <a class="group-btn{" active-group" if active_slug == "" else ""}" href="{href("")}">',
           "          Overview", "        </a>", "      </div>", ""]
    for label, slugs in GROUPS:
        active = active_slug in slugs
        out += ['      <div class="tab-group-dropdown">',
                f'        <button class="group-btn{" active-group" if active else ""}" type="button">',
                f"          {label}", f"          {CARET}", "        </button>",
                '        <div class="group-menu">']
        for slug in slugs:
            cls = "tab-btn active" if slug == active_slug else "tab-btn"
            out.append(f'          <a class="{cls}" href="{href(slug)}">{html.escape(PAGES[slug][1])}</a>')
        out += ["        </div>", "      </div>", ""]
    out.append('      <div class="last-updated" id="last-updated">Data current through '
               '<strong id="last-updated-value">October 2026</strong></div>')
    out += ["", "    </div>", "    "]
    return "\n".join(out)


def build(slug, src):
    page_id, _label, title, h1, desc = PAGES[slug]
    full_title = f"{title} | CarStats.ie"
    path = f"/{SECTION}/" + (f"{slug}/" if slug else "")
    url = SITE + path
    s = src

    s = re.sub(r'(<iframe[^>]*?src=")[^"]*(")',
               rf"\g<1>https://datastudio.google.com/embed/reporting/{REPORT}/page/{page_id}?hl=en\g<2>",
               s, count=1, flags=re.S)
    s = re.sub(r"<title>.*?</title>", f"<title>{html.escape(full_title, quote=False)}</title>", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + html.escape(desc) + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + html.escape(full_title) + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\g<2>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\g<2>", s, count=1)

    crumbs = [("CarStats.ie", SITE + "/"), ("By Vehicle Type", f"{SITE}/{SECTION}/")]
    if slug:
        crumbs.append((h1, url))
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList",
          "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u}
                              for i, (n, u) in enumerate(crumbs)]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)

    bc = '<a href="/">CarStats.ie</a> / ' + (
        f'<a href="/{SECTION}/">By Vehicle Type</a> / {html.escape(h1)}' if slug else "By Vehicle Type")
    s = re.sub(r'<div class="breadcrumb">.*?</div>', f'<div class="breadcrumb">{bc}</div>', s, count=1, flags=re.S)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)',
               lambda m: m.group(1) + html.escape(h1) + m.group(2) + html.escape(desc) + m.group(3), s, count=1, flags=re.S)
    # no new/used switch here: vehicle type is a filter inside the report
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', "", s)

    start = s.index('    <div class="dashboard-tabs">')
    end = s.index('<div class="dashboard-frame">')
    s = s[:start] + tabs_html(slug) + s[end:]

    # this report runs on the monthly snapshots: the status sheet's second row (B2)
    s = s.replace("response.table.rows[0].c[1].v", "response.table.rows[1].c[1].v")
    s = add_nav_item(s)
    return path, s


def main():
    src = read(TEMPLATE)
    for slug in PAGES:
        path, out = build(slug, src)
        write(os.path.join(BASE, SECTION, slug, "index.html") if slug else os.path.join(BASE, SECTION, "index.html"), out)
        print("built", path)

    changed = 0
    for root, dirs, files in os.walk(BASE):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {"_tools", "content", "site-assets", "node_modules"}]
        for f in files:
            if f.endswith(".html"):
                p = os.path.join(root, f)
                s = read(p)
                s2 = add_nav_item(s)
                if s2 != s:
                    write(p, s2)
                    changed += 1
    print(f"nav item added to {changed} files")


if __name__ == "__main__":
    main()
