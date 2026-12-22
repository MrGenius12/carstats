"""
CarStats.ie — Insights generator

Builds the /insights/ section from Markdown posts:
  - /insights/                 index page (list of all posts)
  - /insights/<slug>/          one page per post

Run alongside the existing generate.py. Same visual language as the
rest of the site (dark theme, header/footer/nav, breadcrumbs, per-page SEO).

Usage:
    pip install python-frontmatter markdown
    python generate_insights.py

Content:
    Add a new .md file to content/insights/ for each post. Frontmatter fields:

    title        (required) page <title> / <h1>
    slug         (required) URL segment -> /insights/<slug>/
    date         (required) YYYY-MM-DD, shown on cards and post page
    description  (required) meta description / og:description / intro line
    video_type   "file" (self-hosted <video>) or "youtube" (embedded iframe)
    video_src    file: path under /media/insights/...  |  youtube: video ID or full URL
    video_poster path to a poster/thumbnail image (used as og:image + card image + <video poster>)
    og_image     optional override for og:image (defaults to video_poster)
    tags         optional list of short tags shown on the card and post page

    Body is Markdown, rendered as the article commentary.
"""

import os
import re
import frontmatter
import markdown as md
from datetime import datetime

SITE_ROOT   = "https://carstats.ie"
CONTENT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "content", "insights")
OUTPUT_DIR  = os.path.join(os.path.dirname(os.path.abspath(__file__)), "insights")

# ── Shared chrome (header / nav / footer / cookie banner) ───────────────────
# Kept in one place so both the list page and post pages stay in sync with
# the rest of the site. If generate.py already holds a shared template for
# this, swap these strings out for that template instead of duplicating.

LOGO_SVG = '''<svg width="153" height="40" viewBox="0 0 153 40" xmlns="http://www.w3.org/2000/svg">
<g fill="#F5F7FA">
<path transform="translate(0,29) scale(0.03,-0.03)" d="M392 704Q503 704 589.5 649.5Q676 595 715 495H578Q551 550 503.0 577.0Q455 604 392 604Q323 604 269.0 573.0Q215 542 184.5 484.0Q154 426 154 349Q154 272 184.5 214.0Q215 156 269.0 124.5Q323 93 392 93Q455 93 503.0 120.0Q551 147 578 202H715Q676 102 589.5 48.0Q503 -6 392 -6Q294 -6 213.0 39.5Q132 85 84.5 166.0Q37 247 37 349Q37 451 84.5 532.0Q132 613 213.5 658.5Q295 704 392 704Z"/>
<path transform="translate(23.189999999999998,29) scale(0.03,-0.03)" d="M297 560Q362 560 410.5 534.5Q459 509 488 471V551H603V0H488V82Q459 43 409.0 17.0Q359 -9 295 -9Q224 -9 165.0 27.5Q106 64 71.5 129.5Q37 195 37 278Q37 361 71.5 425.0Q106 489 165.5 524.5Q225 560 297 560ZM321 461Q277 461 239.0 439.5Q201 418 177.5 376.5Q154 335 154 278Q154 221 177.5 178.0Q201 135 239.5 112.5Q278 90 321 90Q365 90 403.0 112.0Q441 134 464.5 176.5Q488 219 488 276Q488 333 464.5 375.0Q441 417 403.0 439.0Q365 461 321 461Z"/>
<path transform="translate(43.53,29) scale(0.03,-0.03)" d="M354 560V442H325Q258 442 223.5 408.0Q189 374 189 290V0H75V551H189V471Q214 513 255.5 536.5Q297 560 354 560Z"/>
</g>
<g fill="#4F8CFF">
<path transform="translate(55.05,29) scale(0.03,-0.03)" d="M58 192H180Q184 147 215.5 118.0Q247 89 304 89Q363 89 396.0 117.5Q429 146 429 191Q429 226 408.5 248.0Q388 270 357.5 282.0Q327 294 273 308Q205 326 162.5 344.5Q120 363 90.0 402.0Q60 441 60 506Q60 566 90.0 611.0Q120 656 174.0 680.0Q228 704 299 704Q400 704 464.5 653.5Q529 603 536 515H410Q407 553 374.0 580.0Q341 607 287 607Q238 607 207.0 582.0Q176 557 176 510Q176 478 195.5 457.5Q215 437 245.0 425.0Q275 413 327 399Q396 380 439.5 361.0Q483 342 513.5 302.5Q544 263 544 197Q544 144 515.5 97.0Q487 50 432.5 21.5Q378 -7 304 -7Q234 -7 178.0 17.5Q122 42 90.0 87.0Q58 132 58 192Z"/>
<path transform="translate(73.17,29) scale(0.03,-0.03)" d="M208 458V153Q208 122 222.5 108.5Q237 95 272 95H342V0H252Q175 0 134.0 36.0Q93 72 93 153V458H28V551H93V688H208V551H342V458Z"/>
<path transform="translate(84.33,29) scale(0.03,-0.03)" d="M297 560Q362 560 410.5 534.5Q459 509 488 471V551H603V0H488V82Q459 43 409.0 17.0Q359 -9 295 -9Q224 -9 165.0 27.5Q106 64 71.5 129.5Q37 195 37 278Q37 361 71.5 425.0Q106 489 165.5 524.5Q225 560 297 560ZM321 461Q277 461 239.0 439.5Q201 418 177.5 376.5Q154 335 154 278Q154 221 177.5 178.0Q201 135 239.5 112.5Q278 90 321 90Q365 90 403.0 112.0Q441 134 464.5 176.5Q488 219 488 276Q488 333 464.5 375.0Q441 417 403.0 439.0Q365 461 321 461Z"/>
<path transform="translate(104.67,29) scale(0.03,-0.03)" d="M208 458V153Q208 122 222.5 108.5Q237 95 272 95H342V0H252Q175 0 134.0 36.0Q93 72 93 153V458H28V551H93V688H208V551H342V458Z"/>
<path transform="translate(115.83,29) scale(0.03,-0.03)" d="M45 169H163Q166 134 196.5 110.5Q227 87 273 87Q321 87 347.5 105.5Q374 124 374 153Q374 184 344.5 199.0Q315 214 251 232Q189 249 150.0 265.0Q111 281 82.5 314.0Q54 347 54 401Q54 445 80.0 481.5Q106 518 154.5 539.0Q203 560 266 560Q360 560 417.5 512.5Q475 465 479 383H365Q362 420 335.0 442.0Q308 464 262 464Q217 464 193.0 447.0Q169 430 169 402Q169 380 185.0 365.0Q201 350 224.0 341.5Q247 333 292 320Q352 304 390.5 287.5Q429 271 457.0 239.0Q485 207 486 154Q486 107 460.0 70.0Q434 33 386.5 12.0Q339 -9 275 -9Q210 -9 158.5 14.5Q107 38 77.0 78.5Q47 119 45 169Z"/>
</g>
<g fill="#8B949E">
<path transform="translate(131.85,29) scale(0.019,-0.019)" d="M48 66Q48 97 69.0 118.0Q90 139 121 139Q151 139 172.0 118.0Q193 97 193 66Q193 35 172.0 14.0Q151 -7 121 -7Q90 -7 69.0 14.0Q48 35 48 66Z"/>
<path transform="translate(136.429,29) scale(0.019,-0.019)" d="M60 697Q60 728 81.0 749.0Q102 770 133 770Q163 770 184.0 749.0Q205 728 205 697Q205 666 184.0 645.0Q163 624 133 624Q102 624 81.0 645.0Q60 666 60 697ZM189 551V0H75V551Z"/>
<path transform="translate(141.445,29) scale(0.019,-0.019)" d="M576 233H155Q160 167 204.0 127.0Q248 87 312 87Q404 87 442 164H565Q540 88 474.5 39.5Q409 -9 312 -9Q233 -9 170.5 26.5Q108 62 72.5 126.5Q37 191 37 276Q37 361 71.5 425.5Q106 490 168.5 525.0Q231 560 312 560Q390 560 451.0 526.0Q512 492 546.0 430.5Q580 369 580 289Q580 258 576 233ZM461 325Q460 388 416.0 426.0Q372 464 307 464Q248 464 206.0 426.5Q164 389 156 325Z"/>
</g>
</svg>'''

