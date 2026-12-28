"""Phase 4: export the dashboard tables from DuckDB to data/marts/*.parquet (committed to git).

ALL DATA IS FICTIONAL.  Run after `dbt build` and the checks:  python scripts/export_marts.py
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "argila.duckdb"
OUT = ROOT / "data" / "marts"

TABLES = [
    "fct_orders",
    "mart_product_profit",
    "mart_monthly_kpis",
    "mart_customer_retention",
    "mart_channel_roi",
    "dim_product",
    "mart_action_card",
    "mart_email_list",
    "mart_email_summary",
    ]

OUT.mkdir(parents=True, exist_ok=True)
con = duckdb.connect(str(DB), read_only=True)
for name in TABLES:
    path = OUT / f"{name}.parquet"
    # ORDER BY ALL: same row order on every run, so git only sees real changes
    con.execute(f"COPY (SELECT * FROM marts.{name} ORDER BY ALL) TO '{path}' (FORMAT parquet)")
    n = con.execute(f"SELECT count(*) FROM read_parquet('{path}')").fetchone()[0]
    print(f"{name + '.parquet':<34}{n:>6} rows{path.stat().st_size / 1024:>8.0f} KB")
con.close()
