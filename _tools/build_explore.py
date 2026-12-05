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

FILTERS = "make, model, engine type, transmission and county"
VIEWS = {
    "monthly-trends-by-year": dict(
        view="monthly", h1="Monthly trends by year", years=3,
        sub="Registrations each month. Pick the years to compare: the 6 newest picked get their own colour, the rest are grey.",
        lead=f"Compare each month across years for any {FILTERS}, new cars or used imports.",
        title="Monthly Car Registrations by Year, Filter by Make, Model and County | CarStats.ie"),
    "cumulative-trends-by-year": dict(
        view="cumulative", h1="Cumulative trends by year", years=3,
        sub="Running total from January. Pick the years to compare: the 6 newest picked get their own colour, the rest are grey.",
        lead=f"How each year builds up month by month, for any {FILTERS}.",
        title="Cumulative Car Registrations by Year in Ireland | CarStats.ie"),
    "same-month-by-year": dict(
        view="same_month", h1="Same month by year", years=10,
        sub="Registrations in the chosen month of each year, by engine type.",
        lead=f"One month compared across years, for example every July, for any {FILTERS}.",
        title="Car Registrations in the Same Month by Year in Ireland | CarStats.ie"),
    "cumulative-month-by-year": dict(
        view="ytd_month", h1="Year to date by year", years=10,
        sub="January to the chosen month of each year, by engine type.",
        lead=f"Year-to-date totals compared across years, for any {FILTERS}.",
        title="Year to Date Car Registrations by Year in Ireland | CarStats.ie"),
    "top-30-models": dict(
        view="top_models", h1="Top models", years=1,
        sub="Most registered models for the chosen years and filters, by engine type. Show the top 10, 30, 50 or 100, or pick a make to rank its models.",
        lead=f"The most registered car models in Ireland for any years, {FILTERS}.",
        title="Top 50 Car Models in Ireland by Year, Make and County | CarStats.ie"),
    "map-view": dict(
        view="map", h1="Map of Ireland by county", years=1,
        sub="Registrations by county for the chosen years and filters. Brighter means more registrations. Click a county for its details.",
        lead=f"Where cars are registered across the 26 counties, for any make, model, engine type or transmission.",
        title="Car Registrations Map of Ireland by County | CarStats.ie"),
    "by-transmission": dict(
        view="transmission", h1="Manual or automatic", years=1, segs=["new"],
        sub="New cars by transmission for the chosen years and filters, by engine type.",
        lead="Manual and automatic new cars for any make, model, engine type or county.",
        title="Manual vs Automatic New Cars in Ireland | CarStats.ie"),
    "transmission-type-by-year": dict(
        view="transmission_year", h1="Transmission by year", years=10, segs=["new"],
        sub="Share of manual and automatic new cars each year.",
        lead="How the share of automatic new cars has grown, for any make, model, engine type or county.",
        title="Automatic vs Manual New Car Share by Year in Ireland | CarStats.ie"),
    "registrations-over-time": dict(
        view="over_time", h1="Registrations over time", years=17,
        sub="Registrations by month, quarter or year, by engine type. With many months, drag the slider under the chart to zoom in.",
        lead=f"Month by month since 2010 for any {FILTERS}.",
        title="Car Registrations Over Time in Ireland, Month by Month | CarStats.ie"),
    "by-make": dict(
        view="top_makes", h1="Registrations by make", years=1,
        sub="Makes ranked for the chosen years and filters, by engine type.",
        lead=f"Every car make ranked for any years, model, engine type, transmission or county.",
        title="Car Registrations by Make in Ireland, by Year and County | CarStats.ie"),
    "top-10-makes-by-year": dict(
        view="top_makes_year", h1="Top 10 makes by year", years=10,
        sub="One line per make: the top 10 to start with. Tick any makes, and untick models to leave them out of the totals.",
        lead=f"How the leading makes rise and fall year by year, for any engine type, transmission or county.",
        title="Top 10 Car Makes by Year in Ireland | CarStats.ie"),
    "top-10-models-by-year": dict(
        view="top_models_year", h1="Top 10 models by year", years=10,
        sub="Tick makes, then the models of those makes you want to see. To start with: the top 10 models.",
        lead=f"How the best-selling models change year by year, for any make, engine type, transmission or county.",
        title="Top 10 Car Models by Year in Ireland | CarStats.ie"),
    "by-county": dict(
        view="county_rank", h1="Registrations by county", years=1,
        sub="All 26 counties ranked for the chosen years and filters, by engine type.",
        lead=f"Counties ranked for any make, model, engine type or transmission.",
        title="Car Registrations by County in Ireland | CarStats.ie"),
    "engine-type-by-county": dict(
        view="engine_county", h1="Engine type by county", years=1,
        sub="Share of each engine type in every county, largest counties first.",
        lead=f"Petrol, diesel, hybrid and electric shares in each county, for any make, model or transmission.",
        title="Electric, Hybrid, Petrol and Diesel Cars by County in Ireland | CarStats.ie"),
    "by-engine-type": dict(
        view="engine_rank", h1="Registrations by engine type", years=1,
        sub="Petrol, diesel, hybrid, plug-in hybrid and electric for the chosen years and filters.",
        lead=f"The engine mix for any years, make, model, transmission or county.",
        title="Car Registrations by Engine Type in Ireland | CarStats.ie"),
    "engine-type-by-year": dict(
        view="engine_year", h1="Engine type by year", years=17,
        sub="Share of each engine type every year.",
        lead=f"How the engine mix has shifted from diesel to hybrid and electric, for any {FILTERS}.",
        title="Engine Type Share by Year in Ireland: Electric, Hybrid, Diesel | CarStats.ie"),
}
for v in VIEWS.values():
    v["desc"] = v["lead"] + " SIMI data from 2010 to September 2026."
    v["lead"] += " Detailed data to September 2026."

