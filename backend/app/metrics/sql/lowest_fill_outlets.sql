-- lowest_fill_outlets (D-07, Q1): outlets ranked by case fill, lowest first, among outlets with
-- at least $min_orders orders in the period. Closed and deleted outlets are excluded for this
-- analysis (they stay in every metric total). Same order set as fill_rate_cases (D-03).
-- Returns every outlet with its eligibility; the service ranks and counts exclusions.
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
    o.outlet_id,
    t.outlet_code,
    t.outlet_name,
    t.city,
    r.region_name AS region,
    o.orders,
    o.ordered_cases,
    o.delivered_cases,
    o.ordered_cases - o.delivered_cases AS cases_short,
    o.delivered_cases / nullif(o.ordered_cases, 0) AS fill,
    CASE
        WHEN t.is_closed OR t.is_deleted THEN 'closed_or_deleted'
        WHEN o.orders < $min_orders THEN 'below_min_orders'
        ELSE 'eligible'
    END AS status
FROM per_outlet o
JOIN clean.outlets t USING (outlet_id)
LEFT JOIN clean.regions r ON r.region_id = t.region_id
ORDER BY fill ASC NULLS LAST, cases_short DESC, t.outlet_code
