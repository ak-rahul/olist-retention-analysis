-- 10_monthly_kpis.sql
-- Business question: how is the marketplace growing month by month?
-- KPIs: orders, active customers, GMV, average order value (AOV), new vs returning
-- customers, month-on-month GMV growth, late-delivery rate, average review.

WITH monthly AS (
    SELECT
        purchase_month,
        count(*)                                          AS orders,
        count(DISTINCT customer_unique_id)                AS active_customers,
        count(DISTINCT customer_unique_id) FILTER (WHERE customer_order_seq = 1) AS new_customers,
        sum(gmv)                                          AS gmv,
        avg(gmv)                                          AS aov,
        avg(is_late::INTEGER)                             AS late_rate,
        avg(review_score)                                 AS avg_review
    FROM fct_orders
    WHERE is_valid_sale
    GROUP BY purchase_month
)
SELECT
    purchase_month,
    orders,
    active_customers,
    new_customers,
    active_customers - new_customers                                  AS returning_customers,
    round(gmv, 0)                                                     AS gmv,
    round(aov, 2)                                                     AS aov,
    round(100.0 * (gmv / lag(gmv) OVER (ORDER BY purchase_month) - 1), 1) AS gmv_growth_mom_pct,
    round(sum(gmv) OVER (ORDER BY purchase_month), 0)                 AS gmv_cumulative,
    round(100 * late_rate, 1)                                         AS late_rate_pct,
    round(avg_review, 2)                                              AS avg_review
FROM monthly
ORDER BY purchase_month;
