-- Outlets: test outlets removed; closed and deleted outlets kept and flagged (D-03);
-- cities canonicalised (F-07). Personal data never reaches the store (pipeline/load_sqlite.py).
CREATE TABLE clean.outlets AS
SELECT
    * EXCLUDE (is_deleted, shares_gst_number)
      REPLACE (clean_city(city) AS city),
    raw_city: city,
    is_closed: status = 'CLOSED',
    is_deleted: coalesce(is_deleted, 0) = 1,
    shares_gst_number: shares_gst_number = 1
FROM raw.outlets
WHERE outlet_id NOT IN (SELECT outlet_id FROM test_outlets);
