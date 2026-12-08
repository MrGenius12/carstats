"""
CarStats.ie | Guides generator

Builds the /guides/ section from Markdown files:
  - /guides/                 index page (list of all guides)
  - /guides/<slug>/          one page per guide

Shares header, footer, nav, cookie banner, GA and base styles with
generate_insights.py, so any change to the site chrome is made once there.

Usage:
    pip install python-frontmatter markdown
    python generate_guides.py
    python update_sitemap.py

Content:
    Add a .md file to content/guides/ for each guide. Frontmatter fields:

    title        (required) page <title> / <h1>
    slug         (required) URL segment -> /guides/<slug>/
    date         (required) YYYY-MM-DD, shown on cards and the guide page
    description  (required) meta description / og:description / card text
    tags         optional list of short tags shown on the card
    og_image     optional og:image (defaults to the site image)
    seo_title    optional <title> for search results (used as-is, no suffix);
                 defaults to "<title> | CarStats.ie Guides"

    Body is Markdown (tables, headings, lists supported).

Plate tokens:
    seo_title, description and the body may use these tokens. They are filled
    in at build time from today's date (Europe/Dublin), so the page stays
    current as long as it is rebuilt when a new plate period starts
    (1 January and 1 July). The workflow .github/workflows/guides-rebuild.yml
    does that automatically.

    {{CURRENT_PLATE}}   e.g. 262
    {{CURRENT_START}}   e.g. 1 July 2026
    {{CURRENT_END}}     e.g. 31 December 2026
    {{NEXT_PLATE}}      e.g. 271
    {{NEXT_START}}      e.g. 1 January 2027
    {{NEXT_END}}        e.g. 30 June 2027
    {{PREV_PLATE}}      e.g. 261

    A guide that uses any token shows "Last updated" as the later of its
    frontmatter date and the start of the current plate period.
"""

import html as html_lib
import json
import os
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

import frontmatter
import markdown as md

