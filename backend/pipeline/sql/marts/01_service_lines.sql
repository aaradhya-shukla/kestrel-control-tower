-- The D-03 order set at line grain: DELIVERED and PARTIAL orders, plus CANCELLED orders with
-- CR03_NO_STOCK counted as zero delivered. OPEN orders, other cancellations and test outlets
-- (already gone in clean) are excluded. Region = orders.region_id (D-04).
CREATE TABLE marts.service_lines AS
SELECT
    o.order_id,
    l.order_line_id,
    o.order_date,
    o.order_status,
    is_no_stock_cancel: o.order_status = 'CANCELLED',
    o.region_id,
    o.warehouse_id,
    o.route_id,
    o.outlet_id,
    o.channel,
    p.category,
    l.ordered_cases,
    l.ordered_eaches,
    delivered_cases:  CASE WHEN o.order_status = 'CANCELLED' THEN 0 ELSE l.delivered_cases  END,
    delivered_eaches: CASE WHEN o.order_status = 'CANCELLED' THEN 0 ELSE l.delivered_eaches END
FROM clean.orders o
JOIN clean.order_lines l USING (order_id)
LEFT JOIN clean.products p USING (product_id)
WHERE o.order_status IN ('DELIVERED', 'PARTIAL')
   OR (o.order_status = 'CANCELLED' AND o.cancelled_reason_code = 'CR03_NO_STOCK');