SHARED_STYLE = '''
* { margin:0; padding:0; box-sizing:border-box; }
body {
  font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Helvetica,Arial,sans-serif;
  background:#0f1419; color:#e8eaed; min-height:100vh; display:flex; flex-direction:column;
}
header {
  background:#161b22; border-bottom:1px solid #2a2f38; padding:20px 32px;
  display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:12px;
}
.logo svg { display:block; }
nav { display:flex; gap:24px; font-size:14px; }
nav a { color:#8b949e; text-decoration:none; transition:color .2s; }
nav a:hover { color:#fff; }
nav a.active-link { color:#fff; }
.header-divider { width:1px; height:24px; background:#2a2f38; margin:0 20px; }
a.header-tagline { text-decoration: none; }
a.header-tagline:hover { color: #e8eaed; }
.header-tagline { flex:1; color:#8b949e; font-size:14px; font-weight:500; }
main { flex:1; display:flex; flex-direction:column; align-items:center; padding:32px 16px; }
.breadcrumb { width:100%; max-width:1400px; font-size:13px; color:#6e7681; margin-bottom:14px; }
.breadcrumb a { color:#4f8cff; text-decoration:none; }
.breadcrumb a:hover { text-decoration:underline; }
.page-heading { width:100%; max-width:1400px; margin-bottom:24px; }
.page-heading h1 { font-size:22px; font-weight:600; color:#fff; margin-bottom:4px; }
.page-heading p { font-size:14px; color:#8b949e; max-width:1000px; }
footer {
  display:grid; grid-template-columns:1fr 1fr 1fr; align-items:center; padding:22px 32px;
  text-align:center; color:#6e7681; font-size:13px; border-top:1px solid #2a2f38;
}
.footer-credit { text-align:center; }
.footer-credit a { color:#6e7681; }
.footer-credit a:hover { color:#8b949e; }
.footer-email a { color:#6e7681; }
.footer-email a:hover { color:#8b949e; }
.social-links { display:flex; justify-content:center; gap:10px; }
.social-links a {
  display:inline-flex; align-items:center; justify-content:center; width:34px; height:34px;
  border-radius:8px; background:#1c222c; border:1px solid #2a2f38; color:#8b949e;
  transition:color .2s,background .2s,border-color .2s;
}
.social-links a:hover { color:#fff; background:#242b36; border-color:#4f8cff; }
.social-links svg { width:17px; height:17px; }
@media (max-width:768px) { footer { grid-template-columns:1fr; gap:14px; text-align:center; } }
@media (max-width:640px) {
  header { padding:14px 16px; }
  .header-divider, .header-tagline { display:none; }
  nav { gap:16px; }
}

/* Insights index — post cards */
.insights-grid {
  width:100%; max-width:1400px; display:grid;
  grid-template-columns:repeat(auto-fill,minmax(320px,1fr)); gap:20px;
}
.post-card {
  background:#161b22; border:1px solid #2a2f38; border-radius:12px; overflow:hidden;
  text-decoration:none; color:inherit; display:flex; flex-direction:column;
  transition:border-color .2s,transform .15s;
}
.post-card:hover { border-color:#4f8cff; transform:translateY(-2px); }
.post-card-media { position:relative; width:100%; aspect-ratio:16/9; background:#0d1117; overflow:hidden; }
.post-card-media img { width:100%; height:100%; object-fit:cover; display:block; }
.post-card-media .play-badge {
  position:absolute; inset:0; display:flex; align-items:center; justify-content:center;
}
.post-card-media .play-badge svg { width:44px; height:44px; opacity:.85; }
.post-card-body { padding:18px 20px 20px; display:flex; flex-direction:column; gap:8px; flex:1; }
.post-card-date { font-size:12px; color:#6e7681; }
.post-card-title { font-size:16px; font-weight:600; color:#fff; line-height:1.35; }
.post-card-desc { font-size:13px; color:#8b949e; line-height:1.5; flex:1; }
.post-card-tags { display:flex; flex-wrap:wrap; gap:6px; margin-top:4px; }
.post-tag {
  font-size:11px; font-weight:500; color:#8b949e; background:#1c222c;
  border:1px solid #2a2f38; border-radius:6px; padding:3px 8px;
}
.insights-empty { color:#6e7681; font-size:14px; }

/* Post page */
.post-wrapper { width:100%; max-width:900px; }
.post-video {
  width:100%; border-radius:12px; overflow:hidden; border:1px solid #2a2f38;
  background:#000; margin-bottom:28px; aspect-ratio:16/9;
}
.post-video video, .post-video iframe { width:100%; height:100%; display:block; border:0; }
.post-video.yt-facade { position:relative; cursor:pointer; }
.post-video.yt-facade img { width:100%; height:100%; object-fit:cover; display:block; }
.post-video.yt-facade .yt-play-badge {
  position:absolute; inset:0; display:flex; align-items:center; justify-content:center;
  transition:transform .15s;
}
.post-video.yt-facade:hover .yt-play-badge { transform:scale(1.06); }
.post-video.yt-vertical {
  aspect-ratio:9/16; max-width:380px; margin-left:auto; margin-right:auto;
}
.post-video.yt-square {
  aspect-ratio:1/1; max-width:480px; margin-left:auto; margin-right:auto;
}
.post-article { font-size:15px; line-height:1.7; color:#c9d1d9; }
.post-article h2 { font-size:18px; color:#fff; margin:28px 0 10px; }
.post-article p { margin-bottom:16px; }
.post-article ul { margin:0 0 16px 20px; }
.post-article li { margin-bottom:6px; }
.post-article a { color:#4f8cff; text-decoration:none; }
.post-article a:hover { text-decoration:underline; }
.post-meta-row {
  display:flex; align-items:center; gap:14px; margin-bottom:18px; flex-wrap:wrap;
}
.post-meta-row .post-card-date { font-size:13px; }
'''

