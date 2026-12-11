-- 03_model.sql
-- Analysis-ready tables built on the staging layer.
--   fct_orders   one row per order, with value, delivery and review facts
--   dim_customer one row per real customer (customer_unique_id)
--   fct_seller   one row per seller

-- Latest review per order (a few orders have more than one).
CREATE OR REPLACE TABLE stg_order_review AS
SELECT order_id, review_score, review_creation_ts,
       review_comment_message IS NOT NULL AS has_comment
FROM reviews
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY review_answer_ts DESC NULLS LAST) = 1;

CREATE OR REPLACE TABLE stg_order_items_agg AS
SELECT
    i.order_id,
    count(*)                              AS n_items,
    count(DISTINCT i.seller_id)           AS n_sellers,
    sum(i.price)                          AS items_value,
    sum(i.freight_value)                  AS freight_value,
    arg_max(p.category, i.price)          AS main_category,
    arg_max(i.seller_id, i.price)         AS main_seller_id
FROM order_items i
LEFT JOIN products p USING (product_id)
GROUP BY i.order_id;

CREATE OR REPLACE TABLE stg_order_payments_agg AS
SELECT
    order_id,
    sum(payment_value)                    AS payment_value,
    max(payment_installments)             AS max_installments,
    arg_max(payment_type, payment_value)  AS main_payment_type
FROM payments
GROUP BY order_id;

CREATE OR REPLACE TABLE fct_orders AS
SELECT
    o.order_id,
    c.customer_unique_id,
    c.customer_state,
    c.customer_city,
    o.order_status,
    -- A sale counts if it was not canceled/unavailable, has items, and falls in the
    -- analysis window (2016 and Sep-Oct 2018 hold only a few hundred orders).
    o.order_status NOT IN ('canceled', 'unavailable')
        AND i.order_id IS NOT NULL
        AND o.order_purchase_ts >= TIMESTAMP '2017-01-01'
        AND o.order_purchase_ts <  TIMESTAMP '2018-09-01'          AS is_valid_sale,
    o.order_purchase_ts,
    date_trunc('month', o.order_purchase_ts)::DATE                  AS purchase_month,
    i.n_items,
    i.n_sellers,
    i.items_value,
    i.freight_value,
    i.items_value + i.freight_value                                 AS gmv,
    i.freight_value / nullif(i.items_value + i.freight_value, 0)   AS freight_share,
    i.main_category,
    i.main_seller_id,
    pay.payment_value,
    pay.max_installments,
    pay.main_payment_type,
    -- Delivery
    o.delivered_customer_ts IS NOT NULL                             AS is_delivered,
    date_diff('hour', o.order_purchase_ts, o.delivered_customer_ts) / 24.0  AS delivery_days,
    date_diff('hour', o.order_purchase_ts, o.estimated_delivery_ts) / 24.0  AS promised_days,
    date_diff('hour', o.estimated_delivery_ts, o.delivered_customer_ts) / 24.0 AS days_late,
    CASE WHEN o.delivered_customer_ts IS NULL THEN NULL
         ELSE o.delivered_customer_ts::DATE > o.estimated_delivery_ts::DATE END AS is_late,
    -- Review
    r.review_score,
    r.has_comment,
    r.review_score <= 2                                             AS is_bad_review,
    -- Customer sequence: placeholder, numbered over valid sales only by the UPDATE below
    NULL::BIGINT                                                    AS customer_order_seq,
    -- Olist asks for the review around the promised date, so for many late orders the
    -- review is written while the parcel is still on its way. Compared by calendar date
    -- because review_creation_ts carries no time of day.
    CASE WHEN r.review_creation_ts IS NULL OR o.delivered_customer_ts IS NULL THEN NULL
         ELSE r.review_creation_ts::DATE < o.delivered_customer_ts::DATE END AS review_before_delivery
FROM orders o
JOIN customers c USING (customer_id)
LEFT JOIN stg_order_items_agg i USING (order_id)
LEFT JOIN stg_order_payments_agg pay USING (order_id)
LEFT JOIN stg_order_review r USING (order_id);

-- Number each customer's valid sales 1, 2, 3 ... so that a canceled or out-of-window order
-- placed before the first valid one does not push it to 2. Invalid orders stay NULL.
UPDATE fct_orders f
SET customer_order_seq = s.seq
FROM (
    SELECT order_id,
           row_number() OVER (PARTITION BY customer_unique_id
                              ORDER BY order_purchase_ts, order_id) AS seq
    FROM fct_orders
    WHERE is_valid_sale
) s
WHERE f.order_id = s.order_id;

CREATE OR REPLACE TABLE dim_customer AS
WITH valid AS (
    SELECT * FROM fct_orders WHERE is_valid_sale
),
first_order AS (
    SELECT customer_unique_id, order_purchase_ts AS first_ts,
           order_id AS first_order_id, purchase_month AS cohort_month,
           customer_state, is_late AS first_order_late, review_score AS first_order_review,
           delivery_days AS first_order_delivery_days, gmv AS first_order_gmv
    FROM valid
    QUALIFY row_number() OVER (PARTITION BY customer_unique_id ORDER BY order_purchase_ts, order_id) = 1
)
-- A repeat customer placed another order at least 24 hours after the first one.
-- About 30% of customers with 2+ orders placed them within a day of each other:
-- one shopping trip split into several checkouts, not a customer coming back.
SELECT
    f.* EXCLUDE (first_ts),
    count(*)                         AS n_orders,
    sum(v.gmv)                       AS lifetime_gmv,
    min(v.order_purchase_ts)         AS first_purchase_ts,
    max(v.order_purchase_ts)         AS last_purchase_ts,
    count(*) FILTER (WHERE v.order_purchase_ts >= f.first_ts + INTERVAL 24 HOUR) > 0 AS is_repeat
FROM first_order f
JOIN valid v USING (customer_unique_id)
GROUP BY ALL;

-- One row per seller. Every measure is averaged over the seller's orders, not over item
-- rows, so an order with five items from one seller counts once.
CREATE OR REPLACE TABLE fct_seller AS
WITH seller_orders AS (
    SELECT order_id, seller_id,
           sum(price)              AS revenue,
           max(shipping_limit_ts)  AS shipping_limit_ts
    FROM order_items
    GROUP BY order_id, seller_id
)
SELECT
    so.seller_id,
    s.seller_state,
    count(*)                                                            AS n_orders,
    sum(so.revenue)                                                     AS revenue,
    avg(o.review_score)                                                 AS avg_review,
    avg(o.is_late::INTEGER)                                             AS late_rate,
    avg(date_diff('hour', o2.order_approved_ts, o2.delivered_carrier_ts) / 24.0) AS avg_days_to_ship,
    avg((o2.delivered_carrier_ts > so.shipping_limit_ts)::INTEGER)      AS missed_ship_limit_rate
FROM seller_orders so
JOIN sellers s USING (seller_id)
JOIN fct_orders o USING (order_id)
JOIN orders o2 USING (order_id)
WHERE o.is_valid_sale
GROUP BY ALL;
