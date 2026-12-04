-- Delivered cases per warehouse per dispatch day: the denominator of freight cost per case.
CREATE TABLE marts.delivered_cases_by_warehouse_day AS
SELECT
    d.dispatch_date,
    d.warehouse_id,
    count(DISTINCT d.delivery_id) AS deliveries,
    sum(l.delivered_cases) AS delivered_cases
FROM marts.service_deliveries d
JOIN marts.service_lines l USING (order_id)
GROUP BY ALL;