from generate_insights import (
    SITE_ROOT,
    FOOTER_HTML,
    header_html,
    page_shell,
    breadcrumb_jsonld,
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONTENT_DIR = os.path.join(BASE_DIR, "content", "guides")
OUTPUT_DIR = os.path.join(BASE_DIR, "guides")

GUIDES_CSS = '''<style>
.guides-list {
  width:100%; max-width:1400px; display:grid;
  grid-template-columns:repeat(auto-fill,minmax(min(320px,100%),1fr)); gap:20px;
}
.guide-card {
  background:#161b22; border:1px solid #2a2f38; border-radius:12px; padding:20px 22px;
  text-decoration:none; color:inherit; display:flex; flex-direction:column; gap:8px;
  transition:border-color .2s,transform .15s;
}
.guide-card:hover { border-color:#4f8cff; transform:translateY(-2px); }
.guide-card-label { font-size:11px; font-weight:600; letter-spacing:.06em; text-transform:uppercase; color:#4f8cff; }
.guide-card-title { font-size:17px; font-weight:600; color:#fff; line-height:1.35; }
.guide-card-desc { font-size:13px; color:#8b949e; line-height:1.55; flex:1; }
.guide-card-tags { display:flex; flex-wrap:wrap; gap:6px; margin-top:6px; }
.guide-tag {
  font-size:11px; font-weight:500; color:#8b949e; background:#1c222c;
  border:1px solid #2a2f38; border-radius:6px; padding:3px 8px;
}
.guide-wrapper { width:100%; max-width:900px; }
.guide-intro { font-size:15px; color:#8b949e; margin-top:6px; }
.post-article h3 { font-size:16px; color:#fff; margin:22px 0 8px; }
.post-article strong { color:#fff; }
.post-article code {
  font-family:SFMono-Regular,Consolas,'Liberation Mono',Menlo,monospace; font-size:13px;
  background:#1c222c; border:1px solid #2a2f38; border-radius:5px; padding:1px 6px; color:#e8eaed;
}
.post-article hr { border:0; border-top:1px solid #2a2f38; margin:28px 0; }
.post-article em { color:#8b949e; }
.post-article .table-scroll { width:100%; overflow-x:auto; margin:0 0 20px; }
.post-article table {
  width:100%; border-collapse:collapse; font-size:14px; background:#161b22;
  border:1px solid #2a2f38; border-radius:10px; overflow:hidden;
}
.post-article th, .post-article td { padding:10px 14px; text-align:left; border-bottom:1px solid #2a2f38; vertical-align:top; }
.post-article th { color:#8b949e; font-weight:600; font-size:12px; text-transform:uppercase; letter-spacing:.04em; background:#1c222c; }
.post-article tr:last-child td { border-bottom:0; }
@media (max-width:640px) { .post-article th, .post-article td { padding:8px 10px; } }
</style>'''


def _fmt(d):
    return f"{d.day} {d.strftime('%B %Y')}"


def plate_periods(today=None):
    """Current, next and previous Irish plate periods for a given date."""
    today = today or datetime.now(ZoneInfo("Europe/Dublin")).date()

    def period(year, half):
        start = date(year, 1, 1) if half == 1 else date(year, 7, 1)
        end = date(year, 6, 30) if half == 1 else date(year, 12, 31)
        return f"{year % 100:02d}{half}", start, end

    y, h = today.year, (1 if today.month <= 6 else 2)
    cur = period(y, h)
    nxt = period(y, 2) if h == 1 else period(y + 1, 1)
    prev = period(y - 1, 2) if h == 1 else period(y, 1)
    tokens = {
        "CURRENT_PLATE": cur[0], "CURRENT_START": _fmt(cur[1]), "CURRENT_END": _fmt(cur[2]),
        "NEXT_PLATE": nxt[0], "NEXT_START": _fmt(nxt[1]), "NEXT_END": _fmt(nxt[2]),
        "PREV_PLATE": prev[0],
    }
    return tokens, cur[1]


TOKEN_RE = re.compile(r"\{\{([A-Z_]+)\}\}")


def fill_tokens(text, tokens):
    def sub(m):
        if m.group(1) not in tokens:
            raise KeyError(f"Unknown token {{{{{m.group(1)}}}}}")
        return tokens[m.group(1)]
    return TOKEN_RE.sub(sub, text)


def extract_faq(body_html):
    """Question/answer pairs from the guide's "FAQ" <h2> section (### question, paragraphs as answer)."""
    m = re.search(r'<h2[^>]*>\s*FAQ\s*</h2>(.*?)(?=<h2|<hr|$)', body_html, flags=re.S | re.I)
    if not m:
        return []
    faq = []
    for q, a in re.findall(r'<h3[^>]*>(.*?)</h3>(.*?)(?=<h3|$)', m.group(1), flags=re.S):
        q = html_lib.unescape(re.sub(r'<[^>]+>', '', q)).strip()
        a = html_lib.unescape(re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', a))).strip()
        if q and a:
            faq.append((q, a))
    return faq


def faq_jsonld(faq):
    if not faq:
        return ''
    data = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
            for q, a in faq
        ],
    }
    return '<script type="application/ld+json">\n' + json.dumps(data, ensure_ascii=False) + '\n</script>'


def load_guides():
    guides = []
    if not os.path.isdir(CONTENT_DIR):
        return guides
    tokens, period_start = plate_periods()
    for fname in sorted(os.listdir(CONTENT_DIR)):
        if not fname.endswith('.md'):
            continue
        post = frontmatter.load(os.path.join(CONTENT_DIR, fname))
        meta = post.metadata
        missing = [k for k in ('title', 'slug', 'date', 'description') if not meta.get(k)]
        if missing:
            print(f"  ! Skipping {fname}: missing {missing}")
            continue
        uses_tokens = any(TOKEN_RE.search(str(x or '')) for x in
                          (post.content, meta.get('title'), meta.get('seo_title'), meta.get('description')))
        for k in ('title', 'seo_title', 'description'):
            if meta.get(k):
                meta[k] = fill_tokens(str(meta[k]), tokens)
        html = md.markdown(fill_tokens(post.content, tokens), extensions=['extra'])
        # Wrap tables so they scroll horizontally on narrow screens
        html = html.replace('<table>', '<div class="table-scroll"><table>').replace('</table>', '</table></div>')
        meta['body_html'] = html
        meta['faq'] = extract_faq(html)
        meta['date_obj'] = datetime.strptime(str(meta['date']), '%Y-%m-%d')
        if uses_tokens:
            meta['date_obj'] = max(meta['date_obj'], datetime.combine(period_start, datetime.min.time()))
        guides.append(meta)
    guides.sort(key=lambda g: g['date_obj'], reverse=True)
    return guides


