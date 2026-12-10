# Project structure

```
sql/
  01_staging.sql              load the 9 raw CSVs into typed tables
  02_quality_checks.sql       primary keys, orphan rows, impossible dates, payment mismatches
  03_model.sql                star schema: fct_orders, dim_customer, fct_seller
  analysis/
    10_monthly_kpis.sql       GMV, AOV, new vs returning, MoM growth (window functions)
    11_cohort_retention.sql   monthly retention by first-purchase cohort
    12_repeat_purchase_summary.sql
    13_late_delivery_vs_review.sql
    14_first_experience_vs_repurchase.sql
    15_delivery_by_state.sql  actual vs promised delivery days
    16_seller_scorecard.sql   seller tiers with NTILE
    17_category_pareto.sql    cumulative GMV share by category
    18_rfm_segments.sql       recency / frequency / monetary segments
    19_payments.sql           instalments vs basket size
  ml/
    20_late_delivery_features.sql  checkout-time features for the late-delivery model

src/
  build_db.py                 runs staging, quality checks and the model
  run_analysis.py             runs every analysis query into reports/tables/, exports the Power BI marts
  stats_tests.py              chi-square, two-proportion z-test, logistic regressions
  make_charts.py              reports/figures/*.png
  late_model.py               late-delivery model: validation, test, importance, figure

tests/
  test_pipeline.py            keys, joins, business rules, headline numbers, feature leakage

reports/
  executive_memo.md           findings and recommendations for a business reader
  tables/                     every query and model result as CSV
  figures/                    charts used in the README

powerbi/
  OlistRetention.pbip         open this in Power BI Desktop
  OlistRetention.SemanticModel/  tables, relationships, Date table, DAX measures (TMDL)
  OlistRetention.Report/      3 report pages (PBIR)

docs/
  data-notes.md               source, definitions, data-quality findings
  late-delivery-model.md      features, splits, results and limits of the model
  powerbi.md                  how to open the dashboard and how it is built
  project-structure.md        this file
  assets/                     README banner and pipeline diagram

run_all.sh                    the whole pipeline in one command
```

`data/` is created by the pipeline and is not in the repository: `data/raw/` holds the Kaggle
download, `data/olist.duckdb` the database, and `data/marts/` the CSVs the dashboard reads.
