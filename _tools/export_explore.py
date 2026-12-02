"""
CarStats.ie | Data for the Explore dashboards (filters by make, model, engine, transmission, county)

Exports the detailed SIMI archive (to September 2026) as one compact Parquet
file per data set. The pages read it in the browser and filter and aggregate
it there, so any combination of filters works without a server.

  site-assets/data/explore/new.parquet   ym, make, model, engine, transmission, county, n
  site-assets/data/explore/used.parquet  ym, make, model, engine, county, n
  site-assets/data/explore/meta.json     data_through and row counts

ym is the month as an integer, year * 100 + month (202609).
Engine types are grouped as on the rest of the site.

Usage: python _tools/export_explore.py   (needs credentials.json in the repo root)
"""
import os
import sys
import json

import pyarrow as pa
import pyarrow.parquet as pq
from google.cloud import bigquery
from google.oauth2.service_account import Credentials

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_commercial import group_engine  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "site-assets", "data", "explore")
creds = Credentials.from_service_account_file(os.path.join(HERE, "credentials.json"),
                                              scopes=["https://www.googleapis.com/auth/bigquery"])
client = bigquery.Client(project="simi-dashboard-496509", credentials=creds)

SETS = {
    "new": ("simi-dashboard-496509.simi_data.registrations", True),
    "used": ("simi-dashboard-496509.simi_used_data.used_registrations", False),
}


def export(name, table, has_transmission):
    tr = ", IFNULL(transmission, 'Unknown') AS transmission" if has_transmission else ""
    q = f"""
        SELECT EXTRACT(YEAR FROM date) * 100 + EXTRACT(MONTH FROM date) AS ym,
               UPPER(TRIM(make)) AS make, UPPER(TRIM(IFNULL(model, 'UNIDENTIFIED'))) AS model,
               engine_type{tr}, INITCAP(TRIM(county)) AS county, SUM(count) AS n
        FROM `{table}`
        GROUP BY ym, make, model, engine_type{', transmission' if has_transmission else ''}, county
        HAVING n > 0"""
    t = client.query(q).to_arrow()
    df = t.to_pandas()
    df["engine"] = df["engine_type"].map(group_engine)
    keys = ["ym", "make", "model", "engine"] + (["transmission"] if has_transmission else []) + ["county"]
    df = df.groupby(keys, as_index=False)["n"].sum().sort_values(["make", "model", "ym"])
    df["ym"] = df["ym"].astype("int32")
    df["n"] = df["n"].astype("int32")
    for c in keys[1:]:
        df[c] = df[c].astype("category")
    table_out = pa.Table.from_pandas(df[keys + ["n"]], preserve_index=False)
    path = os.path.join(OUT, f"{name}.parquet")
    pq.write_table(table_out, path, compression="snappy", use_dictionary=True, row_group_size=1_000_000)
    print(f"{name}: {len(df):,} rows, {os.path.getsize(path) / 1e6:.1f} MB, months {df.ym.min()}..{df.ym.max()}, "
          f"total {int(df.n.sum()):,}")
    return {"rows": len(df), "first": int(df.ym.min()), "through": int(df.ym.max()), "total": int(df.n.sum())}


os.makedirs(OUT, exist_ok=True)
meta = {name: export(name, table, tr) for name, (table, tr) in SETS.items()}
json.dump(meta, open(os.path.join(OUT, "meta.json"), "w"), indent=1)
