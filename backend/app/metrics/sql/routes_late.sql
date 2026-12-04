-- routes_late (Q5): deliveries per route and how many were more than $threshold_min minutes
-- late (delay_minutes, D-05), by dispatch date. Region is the order's region.
SELECT
    d.route_id AS key,
    r.route_code AS label,
    count(*) AS deliveries,
    count(*) FILTER (WHERE d.delay_minutes > $threshold_min) AS late
FROM marts.service_deliveries d
JOIN clean.routes r USING (route_id)
WHERE d.dispatch_date BETWEEN $start AND $end
  AND ($scope_region_id IS NULL OR d.region_id = $scope_region_id)
GROUP BY ALL
