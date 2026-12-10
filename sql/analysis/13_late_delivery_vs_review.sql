-- 13_late_delivery_vs_review.sql
-- Business question: how much does a late delivery hurt the customer's review?
-- Buckets delivered orders by days early/late against the promised date.

WITH delivered AS (
    SELECT
        *,
        CASE
            WHEN days_late <= -10 THEN '1. 10+ days early'
            WHEN days_late <= -5  THEN '2. 5-10 days early'
            WHEN days_late <= 0   THEN '3. 0-5 days early'
            WHEN days_late <= 3   THEN '4. 0-3 days late'
            WHEN days_late <= 7   THEN '5. 3-7 days late'
            WHEN days_late <= 14  THEN '6. 7-14 days late'
            ELSE                       '7. 14+ days late'
        END AS lateness_bucket
    FROM fct_orders
    WHERE is_valid_sale AND is_delivered AND review_score IS NOT NULL
)
SELECT
    lateness_bucket,
    count(*)                                         AS orders,
    round(100.0 * count(*) / sum(count(*)) OVER (), 2) AS share_of_orders_pct,
    round(avg(review_score), 2)                      AS avg_review,
    round(100 * avg(is_bad_review::INTEGER), 1)      AS bad_review_pct,
    round(100 * avg((review_score = 5)::INTEGER), 1) AS five_star_pct
FROM delivered
GROUP BY lateness_bucket
ORDER BY lateness_bucket;
