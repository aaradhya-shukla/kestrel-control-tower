-- Deliveries: test outlets removed; driver_name dropped (D-20).
-- On-time uses delay_minutes only (D-05). Arrival timestamps are unreliable (F-02); they are
-- parsed per vendor solely so the data-quality panel can report on them.
--   TELEMATICS_A: '2025-01-04 10:24:00'
--   TELEMATICS_B: '03-Jan-2025 12:43 PM'
-- Dispatch time drives the delivery period, so it uses strptime: a bad value fails the build.
CREATE TABLE clean.deliveries AS
SELECT
    * EXCLUDE (driver_name),
    dispatch_ts: strptime(dispatch_datetime, '%Y-%m-%d %H:%M:%S'),
    dispatch_date: CAST(strptime(dispatch_datetime, '%Y-%m-%d %H:%M:%S') AS DATE),
    planned_arrival_ts: try_strptime(planned_arrival, '%Y-%m-%d %H:%M:%S'),
    actual_arrival_ts: CASE telematics_vendor
        WHEN 'TELEMATICS_A' THEN try_strptime(actual_arrival, '%Y-%m-%d %H:%M:%S')
        WHEN 'TELEMATICS_B' THEN try_strptime(actual_arrival, '%d-%b-%Y %I:%M %p')
    END
FROM raw.deliveries
WHERE order_id NOT IN (SELECT order_id FROM test_orders);