COOKIE_BANNER_HTML = '''
<div id="cookie-banner" class="cookie-banner">
  <p>This site uses cookies to understand how visitors use it. No personal data is sold or shared with advertisers. <a href="/privacy/" id="cookie-learn-more">Learn more</a></p>
  <div class="cookie-actions">
    <button id="cookie-decline" class="cookie-btn cookie-btn-secondary">Decline</button>
    <button id="cookie-accept" class="cookie-btn cookie-btn-primary">Accept</button>
  </div>
</div>
<script>
(function() {
  const banner = document.getElementById('cookie-banner');
  const consent = localStorage.getItem('cookie_consent');
  if (!consent) banner.style.display = 'flex';
  document.getElementById('cookie-accept').addEventListener('click', function() {
    localStorage.setItem('cookie_consent', 'granted');
    if (typeof gtag === 'function') gtag('consent', 'update', { analytics_storage: 'granted' });
    banner.style.display = 'none';
  });
  document.getElementById('cookie-decline').addEventListener('click', function() {
    localStorage.setItem('cookie_consent', 'denied');
    banner.style.display = 'none';
  });
})();
</script>
'''

# Cookie banner CSS (unchanged from the rest of the site, duplicated here so
# this file is self-contained — merge with the shared stylesheet if one exists)
COOKIE_BANNER_CSS = '''
.cookie-banner {
  display:none; position:fixed; bottom:0; left:0; right:0; background:#161b22;
  border-top:1px solid #2a2f38; padding:16px 24px; z-index:1000; align-items:center;
  justify-content:space-between; gap:20px; flex-wrap:wrap; box-shadow:0 -4px 16px rgba(0,0,0,.3);
}
.cookie-banner p { color:#c9d1d9; font-size:13px; margin:0; max-width:640px; }
.cookie-banner a { color:#4f8cff; }
.cookie-actions { display:flex; gap:10px; flex-shrink:0; }
.cookie-btn { font-family:inherit; font-size:13px; font-weight:500; padding:9px 18px; border-radius:8px; cursor:pointer; border:1px solid #2a2f38; transition:background .2s; }
.cookie-btn-secondary { background:transparent; color:#8b949e; }
.cookie-btn-secondary:hover { background:#1c222c; }
.cookie-btn-primary { background:#4f8cff; color:#fff; border-color:#4f8cff; }
.cookie-btn-primary:hover { background:#3d7ae8; }
@media (max-width:640px) { .cookie-banner { flex-direction:column; align-items:stretch; } .cookie-actions { justify-content:flex-end; } }
'''

