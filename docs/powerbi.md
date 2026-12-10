# Power BI dashboard

The dashboard is saved as a Power BI Project in [`powerbi/`](../powerbi/): the semantic model in
TMDL and the report in PBIR. Both are plain text, so every table, measure and visual can be read
and reviewed in a diff.

## Open it

1. Install [Power BI Desktop](https://aka.ms/pbidesktopstore) (free, Windows only).
2. Run `bash run_all.sh` once, so `data/marts/` and `reports/tables/` exist.
3. Open `powerbi/OlistRetention.pbip`.
4. If the repository is not at `D:\data-analytics-1`, go to Transform data → Edit parameters and
   set `DataFolder` to its path.
5. Click Refresh.

If Desktop refuses to open the project, turn on these options under File → Options and settings →
Options → Preview features, then restart: *Power BI Project (.pbip) save option*, *Store semantic
model using TMDL format* and *Store reports using enhanced metadata format (PBIR)*.

After a refresh, the overview cards match the SQL results: 97,905 orders, Total GMV 15.68M,
AOV 160.19, 94,703 customers, repeat rate 2.1%, late rate 6.8%, average review 4.12.

## Model

| Table | Source | Grain |
|---|---|---|
| `fct_orders` | `data/marts/fct_orders.csv`, valid sales only | one row per order |
| `dim_customer` | `data/marts/dim_customer.csv` | one row per customer (`customer_unique_id`) |
| `fct_seller` | `data/marts/fct_seller.csv` | one row per seller |
| `Date` | DAX: `CALENDAR(2017-01-01, 2018-08-31)` plus a `Month` column | one row per day |
| `cohort_retention` | `reports/tables/11_cohort_retention.csv` | cohort × months since first order |
| `rfm_segments` | `reports/tables/18_rfm_segments.csv` | one row per RFM segment |

Relationships, all one-to-many into `fct_orders`:

- `Date[Date]` → `fct_orders[purchase_date]`
- `dim_customer[customer_unique_id]` → `fct_orders[customer_unique_id]`
- `fct_seller[seller_id]` → `fct_orders[main_seller_id]`

`cohort_retention` and `rfm_segments` are already aggregated and stand alone, so the slicers do not
filter them.

Power Query adds two columns to `fct_orders`: `purchase_date`, from `order_purchase_ts`, and
`lateness_bucket`, with the same buckets as
[`13_late_delivery_vs_review.sql`](../sql/analysis/13_late_delivery_vs_review.sql). The bucket is
blank unless the order was delivered and reviewed.

## Measures

```DAX
Orders = COUNTROWS(fct_orders)
Total GMV = SUM(fct_orders[gmv])
AOV = DIVIDE([Total GMV], [Orders])
Customers = DISTINCTCOUNT(fct_orders[customer_unique_id])

Repeat Rate =                      -- follows the slicers; is_repeat = another order 24+ hours after the first
DIVIDE(CALCULATE([Customers], dim_customer[is_repeat] = TRUE()), [Customers])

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

GMV MoM % =
VAR prev = CALCULATE([Total GMV], DATEADD('Date'[Date], -1, MONTH))
RETURN DIVIDE([Total GMV] - prev, prev)

-- Reviews written once the parcel had arrived; most reviews of late orders are written before
Bad Review Rate (after arrival) =
DIVIDE(
    CALCULATE([Orders], fct_orders[is_bad_review] = TRUE(), fct_orders[review_before_delivery] = FALSE()),
    CALCULATE([Orders], NOT ISBLANK(fct_orders[review_score]), fct_orders[review_before_delivery] = FALSE())
)

Reviewed Before Arrival % =
DIVIDE(
    CALCULATE([Orders], fct_orders[review_before_delivery] = TRUE()),
    CALCULATE([Orders], NOT ISBLANK(fct_orders[review_before_delivery]))
)

Median Delivery Days = MEDIAN(fct_orders[delivery_days])

Retention % = DIVIDE(SUM(cohort_retention[active_customers]), SUM(cohort_retention[cohort_customers]))
Segment Customers = SUM(rfm_segments[customers])
```

The GMV measure is called `Total GMV` because Power BI names are not case-sensitive: a measure
called `GMV` would clash with the column `gmv`.

## Pages

**Executive overview**: slicers for date, customer state and category; seven KPI cards; GMV by
month; late rate by month as its own line chart rather than a second axis.

**Customers and retention**: repeat rate and customer cards; cohort retention matrix; customers
by RFM segment.

**Delivery and sellers**: late rate by state as a sorted bar chart (map visuals can be switched off
in some tenants); 1–2 star review rate by lateness bucket (add `Bad Review Rate (after arrival)`
and `Reviewed Before Arrival %` to the same visual to show how much of it is customers still waiting); seller scorecard sorted by late rate,
with a slicer on the seller's order count.

The cohort matrix has no colour scale in the files. Add one in Desktop: select the matrix, then
Format → Cell elements → Background color.
