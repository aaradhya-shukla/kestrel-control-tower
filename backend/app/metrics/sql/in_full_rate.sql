-- in_full_rate: orders whose case fill >= $tolerance / orders, by order date.
-- No-stock cancellations fail. The epsilon keeps an exact boundary (19/20 at 0.95) a pass
-- despite floating-point division.
SELECT
    order_date AS period_date, order_id, order_status,
    region_id, warehouse_id, route_id, outlet_id, channel,
    (NOT is_no_stock_cancel AND coalesce(case_fill, 0) >= $tolerance - 1e-9)::INT AS num,
    1 AS den
FROM marts.service_orders