GA_SNIPPET = '''
<!-- Google Analytics 4 with Consent Mode: see site-assets/js/analytics.js -->
<script src="/site-assets/js/analytics.js?v=3efc2772"></script>
'''


NAV_DD_CSS = '''  /* sticky-header */ @media (min-width: 641px) { header { position: sticky; top: 0; z-index: 100; } html { scroll-padding-top: 96px; } }
  /* nav-wrap */ nav a, .nav-dd-toggle { white-space: nowrap; } @media (max-width: 640px) { nav { flex-wrap: wrap; row-gap: 8px; } }
  /* mobile-nav */ .mnav-actions { display: none; } @media (max-width: 640px) { header { position: sticky; top: 0; z-index: 100; flex-wrap: nowrap; transition: transform .25s ease; padding: 8px 14px 8px 16px; } header .logo svg { width: 122px; height: 32px; } header.mnav-hide { transform: translateY(-100%); } html { scroll-padding-top: 64px; } header > nav { display: none; position: absolute; top: 100%; left: 0; right: 0; flex-direction: column; align-items: stretch !important; gap: 0; row-gap: 0; background: #161b22; border-bottom: 1px solid #2a2f38; padding: 4px 16px 12px; max-height: calc(100vh - 56px); overflow-y: auto; box-shadow: 0 14px 28px rgba(0,0,0,.45); } header.mnav-open > nav { display: flex; } header > nav > a, header > nav .nav-dd-toggle { padding: 13px 2px; font-size: 16px; color: #e8eaed; border-bottom: 1px solid #21262d; } header > nav .nav-dd { display: block; } header > nav .nav-dd-toggle { display: flex; justify-content: space-between; } header > nav .nav-dd-menu { position: static; padding: 2px 0 8px; min-width: 0; max-width: none; } header > nav .nav-dd-menu::before { display: none; } header > nav .nav-dd-menu a { padding: 9px 12px; font-size: 15px; } header > nav .nav-dd-menu a:first-child { margin-top: 0; } header > nav > .cs-btn { display: none; } .mnav-actions { display: flex; gap: 8px; align-items: center; margin-left: auto; } .mnav-btn { background: none; border: 1px solid #2a2f38; color: #c9d1d9; border-radius: 8px; width: 38px; height: 38px; display: inline-flex; align-items: center; justify-content: center; cursor: pointer; padding: 0; } .mnav-btn svg { width: 20px; height: 20px; } }
  /* nav-dd */
  .nav-dd { position: relative; display: inline-flex; }
  .nav-dd-toggle { display: inline-flex; align-items: center; gap: 4px; cursor: pointer; }
  .nav-dd-chev { width: 12px; height: 12px; transition: transform 0.2s; }
  .nav-dd.open .nav-dd-chev { transform: rotate(180deg); }
  .nav-dd-menu {
    display: none; position: absolute; top: 100%; right: 0; z-index: 900;
    padding-top: 10px; min-width: 200px; max-width: calc(100vw - 16px);
  }
  .nav-dd-menu::before {
    content: ""; position: absolute; inset: 10px 0 0 0;
    background: #161b22; border: 1px solid #2a2f38; border-radius: 10px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.35);
  }
  .nav-dd-menu a {
    position: relative; display: block; padding: 10px 16px;
    color: #c9d1d9; white-space: nowrap; font-size: 14px;
  }
  .nav-dd-menu a:first-child { margin-top: 6px; }
  .nav-dd-menu a:last-child { margin-bottom: 6px; }
  .nav-dd-menu a:hover { color: #ffffff; background: #1c222c; }
  .nav-dd-h { position: relative; display: block; padding: 12px 16px 4px; font-size: 11px; font-weight: 600; letter-spacing: .06em; text-transform: uppercase; color: #6e7681; }
  .nav-dd-h:first-child { margin-top: 6px; padding-top: 8px; }
  .nav-dd-h + a { margin-top: 0; }
  .nav-dd.open .nav-dd-menu { display: block; }
  @media (hover: hover) { .nav-dd:hover .nav-dd-menu { display: block; } }'''

NAV_DD_JS = '''<script id="nav-dd-js">
(function() {
  var dds = document.querySelectorAll('.nav-dd');
  if (!dds.length) return;
  var canHover = window.matchMedia && window.matchMedia('(hover: hover)').matches;
  // Keep the open menu inside the screen: it is right-aligned to its button by default,
  // which pushes it off the left edge when the button sits at the left (Dashboards on phones).
  function place(dd) {
    var m = dd.querySelector('.nav-dd-menu'); if (!m) return;
    m.style.left = ''; m.style.right = '';
    var r = m.getBoundingClientRect(), b = dd.getBoundingClientRect(), vw = document.documentElement.clientWidth;
    if (!r.width) return;
    if (r.left < 8) { m.style.right = 'auto'; m.style.left = Math.round(8 - b.left) + 'px'; }
    else if (r.right > vw - 8) { m.style.right = Math.round(b.right - (vw - 8)) + 'px'; }
  }
  function setOpen(dd, v) {
    dd.classList.toggle('open', v);
    var t = dd.querySelector('.nav-dd-toggle'); if (t) t.setAttribute('aria-expanded', v ? 'true' : 'false');
    if (v) place(dd);
  }
  dds.forEach(function(dd) {
    var toggle = dd.querySelector('.nav-dd-toggle');
    if (toggle) toggle.addEventListener('click', function(e) {
      if (canHover) return;
      e.preventDefault();
      var open = !dd.classList.contains('open');
      dds.forEach(function(x) { setOpen(x, false); });
      setOpen(dd, open);
    });
    dd.addEventListener('mouseenter', function() { place(dd); });
  });
  document.addEventListener('click', function(e) { dds.forEach(function(dd) { if (!dd.contains(e.target)) setOpen(dd, false); }); });
  document.addEventListener('keydown', function(e) { if (e.key === 'Escape') dds.forEach(function(dd) { setOpen(dd, false); }); });
})();
</script>
<script src="/site-assets/js/search.js?v=640a0cf3" defer></script>'''


