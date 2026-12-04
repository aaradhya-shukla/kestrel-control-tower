-- otif_rate: orders both on time (delay_minutes <= $on_time_minutes) and in full
-- (case fill >= $tolerance) / orders. Dated by order date: the order decides the period.
-- No-stock cancellations have no delivery and fail.
SELECT
    order_date AS period_date, order_id, order_status,
    region_id, warehouse_id, route_id, outlet_id, channel,
    coalesce(
        NOT is_no_stock_cancel
        AND coalesce(case_fill, 0) >= $tolerance - 1e-9
        AND delay_minutes <= $on_time_minutes,
        false
    )::INT AS num,
    1 AS den
FROM marts.service_orders
