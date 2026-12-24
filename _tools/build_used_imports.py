"""
CarStats.ie | Used imports section builder

Builds /used-imports/ and its dashboard pages from the matching new-car
dashboard pages, pointing the embedded Looker Studio report at the
"Irish Used Imports Registrations" copy (same page IDs, used-imports data).

Also adds, idempotently:
  * a "New cars / Used imports" switch above the dashboard on both sections
  * a "Dashboards" dropdown in the header nav of every page

Run from the repo root:
    python _tools/build_used_imports.py
    python update_sitemap.py
"""

import os
import re
import json
import html

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = "https://carstats.ie"
NEW_REPORT = "58410ec8-dab4-4654-b87e-b38fde4f569b"
USED_REPORT = "027c52c9-f7f8-4860-981c-e1f1869b42ad"
SECTION = "used-imports"

# slug -> (title, h1, description). Overview uses the homepage dashboard page.
PAGES = {
    "": ("Used Car Imports in Ireland: Dashboard", "Used Car Imports",
         "Overview of used cars imported into Ireland and registered for the first time, by make, model, engine type and county, based on SIMI data from 2010."),
    "registrations-over-time": ("Used Car Imports Over Time in Ireland", "Used Imports Over Time",
         "Monthly used car imports into Ireland since 2010, based on SIMI registration data."),
    "monthly-trends-by-year": ("Monthly Used Car Import Trends by Year", "Monthly Trends by Year",
         "Used car imports into Ireland month by month, compared across years."),
    "cumulative-trends-by-year": ("Cumulative Used Car Imports by Year", "Cumulative Trends by Year",
         "Running total of used car imports into Ireland through each year, compared year on year."),
    "same-month-by-year": ("Used Car Imports by Month, Year on Year", "Same Month by Year",
         "Used car imports into Ireland for the same month across different years."),
    "cumulative-month-by-year": ("Cumulative Monthly Used Car Imports by Year", "Cumulative Month by Year",
         "Year-to-date used car imports into Ireland up to the same month in each year."),
    "by-make": ("Used Car Imports by Make in Ireland", "Used Imports by Make",
         "Which car brands lead used imports into Ireland, based on SIMI registration data."),
    "top-30-models": ("Top Imported Used Car Models in Ireland", "Top Imported Models",
         "The most imported used car models in Ireland, with filters for year, make and engine type."),
    "top-10-makes-by-year": ("Top 10 Imported Used Car Makes by Year", "Top 10 Makes by Year",
         "The ten most imported used car makes in Ireland for each year since 2010."),
    "top-10-models-by-year": ("Top 10 Imported Used Car Models by Year", "Top 10 Models by Year",
         "The ten most imported used car models in Ireland for each year since 2010."),
    "by-engine-type": ("Used Car Imports by Fuel and Engine Type", "Used Imports by Engine Type",
         "Petrol, diesel, hybrid and electric shares of used car imports into Ireland."),
    "engine-type-by-year": ("Used Import Fuel and Engine Type Mix by Year", "Engine Type by Year",
         "How the fuel and engine type mix of used car imports into Ireland has changed year by year."),
    "engine-type-by-county": ("Used Import Engine Type by County in Ireland", "Engine Type by County",
         "Fuel and engine type of used car imports in each Irish county."),
    "by-county": ("Used Car Imports by County in Ireland", "Used Imports by County",
         "Used car imports registered in each county in Ireland."),
    "map-view": ("Used Car Imports Map of Ireland", "Used Imports Map",
         "Map of used car imports into Ireland by county."),
}
TRANSMISSION_PAGES = {"by-transmission", "transmission-type-by-year"}
DASHBOARD_SLUGS = set(PAGES) - {""} | TRANSMISSION_PAGES

