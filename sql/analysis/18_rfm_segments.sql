-- 18_rfm_segments.sql
-- Business question: who are the customers worth a win-back campaign?
-- Recency, frequency and monetary value, scored at the end of the analysis window.
-- Frequency is almost always 1 on this marketplace, so it is used as a flag
-- (is_repeat: another order 24+ hours after the first) rather than a quintile.

WITH base AS (
    SELECT
        customer_unique_id,
        date_diff('day', last_purchase_ts, TIMESTAMP '2018-09-01') AS recency_days,
        n_orders                                                   AS frequency,
        is_repeat,
        lifetime_gmv                                               AS monetary
    FROM dim_customer
),
scored AS (
    SELECT
        *,
        ntile(5) OVER (ORDER BY recency_days DESC, customer_unique_id) AS r_score,   -- 5 = most recent
        ntile(5) OVER (ORDER BY monetary ASC, customer_unique_id) AS m_score    -- 5 = highest spend
    FROM base
),
segmented AS (
    SELECT
        *,
        CASE
            WHEN is_repeat AND r_score >= 4                      THEN 'Loyal - active'
            WHEN is_repeat                                       THEN 'Loyal - lapsing'
            WHEN r_score >= 4 AND m_score >= 4                   THEN 'New - high value'
            WHEN r_score >= 4                                    THEN 'New - low value'
            WHEN m_score >= 4                                    THEN 'Lost - high value (win-back)'
            ELSE                                                      'Lost - low value'
        END AS segment
    FROM scored
)
SELECT
    segment,
    count(*)                                                AS customers,
    round(100.0 * count(*) / sum(count(*)) OVER (), 1)      AS customer_share_pct,
    round(avg(recency_days), 0)                             AS avg_recency_days,
    round(avg(frequency), 2)                                AS avg_orders,
    round(avg(monetary), 2)                                 AS avg_spend,
    round(sum(monetary), 0)                                 AS total_spend
FROM segmented
GROUP BY segment
ORDER BY total_spend DESC;