def header_html(active="insights"):
    def cls(name):
        return ' class="active-link"' if name == active else ''
    dd_active = ' active-link' if active == 'buying-tools' else ''
    return f'''<header>
  <div class="logo">
    <a href="/" aria-label="CarStats.ie — Home" style="display:block; line-height:0;">
    {LOGO_SVG}
    </a>
  </div>
  <div class="header-divider"></div>
  <a href="/" class="header-tagline">Irish Car Registration Statistics</a>
  <nav>
    <div class="nav-dd">
      <a href="/#dashboard" class="nav-dd-toggle{' active-link' if active == 'dashboard' else ''}" aria-haspopup="true" aria-expanded="false">Dashboards <svg class="nav-dd-chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg></a>
      <div class="nav-dd-menu">
        <span class="nav-dd-h">Cars</span>
        <a href="/new-cars/">New Cars</a>
        <a href="/used-imports/">Used Imports</a>
        <a href="/new-vs-used/">New vs Used</a>
        <a href="/electric/">Electric Cars</a>
        <a href="/models/">Car Models</a>
        <a href="/make/">By Make</a>
        <a href="/county/">By County</a>
        <a href="/explore/">Explore</a>
        <span class="nav-dd-h">Vans, trucks and buses</span>
        <a href="/commercial/">Commercial Vehicles</a>
        <span class="nav-dd-h">All vehicle types</span>
        <a href="/licensing/">Motorcycles, Tractors and More</a>
      </div>
    </div>
    <a href="/insights/"{cls('insights')}>Insights</a>
    <a href="/guides/"{cls('guides')}>Guides</a>
    <div class="nav-dd">
      <a href="/buying-tools/" class="nav-dd-toggle{dd_active}" aria-haspopup="true" aria-expanded="false">Buying Tools <svg class="nav-dd-chev" viewBox="0 0 12 12" aria-hidden="true"><path d="M3 4.5l3 3 3-3" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg></a>
      <div class="nav-dd-menu">
        <a href="/buying-tools/">All Buying Tools</a>
        <a href="/where-to-buy-a-car/">Where to Buy a Car</a>
        <a href="/car-check-comparison/">Car Check Tools</a>
        <a href="/car-insurance/">Car Insurance</a>
        <a href="/motor-tax-calculator/">Motor Tax Calculator</a>
      </div>
    </div>
    <a href="/about/"{cls('about')}>About</a>
  </nav>
</header>'''


