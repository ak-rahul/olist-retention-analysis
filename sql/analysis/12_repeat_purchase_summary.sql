-- 12_repeat_purchase_summary.sql
-- Business question: how big is the "one and done" problem?
-- Share of customers who ever buy again, and how much of GMV repeat customers bring.

SELECT
    count(*)                                                    AS customers,
    count(*) FILTER (WHERE is_repeat)                           AS repeat_customers,
    round(100.0 * count(*) FILTER (WHERE is_repeat) / count(*), 2) AS repeat_rate_pct,
    round(sum(lifetime_gmv), 0)                                 AS total_gmv,
    round(100.0 * sum(lifetime_gmv) FILTER (WHERE is_repeat) / sum(lifetime_gmv), 2) AS repeat_gmv_share_pct,
    round(avg(lifetime_gmv) FILTER (WHERE is_repeat), 2)        AS avg_ltv_repeat,
    round(avg(lifetime_gmv) FILTER (WHERE NOT is_repeat), 2)    AS avg_ltv_one_time,
    round(median(date_diff('day', first_purchase_ts, last_purchase_ts))
          FILTER (WHERE is_repeat), 0)                          AS median_days_first_to_last_repeat
FROM dim_customer;
