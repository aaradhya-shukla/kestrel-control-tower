-- Freight cost per delivered case per warehouse (D-11, section 6). Invoices by service_date as
-- given; delivered cases by dispatch date. Base = amount; all-in = amount x (1 + fuel
-- surcharge %) + detention; rupees (paise / 100). Disputed invoices are kept out of the rate and
-- returned separately. National only: an invoice names a warehouse and route but not the
-- outlet's region, and every warehouse serves every region (the runner refuses a region view;
-- the template returns nothing for one).
WITH inv AS (
    SELECT
        warehouse_id,
        count(*) AS invoices,
        count(*) FILTER (WHERE status <> 'DISPUTED') AS rated_invoices,
        sum(base_inr) FILTER (WHERE status <> 'DISPUTED') AS base_inr,
        sum(all_in_inr) FILTER (WHERE status <> 'DISPUTED') AS all_in_inr,
        count(*) FILTER (WHERE status = 'DISPUTED') AS disputed_invoices,
        sum(base_inr) FILTER (WHERE status = 'DISPUTED') AS disputed_base_inr,
        sum(all_in_inr) FILTER (WHERE status = 'DISPUTED') AS disputed_all_in_inr
    FROM clean.freight_invoices
    WHERE service_date BETWEEN $start AND $end
      AND $scope_region_id IS NULL
    GROUP BY warehouse_id
),
cases AS (
    SELECT warehouse_id, sum(delivered_cases) AS delivered_cases
    FROM marts.delivered_cases_by_warehouse_day
    WHERE dispatch_date BETWEEN $start AND $end
    GROUP BY warehouse_id
)
SELECT
    w.warehouse_id,
    w.warehouse_code,
    w.warehouse_name,
    coalesce(inv.invoices, 0) AS invoices,
    coalesce(inv.rated_invoices, 0) AS rated_invoices,
    coalesce(inv.base_inr, 0) AS base_inr,
    coalesce(inv.all_in_inr, 0) AS all_in_inr,
    coalesce(inv.disputed_invoices, 0) AS disputed_invoices,
    coalesce(inv.disputed_base_inr, 0) AS disputed_base_inr,
    coalesce(inv.disputed_all_in_inr, 0) AS disputed_all_in_inr,
    coalesce(cases.delivered_cases, 0) AS delivered_cases
FROM clean.warehouses w
LEFT JOIN inv USING (warehouse_id)
LEFT JOIN cases USING (warehouse_id)
ORDER BY w.warehouse_code
