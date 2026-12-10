"""
CarStats.ie | Electric car models from the detailed SIMI archive (to September 2026)

The monthly data no longer has models, so the top electric models per year come
from the archive Parquet files once and are kept in site-assets/data/electric_models.json.
Run again only if the archive files change:
    python _tools/export_electric_archive.py
"""
import json
import os
from collections import defaultdict

import pyarrow.parquet as pq

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(BASE, "site-assets", "data", "explore")
out = {}
meta = json.load(open(os.path.join(SRC, "meta.json")))
for seg in ("new", "used"):
    t = pq.read_table(os.path.join(SRC, seg + ".parquet"), columns=["ym", "make", "model", "engine", "n"]).to_pydict()
    acc = defaultdict(lambda: defaultdict(int))
    for ym, mk, md, e, n in zip(t["ym"], t["make"], t["model"], t["engine"], t["n"]):
        if e == "Electric" and md and not str(md).upper().startswith("UNIDENT"):
            acc[str(ym // 100)][f"{mk} {md}"] += n
    out[seg] = {y: sorted([[k, v] for k, v in m.items()], key=lambda r: -r[1])[:20] for y, m in sorted(acc.items())}
    out[seg + "_through"] = str(meta[seg]["through"])
json.dump(out, open(os.path.join(BASE, "site-assets", "data", "electric_models.json"), "w"), separators=(",", ":"))
print({k: (len(v) if isinstance(v, dict) else v) for k, v in out.items()}, out["new"]["2025"][:3])
