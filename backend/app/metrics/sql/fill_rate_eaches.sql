-- fill_rate_eaches: Σ delivered eaches / Σ ordered eaches over the D-03 order set, by order date.
SELECT
    order_date AS period_date, order_id, order_status,
    region_id, warehouse_id, route_id, outlet_id, channel, category,
    delivered_eaches AS num,
    ordered_eaches AS den
FROM marts.service_lines
