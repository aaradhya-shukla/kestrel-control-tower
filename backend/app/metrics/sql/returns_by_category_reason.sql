-- returns_by_category_reason (Q3): credit notes per category and reason code, by return date.
-- Region is the originating order's region. Quantities are not used; values are flagged.
SELECT
    p.category,
    r.return_reason_code AS reason,
    count(*) AS notes,
    sum(r.credit_note_value_inr) AS credited_inr,
    count(*) FILTER (WHERE r.status = 'REJECTED') AS rejected,
    count(*) FILTER (WHERE r.status = 'PENDING') AS pending
FROM clean.returns r
JOIN clean.products p USING (product_id)
JOIN clean.orders o USING (order_id)
WHERE r.return_date BETWEEN $start AND $end
  AND ($scope_region_id IS NULL OR o.region_id = $scope_region_id)
GROUP BY ALL
