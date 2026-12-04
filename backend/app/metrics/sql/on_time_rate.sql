-- on_time_rate: deliveries with delay_minutes <= $on_time_minutes / deliveries, by dispatch date.
-- Uses delay_minutes only; arrival timestamps are unreliable (D-05, F-02).
SELECT
    dispatch_date AS period_date, order_id, order_status,
    region_id, warehouse_id, route_id, outlet_id, channel,
    (delay_minutes <= $on_time_minutes)::INT AS num,
    1 AS den
FROM marts.service_deliveries
