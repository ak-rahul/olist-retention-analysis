"""Build data/olist.duckdb from the raw CSVs: staging, quality checks, model.

Usage:
    uv run python src/build_db.py
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
DB = ROOT / "data" / "olist.duckdb"
SQL = ROOT / "sql"


def run_file(con: duckdb.DuckDBPyConnection, path: Path) -> None:
    sql = path.read_text(encoding="utf-8").replace("{raw}", RAW.as_posix())
    con.execute(sql)


def main() -> int:
    if not (RAW / "olist_orders_dataset.csv").exists():
        print(f"Raw data not found in {RAW}. Download it first:")
        print("  kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip")
        return 1

    con = duckdb.connect(str(DB))
    print("Loading staging tables ...")
    run_file(con, SQL / "01_staging.sql")
    for table in ["customers", "orders", "order_items", "payments", "reviews",
                  "products", "sellers", "geolocation"]:
        n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        print(f"  {table:<12} {n:>9,} rows")

    print("\nData quality checks:")
    checks = con.execute((SQL / "02_quality_checks.sql").read_text(encoding="utf-8")).df()
    print(checks.to_string(index=False))

    print("\nBuilding model tables ...")
    run_file(con, SQL / "03_model.sql")
    for table in ["fct_orders", "dim_customer", "fct_seller"]:
        n = con.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
        print(f"  {table:<12} {n:>9,} rows")

    con.close()
    print(f"\nDone: {DB.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
