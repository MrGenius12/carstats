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
U = "simi-dashboard-496509.simi_used_data"


def passenger(seg, by_make, by_county, models_table, model_col):
    return {
        f"{seg}_monthly": f"""
            SELECT date, engine_type, SUM(count) AS registrations
            FROM `{P}.lk_monthly_totals` WHERE segment = 'passenger_{seg}'
            GROUP BY 1,2 ORDER BY 1,2""",
        f"{seg}_make_year": f"""
            SELECT EXTRACT(YEAR FROM date) AS year, make, engine_type, SUM(count) AS registrations
            FROM `{by_make}` GROUP BY 1,2,3 HAVING registrations > 0 ORDER BY 1,2,3""",
        f"{seg}_county_year": f"""
            SELECT EXTRACT(YEAR FROM date) AS year, county, engine_type, SUM(count) AS registrations
            FROM `{by_county}` GROUP BY 1,2,3 HAVING registrations > 0 ORDER BY 1,2,3""",
        f"{seg}_model_year": f"""
            WITH m AS (
              SELECT EXTRACT(YEAR FROM date) AS year, make, {model_col} AS model, engine_type,
                     SUM(count) AS registrations, MAX(date) AS last_date
              FROM `{models_table}`
              WHERE {model_col} IS NOT NULL AND UPPER({model_col}) NOT LIKE 'UNIDENT%'
              GROUP BY 1,2,3,4),
            top AS (
              SELECT year, make, model FROM m GROUP BY 1,2,3
              QUALIFY ROW_NUMBER() OVER (PARTITION BY year ORDER BY SUM(registrations) DESC) <= 30)
            SELECT m.year, m.make, m.model, m.engine_type, m.registrations,
                   MAX(m.last_date) OVER (PARTITION BY m.year) AS data_through
            FROM m JOIN top USING (year, make, model) ORDER BY 1,2,3,4""",
        # make pages: every make by month, and models and counties inside each make (archive)
        f"{seg}_make_monthly": f"""
            SELECT date, make, engine_type, SUM(count) AS registrations
            FROM `{by_make}` GROUP BY 1,2,3 HAVING registrations > 0 ORDER BY 2,1,3""",
        f"{seg}_make_model_year": f"""
            WITH m AS (
              SELECT EXTRACT(YEAR FROM date) AS year, UPPER(make) AS make, UPPER({model_col}) AS model, engine_type,
                     SUM(count) AS registrations
              FROM `{models_table}`
              WHERE {model_col} IS NOT NULL AND UPPER({model_col}) NOT LIKE 'UNIDENT%'
              GROUP BY 1,2,3,4 HAVING registrations > 0),
            top AS (
              SELECT year, make, model FROM m GROUP BY 1,2,3
              QUALIFY ROW_NUMBER() OVER (PARTITION BY year, make ORDER BY SUM(registrations) DESC) <= 10)
            SELECT m.year, m.make, m.model, m.engine_type, m.registrations,
                   (SELECT MAX(date) FROM `{models_table}`) AS data_through
            FROM m JOIN top USING (year, make, model) ORDER BY 1,2,3,4""",
        # county pages: every county by month, and makes and models inside each county (archive)
        f"{seg}_county_monthly": f"""
            SELECT date, county, engine_type, SUM(count) AS registrations
            FROM `{by_county}` GROUP BY 1,2,3 HAVING registrations > 0 ORDER BY 2,1,3""",
        f"{seg}_county_model_year": f"""
            WITH m AS (
              SELECT EXTRACT(YEAR FROM date) AS year, county, UPPER(make) AS make,
                     CONCAT(UPPER(make), ' ', UPPER({model_col})) AS model, SUM(count) AS registrations
              FROM `{models_table}`
              WHERE {model_col} IS NOT NULL AND UPPER({model_col}) NOT LIKE 'UNIDENT%'
              GROUP BY 1,2,3,4 HAVING registrations > 0)
            SELECT year, county, model, registrations FROM m
            QUALIFY ROW_NUMBER() OVER (PARTITION BY year, county ORDER BY registrations DESC) <= 10
            ORDER BY 1,2,4 DESC""",
        f"{seg}_make_county_year": f"""
            SELECT EXTRACT(YEAR FROM date) AS year, UPPER(make) AS make, county, SUM(count) AS registrations
            FROM `{models_table}` GROUP BY 1,2,3 HAVING registrations > 0 ORDER BY 1,2,3""",
    }


QUERIES = {
    "commercial_monthly": f"""
        SELECT date, segment, vehicle_type, engine_type, SUM(count) AS registrations
        FROM `{P}.lk_monthly_totals` WHERE segment IN ('lcv','hcv','bus','lcv_used','hcv_used','bus_used')
        GROUP BY 1,2,3,4 ORDER BY 1,2,4""",
    "commercial_ytd": f"""
        SELECT segment, vehicle_type, year, data_through, breakdown, item, engine_type, SUM(count) AS registrations
        FROM `{P}.lk_ytd_breakdown` WHERE segment IN ('lcv','hcv','bus','lcv_used','hcv_used','bus_used')
        GROUP BY 1,2,3,4,5,6,7 ORDER BY 1,3,5,6""",
    # CSO annual vehicle licensing (first licensing, all vehicle types), dataset cso_data
    "cso_make_year": """
        SELECT year, taxation_class, make, vehicles FROM `simi-dashboard-496509.cso_data.make_year` ORDER BY 1,2,4 DESC""",
    "cso_fuel_year": """
        SELECT year, taxation_class, fuel, vehicles FROM `simi-dashboard-496509.cso_data.fuel_year` ORDER BY 1,2,3""",
    "cso_models_year": """
        SELECT year, make_model, cars, cso_rank FROM `simi-dashboard-496509.cso_data.models_year` ORDER BY 1,3 DESC""",
    "cso_models_month": """
        SELECT month, make_model, cars FROM `simi-dashboard-496509.cso_data.models_month` ORDER BY 1,3 DESC""",
    "cso_models_fuel_month": """
        SELECT month, fuel, make_model, cars FROM `simi-dashboard-496509.cso_data.models_fuel_month` ORDER BY 1,2,4 DESC""",
    "cso_class_month": """
        SELECT month, taxation_class, vehicles FROM `simi-dashboard-496509.cso_data.class_month` WHERE month >= '2010-01-01' ORDER BY 1,2""",
    "cso_engine_size_month": """
        SELECT month, status, engine, make, county, cars FROM `simi-dashboard-496509.cso_data.engine_size_month` ORDER BY 2,1,3,4,5""",
    "cso_county_year": """
        SELECT year, status, county, SUM(cars) AS cars FROM `simi-dashboard-496509.cso_data.make_county_year`
        GROUP BY 1,2,3 ORDER BY 1,2,3""",
    **passenger("new", f"{P}.monthly_by_make", f"{P}.monthly_by_county", f"{P}.registrations", "model"),
    **passenger("used", f"{P}.used_monthly_by_make", f"{P}.used_monthly_by_county", f"{U}.used_registrations", "model"),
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
