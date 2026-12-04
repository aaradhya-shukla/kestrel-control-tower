-- Freight (D-11): invoices and carriers from the partner API, as ingested. Amounts in rupees
-- (paise / 100, done at ingest). Periods use service_date as given: a plain date, no timezone
-- conversion. Empty until the first freight ingest.
CREATE TABLE clean.carriers AS
SELECT
    carrier_id,
    name,
    mode,
    reefer_capable = 1 AS reefer_capable,
    sla_hours,
    -- regions arrive as a JSON list of names; parsed without the JSON extension (offline build)
    list_transform(
        string_split(regexp_replace(regions, '[\[\]"]', '', 'g'), ','), lambda x: trim(x)
    ) AS regions
FROM raw.carriers;

CREATE TABLE clean.freight_invoices AS
SELECT
    i.invoice_id,
    i.carrier_id,
    i.carrier_name,
    i.warehouse_code,
    w.warehouse_id,
    i.route_code,
    r.route_id,
    CAST(i.invoice_date AS DATE) AS invoice_date,
    CAST(i.service_date AS DATE) AS service_date,
    i.status,
    i.temperature_controlled = 1 AS temperature_controlled,
    i.amount_paise,
    i.fuel_surcharge_pct,
    i.detention_paise,
    i.amount_inr AS base_inr,
    i.amount_inr * (1 + i.fuel_surcharge_pct / 100) + i.detention_inr AS all_in_inr,
    i.distance_km,
    i.weight_kg
FROM raw.freight_invoices i
LEFT JOIN clean.warehouses w ON w.warehouse_code = i.warehouse_code
LEFT JOIN clean.routes r ON r.route_code = i.route_code;
