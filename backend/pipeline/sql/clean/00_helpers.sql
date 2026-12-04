-- Canonical city names (F-07). Anything not listed passes through trimmed.
CREATE TABLE clean.city_map (raw_city VARCHAR, city VARCHAR);
INSERT INTO clean.city_map VALUES ('Bangalore', 'Bengaluru'), ('New Delhi', 'Delhi');

CREATE TEMP MACRO clean_city(c) AS
    coalesce((SELECT m.city FROM clean.city_map m WHERE m.raw_city = trim(c)), trim(c));

-- Test outlets (D-03) and everything hanging off them are excluded from every clean table.
-- Temporary: exists only for the build connection, not in the built store.
CREATE TEMP TABLE test_outlets AS
    SELECT outlet_id FROM raw.outlets WHERE outlet_code LIKE 'TST%';
CREATE TEMP TABLE test_orders AS
    SELECT order_id FROM raw.orders WHERE outlet_id IN (SELECT outlet_id FROM test_outlets);
