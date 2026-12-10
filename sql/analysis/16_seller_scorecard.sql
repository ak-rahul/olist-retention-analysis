-- 16_seller_scorecard.sql
-- Business question: which sellers drag down customer experience, and how much
-- revenue runs through them?
-- Sellers with at least 30 orders are ranked and put into tiers.

WITH scored AS (
    SELECT
        *,
        ntile(4) OVER (ORDER BY avg_review DESC, seller_id) AS review_quartile,
        ntile(4) OVER (ORDER BY late_rate ASC, seller_id)   AS late_quartile
    FROM fct_seller
    WHERE n_orders >= 30
),
tiered AS (
    SELECT
        *,
        CASE
            WHEN avg_review < 3.5 OR late_rate > 0.20 THEN 'D - at risk'
            WHEN review_quartile = 1 AND late_quartile <= 2 THEN 'A - top'
            WHEN review_quartile <= 2 THEN 'B - good'
            ELSE 'C - watch'
        END AS tier
    FROM scored
)
SELECT
    tier,
    count(*)                                                  AS sellers,
    sum(n_orders)                                             AS orders,
    round(sum(revenue), 0)                                    AS revenue,
    round(100.0 * sum(revenue) / sum(sum(revenue)) OVER (), 1) AS revenue_share_pct,
    round(avg(avg_review), 2)                                 AS avg_review,
    round(100 * avg(late_rate), 1)                            AS avg_late_rate_pct,
    round(100 * avg(missed_ship_limit_rate), 1)               AS avg_missed_ship_limit_pct,
    round(avg(avg_days_to_ship), 1)                           AS avg_days_to_ship
FROM tiered
GROUP BY tier
ORDER BY tier;
