-- lowest_fill_outlets (D-07, Q1): case fill per outlet over the period, same order set as
-- fill_rate_cases (D-03). Closed and deleted outlets are flagged so the ranking can exclude
-- them (they stay in every metric total). The shared ranking rule (min orders, worst first)
-- is applied by the service, identically for outlets, warehouses and routes.
WITH per_outlet AS (
    SELECT
        outlet_id,
        count(DISTINCT order_id) AS orders,
        sum(ordered_cases) AS ordered_cases,
        sum(delivered_cases) AS delivered_cases
    FROM marts.service_lines
    WHERE order_date BETWEEN $start AND $end
      AND ($scope_region_id IS NULL OR region_id = $scope_region_id)
    GROUP BY outlet_id
)
SELECT
    o.outlet_id AS key,
    t.outlet_code,
    t.outlet_name,
    t.city,
    r.region_name AS region,
    o.orders,
    o.ordered_cases - o.delivered_cases AS cases_short,
    o.delivered_cases / nullif(o.ordered_cases, 0) AS value,
    t.is_closed OR t.is_deleted AS closed_or_deleted
FROM per_outlet o
JOIN clean.outlets t USING (outlet_id)
LEFT JOIN clean.regions r ON r.region_id = t.region_id
