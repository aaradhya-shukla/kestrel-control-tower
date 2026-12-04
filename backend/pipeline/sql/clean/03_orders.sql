-- Orders: test outlets' orders removed. Region = orders.region_id (D-04);
-- channel = orders.channel, never source_system (D-19).
CREATE TABLE clean.orders AS
SELECT * REPLACE (CAST(order_date AS DATE) AS order_date)
FROM raw.orders
WHERE order_id NOT IN (SELECT order_id FROM test_orders);