SWITCH_CSS = """
  /* section-switch */
  .section-switch { display: inline-flex; gap: 4px; padding: 3px; margin: 10px 0 2px;
    background: #161b22; border: 1px solid #30363d; border-radius: 8px; }
  .section-switch a { font-size: 13px; padding: 5px 12px; border-radius: 6px;
    color: #8b949e; text-decoration: none; }
  .section-switch a:hover { color: #ffffff; }
  .section-switch a.active { background: #2F6FED; color: #ffffff; }
"""

DASH_DD = """<div class="nav-dd">
      <a href="/#dashboard" class="nav-dd-toggle" aria-haspopup="true" aria-expanded="false">Dashboards <svg class="nav-dd-chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg></a>
      <div class="nav-dd-menu">
        <span class="nav-dd-h">Cars</span>
        <a href="/new-cars/">New Cars</a>
        <a href="/used-imports/">Used Imports</a>
        <a href="/new-vs-used/">New vs Used</a>
        <a href="/electric/">Electric Cars</a>
        <a href="/models/">Car Models</a>
        <a href="/engine-size/">Engine Size</a>
        <a href="/make/">By Make</a>
        <a href="/county/">By County</a>
        <a href="/explore/">Explore</a>
        <span class="nav-dd-h">Vans, trucks and buses</span>
        <a href="/commercial/">Commercial Vehicles</a>
        <span class="nav-dd-h">All vehicle types</span>
        <a href="/licensing/">Motorcycles, Tractors and More</a>
      </div>
    </div>"""


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    from build_redirects import is_redirect
    if is_redirect(p):
        return
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


def switch_html(new_href, used_href, used_active):
    a = ' class="active"'
    return (f'<div class="section-switch" aria-label="Data set">'
            f'<a href="{new_href}"{"" if used_active else a}>New cars</a>'
            f'<a href="{used_href}"{a if used_active else ""}>Used imports</a></div>')


def add_switch(s, new_href, used_href, used_active):
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', "", s)
    if "/* section-switch */" not in s:
        s = s.replace("</style>", SWITCH_CSS + "</style>", 1)
    sw = switch_html(new_href, used_href, used_active)
    if '<div class="page-heading">' in s:
        s = re.sub(r'(<div class="page-heading">.*?)(\n  </div>)', lambda m: m.group(1) + "\n    " + sw + m.group(2),
                   s, count=1, flags=re.S)
    else:  # homepage: put it right above the dashboard tabs
        s = s.replace('<div class="dashboard-wrapper" id="dashboard">',
                      sw + '\n  <div class="dashboard-wrapper" id="dashboard">', 1)
    return s


def add_nav_dropdown(s):
    if "<a href=\"/used-imports/\">Used Imports</a>" in s:
        return s
    return s.replace('<a href="/#dashboard">Dashboard</a>', DASH_DD, 1)


