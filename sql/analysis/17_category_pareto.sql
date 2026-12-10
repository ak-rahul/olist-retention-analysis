-- 17_category_pareto.sql
-- Business question: which categories carry the business, and which ones
-- combine high revenue with poor experience?

WITH cat AS (
    SELECT
        main_category                              AS category,
        count(*)                                   AS orders,
        sum(gmv)                                   AS gmv,
        avg(review_score)                          AS avg_review,
        avg(is_late::INTEGER)                      AS late_rate,
        avg(freight_share)                         AS freight_share
    FROM fct_orders
    WHERE is_valid_sale
    GROUP BY main_category
)
SELECT
    row_number() OVER (ORDER BY gmv DESC)                                AS rank,
    category,
    orders,
    round(gmv, 0)                                                        AS gmv,
    round(100.0 * gmv / sum(gmv) OVER (), 2)                             AS gmv_share_pct,
    round(100.0 * sum(gmv) OVER (ORDER BY gmv DESC) / sum(gmv) OVER (), 1) AS cumulative_share_pct,
    round(avg_review, 2)                                                 AS avg_review,
    round(100 * late_rate, 1)                                            AS late_rate_pct,
    round(100 * freight_share, 1)                                        AS freight_share_pct
FROM cat
ORDER BY gmv DESC;
