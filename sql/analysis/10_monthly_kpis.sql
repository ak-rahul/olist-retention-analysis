-- 10_monthly_kpis.sql
-- Business question: how is the marketplace growing month by month?
-- KPIs: orders, active customers, GMV, average order value (AOV), new vs returning
-- customers, month-on-month GMV growth, late-delivery rate, average review.
-- New = first valid order this month. Returning = an order this month placed 24+ hours
-- after the customer's first (same rule as dim_customer.is_repeat). A customer who
-- first bought early in the month and came back later that month is both.

WITH monthly AS (
    SELECT
        o.purchase_month,
        count(*)                                          AS orders,
        count(DISTINCT o.customer_unique_id)              AS active_customers,
        count(DISTINCT o.customer_unique_id) FILTER (WHERE o.order_id = d.first_order_id) AS new_customers,
        count(DISTINCT o.customer_unique_id) FILTER (
            WHERE o.order_purchase_ts >= d.first_purchase_ts + INTERVAL 24 HOUR) AS returning_customers,
        sum(o.gmv)                                        AS gmv,
        avg(o.gmv)                                        AS aov,
        avg(o.is_late::INTEGER)                           AS late_rate,
        avg(o.review_score)                               AS avg_review
    FROM fct_orders o
    JOIN dim_customer d USING (customer_unique_id)
    WHERE o.is_valid_sale
    GROUP BY o.purchase_month
)
SELECT
    purchase_month,
    orders,
    active_customers,
    new_customers,
    returning_customers,
    round(gmv, 0)                                                     AS gmv,
    round(aov, 2)                                                     AS aov,
    round(100.0 * (gmv / lag(gmv) OVER (ORDER BY purchase_month) - 1), 1) AS gmv_growth_mom_pct,
    round(sum(gmv) OVER (ORDER BY purchase_month), 0)                 AS gmv_cumulative,
    round(100 * late_rate, 1)                                         AS late_rate_pct,
    round(avg_review, 2)                                              AS avg_review
FROM monthly
ORDER BY purchase_month;
