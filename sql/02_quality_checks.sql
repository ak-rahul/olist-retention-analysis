-- 02_quality_checks.sql
-- Each row is one check. `problem_rows` should be 0 unless the note says otherwise.
-- Run by src/build_db.py, which prints the result.

SELECT 'orders: duplicate order_id' AS check_name,
       count(*) - count(DISTINCT order_id) AS problem_rows,
       'primary key' AS note
FROM orders

UNION ALL
SELECT 'customers: duplicate customer_id',
       count(*) - count(DISTINCT customer_id),
       'primary key (customer_id is per order; customer_unique_id is the person)'
FROM customers

UNION ALL
SELECT 'order_items: duplicate (order_id, order_item_id)',
       count(*) - count(DISTINCT (order_id, order_item_id)),
       'primary key'
FROM order_items

UNION ALL
SELECT 'orders without a customer',
       count(*),
       'orphan foreign key'
FROM orders o LEFT JOIN customers c USING (customer_id)
WHERE c.customer_id IS NULL

UNION ALL
SELECT 'order_items without an order',
       count(*),
       'orphan foreign key'
FROM order_items i LEFT JOIN orders o USING (order_id)
WHERE o.order_id IS NULL

UNION ALL
SELECT 'order_items with unknown product',
       count(*),
       'orphan foreign key'
FROM order_items i LEFT JOIN products p USING (product_id)
WHERE p.product_id IS NULL

UNION ALL
SELECT 'orders with no items',
       count(*),
       'expected for some canceled/unavailable orders'
FROM orders o
WHERE NOT EXISTS (SELECT 1 FROM order_items i WHERE i.order_id = o.order_id)

UNION ALL
SELECT 'orders with no payment',
       count(*),
       'expected to be tiny'
FROM orders o
WHERE NOT EXISTS (SELECT 1 FROM payments p WHERE p.order_id = o.order_id)

UNION ALL
SELECT 'delivered orders missing delivery date',
       count(*),
       'excluded from delivery analysis'
FROM orders
WHERE order_status = 'delivered' AND delivered_customer_ts IS NULL

UNION ALL
SELECT 'delivered before purchase',
       count(*),
       'impossible dates'
FROM orders
WHERE delivered_customer_ts < order_purchase_ts

UNION ALL
SELECT 'orders with more than one review',
       count(*),
       'handled by keeping the latest review per order'
FROM (SELECT order_id FROM reviews GROUP BY order_id HAVING count(*) > 1)

UNION ALL
SELECT 'payment total differs from items + freight by > 1 BRL',
       count(*),
       'interest on installments explains most of these'
FROM (
    SELECT o.order_id,
           (SELECT sum(payment_value) FROM payments p WHERE p.order_id = o.order_id) AS paid,
           (SELECT sum(price + freight_value) FROM order_items i WHERE i.order_id = o.order_id) AS billed
    FROM orders o
)
WHERE abs(paid - billed) > 1

UNION ALL
SELECT 'products with no category',
       count(*),
       'labelled unknown'
FROM products
WHERE product_category_name IS NULL;