FOOTER_HTML = '''<footer id="about">
  <div class="footer-credit">
    Powered by <a href="https://yes-analytics.com/" target="_blank" rel="noopener">YeS Analytics</a> (<a href="https://www.linkedin.com/in/eugene-sierikov/" target="_blank" rel="noopener">Yevhen Sierikov</a>)
  </div>
  <div class="social-links">
    <a href="https://www.linkedin.com/company/yes-analytics" target="_blank" rel="noopener" aria-label="YeS Analytics on LinkedIn">
      <svg viewBox="0 0 24 24" fill="currentColor"><path d="M20.45 20.45h-3.56v-5.57c0-1.33-.02-3.04-1.85-3.04-1.86 0-2.14 1.45-2.14 2.94v5.67H9.34V9h3.41v1.56h.05c.48-.9 1.64-1.85 3.38-1.85 3.6 0 4.27 2.37 4.27 5.46v6.28zM5.34 7.43a2.07 2.07 0 1 1 0-4.13 2.07 2.07 0 0 1 0 4.13zM7.12 20.45H3.56V9h3.56v11.45z"/></svg>
    </a>
    <a href="https://x.com/CarStatsIE" target="_blank" rel="noopener" aria-label="CarStats.ie on X">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4.5 4.5l15 15M19.5 4.5l-15 15"/></svg>
    </a>
    <a href="https://www.youtube.com/@CarStatsIE" target="_blank" rel="noopener" aria-label="CarStats.ie on YouTube">
      <svg viewBox="0 0 24 24" fill="currentColor"><path d="M23.5 6.2a3 3 0 0 0-2.1-2.1C19.5 3.5 12 3.5 12 3.5s-7.5 0-9.4.6A3 3 0 0 0 .5 6.2 31 31 0 0 0 0 12a31 31 0 0 0 .5 5.8 3 3 0 0 0 2.1 2.1c1.9.6 9.4.6 9.4.6s7.5 0 9.4-.6a3 3 0 0 0 2.1-2.1A31 31 0 0 0 24 12a31 31 0 0 0-.5-5.8zM9.6 15.5V8.5l6.3 3.5-6.3 3.5z"/></svg>
    </a>
    <a href="https://www.tiktok.com/@carstats.ie" target="_blank" rel="noopener" aria-label="CarStats.ie on TikTok">
      <svg viewBox="0 0 24 24" fill="currentColor"><path d="M16.6 5.82c-.9-.83-1.47-2-1.66-3.32h-3.02v14.1c0 1.4-1.14 2.53-2.53 2.53a2.53 2.53 0 0 1-2.53-2.53 2.53 2.53 0 0 1 2.53-2.53c.26 0 .5.04.74.1V11.1a5.6 5.6 0 0 0-.74-.05A5.58 5.58 0 0 0 4.06 16.6 5.58 5.58 0 0 0 9.64 22.2a5.58 5.58 0 0 0 5.58-5.58V9.35a8.16 8.16 0 0 0 4.76 1.52V7.85a4.85 4.85 0 0 1-3.38-2.03z"/></svg>
    </a>
    <a href="https://www.instagram.com/carstats.ie/" target="_blank" rel="noopener" aria-label="CarStats.ie on Instagram">
      <svg viewBox="0 0 24 24" fill="currentColor"><path d="M12 2.16c3.2 0 3.58.01 4.85.07 1.17.05 1.8.24 2.22.4.56.21.96.47 1.38.89.42.42.68.82.89 1.38.16.42.35 1.05.4 2.22.06 1.27.07 1.65.07 4.85s-.01 3.58-.07 4.85c-.05 1.17-.24 1.8-.4 2.22-.21.56-.47.96-.89 1.38-.42.42-.82.68-1.38.89-.42.16-1.05.35-2.22.4-1.27.06-1.65.07-4.85.07s-3.58-.01-4.85-.07c-1.17-.05-1.8-.24-2.22-.4a3.72 3.72 0 0 1-1.38-.89 3.72 3.72 0 0 1-.89-1.38c-.16-.42-.35-1.05-.4-2.22-.06-1.27-.07-1.65-.07-4.85s.01-3.58.07-4.85c.05-1.17.24-1.8.4-2.22.21-.56.47-.96.89-1.38.42-.42.82-.68 1.38-.89.42-.16 1.05-.35 2.22-.4C8.42 2.17 8.8 2.16 12 2.16zm0 1.62c-3.15 0-3.5.01-4.73.07-1.03.05-1.6.22-1.97.36-.5.19-.85.42-1.22.79-.37.37-.6.72-.79 1.22-.14.37-.31.94-.36 1.97-.06 1.23-.07 1.58-.07 4.73s.01 3.5.07 4.73c.05 1.03.22 1.6.36 1.97.19.5.42.85.79 1.22.37.37.72.6 1.22.79.37.14.94.31 1.97.36 1.23.06 1.58.07 4.73.07s3.5-.01 4.73-.07c1.03-.05 1.6-.22 1.97-.36.5-.19.85-.42 1.22-.79.37-.37.6-.72.79-1.22.14-.37.31-.94.36-1.97.06-1.23.07-1.58.07-4.73s-.01-3.5-.07-4.73c-.05-1.03-.22-1.6-.36-1.97a3.28 3.28 0 0 0-.79-1.22 3.28 3.28 0 0 0-1.22-.79c-.37-.14-.94-.31-1.97-.36-1.23-.06-1.58-.07-4.73-.07zm0 4.14a5.08 5.08 0 1 1 0 10.16 5.08 5.08 0 0 1 0-10.16zm0 1.62a3.46 3.46 0 1 0 0 6.92 3.46 3.46 0 0 0 0-6.92zm5.29-1.8a1.19 1.19 0 1 1-2.38 0 1.19 1.19 0 0 1 2.38 0z"/></svg>
    </a>
    <a href="https://www.threads.com/@carstats.ie/" target="_blank" rel="noopener" aria-label="CarStats.ie on Threads">
      <svg viewBox="0 0 24 24" fill="currentColor"><path d="M12.2 22c-2.85 0-5.1-.83-6.68-2.46C3.9 17.85 3.1 15.4 3.08 12.05v-.03c.02-3.3.82-5.75 2.44-7.44C7.1 2.85 9.35 2 12.2 2c2.7 0 4.85.75 6.4 2.24 1.4 1.34 2.24 3.16 2.5 5.4l-1.98.22c-.22-1.84-.87-3.28-1.98-4.33-1.18-1.13-2.87-1.71-5.02-1.71-2.3 0-4.08.68-5.3 2.03-1.2 1.33-1.83 3.3-1.85 5.87.02 2.5.65 4.42 1.85 5.75 1.2 1.33 2.9 2.02 5.06 2.05.4 0 .78-.02 1.14-.08a4.9 4.9 0 0 1-1.83-2.63c-.32-1.16-.24-2.44.33-3.44.6-1.07 1.7-1.83 3.13-2.13a8.9 8.9 0 0 1 3.28-.06 4.7 4.7 0 0 0-.9-1.72c-.6-.68-1.5-1.05-2.7-1.08-1.36-.04-2.55.35-3.55 1.15l-1.14-1.6c1.34-1.06 2.94-1.6 4.75-1.55 1.8.04 3.24.63 4.28 1.75 1 1.07 1.55 2.5 1.63 4.25.02.28.02.55.02.83 0 2.5-.7 4.5-2.05 5.94-1.5 1.6-3.7 2.44-6.4 2.44zm.32-9.9c-.24 0-.47.01-.7.04-.9.13-1.55.5-1.87 1.08-.28.5-.32 1.14-.13 1.8.25.9.98 1.55 2.03 1.83.87.23 1.83.16 2.7-.2 1.03-.42 1.75-1.28 2.02-2.42.12-.53.13-1.06.04-1.56a7.13 7.13 0 0 0-2.53-.5c-.5-.04-1.02-.06-1.56-.07z"/></svg>
    </a>
    <a href="https://www.facebook.com/profile.php?id=61592304374036" target="_blank" rel="noopener" aria-label="CarStats.ie on Facebook">
      <svg viewBox="0 0 24 24" fill="currentColor"><path d="M22 12.06C22 6.51 17.52 2 12 2S2 6.51 2 12.06c0 5 3.66 9.15 8.44 9.94v-7.03H7.9v-2.91h2.54V9.85c0-2.51 1.49-3.9 3.77-3.9 1.09 0 2.24.2 2.24.2v2.46h-1.26c-1.24 0-1.63.77-1.63 1.56v1.89h2.78l-.44 2.91h-2.34V22c4.78-.79 8.44-4.94 8.44-9.94z"/></svg>
    </a>
  </div>
  <div class="footer-email">
    <a href="mailto:info@carstats.ie">info@carstats.ie</a> · <a href="/privacy/">Privacy</a>
  </div>
</footer>'''