DASHBOARDS = [
    ("Monthly trends", [("monthly-trends-by-year", "Monthly"), ("cumulative-trends-by-year", "Cumulative")]),
    ("Over time", [("registrations-over-time", "")]),
    ("Same month", [("same-month-by-year", "One month"), ("cumulative-month-by-year", "Year to date")]),
    ("Makes", [("by-make", "Ranking"), ("top-10-makes-by-year", "By year")]),
    ("Models", [("top-30-models", "Ranking"), ("top-10-models-by-year", "By year")]),
    ("Engine type", [("by-engine-type", "Share"), ("engine-type-by-year", "By year"), ("engine-type-by-county", "By county")]),
    ("Transmission", [("by-transmission", "Share"), ("transmission-type-by-year", "By year")]),
    ("Counties", [("map-view", "Map"), ("by-county", "Ranking")]),
]
DASH_OF = {sl: (title, views) for title, views in DASHBOARDS for sl, _ in views}


def view_switch(current):
    title, views = DASH_OF[current]
    if len(views) < 2:
        return ""
    return ('<div class="ex-views" role="tablist" aria-label="View">' + "".join(
        f'<a role="tab" href="/explore/{sl}/" class="ex-view{" on" if sl == current else ""}" aria-selected="{str(sl == current).lower()}">{lbl}</a>'
        for sl, lbl in views) + "</div>")


TABS_JS = """<script>
// keep filters when switching dashboards: only when the box is ticked (remembered in this browser)
(function () {
  const box = document.getElementById('ex-keep'); if (!box) return;
  try { box.checked = localStorage.getItem('cs-keep-filters') === '1'; } catch (e) {}
  box.addEventListener('change', () => { try { localStorage.setItem('cs-keep-filters', box.checked ? '1' : '0'); } catch (e) {} });
})();
document.addEventListener('click', e => {
  const a = e.target.closest('a[href^="/explore/"]'); if (!a || a.classList.contains('ex-home')) return;
  // switching the view of the same dashboard always keeps the filters; other dashboards only when ticked
  const keep = document.getElementById('ex-keep');
  if (!a.classList.contains('ex-view') && (!keep || !keep.checked)) return;
  const p = new URLSearchParams(location.search); ['top', 'month', 'by', 'sel', 'years'].forEach(k => p.delete(k));
  const q = p.toString(); if (q) { e.preventDefault(); location.href = a.getAttribute('href').split('?')[0] + '?' + q; }
});
</script>
"""


