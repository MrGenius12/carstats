"""
CarStats.ie | Extra cards shared by the make pages and the county pages

  engine mix by year          share of each engine type, from the page's own monthly data
  rank over the years         place among all makes / counties and share, from payload["ranks"]
  new cars and used imports   both data sets of the page side by side
  electric share vs Ireland   the page's electric share against the whole market (payload["market"])
  vans, trucks and buses      new commercial vehicles of the same make / county (payload["commercial"])

Charts are drawn by site-assets/js/make-page.js; a card hides itself when it has no data.
"""
import csv
import json
import os
from collections import defaultdict

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CARDS = """
      <div class="cv-card" id="card-mix"><h2>Engine mix by year</h2><p class="sub" id="sub-mix"></p><div class="cv-mini-legend"></div><div class="cv-chart" id="ch-mix"></div></div>
      <div class="cv-card" id="card-rank"><h2>Rank over the years</h2><p class="sub" id="sub-rank"></p><div class="cv-chart" id="ch-rank"></div></div>
      <div class="cv-card" id="card-nu"><h2>New cars and used imports</h2><p class="sub" id="sub-nu"></p><div class="cv-chart" id="ch-nu"></div></div>
      <div class="cv-card" id="card-ev"><h2>Electric share compared with Ireland</h2><p class="sub" id="sub-ev"></p><div class="cv-chart" id="ch-ev"></div></div>
      <div class="cv-card" id="card-cso"><h2>Top models, latest CSO data</h2><p class="sub" id="sub-cso"></p><div class="cv-chart" id="ch-cso"></div></div>
      <div class="cv-card wide" id="card-com"><h2>Vans, trucks and buses</h2><p class="sub" id="sub-com"></p><div class="cv-chart" id="ch-com"></div></div>"""


def market_ev(src):
    """{seg: {year: [electric, total]}} for the whole market, from <seg>_monthly.csv."""
    out = {}
    for seg in ("new", "used"):
        p = os.path.join(src, f"{seg}_monthly.csv")
        if not os.path.exists(p):
            continue
        acc = defaultdict(lambda: [0, 0])
        for r in csv.DictReader(open(p, encoding="utf-8")):
            n = int(r["registrations"])
            a = acc[r["date"][:4]]
            a[1] += n
            if r["engine_type"] == "Electric":
                a[0] += n
        out[seg] = dict(sorted(acc.items()))
    return out


def commercial_lookup():
    """Returns f(breakdown, name) -> {'lcv': {year: n}, 'hcv': ..., 'bus': ...} for new vehicles, empty types left out."""
    p = os.path.join(BASE, "site-assets", "data", "commercial.json")
    if not os.path.exists(p):
        return lambda bd, name: {}
    segs = {S["id"]: S for S in json.load(open(p, encoding="utf-8"))["segments"] if S["id"] in ("lcv", "hcv", "bus")}

    def f(bd, name):
        key = name.upper()
        res = {}
        for sid, S in segs.items():
            per = {}
            for y, Y in S["years"].items():
                for r in Y.get(bd, []):
                    if r[0].upper() == key:
                        per[y] = sum(r[1:])
            if any(per.values()):
                res[sid] = per
        if res:
            res["through"] = {y: Y["through"] for y, Y in segs["lcv"]["years"].items()}
        return res
    return f


def cso_models_lookup():
    """Returns f(make) -> {"latest": "YYYY-MM", "years": {year: [[model, cars], ...top 10]}} from models.json (build_models.py)."""
    p = os.path.join(BASE, "site-assets", "data", "models.json")
    if not os.path.exists(p):
        return lambda make: {}
    D = json.load(open(p, encoding="utf-8"))
    months = D["months"]
    years = sorted({m[:4] for m in months})

    def f(make):
        key = make.lower().replace("-", " ")
        mine = [md for md in D["models"] if md["mk"].lower().replace("-", " ") == key]
        if not mine:
            return {}
        out = {}
        for y in years:
            ids = [str(i) for i, m in enumerate(months) if m[:4] == y]
            rows = sorted(([md["n"], sum(md["m"].get(i, 0) for i in ids)] for md in mine), key=lambda r: -r[1])
            rows = [r for r in rows if r[1] > 0][:10]
            if rows:
                out[y] = rows
        # by fuel, in the make pages' engine order (Petrol, Diesel, Gas and other, Hybrid, Plug-in hybrid, Electric)
        fuels, ff = D["fuels"], D.get("fuel_from", len(months))
        order = [fuels.index(x) for x in ("Petrol", "Diesel", "Hybrid", "Plug-in hybrid", "Electric")]
        by_fuel = {}
        for y in years:
            ids = [str(i) for i, m in enumerate(months) if m[:4] == y and i >= ff]
            if not ids or len(ids) != len([m for m in months if m[:4] == y]):
                continue
            rows = []
            for md in mine:
                tot = sum(md["m"].get(i, 0) for i in ids)
                if tot <= 0:
                    continue
                fv = [sum(md.get("f", {}).get(str(fi), {}).get(i, 0) for i in ids) for fi in order]
                p_, d_, h_, ph_, e_ = fv
                rows.append([md["n"], p_, d_, max(tot - sum(fv), 0), h_, ph_, e_])
            rows.sort(key=lambda r: -sum(r[1:]))
            if rows:
                by_fuel[y] = rows[:10]
        return {"latest": months[-1], "years": out, "fuel": by_fuel}
    return f
