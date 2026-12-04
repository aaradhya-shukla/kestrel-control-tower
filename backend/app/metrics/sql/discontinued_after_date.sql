-- discontinued_after_date (Q8): per outlet, order lines for a SKU dated after the SKU's
-- discontinued_date (any order status), by order date. Region is the order's region.
SELECT
    t.outlet_code,
    t.outlet_name,
    t.city,
    count(*) AS lines,
    count(*) FILTER (WHERE l.delivered_qty > 0 AND o.order_status IN ('DELIVERED', 'PARTIAL'))
        AS delivered_lines,
    count(DISTINCT o.order_id) AS orders,
    list(DISTINCT p.sku_code) AS skus,
    max(o.order_date - CAST(p.discontinued_date AS DATE)) AS max_days_after
FROM clean.order_lines l
JOIN clean.orders o USING (order_id)
JOIN clean.products p USING (product_id)
JOIN clean.outlets t USING (outlet_id)
WHERE p.discontinued_date IS NOT NULL
  AND o.order_date > CAST(p.discontinued_date AS DATE)
  AND o.order_date BETWEEN $start AND $end
  AND ($scope_region_id IS NULL OR o.region_id = $scope_region_id)
GROUP BY ALL