def page_shell(*, title, description, canonical, og_image, body, breadcrumb_jsonld="", extra_head=""):
    if og_image and og_image.startswith('http'):
        og_image_tag = og_image
    elif og_image:
        og_image_tag = f'https://carstats.ie{og_image}'
    else:
        og_image_tag = 'https://carstats.ie/site-assets/og_image.png'
    return f'''<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<meta name="description" content="{description}">
{GA_SNIPPET}
<link rel="icon" type="image/svg+xml" href="/site-assets/favicon.svg">
<link rel="icon" type="image/png" sizes="32x32" href="/site-assets/favicon-32.png">
<link rel="icon" type="image/png" sizes="16x16" href="/site-assets/favicon-16.png">
<link rel="apple-touch-icon" sizes="180x180" href="/site-assets/apple-touch-icon.png">
<link rel="icon" type="image/png" sizes="192x192" href="/site-assets/favicon-192.png">
<meta property="og:type" content="website">
<meta property="og:title" content="{title}">
<meta property="og:description" content="{description}">
<meta property="og:image" content="{og_image_tag}">
<meta property="og:url" content="{canonical}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{title}">
<meta name="twitter:description" content="{description}">
<meta name="twitter:image" content="{og_image_tag}">
<link rel="canonical" href="{canonical}">
{breadcrumb_jsonld}
<style>
{SHARED_STYLE}
{COOKIE_BANNER_CSS}
{NAV_DD_CSS}
</style>
{extra_head}
</head>
<body>
{body}
{COOKIE_BANNER_HTML}
{NAV_DD_JS}
</body>
</html>'''


def breadcrumb_jsonld(items):
    # items: list of (name, url)
    entries = ",\n".join(
        f'{{"@type":"ListItem","position":{i+1},"name":"{name}","item":"{url}"}}'
        for i, (name, url) in enumerate(items)
    )
    return f'''<script type="application/ld+json">
{{"@context":"https://schema.org","@type":"BreadcrumbList","itemListElement":[{entries}]}}
</script>'''


def slugify(text):
    return re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')


def youtube_video_id(src):
    if 'shorts/' in src:
        return src.split('shorts/')[-1].split('?')[0].split('/')[0]
    if 'youtube' in src or 'youtu.be' in src:
        return src.split('v=')[-1].split('/')[-1].split('&')[0]
    return src  # assume a bare video ID was given


def load_posts():
    posts = []
    if not os.path.isdir(CONTENT_DIR):
        return posts
    for fname in sorted(os.listdir(CONTENT_DIR)):
        if not fname.endswith('.md'):
            continue
        fpath = os.path.join(CONTENT_DIR, fname)
        post = frontmatter.load(fpath)
        meta = post.metadata
        required = ['title', 'slug', 'date', 'description']
        missing = [k for k in required if not meta.get(k)]
        if missing:
            print(f"  ⚠ Skipping {fname}: missing {missing}")
            continue
        # Auto-derive a poster/thumbnail from YouTube if none was supplied,
        # so a post isn't left with a broken image just because no custom
        # thumbnail was made yet.
        if meta.get('video_type') == 'youtube' and not meta.get('video_poster'):
            vid = youtube_video_id(meta.get('video_src', ''))
            meta['video_poster'] = f'https://img.youtube.com/vi/{vid}/hqdefault.jpg'
        meta['body_html'] = md.markdown(post.content, extensions=['extra'])
        meta['date_obj'] = datetime.strptime(str(meta['date']), '%Y-%m-%d')
        posts.append(meta)
    posts.sort(key=lambda p: p['date_obj'], reverse=True)
    return posts


