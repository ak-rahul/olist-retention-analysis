-- 11_cohort_retention.sql
-- Business question: of the customers who first bought in month M,
-- what share bought again 1, 2, 3 ... months later?
-- Output is long format (cohort_month, months_since_first, retention_pct);
-- pivot it in Power BI or pandas into the classic triangle.
-- Orders placed within 24 hours of the first order are part of the first shopping
-- trip (split checkouts), so they do not count as coming back. Same rule as
-- dim_customer.is_repeat.

WITH activity AS (
    SELECT DISTINCT
        d.cohort_month,
        o.customer_unique_id,
        date_diff('month', d.cohort_month, o.purchase_month) AS months_since_first
    FROM fct_orders o
    JOIN dim_customer d USING (customer_unique_id)
    WHERE o.is_valid_sale
      AND (o.order_purchase_ts = d.first_purchase_ts
           OR o.order_purchase_ts >= d.first_purchase_ts + INTERVAL 24 HOUR)
),
cohort_size AS (
    SELECT cohort_month, count(DISTINCT customer_unique_id) AS cohort_customers
    FROM dim_customer
    GROUP BY cohort_month
)
SELECT
    a.cohort_month,
    s.cohort_customers,
    a.months_since_first,
    count(DISTINCT a.customer_unique_id)                                   AS active_customers,
    round(100.0 * count(DISTINCT a.customer_unique_id) / s.cohort_customers, 2) AS retention_pct
FROM activity a
JOIN cohort_size s USING (cohort_month)
GROUP BY a.cohort_month, s.cohort_customers, a.months_since_first
ORDER BY a.cohort_month, a.months_since_first;
