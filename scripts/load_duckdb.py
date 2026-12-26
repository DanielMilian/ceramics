"""Phase 3 / step 1: load the raw CSVs into DuckDB (schema `raw`), every column as text.

Raw stays faithful to the source files; casting and cleaning happen in dbt staging.
Safe to re-run: tables are replaced.
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DB = ROOT / "data" / "argila.duckdb"

TABLES = {
    "shopify_customers": "shopify_customers.csv",
    "shopify_orders": "shopify_orders.csv",
    "shopify_order_items": "shopify_order_items.csv",
    "shopify_refunds": "shopify_refunds.csv",
    "stripe_events": "stripe_events.csv",
    "gsheet_product_costs": "gsheet_product_costs.csv",
    "meta_ads_daily": "meta_ads_daily.csv",
    "google_ads_daily": "google_ads_daily.csv",
    "carrier_invoices": "carrier_invoices/*.csv",      # 36 monthly files -> one table
}

con = duckdb.connect(str(DB))
con.execute("CREATE SCHEMA IF NOT EXISTS raw")
for name, pattern in TABLES.items():
    con.execute(f"""
        CREATE OR REPLACE TABLE raw.{name} AS
        SELECT * FROM read_csv('{RAW / pattern}', all_varchar = true, filename = true)
    """)
    n = con.execute(f"SELECT count(*) FROM raw.{name}").fetchone()[0]
    print(f"raw.{name:<22}{n:>7} rows")
con.close()
print(f"\nwrote {DB.relative_to(ROOT)} ({DB.stat().st_size / 1e6:.1f} MB)")
