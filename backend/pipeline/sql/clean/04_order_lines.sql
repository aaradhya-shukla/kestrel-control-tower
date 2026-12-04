-- Order lines: every quantity converted to cases and to eaches before anything sums it
-- (F-04, F-34). qty_uom is per line; case_pack_at_order is the pack at order time.
-- An unknown qty_uom yields NULL rather than a guess.
CREATE TABLE clean.order_lines AS
SELECT
    *,
    ordered_cases:   CASE qty_uom WHEN 'CASE' THEN ordered_qty   WHEN 'EACH' THEN ordered_qty   / case_pack_at_order END,
    allocated_cases: CASE qty_uom WHEN 'CASE' THEN allocated_qty WHEN 'EACH' THEN allocated_qty / case_pack_at_order END,
    delivered_cases: CASE qty_uom WHEN 'CASE' THEN delivered_qty WHEN 'EACH' THEN delivered_qty / case_pack_at_order END,
    ordered_eaches:   CASE qty_uom WHEN 'EACH' THEN ordered_qty   WHEN 'CASE' THEN ordered_qty   * case_pack_at_order END,
    allocated_eaches: CASE qty_uom WHEN 'EACH' THEN allocated_qty WHEN 'CASE' THEN allocated_qty * case_pack_at_order END,
    delivered_eaches: CASE qty_uom WHEN 'EACH' THEN delivered_qty WHEN 'CASE' THEN delivered_qty * case_pack_at_order END
FROM raw.order_lines
WHERE order_id NOT IN (SELECT order_id FROM test_orders);