def build_used_page(slug, src_html):
    title, h1, desc = PAGES[slug]
    full_title = f"{title} | CarStats.ie"
    path = f"/{SECTION}/" + (f"{slug}/" if slug else "")
    url = SITE + path
    s = src_html

    s = s.replace(f"embed/reporting/{NEW_REPORT}/", f"embed/reporting/{USED_REPORT}/")
    s = re.sub(r"<title>.*?</title>", f"<title>{html.escape(full_title, quote=False)}</title>", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + html.escape(desc) + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + html.escape(full_title) + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\g<2>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\g<2>", s, count=1)

    crumbs = [("CarStats.ie", SITE + "/"), ("Used Imports", f"{SITE}/{SECTION}/")]
    if slug:
        crumbs.append((h1, url))
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList",
          "itemListElement": [{"@type": "ListItem", "position": i + 1, "name": n, "item": u}
                              for i, (n, u) in enumerate(crumbs)]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)

    bc = '<a href="/">CarStats.ie</a> / ' + (f'<a href="/{SECTION}/">Used Imports</a> / {html.escape(h1)}' if slug else "Used Imports")
    s = re.sub(r'<div class="breadcrumb">.*?</div>', f'<div class="breadcrumb">{bc}</div>', s, count=1, flags=re.S)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)',
               lambda m: m.group(1) + html.escape(h1) + m.group(2) + html.escape(desc) + m.group(3), s, count=1, flags=re.S)

    # dashboard tabs: point at the used section, drop transmission pages
    def retarget(m):
        target = m.group(2).strip("/")
        if target in TRANSMISSION_PAGES:
            return ""
        if target in DASHBOARD_SLUGS:
            return f'{m.group(1)}/{SECTION}/{target}/{m.group(3)}'
        return m.group(0)
    tabs_start = s.index('<div class="dashboard-tabs">')
    tabs_end = s.index('<div class="dashboard-frame">')
    tabs = s[tabs_start:tabs_end]
    tabs = re.sub(r'\n\s*<a class="tab-btn[^"]*" href="/(by-transmission|transmission-type-by-year)/">[^<]*</a>', "", tabs)
    tabs = re.sub(r'(<a class="tab-btn[^"]*" href=")(/[^"]+/)(")', retarget, tabs)
    tabs = tabs.replace('<a class="group-btn" href="/">', f'<a class="group-btn" href="/{SECTION}/">')
    tabs = tabs.replace('<a class="group-btn active-group" href="/">', f'<a class="group-btn active-group" href="/{SECTION}/">')
    tabs = tabs.replace("Engine &amp; Transmission", "Engine Type")
    s = s[:tabs_start] + tabs + s[tabs_end:]

    new_href = "/" + (f"{slug}/" if slug else "new-cars/")
    s = add_switch(s, new_href, path, used_active=True)
    s = add_nav_dropdown(s)
    return path, s


def build_overview_source():
    """The used overview is built from by-make (a standard dashboard page) with the overview embed."""
    s = read(os.path.join(BASE, "by-make", "index.html"))
    home = read(os.path.join(BASE, "index.html"))
    home_src = re.search(r'embed/reporting/[^"]+', home).group(0)
    s = re.sub(r'embed/reporting/[^"]+', home_src, s, count=1)
    s = s.replace('<a class="group-btn" href="/">', '<a class="group-btn active-group" href="/">', 1)
    s = s.replace('<button class="group-btn active-group" type="button">', '<button class="group-btn" type="button">')
    s = s.replace('<a class="tab-btn active" href="/by-make/">', '<a class="tab-btn" href="/by-make/">')
    return s


def main():
    built = []
    for slug in PAGES:
        if slug == "":
            continue  # the /used-imports/ overview is built by build_passenger.py (native charts)
        src = read(os.path.join(BASE, slug, "index.html"))
        path, out = build_used_page(slug, src)
        write(os.path.join(BASE, SECTION, slug, "index.html") if slug else os.path.join(BASE, SECTION, "index.html"), out)
        built.append(path)

    # switch on the new-car pages
    for slug in sorted(DASHBOARD_SLUGS):
        p = os.path.join(BASE, slug, "index.html")
        if not os.path.exists(p):
            continue
        used_href = f"/{SECTION}/{slug}/" if slug not in TRANSMISSION_PAGES else f"/{SECTION}/"
        s = add_switch(read(p), f"/{slug}/", used_href, used_active=False)
        write(p, s)
    home_p = os.path.join(BASE, "index.html")
    write(home_p, add_switch(read(home_p), "/new-cars/", f"/{SECTION}/", used_active=False))

    # header dropdown on every page
    changed = 0
    for root, dirs, files in os.walk(BASE):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in {"_tools", "content", "site-assets", "node_modules"}]
        for f in files:
            if f.endswith(".html"):
                p = os.path.join(root, f)
                s = read(p)
                s2 = add_nav_dropdown(s)
                if s2 != s:
                    write(p, s2)
                    changed += 1
    print(f"Built {len(built)} used-imports pages; nav dropdown added to {changed} files")


if __name__ == "__main__":
    main()
