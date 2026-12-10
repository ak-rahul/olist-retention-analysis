"""Run every query in sql/analysis/ and save each result as a CSV in reports/tables/.

Also exports the model tables to data/marts/ as CSV for Power BI.

Usage:
    uv run python src/run_analysis.py            # run all queries
    uv run python src/run_analysis.py 13 14      # run only files starting with 13 or 14
"""

from __future__ import annotations

import sys
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DB = ROOT / "data" / "olist.duckdb"
ANALYSIS = ROOT / "sql" / "analysis"
TABLES = ROOT / "reports" / "tables"
MARTS = ROOT / "data" / "marts"

MART_TABLES = ["fct_orders", "dim_customer", "fct_seller"]


def main(prefixes: list[str]) -> int:
    if not DB.exists():
        print("Database not found. Run: uv run python src/build_db.py")
        return 1

    TABLES.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(DB), read_only=True)
    pd.set_option("display.width", 200)
    pd.set_option("display.max_columns", 20)

    for path in sorted(ANALYSIS.glob("*.sql")):
        if prefixes and not any(path.name.startswith(p) for p in prefixes):
            continue
        df = con.execute(path.read_text(encoding="utf-8")).df()
        out = TABLES / f"{path.stem}.csv"
        df.to_csv(out, index=False)
        print(f"\n=== {path.name}  ->  {out.relative_to(ROOT)}  ({len(df)} rows)")
        print(df.head(25).to_string(index=False))

    if not prefixes:
        MARTS.mkdir(parents=True, exist_ok=True)
        for table in MART_TABLES:
            out = MARTS / f"{table}.csv"
            con.execute(f"COPY {table} TO '{out.as_posix()}' (HEADER, DELIMITER ',')")
        print(f"\nPower BI marts written to {MARTS.relative_to(ROOT)}/")

    con.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
