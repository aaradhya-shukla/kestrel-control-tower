-- excursions_per_100_chilled: temperature excursions on deliveries carrying >= 1 chilled SKU
-- (a chilled line with delivered_qty > 0),
-- per 100 such deliveries, by dispatch date. Numerator and denominator both chilled-only;
-- flags on ambient-only deliveries are a data-quality finding, not counted.
SELECT
    dispatch_date AS period_date, order_id, order_status,
    region_id, warehouse_id, route_id, outlet_id, channel,
    temperature_excursion_flag AS num,
    1 AS den
FROM marts.service_deliveries
WHERE carries_chilled
