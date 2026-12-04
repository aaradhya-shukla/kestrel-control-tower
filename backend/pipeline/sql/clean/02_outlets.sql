-- Outlets: test outlets removed; closed and deleted outlets kept and flagged (D-03);
-- personal data dropped (D-20, F-46); cities canonicalised (F-07).
CREATE TABLE clean.outlets AS
SELECT
    * EXCLUDE (contact_name, contact_phone, contact_email, gst_number, is_deleted)
      REPLACE (clean_city(city) AS city),
    raw_city: city,
    is_closed: status = 'CLOSED',
    is_deleted: coalesce(is_deleted, 0) = 1
FROM raw.outlets
WHERE outlet_id NOT IN (SELECT outlet_id FROM test_outlets);