def tabs(current):
    cur = DASH_OF[current][0]
    items = "".join(f'<a class="ex-dash{" on" if t == cur else ""}" href="/explore/{v[0][0]}/"{" aria-current=\"page\"" if t == cur else ""}>{t}</a>'
                    for t, v in DASHBOARDS)
    return ('<nav class="ex-tabs" aria-label="Explore dashboards"><a class="ex-home" href="/explore/">All</a>' + items
            + '<label class="ex-keep" title="Carry make, model, engine type, transmission, county and data set to the next dashboard">'
              '<input type="checkbox" id="ex-keep"> Keep filters when switching</label></nav>')


CSS = """
  .ex-filters { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 10px; align-items: end; margin: 0 0 12px; }
  .ex-f { display: flex; flex-direction: column; gap: 4px; font-size: 12px; color: #8b949e; }
  .ex-f select { font: inherit; font-size: 13px; height: 34px; padding: 0 8px; border: 1px solid #2a2f38; border-radius: 8px; background: #0f1419; color: #e8eaed; }
  .ex-f select:disabled { color: #6e7681; }
  .ex-reset { font: inherit; font-size: 13px; height: 34px; padding: 0 12px; border: 1px solid #2a2f38; border-radius: 8px; background: transparent; color: #4f8cff; cursor: pointer; }
  .ex-reset:hover { border-color: #2F6FED; color: #fff; }
  #ex-status { font-size: 13px; color: #8b949e; }
  .ex-detail { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr) minmax(0, 1fr); gap: 20px; margin: 0 0 14px; }
  .ex-detail[hidden] { display: none; }
  .ex-detail h4:first-child { margin-top: 0; }
  @media (max-width: 900px) { .ex-detail { grid-template-columns: minmax(0, 1fr); } }
  .ex-mapwrap { display: grid; grid-template-columns: minmax(0, 3fr) minmax(260px, 2fr); gap: 16px; align-items: start; }
  .ex-panel { background: #0f1419; border: 1px solid #2a2f38; border-radius: 10px; padding: 14px 16px; font-size: 13px; color: #c9d1d9; }
  .ex-p-hint { color: #8b949e; line-height: 1.6; padding: 24px 4px; text-align: center; }
  .ex-p-head { display: flex; justify-content: space-between; align-items: center; }
  .ex-p-head h3 { margin: 0; font-size: 18px; color: #e8eaed; flex: 1; }
  .ex-p-head .ex-logo { flex: none; margin-right: 12px; border-radius: 6px; }
  .ex-p-x { font: inherit; font-size: 20px; line-height: 1; background: none; border: 0; color: #8b949e; cursor: pointer; padding: 2px 6px; }
  .ex-p-x:hover { color: #fff; }
  .ex-p-sub { color: #8b949e; font-size: 12px; margin: 2px 0 10px; }
  .ex-p-kpis { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
  .ex-p-kpis div { background: #161b22; border: 1px solid #232a33; border-radius: 8px; padding: 8px 10px; display: flex; flex-direction: column; gap: 2px; }
  .ex-p-kpis span { font-size: 11px; color: #8b949e; }
  .ex-p-kpis b { font-size: 17px; font-weight: 600; color: #e8eaed; }
  .ex-p-kpis b.up { color: #3fb950; } .ex-p-kpis b.down { color: #f85149; }
  .ex-panel h4 { font-size: 12px; font-weight: 600; color: #e8eaed; margin: 14px 0 6px; }
  .ex-p-top { margin: 0; padding: 0; list-style: none; counter-reset: t; }
  .ex-p-top li { display: flex; justify-content: space-between; padding: 3px 0; border-bottom: 1px solid #1f242c; counter-increment: t; }
  .ex-p-top li span:first-child::before { content: counter(t) ". "; color: #8b949e; }
  .ex-p-top em { font-style: normal; color: #8b949e; margin-left: 4px; }
  .ex-p-bar { display: flex; height: 12px; border-radius: 6px; overflow: hidden; gap: 2px; background: #161b22; }
  .ex-p-bar i { display: block; height: 100%; }
  .ex-p-legend { display: flex; flex-wrap: wrap; gap: 4px 10px; margin-top: 6px; font-size: 11px; color: #8b949e; }
  .ex-p-legend i { display: inline-block; width: 8px; height: 8px; border-radius: 2px; margin-right: 4px; }
  .ex-p-links { display: flex; flex-direction: column; gap: 6px; margin-top: 12px; }
  .ex-p-links a { color: #4f8cff; text-decoration: none; }
  .ex-p-links a:hover { text-decoration: underline; }
  @media (max-width: 800px) { .ex-mapwrap { grid-template-columns: minmax(0, 1fr); } }
  .ex-tabs { display: flex; flex-wrap: wrap; gap: 8px; margin: 0 0 14px; align-items: center; }
  .ex-tabs > a.ex-dash { font-size: 13px; padding: 7px 12px; border: 1px solid #2a2f38; border-radius: 8px; background: #161b22; color: #c9d1d9; text-decoration: none; }
  .ex-tabs > a.ex-dash:hover { border-color: #2F6FED; color: #fff; }
  .ex-tabs > a.ex-dash.on { background: #2F6FED; border-color: #2F6FED; color: #fff; }
  .ex-views { display: inline-flex; border: 1px solid #2a2f38; border-radius: 8px; overflow: hidden; margin: 4px 0 2px; }
  .ex-view { font-size: 13px; padding: 6px 14px; color: #8b949e; text-decoration: none; background: #0f1419; }
  .ex-view + .ex-view { border-left: 1px solid #2a2f38; }
  .ex-view:hover { color: #fff; }
  .ex-view.on { background: rgba(47,111,237,.2); color: #e8eaed; }
  .ex-card-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 12px; flex-wrap: wrap; }
  .ex-tabs > a.ex-home, .ex-tab > summary { font-size: 13px; padding: 7px 12px; border: 1px solid #2a2f38; border-radius: 8px; background: #161b22; color: #c9d1d9; cursor: pointer; list-style: none; text-decoration: none; user-select: none; }
  .ex-tab > summary::-webkit-details-marker { display: none; }
  .ex-tab > summary::after { content: " ▾"; color: #8b949e; }
  .ex-tab.on > summary { background: #2F6FED; border-color: #2F6FED; color: #fff; }
  .ex-tab.on > summary::after { color: #dbe6ff; }
  .ex-tabs > a.ex-home:hover, .ex-tab > summary:hover { border-color: #2F6FED; color: #fff; }
  .ex-tab { position: relative; }
  .ex-menu { position: absolute; z-index: 30; top: calc(100% + 6px); left: 0; min-width: 230px; background: #161b22; border: 1px solid #2a2f38; border-radius: 10px; padding: 6px; box-shadow: 0 8px 24px rgba(0,0,0,.4); display: flex; flex-direction: column; }
  .ex-menu a { font-size: 13px; padding: 8px 10px; border-radius: 6px; color: #c9d1d9; text-decoration: none; white-space: nowrap; }
  .ex-menu a:hover { background: #0f1419; color: #fff; }
  .ex-menu a.on { color: #4f8cff; font-weight: 600; }
  .ex-compare { margin: 8px 0 10px; }
  .ex-active { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: -2px 0 12px; min-height: 4px; }
  .ex-af-label { font-size: 12px; color: #8b949e; margin-right: 2px; }
  .ex-af { display: inline-flex; align-items: center; gap: 4px; font-size: 12px; padding: 3px 4px 3px 10px; border-radius: 999px; background: rgba(47,111,237,.16); border: 1px solid rgba(47,111,237,.5); color: #e8eaed; }
  .ex-af em { font-style: normal; color: #9fb7e8; }
  .ex-af button { font: inherit; font-size: 14px; line-height: 1; background: none; border: 0; color: #9fb7e8; cursor: pointer; padding: 0 5px; }
  .ex-af button:hover { color: #fff; }
  .ex-af-hint { font-size: 12px; color: #6e7681; }
  .ex-ms { position: relative; }
  .ex-ms-btn { font: inherit; font-size: 13px; height: 34px; padding: 0 28px 0 10px; border: 1px solid #2a2f38; border-radius: 8px; background: #0f1419; color: #e8eaed; text-align: left; cursor: pointer; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; position: relative; }
  .ex-ms-btn::after { content: "▾"; position: absolute; right: 10px; color: #8b949e; }
  .ex-ms-btn:hover, .ex-ms-btn[aria-expanded="true"] { border-color: #2F6FED; }
  .ex-ms-pop { position: absolute; z-index: 40; top: calc(100% + 4px); left: 0; width: max(100%, 280px); background: #161b22; border: 1px solid #2a2f38; border-radius: 10px; padding: 8px; box-shadow: 0 10px 28px rgba(0,0,0,.45); }
  .ex-ms-q { font: inherit; font-size: 13px; width: 100%; box-sizing: border-box; height: 30px; padding: 0 10px; border: 1px solid #2a2f38; border-radius: 6px; background: #0f1419; color: #e8eaed; }
  .ex-ms-q:focus { outline: none; border-color: #2F6FED; }
  .ex-ms-act { display: flex; gap: 14px; margin: 8px 2px 6px; }
  .ex-ms-act button { font: inherit; font-size: 12px; background: none; border: 0; padding: 0; color: #4f8cff; cursor: pointer; }
  .ex-ms-list { max-height: 280px; overflow-y: auto; display: flex; flex-direction: column; }
  .ex-ms-list label { display: flex; align-items: center; gap: 8px; padding: 5px 6px; border-radius: 6px; font-size: 13px; color: #c9d1d9; cursor: pointer; }
  .ex-ms-list label:hover { background: #0f1419; }
  .ex-ms-list label.on { color: #e8eaed; }
  .ex-ms-list input { accent-color: #2F6FED; margin: 0; }
  .ex-ms-list i { width: 8px; height: 8px; border-radius: 50%; flex: none; }
  .ex-ms-list span { flex: 1; }
  .ex-ms-list em { font-style: normal; font-size: 11px; color: #6e7681; }
  .ex-pick-head { display: flex; justify-content: space-between; align-items: center; font-size: 12px; color: #8b949e; margin-bottom: 6px; }
  .ex-link { font: inherit; font-size: 12px; background: none; border: 0; color: #4f8cff; cursor: pointer; padding: 0; }
  .ex-pick { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .ex-pick-group + .ex-pick-group { margin-top: 14px; padding-top: 12px; border-top: 1px solid #232a33; }
  .ex-pick-head b { color: #e8eaed; font-weight: 600; }
  .ex-rest { max-height: 168px; overflow-y: auto; padding: 2px 2px 4px 0; }
  .ex-pick-act { display: inline-flex; gap: 14px; }
  .ex-pk { display: inline-flex; align-items: center; gap: 6px; font: inherit; font-size: 12px; padding: 4px 10px; border: 1px solid #2a2f38; border-radius: 999px; background: transparent; color: #8b949e; cursor: pointer; }
  .ex-pk i { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .ex-pk.on { color: #e8eaed; background: #0f1419; }
  .ex-pk:hover { color: #fff; border-color: #444c56; }
  .ex-pk-in { font: inherit; font-size: 12px; height: 28px; padding: 0 10px; border: 1px solid #2a2f38; border-radius: 999px; background: #0f1419; color: #e8eaed; width: 170px; }
  .ex-pk-in:focus { outline: none; border-color: #2F6FED; border-style: solid; }
  .ex-compare:empty { display: none; }
  .ex-cmp input { font: inherit; font-size: 13px; height: 34px; padding: 0 10px; border: 1px solid #2a2f38; border-radius: 8px; background: #0f1419; color: #e8eaed; max-width: 420px; }
  .ex-cmp input:focus { outline: none; border-color: #2F6FED; }
  .ex-chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 8px; align-items: center; }
  .ex-chip { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; padding: 3px 4px 3px 9px; border: 1px solid #2a2f38; border-radius: 999px; color: #e8eaed; background: #0f1419; }
  .ex-chip i { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .ex-chip button { font: inherit; background: none; border: 0; color: #8b949e; cursor: pointer; padding: 0 4px; font-size: 14px; line-height: 1; }
  .ex-chip button:hover { color: #fff; }
  .ex-chips .ex-reset { height: 26px; font-size: 12px; }
  .ex-cmp-hint { font-size: 12px; color: #6e7681; }
  .ex-keep { display: inline-flex; align-items: center; gap: 6px; font-size: 12px; color: #8b949e; margin-left: auto; cursor: pointer; user-select: none; }
  .ex-keep input { accent-color: #2F6FED; width: 15px; height: 15px; cursor: pointer; }
  @media (max-width: 700px) { .ex-keep { margin-left: 0; width: 100%; } }
  .ex-chips-label { font-size: 12px; color: #8b949e; margin: 8px 0 4px; }
  .cv-table.ex-rank td:first-child { color: #8b949e; }
  .ex-dot { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; }
  .cv-years { display: flex; flex-wrap: wrap; gap: 6px; margin: 2px 0 6px; align-items: center; }
  .cv-years button { font: inherit; font-size: 12px; padding: 3px 9px; border-radius: 999px; border: 1px solid #2a2f38; background: transparent; color: #8b949e; cursor: pointer; }
  .cv-years button:hover { color: #fff; border-color: #444c56; }
  .cv-years button.on { color: #e8eaed; background: #0f1419; }
  .cv-years button i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 5px; }
  .cv-years-sep { width: 1px; height: 18px; background: #2a2f38; margin: 0 4px; }
"""