def video_embed_html(meta):
    vtype = meta.get('video_type', 'file')
    src = meta.get('video_src', '')
    poster = meta.get('video_poster', '')
    if vtype == 'youtube':
        vid = youtube_video_id(src)
        orientation = meta.get('video_orientation') or ('vertical' if 'shorts/' in src else 'horizontal')
        orientation_class = {'vertical': ' yt-vertical', 'square': ' yt-square'}.get(orientation, '')
        wrapper_class = 'post-video yt-facade' + orientation_class
        title_attr = meta['title'].replace('"', '&quot;')
        # Click-to-load facade: no YouTube request (and no cookie) until the
        # user actively presses play, consistent with the site's cookie
        # consent banner. Uses youtube-nocookie.com once loaded.
        poster_html = f'<img src="{poster}" alt="{title_attr}" loading="lazy">' if poster else ''
        return f'''<div class="{wrapper_class}" data-video-id="{vid}" data-title="{title_attr}" role="button" tabindex="0" aria-label="Play video: {title_attr}">
  {poster_html}
  <div class="yt-play-badge">
    <svg viewBox="0 0 68 48" width="68" height="48"><path d="M66.5 7.7c-.8-2.9-2.5-5.2-5.4-6C55.8 0 34 0 34 0S12.2 0 6.9 1.7C4 2.5 2.3 4.8 1.5 7.7 0 13 0 24 0 24s0 11 1.5 16.3c.8 2.9 2.5 5.2 5.4 6C12.2 48 34 48 34 48s21.8 0 27.1-1.7c2.9-.8 4.6-3.1 5.4-6C68 35 68 24 68 24s0-11-1.5-16.3z" fill="rgba(15,20,25,.75)"/><path d="M45 24 27 14v20z" fill="#fff"/></svg>
  </div>
</div>
<script>
(function() {{
  document.querySelectorAll('.yt-facade').forEach(function(el) {{
    function load() {{
      var vid = el.getAttribute('data-video-id');
      var title = el.getAttribute('data-title');
      el.innerHTML = '<iframe src="https://www.youtube-nocookie.com/embed/' + vid + '?autoplay=1" title="' + title + '" allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture" allowfullscreen></iframe>';
    }}
    el.addEventListener('click', load);
    el.addEventListener('keydown', function(e) {{ if (e.key === 'Enter' || e.key === ' ') {{ e.preventDefault(); load(); }} }});
  }});
}})();
</script>'''
    poster_attr = f' poster="{poster}"' if poster else ''
    return f'<div class="post-video"><video controls preload="metadata"{poster_attr}><source src="{src}" type="video/mp4"></video></div>'


def render_post_page(meta):
    canonical = f'{SITE_ROOT}/insights/{meta["slug"]}/'
    date_str = meta['date_obj'].strftime('%d %B %Y')

    bc_json = breadcrumb_jsonld([
        ("Home", SITE_ROOT + "/"),
        ("Insights", SITE_ROOT + "/insights/"),
        (meta['title'], canonical),
    ])

    body = f'''{header_html(active="insights")}
<main>
  <div class="breadcrumb"><a href="/">Home</a> / <a href="/insights/">Insights</a> / {meta['title']}</div>
  <div class="post-wrapper">
    <div class="page-heading">
      <h1>{meta['title']}</h1>
    </div>
    <div class="post-meta-row">
      <span class="post-card-date">{date_str}</span>
    </div>
    {video_embed_html(meta)}
    <div class="post-article">
{meta['body_html']}
    </div>
  </div>
</main>
{FOOTER_HTML}'''

    return page_shell(
        title=f"{meta['title']} | CarStats.ie Insights",
        description=meta['description'],
        canonical=canonical,
        og_image=meta.get('og_image') or meta.get('video_poster'),
        body=body,
        breadcrumb_jsonld=bc_json,
    )


def render_index_page(posts):
    canonical = f'{SITE_ROOT}/insights/'
    bc_json = breadcrumb_jsonld([
        ("Home", SITE_ROOT + "/"),
        ("Insights", canonical),
    ])

    if posts:
        cards = []
        for p in posts:
            date_str = p['date_obj'].strftime('%d %B %Y')
            poster = p.get('video_poster', '')
            media = f'<img src="{poster}" alt="{p["title"]}" loading="lazy">' if poster else ''
            cards.append(f'''<a class="post-card" href="/insights/{p['slug']}/">
      <div class="post-card-media">
        {media}
        <div class="play-badge">
          <svg viewBox="0 0 24 24" fill="#ffffff"><circle cx="12" cy="12" r="11" fill="rgba(15,20,25,0.55)"/><path d="M10 8l6 4-6 4V8z"/></svg>
        </div>
      </div>
      <div class="post-card-body">
        <span class="post-card-date">{date_str}</span>
        <span class="post-card-title">{p['title']}</span>
        <span class="post-card-desc">{p['description']}</span>
      </div>
    </a>''')
        grid = f'<div class="insights-grid">\n' + '\n'.join(cards) + '\n</div>'
    else:
        grid = '<p class="insights-empty">No posts yet. Check back soon.</p>'

    body = f'''{header_html(active="insights")}
<main>
  <div class="breadcrumb"><a href="/">Home</a> / Insights</div>
  <div class="page-heading">
    <h1>Insights</h1>
    <p>Commentary, visualisations, and short write-ups built on top of the CarStats.ie dataset.</p>
  </div>
  {grid}
</main>
{FOOTER_HTML}'''

    return page_shell(
        title="Insights | CarStats.ie",
        description="Commentary, visualisations, and short write-ups on Irish car registration trends, built on the CarStats.ie dataset.",
        canonical=canonical,
        og_image="/site-assets/og_image.png",
        body=body,
        breadcrumb_jsonld=bc_json,
    )


def main():
    posts = load_posts()
    print(f"Loaded {len(posts)} post(s)")

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(os.path.join(OUTPUT_DIR, 'index.html'), 'w', encoding='utf-8') as f:
        f.write(render_index_page(posts))
    print("  ✓ Wrote insights/index.html")

    for p in posts:
        post_dir = os.path.join(OUTPUT_DIR, p['slug'])
        os.makedirs(post_dir, exist_ok=True)
        with open(os.path.join(post_dir, 'index.html'), 'w', encoding='utf-8') as f:
            f.write(render_post_page(p))
        print(f"  ✓ Wrote insights/{p['slug']}/index.html")


if __name__ == '__main__':
    main()

