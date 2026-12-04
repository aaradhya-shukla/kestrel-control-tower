-- Returns: sign is inconsistent between feeds (KP-2402), so quantities are abs(return_qty),
-- then converted with the originating line's case pack. credit_note_value_inr is kept as the
-- separate "credited" value, not derived from quantities (D-10, F-21, F-22).
CREATE TABLE clean.returns AS
SELECT
    r.* REPLACE (CAST(r.return_date AS DATE) AS return_date),
    return_qty_was_negative: r.return_qty < 0,
    l.case_pack_at_order,
    return_cases:  CASE r.qty_uom WHEN 'CASE' THEN abs(r.return_qty) WHEN 'EACH' THEN abs(r.return_qty) / l.case_pack_at_order END,
    return_eaches: CASE r.qty_uom WHEN 'EACH' THEN abs(r.return_qty) WHEN 'CASE' THEN abs(r.return_qty) * l.case_pack_at_order END
FROM raw.returns_credit_notes r
LEFT JOIN raw.order_lines l USING (order_line_id)
WHERE r.order_id NOT IN (SELECT order_id FROM test_orders)
  AND r.outlet_id NOT IN (SELECT outlet_id FROM test_outlets);
