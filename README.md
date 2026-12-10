<p align="center">
  <img src="docs/assets/banner.svg" alt="Olist Retention Analysis: why 97 of every 100 shoppers never buy again" width="100%">
</p>

<p align="center">
  <img alt="Python" src="https://img.shields.io/badge/Python-3.12%2B-1d3b47?style=flat-square&logo=python&logoColor=f4a63a">
  <img alt="DuckDB" src="https://img.shields.io/badge/SQL-DuckDB-1d3b47?style=flat-square&logo=duckdb&logoColor=f4a63a">
  <img alt="scikit-learn" src="https://img.shields.io/badge/ML-scikit--learn-1d3b47?style=flat-square&logo=scikitlearn&logoColor=f4a63a">
  <img alt="statsmodels" src="https://img.shields.io/badge/stats-statsmodels-1d3b47?style=flat-square">
  <img alt="Power BI" src="https://img.shields.io/badge/dashboard-Power%20BI-1d3b47?style=flat-square&logo=powerbi&logoColor=f4a63a">
  <img alt="pytest" src="https://img.shields.io/badge/tests-14%20passing-1d3b47?style=flat-square&logo=pytest&logoColor=f4a63a">
  <img alt="MIT License" src="https://img.shields.io/badge/license-MIT-1d3b47?style=flat-square">
</p>

<p align="center">
  <b>A retention and delivery study of a Brazilian e-commerce marketplace</b><br>
  <sub>97,905 orders · 94,703 customers · Jan 2017 – Aug 2018 · <a href="https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce">Olist public dataset</a></sub>
</p>

<p align="center">
  <a href="#the-question">The question</a> ·
  <a href="#what-the-data-says">Findings</a> ·
  <a href="#can-a-late-parcel-be-seen-coming">Late-delivery model</a> ·
  <a href="#the-dashboard">Dashboard</a> ·
  <a href="#how-it-is-built">How it is built</a> ·
  <a href="#run-it-yourself">Run it</a>
</p>

---

## The question

Only **3 in 100** customers on this marketplace ever place a second order. The obvious suspect is
delivery: parcels that arrive late, angry reviews, customers who leave for good. This project puts
that suspicion on trial. Is bad delivery driving customers away? Which states, months and sellers
do the damage? And what should the business fix first?

## What the data says

<table>
  <tr>
    <td align="center" width="33%">
      <h1>3.0%</h1>
      of customers ever buy again<br>
      <sub>they bring in 5.7% of GMV</sub>
    </td>
    <td align="center" width="33%">
      <h1>16×</h1>
      the odds of a 1–2 star review<br>when an order is late
      <br><sub>logistic regression with controls</sub>
    </td>
    <td align="center" width="33%">
      <h1>28%</h1>
      of late orders flagged at checkout<br>by marking the riskiest 10%
      <br><sub>2018 test period</sub>
    </td>
  </tr>
</table>

> **Late delivery breaks the rating, not the relationship.**
> 62% of late orders get a 1–2 star review, against 9% of orders on time. Yet a late *first* order
> does not measurably stop a customer from coming back, because almost no one comes back however
> their first order went. The business needs two separate fixes: a delivery and seller fix to
> protect ratings, and a retention programme to earn the second order.
> The [executive memo](reports/executive_memo.md) sets out both.

![Late delivery vs bad reviews](reports/figures/02_lateness_vs_bad_review.png)

| Finding | Result |
|---|---|
| Repeat customers | **3.0%** of 94,703 customers; **5.7%** of GMV |
| Late orders with a 1–2 star review | **62%**, against **9%** for orders on time |
| Odds of a bad review when late (logistic regression, with controls) | **16×** (95% CI 15.4–17.3) |
| Effect of a late *first* order on buying again, after controls | not significant (OR 0.85, 95% CI 0.69–1.05, p = 0.13) |
| Late-delivery rate, worst state vs São Paulo | AL **21.5%**, SP **4.5%** |
| At-risk sellers (38) | late on **16%** of orders; miss the ship-by date on **25%** |
| Late orders caught at checkout by flagging the riskiest 10% (2018 test) | **28%**, with **21%** of flagged orders late (base rate 7.7%) |

![Monthly GMV and late rate](reports/figures/01_monthly_gmv_and_late_rate.png)

<details>
<summary><b>More figures</b>: cohort retention, late rate by state</summary>
<br>

![Cohort retention](reports/figures/03_cohort_retention.png)
![Late rate by state](reports/figures/04_late_rate_by_state.png)

</details>

## Can a late parcel be seen coming?

A model scores every order at checkout, using only what is known at that moment: destination and
origin state, distance, the promised delivery time, basket size and weight, the seller's past late
rate, and how stretched the delivery network is that day (recent late rate, share of recent orders
still in transit). [`src/late_model.py`](src/late_model.py) builds it on
[`sql/ml/20_late_delivery_features.sql`](sql/ml/20_late_delivery_features.sql).

- **Time-based splits only.** Models are compared on Oct–Dec 2017 after fitting on Jan–Sep 2017.
  The chosen model is refitted on 2017 and scored once on Jan–Aug 2018.
- **Chosen on validation: gradient-boosted trees** (PR-AUC 0.12 vs 0.09 for logistic regression).
- **2018 test:** PR-AUC **0.17** against a base rate of 0.077. Flagging the riskiest 10% of orders
  catches **28%** of late orders, and **21%** of flagged orders are late, 2.8 times the base rate.