INDEX_CSS = """
  .ex-cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 16px; }
  .ex-card { background: #161b22; border: 1px solid #2a2f38; border-radius: 12px; overflow: hidden; display: flex; flex-direction: column; transition: border-color .15s, transform .15s; }
  .ex-card:hover { border-color: #2F6FED; transform: translateY(-2px); }
  .ex-card-img { display: block; background: #161b22; border-bottom: 1px solid #232a33; }
  .ex-card-img img { display: block; width: 100%; height: auto; aspect-ratio: 16 / 9; object-fit: cover; }
  .ex-card-body { padding: 14px 16px 16px; display: flex; flex-direction: column; gap: 8px; flex: 1; }
  .ex-card h2 { font-size: 16px; margin: 0; }
  .ex-card h2 a { color: #e8eaed; text-decoration: none; }
  .ex-card p { font-size: 13px; line-height: 1.55; color: #8b949e; margin: 0; flex: 1; }
  .ex-card-views { display: flex; flex-wrap: wrap; gap: 6px; }
  .ex-card-views a { font-size: 12px; padding: 4px 10px; border: 1px solid #2a2f38; border-radius: 999px; color: #c9d1d9; text-decoration: none; background: #0f1419; }
  .ex-card-views a:hover { border-color: #2F6FED; color: #fff; }
"""


