-- 01_staging.sql
-- Load the nine raw Olist CSVs into typed staging tables.
-- {raw} is replaced with the raw data folder by src/build_db.py.

CREATE OR REPLACE TABLE customers AS
SELECT
    customer_id::VARCHAR              AS customer_id,
    customer_unique_id::VARCHAR       AS customer_unique_id,
    lpad(customer_zip_code_prefix::VARCHAR, 5, '0') AS customer_zip_code_prefix,
    customer_city::VARCHAR            AS customer_city,
    customer_state::VARCHAR           AS customer_state
FROM read_csv('{raw}/olist_customers_dataset.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE orders AS
SELECT
    order_id::VARCHAR                              AS order_id,
    customer_id::VARCHAR                           AS customer_id,
    order_status::VARCHAR                          AS order_status,
    order_purchase_timestamp::TIMESTAMP            AS order_purchase_ts,
    order_approved_at::TIMESTAMP                   AS order_approved_ts,
    order_delivered_carrier_date::TIMESTAMP        AS delivered_carrier_ts,
    order_delivered_customer_date::TIMESTAMP       AS delivered_customer_ts,
    order_estimated_delivery_date::TIMESTAMP       AS estimated_delivery_ts
FROM read_csv('{raw}/olist_orders_dataset.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE order_items AS
SELECT
    order_id::VARCHAR            AS order_id,
    order_item_id::INTEGER       AS order_item_id,
    product_id::VARCHAR          AS product_id,
    seller_id::VARCHAR           AS seller_id,
    shipping_limit_date::TIMESTAMP AS shipping_limit_ts,
    price::DECIMAL(10, 2)        AS price,
    freight_value::DECIMAL(10, 2) AS freight_value
FROM read_csv('{raw}/olist_order_items_dataset.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE payments AS
SELECT
    order_id::VARCHAR               AS order_id,
    payment_sequential::INTEGER     AS payment_sequential,
    payment_type::VARCHAR           AS payment_type,
    payment_installments::INTEGER   AS payment_installments,
    payment_value::DECIMAL(10, 2)   AS payment_value
FROM read_csv('{raw}/olist_order_payments_dataset.csv', header = true, all_varchar = true);

-- Review comments contain line breaks, so the CSV must be read with quoting on.
CREATE OR REPLACE TABLE reviews AS
SELECT
    review_id::VARCHAR                   AS review_id,
    order_id::VARCHAR                    AS order_id,
    review_score::INTEGER                AS review_score,
    review_comment_title::VARCHAR        AS review_comment_title,
    review_comment_message::VARCHAR      AS review_comment_message,
    review_creation_date::TIMESTAMP      AS review_creation_ts,
    review_answer_timestamp::TIMESTAMP   AS review_answer_ts
FROM read_csv('{raw}/olist_order_reviews_dataset.csv', header = true, all_varchar = true,
              quote = '"', escape = '"');

CREATE OR REPLACE TABLE products AS
SELECT
    p.product_id::VARCHAR                       AS product_id,
    p.product_category_name::VARCHAR            AS product_category_name,
    coalesce(t.product_category_name_english, p.product_category_name, 'unknown') AS category,
    p.product_photos_qty::INTEGER               AS photos_qty,
    p.product_weight_g::INTEGER                 AS weight_g,
    p.product_length_cm::INTEGER                AS length_cm,
    p.product_height_cm::INTEGER                AS height_cm,
    p.product_width_cm::INTEGER                 AS width_cm
FROM read_csv('{raw}/olist_products_dataset.csv', header = true, all_varchar = true) AS p
LEFT JOIN read_csv('{raw}/product_category_name_translation.csv', header = true, all_varchar = true) AS t
    USING (product_category_name);

CREATE OR REPLACE TABLE sellers AS
SELECT
    seller_id::VARCHAR                              AS seller_id,
    lpad(seller_zip_code_prefix::VARCHAR, 5, '0')   AS seller_zip_code_prefix,
    seller_city::VARCHAR                            AS seller_city,
    seller_state::VARCHAR                           AS seller_state
FROM read_csv('{raw}/olist_sellers_dataset.csv', header = true, all_varchar = true);

-- One point per zip prefix (the raw file has ~1M rows, many per prefix).
CREATE OR REPLACE TABLE geolocation AS
SELECT
    lpad(geolocation_zip_code_prefix::VARCHAR, 5, '0') AS zip_code_prefix,
    median(geolocation_lat::DOUBLE)                     AS lat,
    median(geolocation_lng::DOUBLE)                     AS lng,
    mode(geolocation_state::VARCHAR)                    AS state
FROM read_csv('{raw}/olist_geolocation_dataset.csv', header = true, all_varchar = true)
GROUP BY 1;
