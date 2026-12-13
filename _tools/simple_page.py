"""
CarStats.ie | Shared helper: a plain content page built from the site template
(title, meta, breadcrumb, heading, body, optional extra CSS and structured data).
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


def render(path, title, h1, lead_html, desc, crumb, body, css="", extra_ld=()):
    s = open(TEMPLATE, encoding="utf-8").read()
    url = "https://carstats.ie" + path
    s = re.sub(r"<title>.*?</title>", f"<title>{escape(title)}</title>", s, count=1)
    s = re.sub(r'(<link rel="canonical" href=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    for attr in ('name="description"', 'property="og:description"', 'name="twitter:description"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(desc) + m.group(2), s, count=1)
    for attr in ('property="og:title"', 'name="twitter:title"'):
        s = re.sub(rf'(<meta {attr} content=")[^"]*(")', lambda m: m.group(1) + escape(title) + m.group(2), s, count=1)
    s = re.sub(r'(<meta property="og:url" content=")[^"]*(")', rf"\g<1>{url}\2", s, count=1)
    ld = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "CarStats.ie", "item": "https://carstats.ie/"},
        {"@type": "ListItem", "position": 2, "name": crumb, "item": url}]}
    s = re.sub(r'<script type="application/ld\+json">\s*\{\s*"@context": "https://schema.org",\s*"@type": "BreadcrumbList".*?</script>',
               lambda m: '<script type="application/ld+json">\n' + json.dumps(ld, indent=2) + "\n</script>", s, count=1, flags=re.S)
    s = s.replace("</head>", "".join('<script type="application/ld+json">' + json.dumps(x) + "</script>\n" for x in extra_ld) + "</head>", 1)
    s = s.replace("</style>", PAGE_CSS + sf.CSS + css + "</style>", 1)
    s = re.sub(r'<div class="breadcrumb">.*?</div>', f'<div class="breadcrumb"><a href="/">CarStats.ie</a> / {escape(crumb)}</div>', s, count=1, flags=re.S)
    s = re.sub(r'(<div class="page-heading">\s*<h1>).*?(</h1>\s*<p>).*?(</p>)', lambda m: m.group(1) + escape(h1) + m.group(2) + lead_html + m.group(3), s, count=1, flags=re.S)
    s = re.sub(r'\n[ \t]*<div class="section-switch"[^\n]*</div>', '', s)
    start = s.index('<div class="dashboard-wrapper" id="dashboard">')
    end = s.index('<section class="feedback-section">')
    s = s[:start] + body + "\n  " + s[end:]
    s = re.sub(r"<script>\s*// Подтягиваем актуальную дату.*?</script>", "", s, count=1, flags=re.S)
    out = os.path.join(BASE, path.strip("/"), "index.html")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    open(out, "w", encoding="utf-8", newline="\n").write(s)
    return out
