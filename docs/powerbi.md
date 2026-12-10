# Power BI dashboard

The dashboard is saved as a Power BI Project in [`powerbi/`](../powerbi/): the semantic model in TMDL
and the report in PBIR, both plain text. It is the build described below, already done.

## Open it

1. Install [Power BI Desktop](https://aka.ms/pbidesktopstore) (free, Windows only).
2. Run `bash run_all.sh` once, so `data/marts/` and `reports/tables/` exist.
3. Open `powerbi/OlistRetention.pbip`.
4. If the repository is not at `D:\data-analytics-1`, go to Transform data → Edit parameters and set
   `DataFolder` to its path.
5. Click Refresh.

If Desktop refuses to open the project, turn on these options under File → Options and settings →
Options → Preview features, then restart: *Power BI Project (.pbip) save option*, *Store semantic
model using TMDL format* and *Store reports using enhanced metadata format (PBIR)*.

After a refresh, the overview cards should match the SQL results: 97,905 orders, GMV 15.68M,
AOV 160.19, 94,703 customers, repeat rate 3.0%, late rate 6.8%, average review 4.12.

## How it is built

The dashboard reads three CSV files that `src/run_analysis.py` writes to `data/marts/`:

| File | Grain | Use |
|---|---|---|
| `fct_orders.csv` | one row per order | KPIs, trends, delivery, reviews |
| `dim_customer.csv` | one row per customer (`customer_unique_id`) | cohorts, repeat rate, RFM |
| `fct_seller.csv` | one row per seller | seller scorecard |

## 1. Load and model

1. Get Data → Text/CSV → load the three files.
2. In Power Query set types: timestamps as Date/Time, `purchase_month` and `cohort_month` as Date,
   the `is_*` columns as True/False, money columns as Fixed Decimal.
3. Filter `fct_orders` to `is_valid_sale = TRUE` in Power Query, so every measure sees only real sales
   in the Jan 2017 – Aug 2018 window.
4. Create a date table and mark it as a date table:
   ```DAX
   Date = CALENDAR(DATE(2017,1,1), DATE(2018,8,31))
   ```
   Add `Month = STARTOFMONTH('Date'[Date])`. Relate `Date[Date]` → `fct_orders[purchase_month]`.
5. Relationships:
   - `dim_customer[customer_unique_id]` 1 → * `fct_orders[customer_unique_id]`
   - `fct_seller[seller_id]` 1 → * `fct_orders[main_seller_id]`

## 2. Measures

```DAX
Orders = COUNTROWS(fct_orders)
Total GMV = SUM(fct_orders[gmv])
AOV = DIVIDE([Total GMV], [Orders])
Customers = DISTINCTCOUNT(fct_orders[customer_unique_id])

Late Rate =
DIVIDE(
    CALCULATE([Orders], fct_orders[is_late] = TRUE()),
    CALCULATE([Orders], fct_orders[is_delivered] = TRUE())
)

Avg Review = AVERAGE(fct_orders[review_score])

Bad Review Rate =
DIVIDE(
    CALCULATE([Orders], fct_orders[is_bad_review] = TRUE()),
    CALCULATE([Orders], NOT ISBLANK(fct_orders[review_score]))
)

Repeat Rate =
DIVIDE(
    CALCULATE(COUNTROWS(dim_customer), dim_customer[is_repeat] = TRUE()),
    COUNTROWS(dim_customer)
)

GMV MoM % =
VAR prev = CALCULATE([Total GMV], DATEADD('Date'[Date], -1, MONTH))
RETURN DIVIDE([Total GMV] - prev, prev)

Median Delivery Days = MEDIAN(fct_orders[delivery_days])
```

## 3. Pages

**Page 1: Executive overview**
- KPI cards: Total GMV, Orders, AOV, Customers, Repeat Rate, Late Rate, Avg Review.
- Column chart: GMV by month.
- Line chart (separate visual, not a second axis): Late Rate by month.
- Slicers in one row at the top: date range, customer state, category.

**Page 2: Customers and retention**
- Matrix as a cohort table: rows `dim_customer[cohort_month]`, columns months since first purchase,
  values = customers active that month / cohort size. Simplest route: import
  `reports/tables/11_cohort_retention.csv` and use `retention_pct`, with conditional formatting
  on a single-hue blue scale.
- Bar chart: RFM segments from `reports/tables/18_rfm_segments.csv`.
- Card: Repeat Rate, with a note that it is about 3%.

**Page 3: Delivery and sellers**
- Filled map or bar chart: Late Rate by `customer_state`.
- Column chart: Bad Review Rate by lateness bucket (add a calculated column using the same
  buckets as `sql/analysis/13_late_delivery_vs_review.sql`).
- Table: seller scorecard (orders, revenue, avg review, late rate, missed shipping limit rate),
  sorted by late rate, with a slicer on minimum orders.

## 4. Publish

Publish to the Power BI service. If you have no work account, take screenshots of each page into
`reports/figures/powerbi_*.png` and link them from the README.

## Differences from the plan above

- The GMV measure is called `Total GMV`. Power BI names are not case-sensitive, so a measure called
  `GMV` clashes with the column `gmv`.
- The Date table is daily and relates to `fct_orders[purchase_date]`, the order's purchase date, which
  Power Query derives from `order_purchase_ts`. `Date[Month]` is the month axis.
- `Repeat Rate` counts customers through `fct_orders`, so it follows the slicers. With no filter it
  equals the 3.0% in the SQL results.
- Power Query adds `lateness_bucket` to `fct_orders`, with the same buckets as
  `sql/analysis/13_late_delivery_vs_review.sql`. It is blank unless the order was delivered and reviewed;
  the chart filters out blanks.
- The cohort matrix uses a `Retention %` measure (active customers / cohort size) over
  `reports/tables/11_cohort_retention.csv`, and the RFM chart reads `reports/tables/18_rfm_segments.csv`.
  These two tables are not related to the others, so the slicers do not filter them.
- Late rate by state is a sorted bar chart instead of a map, because map visuals can be switched off.
- Colour scales on the cohort matrix are not set in the files. Add them in Desktop: select the matrix,
  then Format → Cell elements → Background color.
