"""
CarStats.ie | Old Looker Studio pages -> Explore dashboards

The 30 Looker Studio pages (16 for new cars at the site root, 14 under
/used-imports/) are replaced by the native Explore dashboards. Each old URL
becomes a small redirect page (noindex, canonical to the new page), so old
links and search results keep working. Query strings are carried over.

The old generators (generate_pages.py, _tools/build_used_imports.py) skip any
page that is a redirect, so running them again does not bring Looker back.

Usage: python _tools/build_redirects.py
"""

import os

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MARK = '<meta name="carstats-redirect" content="explore">'

NEW = ["registrations-over-time", "monthly-trends-by-year", "same-month-by-year", "cumulative-trends-by-year",
       "cumulative-month-by-year", "by-make", "top-10-makes-by-year", "top-30-models", "top-10-models-by-year",
       "by-county", "map-view", "engine-type-by-county", "by-engine-type", "engine-type-by-year",
       "by-transmission", "transmission-type-by-year"]
USED = [s for s in NEW if "transmission" not in s]


def is_redirect(path):
    """True when an index.html is one of these redirect pages (generators use this to skip it)."""
    try:
        with open(path, encoding="utf-8") as f:
            return MARK in f.read(2000)
    except OSError:
        return False


def page(target, extra=""):
    url = f"/explore/{target}/"
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
{MARK}
<title>Moved to Explore | CarStats.ie</title>
<meta name="robots" content="noindex">
<link rel="canonical" href="https://carstats.ie{url}">
<meta http-equiv="refresh" content="0; url={url}{'?' + extra if extra else ''}">
<script>(function(){{var p=new URLSearchParams(location.search);{f"p.set('type','{extra.split('=')[1]}');" if extra else ''}var q=p.toString();location.replace('{url}'+(q?'?'+q:''));}})();</script>
</head><body><p>This dashboard has moved to <a href="{url}{'?' + extra if extra else ''}">CarStats.ie Explore</a>.</p></body></html>
"""


def main():
    n = 0
    for slug in NEW:
        p = os.path.join(BASE, slug, "index.html")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8", newline="\n").write(page(slug))
        n += 1
    for slug in USED:
        p = os.path.join(BASE, "used-imports", slug, "index.html")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        open(p, "w", encoding="utf-8", newline="\n").write(page(slug, "type=used"))
        n += 1
    print(f"wrote {n} redirect pages")


if __name__ == "__main__":
    main()
