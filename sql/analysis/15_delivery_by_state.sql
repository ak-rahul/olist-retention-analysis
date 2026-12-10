-- 15_delivery_by_state.sql
-- Business question: where is delivery worst, and is the promised date realistic?
-- Compares actual vs promised delivery time per customer state.

SELECT
    customer_state,
    count(*)                                              AS delivered_orders,
    round(median(delivery_days), 1)                       AS median_delivery_days,
    round(median(promised_days), 1)                       AS median_promised_days,
    round(median(promised_days - delivery_days), 1)       AS median_buffer_days,
    round(100 * avg(is_late::INTEGER), 1)                 AS late_rate_pct,
    round(avg(review_score), 2)                           AS avg_review,
    round(avg(freight_share) * 100, 1)                    AS avg_freight_share_pct,
    round(sum(gmv), 0)                                    AS gmv
FROM fct_orders
WHERE is_valid_sale AND is_delivered
GROUP BY customer_state
HAVING count(*) >= 100
ORDER BY late_rate_pct DESC;
