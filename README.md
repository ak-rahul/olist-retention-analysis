<p align="center">
  <img src="docs/assets/banner.svg" alt="Olist Retention Analysis: why 97 of every 100 shoppers never buy again. 3.0% of customers buy a second time; late orders get 16 times the odds of a 1–2 star review; a checkout model flags 28% of late orders." width="100%">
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

A model scores every order at checkout, using only what is known at that moment: where the parcel
goes, how far, how generous the promised date is, what is in the basket, the seller's record so far,
and how stretched the delivery network is that day. It is trained on 2017 and tested once on 2018.

- **Flag the riskiest 10%** of 2018 orders and you catch **28%** of late ones; **21%** of flagged
  orders are late, 2.8 times the base rate.
- **Lateness comes in waves**, up to 19% of orders in March 2018, and the model is at its best in
  exactly those months.

> [!NOTE]
> The gradient-boosted trees were chosen on a validation period, but on the 2018 test the simpler
> logistic regression did better (32% of late orders caught). The choice is kept as made rather than
> switched after seeing the test score.

![Late-delivery model](reports/figures/05_late_model.png)

Features, splits, full results and limits: [docs/late-delivery-model.md](docs/late-delivery-model.md).

## The dashboard

A three-page Power BI report on a star schema with a Date table and DAX measures.

| Page | What it shows |
|---|---|
| **Executive overview** | KPI cards, GMV and late rate by month, filters for date, state and category |
| **Customers and retention** | repeat rate, cohort retention matrix, RFM segments |
| **Delivery and sellers** | late rate by state, bad reviews by days late, seller scorecard |

It is saved as a Power BI project, so every measure and visual is plain text. Open
`powerbi/OlistRetention.pbip` in Power BI Desktop and press Refresh;
[docs/powerbi.md](docs/powerbi.md) has the model, the measures and the pages.

## How it is built

<p align="center">
  <img src="docs/assets/pipeline.svg" alt="Pipeline: 9 raw CSVs, staging, quality checks, DuckDB star schema; then SQL analyses, statistical tests, a late-delivery model, a Power BI dashboard and pytest checks; analyses, tests and model feed the executive memo." width="100%">
</p>

<p align="center">
  <a href="sql/"><b>sql/</b></a> staging, checks, model, analyses ·
  <a href="src/"><b>src/</b></a> pipeline steps ·
  <a href="tests/"><b>tests/</b></a> data tests ·
  <a href="powerbi/"><b>powerbi/</b></a> dashboard ·
  <a href="reports/"><b>reports/</b></a> memo, tables, figures
</p>

## Run it yourself

Needs [uv](https://docs.astral.sh/uv/) and a Kaggle API token (`~/.kaggle/kaggle.json`).

```bash
uv sync
bash run_all.sh
```

`run_all.sh` downloads the dataset if it is missing, builds the database, and runs every analysis,
the statistical tests, the charts, the model and the tests.

## Documentation

| | |
|---|---|
| [Executive memo](reports/executive_memo.md) | findings and recommendations for a business reader |
| [Late-delivery model](docs/late-delivery-model.md) | features, splits, results, limits |
| [Power BI dashboard](docs/powerbi.md) | how to open it, model, measures, pages |
| [Data notes](docs/data-notes.md) | source, definitions, data-quality findings |
| [Project structure](docs/project-structure.md) | what every file does |

---

<p align="center"><sub>Code under the <a href="LICENSE.md">MIT License</a> · data © Olist, CC BY-NC-SA 4.0, not included</sub></p>