def main():
    tpl = open(TEMPLATE, encoding="utf-8").read()
    import hashlib
    jsv = hashlib.md5(open(os.path.join(BASE, "site-assets", "js", "explore.js"), "rb").read()).hexdigest()[:8]
    for slug, v in VIEWS.items():
        segs = v.get("segs", ["new", "used"])
        on = ' class="on"'
        segbtn = "".join(f'<button role="tab" data-seg="{k}"{on if k == segs[0] else ""}>{lbl}</button>'
                         for k, lbl in (("new", "New cars"), ("used", "Used imports")) if k in segs)
        chartbox = ('<div class="ex-mapwrap"><div class="cv-chart" id="ex-chart" style="height:560px"></div><aside class="ex-panel" id="ex-panel"></aside></div>'
                    if v["view"] == "map" else '<div class="cv-chart" id="ex-chart" style="height:380px"></div>')
        chips = "Years to compare" if v["view"] in ("monthly", "cumulative") else "Years included"
        body = f"""<div class="cv-wrap" id="dashboard">
    {tabs(slug)}
    <div class="cv-bar">
      <div class="cv-seg" id="ex-seg" role="tablist" aria-label="Data set">{segbtn}</div>
      <span id="ex-status"></span>
      <div class="cv-note">Detailed data to September 2026 <span class="mk-badge">archive</span></div>
    </div>
    <div class="ex-filters" id="ex-filters"></div>
    <div class="ex-active" id="ex-active"></div>
    <section class="ex-panel ex-detail" id="ex-detail" hidden aria-live="polite"></section>
    <div class="cv-grid">
      <div class="cv-card wide"><div class="ex-card-head"><h2 id="ex-title">{v['h1']}</h2>{view_switch(slug)}</div><p class="sub"><span id="ex-period"></span>. {v['sub']}</p>
        <p class="ex-chips-label">{chips}</p><div class="cv-years" id="ex-years" aria-label="{chips}"></div>
        <div class="ex-compare" id="ex-compare"></div><div class="cv-mini-legend" id="ex-legend"></div>{chartbox}</div>
      <div class="cv-card wide"><h2>Numbers</h2><p class="sub">For the filters above</p><div id="ex-table"></div><div style="height:6px"></div></div>
      <div class="cv-card wide"><h2>More dashboards</h2><div class="mk-others">__OTHERS__</div><div style="height:10px"></div></div>
    </div>
  </div>"""
        others = "".join(f'<a href="/explore/{v[0][0]}/">{t}</a>' for t, v in DASHBOARDS if t != DASH_OF[slug][0])
        body = body.replace("__OTHERS__", others)
        s = page_head(tpl, v["title"], v["desc"], f"{SITE}/explore/{slug}/",
                      [("CarStats.ie", "/"), ("Explore", "/explore/"), (v["h1"], f"/explore/{slug}/")])
        s = s.replace("</style>", CSS + "</style>", 1)
        s = set_heading(s, v["h1"], v["lead"])
        s = set_body(s, body)
        s = s.replace("</body>", '<script src="/site-assets/js/echarts-5.5.1.min.js"></script>\n'
                                 f'<script>window.EXPLORE = {json.dumps({"view": v["view"], "segs": segs, "defaultYears": v["years"]})};</script>\n'
                                 f'<script type="module" src="/site-assets/js/explore.js?v={jsv}"></script>\n'
                                 + TABS_JS + '</body>', 1)
        os.makedirs(os.path.join(BASE, "explore", slug), exist_ok=True)
        open(os.path.join(BASE, "explore", slug, "index.html"), "w", encoding="utf-8", newline="\n").write(s)
        print("built /explore/" + slug + "/")

    # /explore/ index
    import hashlib
    PREVIEW = {"Engine type": "engine-type-by-year", "Transmission": "transmission-type-by-year", "Models": "top-10-models-by-year"}

    def thumb(title, views):
        sl = PREVIEW.get(title, views[0][0])
        f = os.path.join(BASE, "site-assets", "img", "explore", sl + ".webp")
        v = hashlib.md5(open(f, "rb").read()).hexdigest()[:8] if os.path.exists(f) else "0"
        return f'/site-assets/img/explore/{sl}.webp?v={v}'
    cards = "".join(
        f'<article class="ex-card"><a class="ex-card-img" href="/explore/{views[0][0]}/" aria-label="Open {title}">'
        f'<img src="{thumb(title, views)}" width="640" height="360" loading="lazy" alt="Preview of the {title} dashboard"></a>'
        f'<div class="ex-card-body"><h2><a href="/explore/{views[0][0]}/">{title}</a></h2><p>{VIEWS[views[0][0]]["lead"].replace(" Detailed data to September 2026.", "")}</p>'
        f'<div class="ex-card-views">' + "".join(f'<a href="/explore/{sl}/">{lbl or "Open"}</a>' for sl, lbl in views) + '</div></div></article>'
        for title, views in DASHBOARDS)
    body = f"""<div class="cv-wrap" id="dashboard">
    <div class="ex-cards">{cards}</div>
  </div>"""
    s = page_head(tpl, "Explore Irish Car Registrations: Filter by Make, Model and County | CarStats.ie",
                  "Interactive dashboards of Irish car registrations with filters by make, model, engine type, transmission and county.",
                  f"{SITE}/explore/", [("CarStats.ie", "/"), ("Explore", "/explore/")])
    s = s.replace("</style>", INDEX_CSS + "</style>", 1)
    s = set_heading(s, "Explore", "Dashboards with filters by make, model, engine type, transmission and county, "
                    "for new cars and used imports. Detailed data to September 2026.")
    s = set_body(s, body)
    open(os.path.join(BASE, "explore", "index.html"), "w", encoding="utf-8", newline="\n").write(s)


if __name__ == "__main__":
    main()
