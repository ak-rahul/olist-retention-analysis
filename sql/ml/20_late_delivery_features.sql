-- 20_late_delivery_features.sql
-- One row per delivered valid order, with features that are known when the customer checks out,
-- and the label is_late. Used by src/late_model.py.
--
-- Leakage rules:
--   * Nothing measured after checkout: no carrier dates, delivery dates or reviews of this order.
--   * Seller history uses only the seller's earlier orders that were already delivered when this
--     order was placed, so their lateness was known at that moment.
--   * "Network" features describe the days before the purchase date only: late rate of orders
--     delivered in the previous 14 days, and the orders placed in the previous 60 days that were
--     still undelivered (count and share). A platform would have both numbers on the morning of the purchase.

WITH base AS (
    SELECT
        f.order_id,
        f.order_purchase_ts,
        f.customer_state,
        f.main_seller_id,
        f.main_category,
        f.n_items,
        f.n_sellers,
        f.items_value::DOUBLE         AS items_value,
        f.freight_value::DOUBLE       AS freight_value,
        f.freight_share,
        f.max_installments,
        f.main_payment_type,
        f.promised_days,
        f.is_late,
        o.delivered_customer_ts,
        c.customer_zip_code_prefix
    FROM fct_orders f
    JOIN orders o USING (order_id)
    JOIN customers c ON c.customer_id = o.customer_id
    WHERE f.is_valid_sale AND f.is_delivered
),
item_size AS (
    SELECT
        i.order_id,
        sum(p.weight_g)                              AS total_weight_g,
        sum(p.length_cm * p.height_cm * p.width_cm)  AS total_volume_cm3
    FROM order_items i
    LEFT JOIN products p USING (product_id)
    GROUP BY i.order_id
),
days AS (
    SELECT DISTINCT order_purchase_ts::DATE AS d, customer_state FROM base
),
recent_delivered AS (
    -- deliveries per day and state, for the 14-day look-back
    SELECT delivered_customer_ts::DATE AS dd, customer_state,
           count(*) AS n, sum(is_late::INTEGER) AS n_late
    FROM base
    GROUP BY ALL
),
network_state AS (
    SELECT x.d, x.customer_state,
           sum(r.n_late) / nullif(sum(r.n), 0)  AS state_recent_late_rate
    FROM days x
    LEFT JOIN recent_delivered r
        ON r.customer_state = x.customer_state AND r.dd >= x.d - 14 AND r.dd < x.d
    GROUP BY ALL
),
network_all AS (
    SELECT x.d,
           sum(r.n_late) / nullif(sum(r.n), 0)  AS all_recent_late_rate
    FROM (SELECT DISTINCT d FROM days) x
    LEFT JOIN recent_delivered r ON r.dd >= x.d - 14 AND r.dd < x.d
    GROUP BY ALL
),
in_transit AS (
    -- all valid orders, delivered or not: undelivered ones count as still in transit
    -- count (absolute load on carriers) and share (independent of sales volume)
    SELECT x.d,
           count(v.order_id) FILTER (
               WHERE v.delivered_customer_ts IS NULL OR v.delivered_customer_ts::DATE >= x.d
           )                                  AS orders_in_transit,
           count(v.order_id) FILTER (
               WHERE v.delivered_customer_ts IS NULL OR v.delivered_customer_ts::DATE >= x.d
           ) / nullif(count(v.order_id), 0)  AS in_transit_share
    FROM (SELECT DISTINCT d FROM days) x
    LEFT JOIN (
        SELECT f.order_id, f.order_purchase_ts, o.delivered_customer_ts
        FROM fct_orders f JOIN orders o USING (order_id)
        WHERE f.is_valid_sale
    ) v
        ON v.order_purchase_ts::DATE >= x.d - 60 AND v.order_purchase_ts::DATE < x.d
    GROUP BY ALL
),
seller_history AS (
    SELECT
        a.order_id,
        count(b.order_id)              AS seller_prior_delivered,
        avg(b.is_late::INTEGER)        AS seller_prior_late_rate
    FROM base a
    LEFT JOIN base b
        ON b.main_seller_id = a.main_seller_id
       AND b.delivered_customer_ts < a.order_purchase_ts
    GROUP BY a.order_id
)
SELECT
    b.order_id,
    b.order_purchase_ts,
    -- what and how much
    b.main_category,
    b.n_items,
    b.n_sellers,
    b.items_value,
    b.freight_value,
    b.freight_share,
    sz.total_weight_g,
    sz.total_volume_cm3,
    b.max_installments,
    b.main_payment_type,
    -- where from, where to
    b.customer_state,
    s.seller_state,
    b.customer_state = s.seller_state                            AS same_state,
    -- great-circle distance in km between the customer and seller zip-code areas
    2 * 6371 * asin(sqrt(
        pow(sin(radians(gs.lat - gc.lat) / 2), 2)
        + cos(radians(gc.lat)) * cos(radians(gs.lat)) * pow(sin(radians(gs.lng - gc.lng) / 2), 2)
    ))                                                            AS distance_km,
    -- when
    month(b.order_purchase_ts)                                    AS purchase_month_of_year,
    dayofweek(b.order_purchase_ts)                                AS purchase_dow,
    hour(b.order_purchase_ts)                                     AS purchase_hour,
    -- the promise shown at checkout
    b.promised_days,
    -- seller track record, as known at checkout
    sh.seller_prior_delivered,
    sh.seller_prior_late_rate,
    -- state of the delivery network on the purchase date
    ns.state_recent_late_rate,
    na.all_recent_late_rate,
    it.orders_in_transit,
    it.in_transit_share,
    -- label
    b.is_late
FROM base b
JOIN sellers s ON s.seller_id = b.main_seller_id
LEFT JOIN item_size sz USING (order_id)
LEFT JOIN seller_history sh USING (order_id)
LEFT JOIN network_state ns ON ns.d = b.order_purchase_ts::DATE AND ns.customer_state = b.customer_state
LEFT JOIN network_all na ON na.d = b.order_purchase_ts::DATE
LEFT JOIN in_transit it ON it.d = b.order_purchase_ts::DATE
-- A few zip areas have coordinates outside Brazil; those get no distance.
LEFT JOIN geolocation gc ON gc.zip_code_prefix = b.customer_zip_code_prefix
     AND gc.lat BETWEEN -34 AND 6 AND gc.lng BETWEEN -74 AND -34
LEFT JOIN geolocation gs ON gs.zip_code_prefix = s.seller_zip_code_prefix
     AND gs.lat BETWEEN -34 AND 6 AND gs.lng BETWEEN -74 AND -34
ORDER BY b.order_purchase_ts, b.order_id;
