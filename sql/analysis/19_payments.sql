-- 19_payments.sql
-- Business question: how do customers pay, and do installments go with
-- bigger baskets?

SELECT
    main_payment_type,
    CASE
        WHEN max_installments <= 1 THEN '1 (single payment)'
        WHEN max_installments <= 3 THEN '2-3'
        WHEN max_installments <= 6 THEN '4-6'
        ELSE '7+'
    END                                                AS installments,
    count(*)                                           AS orders,
    round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS share_pct,
    round(avg(gmv), 2)                                 AS aov,
    round(avg(review_score), 2)                        AS avg_review
FROM fct_orders
WHERE is_valid_sale AND main_payment_type IS NOT NULL
GROUP BY ALL
ORDER BY main_payment_type, installments;
