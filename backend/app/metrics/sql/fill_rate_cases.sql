-- fill_rate_cases: Σ delivered cases / Σ ordered cases over the D-03 order set, by order date.
SELECT
    order_date AS period_date, order_id, order_status,
    region_id, warehouse_id, route_id, outlet_id, channel, category,
    delivered_cases AS num,
    ordered_cases AS den
FROM marts.service_lines