def render_guide_page(meta):
    canonical = f'{SITE_ROOT}/guides/{meta["slug"]}/'
    date_str = meta['date_obj'].strftime('%d %B %Y')
    bc_json = breadcrumb_jsonld([
        ("Home", SITE_ROOT + "/"),
        ("Guides", SITE_ROOT + "/guides/"),
        (meta['title'], canonical),
    ])
    article_json = f'''<script type="application/ld+json">
{{"@context":"https://schema.org","@type":"Article","headline":"{meta['title']}","description":"{meta['description']}","datePublished":"{meta['date_obj'].strftime('%Y-%m-%d')}","author":{{"@type":"Organization","name":"YeS Analytics"}},"publisher":{{"@type":"Organization","name":"CarStats.ie"}},"mainEntityOfPage":"{canonical}"}}
</script>'''

    body = f'''{header_html(active="guides")}
<main>
  <div class="breadcrumb"><a href="/">Home</a> / <a href="/guides/">Guides</a> / {meta['title']}</div>
  <div class="guide-wrapper">
    <div class="page-heading">
      <h1>{meta['title']}</h1>
    </div>
    <div class="post-meta-row">
      <span class="post-card-date">Last updated {date_str}</span>
    </div>
    <div class="post-article">
{meta['body_html']}
    </div>
  </div>
</main>
{FOOTER_HTML}'''

    return page_shell(
        title=meta.get('seo_title') or f"{meta['title']} | CarStats.ie Guides",
        description=meta['description'],
        canonical=canonical,
        og_image=meta.get('og_image') or '/site-assets/og_image.png',
        body=body,
        breadcrumb_jsonld='\n'.join(x for x in (bc_json, article_json, faq_jsonld(meta.get('faq'))) if x),
        extra_head=GUIDES_CSS,
    )


def render_index_page(guides):
    canonical = f'{SITE_ROOT}/guides/'
    bc_json = breadcrumb_jsonld([
        ("Home", SITE_ROOT + "/"),
        ("Guides", canonical),
    ])

    if guides:
        cards = []
        for g in guides:
            tags = ''.join(f'<span class="guide-tag">{t}</span>' for t in (g.get('tags') or []))
            tags_html = f'<div class="guide-card-tags">{tags}</div>' if tags else ''
            cards.append(f'''<a class="guide-card" href="/guides/{g['slug']}/">
      <span class="guide-card-label">Guide</span>
      <span class="guide-card-title">{g['title']}</span>
      <span class="guide-card-desc">{g['description']}</span>
      {tags_html}
    </a>''')
        grid = '<div class="guides-list">\n' + '\n'.join(cards) + '\n</div>'
    else:
        grid = '<p class="insights-empty">No guides yet. Check back soon.</p>'

    body = f'''{header_html(active="guides")}
<main>
  <div class="breadcrumb"><a href="/">Home</a> / Guides</div>
  <div class="page-heading">
    <h1>Guides</h1>
    <p>Plain-English explainers on buying, registering and owning a car in Ireland, checked against official sources.</p>
  </div>
  {grid}
</main>
{FOOTER_HTML}'''

    return page_shell(
        title="Guides | CarStats.ie",
        description="Plain-English guides to buying, registering and owning a car in Ireland, checked against official sources such as Revenue.",
        canonical=canonical,
        og_image="/site-assets/og_image.png",
        body=body,
        breadcrumb_jsonld=bc_json,
        extra_head=GUIDES_CSS,
    )


def main():
    guides = load_guides()
    print(f"Loaded {len(guides)} guide(s)")
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(os.path.join(OUTPUT_DIR, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(render_index_page(guides))
    print("  + Wrote guides/index.html")
    for g in guides:
        out_dir = os.path.join(OUTPUT_DIR, g['slug'])
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8') as f:
            f.write(render_guide_page(g))
        print(f"  + Wrote guides/{g['slug']}/index.html")


if __name__ == '__main__':
    main()
