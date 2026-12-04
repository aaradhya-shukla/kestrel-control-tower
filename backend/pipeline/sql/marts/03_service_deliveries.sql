-- Deliveries with the order's dimensions (region from the order, D-04) and whether the
-- delivery carries a chilled SKU: a line on its order for a product with is_chilled = 1
-- (Dairy and Frozen) with delivered_qty > 0. A truck only carries what was delivered.
CREATE TABLE marts.service_deliveries AS
SELECT
    d.delivery_id,
    d.order_id,
    d.dispatch_date,
    d.delay_minutes,
    d.temperature_excursion_flag,
    o.order_status,
    o.region_id,
    d.warehouse_id,
    d.route_id,
    o.outlet_id,
    o.channel,
    carries_chilled: EXISTS (
        SELECT 1 FROM clean.order_lines l JOIN clean.products p USING (product_id)
        WHERE l.order_id = d.order_id AND p.is_chilled = 1 AND l.delivered_qty > 0
    )
FROM clean.deliveries d
JOIN clean.orders o USING (order_id);
