-- 14_first_experience_vs_repurchase.sql
-- Business question: do customers whose first order arrived late, or who left
-- a bad first review, come back less often?
-- Restricted to first orders before 2018-03 so every customer had at least
-- six months to buy again.
-- Customers whose first order has no review are kept here (segment 'no review'), so the
-- counts are a little larger than in src/stats_tests.py, whose regressions need a review.

WITH eligible AS (
    SELECT *
    FROM dim_customer
    WHERE cohort_month < DATE '2018-03-01'
      AND first_order_late IS NOT NULL
)
SELECT
    'first order late?' AS dimension,
    CASE WHEN first_order_late THEN 'late' ELSE 'on time' END AS segment,
    count(*)                                              AS customers,
    round(100 * avg(is_repeat::INTEGER), 2)               AS repeat_rate_pct
FROM eligible
GROUP BY ALL

UNION ALL
SELECT
    'first review score',
    coalesce(first_order_review::VARCHAR || ' stars', 'no review'),
    count(*),
    round(100 * avg(is_repeat::INTEGER), 2)
FROM eligible
GROUP BY ALL
ORDER BY dimension, segment;
