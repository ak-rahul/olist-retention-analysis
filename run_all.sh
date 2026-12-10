#!/usr/bin/env bash
# Rebuild everything from the raw Kaggle CSVs: database, query results, stats, figures.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -f data/raw/olist_orders_dataset.csv ]; then
    echo "Downloading the Olist dataset from Kaggle ..."
    kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip
fi

uv run python src/build_db.py
uv run python src/run_analysis.py > /dev/null
uv run python src/stats_tests.py
uv run python src/make_charts.py
uv run python src/late_model.py
uv run pytest -q
