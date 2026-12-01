"""Exports BigQuery aggregates for the native dashboards to CSV.

Usage: python _tools/export_site_data.py <out_dir>   (needs credentials.json in the repo root)
"""
import os, csv, sys
from google.cloud import bigquery
from google.oauth2.service_account import Credentials

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "site_data")
creds = Credentials.from_service_account_file(os.path.join(HERE, "credentials.json"),
                                              scopes=["https://www.googleapis.com/auth/bigquery"])
client = bigquery.Client(project="simi-dashboard-496509", credentials=creds)
P = "simi-dashboard-496509.simi_data"
QUERIES = {
    "commercial_monthly": f"""
        SELECT date, segment, vehicle_type, engine_type, SUM(count) AS registrations
        FROM `{P}.lk_monthly_totals` WHERE segment IN ('lcv','hcv','bus')
        GROUP BY 1,2,3,4 ORDER BY 1,2,4""",
    "commercial_ytd": f"""
        SELECT segment, vehicle_type, year, data_through, breakdown, item, engine_type, SUM(count) AS registrations
        FROM `{P}.lk_ytd_breakdown` WHERE segment IN ('lcv','hcv','bus')
        GROUP BY 1,2,3,4,5,6,7 ORDER BY 1,3,5,6""",
}
os.makedirs(OUT, exist_ok=True)
for name, q in QUERIES.items():
    rows = list(client.query(q).result())
    path = os.path.join(OUT, f"{name}.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(list(rows[0].keys()))
        for r in rows:
            w.writerow([v.isoformat() if hasattr(v, "isoformat") else v for v in r.values()])
    print(f"{name}: {len(rows)} rows -> {path}")
