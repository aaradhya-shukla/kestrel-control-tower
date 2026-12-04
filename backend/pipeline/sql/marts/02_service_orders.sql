-- The D-03 order set at order grain, with case fill and the order's delivery (if any).
-- In-full and OTIF are computed from this at query time because the tolerance is a parameter.

-- Guard: the order grain assumes at most one delivery per order.
SELECT CASE WHEN count(*) <> count(DISTINCT order_id)
            THEN error('clean.deliveries has more than one delivery for some order') END
FROM clean.deliveries;

CREATE TABLE marts.service_orders AS
SELECT
    o.order_id,
    o.order_date,
    o.order_status,
    o.cancelled_reason_code,
    is_no_stock_cancel: o.order_status = 'CANCELLED',
    o.region_id,
    o.warehouse_id,
    o.route_id,
    o.outlet_id,
    o.channel,
    l.ordered_cases,
    l.delivered_cases,
    case_fill: l.delivered_cases / nullif(l.ordered_cases, 0),
    d.delivery_id,
    d.dispatch_date,
    d.delay_minutes
FROM clean.orders o
JOIN (
    SELECT order_id, sum(ordered_cases) AS ordered_cases, sum(delivered_cases) AS delivered_cases
    FROM marts.service_lines GROUP BY order_id
) l USING (order_id)
LEFT JOIN clean.deliveries d USING (order_id);