- **Where the signal lives:** where the parcel goes (state, distance), how generous the promise is,
  and how much is already in transit. Lateness comes in waves (14–19% of orders in Feb–Mar 2018),
  so the model is useful in bad months (PR-AUC 0.29–0.36) and weak in calm ones.

> [!NOTE]
> **An honest caveat.** On the test period the simpler logistic regression did better (PR-AUC 0.22,
> 32% of late orders caught); the trees fitted 2017 patterns too closely. The validation choice is
> kept as made, rather than switched after seeing the test score. The network features were added
> after a first test run showed the model had no view of the late waves; from then on, every choice
> was made on the validation period.

![Late-delivery model](reports/figures/05_late_model.png)

## The dashboard

A three-page Power BI report sits on a star schema with a Date table and DAX measures
(Total GMV, AOV, repeat rate, late rate, bad-review rate, month-on-month growth).

| Page | What it shows |
|---|---|
| **Executive overview** | KPI cards, GMV and late rate by month, filters for date, state and category |
| **Customers and retention** | repeat rate, cohort retention matrix, RFM segments |
| **Delivery and sellers** | late rate by state, bad reviews by days late, seller scorecard |

It is saved as a Power BI project ([`powerbi/`](powerbi/)), so every measure and visual is plain
text and reviewable in a diff. Open `powerbi/OlistRetention.pbip` in Power BI Desktop and press
Refresh; [docs/powerbi.md](docs/powerbi.md) walks through it.

## How it is built

```mermaid
flowchart LR
    A[9 raw CSVs<br>Kaggle] --> B[Staging<br>typed tables]
    B --> C[Quality checks<br>keys, orphans, dates]
    C --> D[(Star schema<br>DuckDB)]
    D --> E[10 SQL analyses<br>cohorts, RFM, Pareto]
    D --> F[Statistical tests<br>chi-square, logit]
    D --> G[Late-delivery model<br>scikit-learn]
    D --> H[Power BI<br>dashboard]
    D --> I[pytest<br>14 checks]
    E & F & G --> J[Executive memo]
```

<details>
<summary><b>Repository layout</b></summary>

```
sql/
  01_staging.sql              load 9 raw CSVs into typed tables
  02_quality_checks.sql       primary keys, orphan rows, impossible dates, payment mismatches
  03_model.sql                fct_orders, dim_customer, fct_seller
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
    19_payments.sql           installments vs basket size
  ml/
    20_late_delivery_features.sql  checkout-time features for the late-delivery model
src/
  build_db.py                 runs staging, quality checks, model
  run_analysis.py             runs every analysis query -> reports/tables/*.csv, exports Power BI marts
  stats_tests.py              chi-square, two-proportion z-test, logistic regressions
  make_charts.py              reports/figures/*.png
  late_model.py               late-delivery model: validation, test, importance, figure
tests/
  test_pipeline.py            keys, joins, business rules, headline numbers, feature leakage
reports/
  executive_memo.md           findings and recommendations for a business reader
  tables/                     every query result as CSV
  figures/
powerbi/
  OlistRetention.pbip         Power BI project: open this in Power BI Desktop
  OlistRetention.SemanticModel/  star schema, Date table, DAX measures (TMDL)
  OlistRetention.Report/      3 pages: overview, retention, delivery and sellers (PBIR)
docs/
  powerbi.md                  how to open the dashboard, and how it is built
```

</details>

## Run it yourself

Needs [uv](https://docs.astral.sh/uv/) and a Kaggle API token (`~/.kaggle/kaggle.json`).

```bash
kaggle datasets download -d olistbr/brazilian-ecommerce -p data/raw --unzip
uv sync
uv run python src/build_db.py       # database + data-quality report
uv run python src/run_analysis.py   # all SQL analyses -> reports/tables/
uv run python src/stats_tests.py    # hypothesis tests
uv run python src/make_charts.py    # figures
uv run python src/late_model.py     # late-delivery model
uv run pytest                       # checks on the built database
```

Or run the whole pipeline with `bash run_all.sh`.

## Data notes

- **Source:** [Olist Brazilian E-Commerce Public Dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (CC BY-NC-SA 4.0). The data is not in this repository.
- **Window:** Jan 2017 – Aug 2018. 2016 and Sep–Oct 2018 hold only a few hundred orders and are excluded.
- **Customer:** `customer_unique_id`. In the raw data, `customer_id` changes with every order.
- **Valid sale:** any order that is not canceled or unavailable and has at least one item.
- **Late:** the delivery date falls after the estimated delivery date.
- **Data quality:** findings such as 547 orders with more than one review and 610 products without a category are printed by `build_db.py` and handled in `03_model.sql`.

## Roadmap

- [x] SQL data model and quality checks
- [x] Analysis queries, statistical tests, figures
- [x] Executive memo
- [x] Power BI dashboard ([powerbi/](powerbi/), [guide](docs/powerbi.md))
- [ ] Dashboard screenshots added here
- [x] Late-delivery model: predict at checkout which orders will be late
- [x] Tests: keys, business rules, headline numbers, feature leakage

---

<p align="center"><sub>Code under the <a href="LICENSE.md">MIT License</a> · data © Olist, CC BY-NC-SA 4.0</sub></p>
