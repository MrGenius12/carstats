"""
CarStats.ie | Explore dashboards: Looker Studio reports rebuilt on native charts

Each page reads the SIMI archive (Parquet, to September 2026) in the browser
through /site-assets/js/explore.js and filters it by make, model, engine type,
transmission and county. No data is baked into the HTML, so pages only need
rebuilding when this layout changes.

Usage: python _tools/build_explore.py
"""

import os
import sys
import json

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_makes import TEMPLATE, SITE, page_head, set_heading, set_body  # noqa: E402

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

VIEWS = {
    "monthly-trends-by-year": dict(
        view="monthly", h1="Monthly trends by year",
        title="Monthly Car Registrations by Year, Filter by Make, Model and County | CarStats.ie",
        lead="Compare each month across years for any make, model, engine type, transmission or county, "
             "new cars or used imports. Detailed data to September 2026.",
        desc="Monthly new car registrations and used imports in Ireland by year, filtered by make, model, "
             "engine type, transmission and county. SIMI data from 2010 to September 2026."),
}

CSS = """
  .ex-filters { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 10px; align-items: end; margin: 0 0 12px; }
  .ex-f { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: #8b949e; }
  .ex-f select { font: inherit; font-size: 13px; height: 34px; padding: 0 8px; border: 1px solid #2a2f38; border-radius: 8px; background: #0f1419; color: #e8eaed; }
  .ex-f select:disabled { color: #6e7681; }
  .ex-reset { font: inherit; font-size: 13px; height: 34px; padding: 0 12px; border: 1px solid #2a2f38; border-radius: 8px; background: transparent; color: #4f8cff; cursor: pointer; }
  .ex-reset:hover { border-color: #2F6FED; color: #fff; }
  #ex-status { font-size: 13px; color: #8b949e; }
  .ex-dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; }
  .cv-years { display: flex; flex-wrap: wrap; gap: 6px; margin: 2px 0 6px; align-items: center; }
  .cv-years button { font: inherit; font-size: 12px; padding: 3px 9px; border-radius: 999px; border: 1px solid #2a2f38; background: transparent; color: #8b949e; cursor: pointer; }
  .cv-years button:hover { color: #fff; border-color: #444c56; }
  .cv-years button.on { color: #e8eaed; background: #0f1419; }
  .cv-years button i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 5px; }
  .cv-years-sep { width: 1px; height: 18px; background: #2a2f38; margin: 0 4px; }
"""


def main():
    tpl = open(TEMPLATE, encoding="utf-8").read()
    import hashlib
    jsv = hashlib.md5(open(os.path.join(BASE, "site-assets", "js", "explore.js"), "rb").read()).hexdigest()[:8]
    for slug, v in VIEWS.items():
        body = f"""<div class="cv-wrap" id="dashboard">
    <div class="cv-bar">
      <div class="cv-seg" id="ex-seg" role="tablist" aria-label="Data set"><button role="tab" data-seg="new" class="on">New cars</button><button role="tab" data-seg="used">Used imports</button></div>
      <span id="ex-status"></span>
      <div class="cv-note">Detailed data to September 2026 <span class="mk-badge">archive</span></div>
    </div>
    <div class="ex-filters" id="ex-filters"></div>
    <div class="cv-grid">
      <div class="cv-card wide"><h2 id="ex-title">{v['h1']}</h2><p class="sub">Registrations each month. Pick the years to compare: the 6 newest picked get their own colour, the rest are grey.</p>
        <div class="cv-years" id="ex-years" aria-label="Years to compare"></div><div class="cv-chart" id="ex-chart" style="height:380px"></div></div>
      <div class="cv-card wide"><h2>Totals by year</h2><p class="sub">For the filters above</p><div id="ex-table"></div><div style="height:6px"></div></div>
    </div>
  </div>"""
        s = page_head(tpl, v["title"], v["desc"], f"{SITE}/explore/{slug}/",
                      [("CarStats.ie", "/"), ("Explore", "/explore/"), (v["h1"], f"/explore/{slug}/")])
        s = s.replace("</style>", CSS + "</style>", 1)
        s = set_heading(s, v["h1"], v["lead"])
        s = set_body(s, body)
        s = s.replace("</body>", '<script src="/site-assets/js/echarts-5.5.1.min.js"></script>\n'
                                 f'<script>window.EXPLORE = {{"view": "{v["view"]}"}};</script>\n'
                                 f'<script type="module" src="/site-assets/js/explore.js?v={jsv}"></script>\n</body>', 1)
        os.makedirs(os.path.join(BASE, "explore", slug), exist_ok=True)
        open(os.path.join(BASE, "explore", slug, "index.html"), "w", encoding="utf-8", newline="\n").write(s)
        print("built /explore/" + slug + "/")

    # /explore/ index
    cards = "".join(f'<a class="hm-card" href="/explore/{slug}/" style="--c:#2F6FED"><span class="hm-label">{v["h1"]}</span>'
                    f'<span class="hm-meta">{v["lead"]}</span><span class="hm-go">Open →</span></a>' for slug, v in VIEWS.items())
    body = f"""<div class="cv-wrap" id="dashboard">
    <div class="hm-cards">{cards}</div>
  </div>"""
    s = page_head(tpl, "Explore Irish Car Registrations: Filter by Make, Model and County | CarStats.ie",
                  "Interactive dashboards of Irish car registrations with filters by make, model, engine type, transmission and county.",
                  f"{SITE}/explore/", [("CarStats.ie", "/"), ("Explore", "/explore/")])
    from build_home import HOME_CSS
    s = s.replace("</style>", HOME_CSS + "</style>", 1)
    s = set_heading(s, "Explore", "Dashboards with filters by make, model, engine type, transmission and county, "
                    "for new cars and used imports. Detailed data to September 2026.")
    s = set_body(s, body)
    open(os.path.join(BASE, "explore", "index.html"), "w", encoding="utf-8", newline="\n").write(s)


if __name__ == "__main__":
    main()
