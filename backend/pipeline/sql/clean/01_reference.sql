-- Reference tables: carried through, cities canonicalised.
CREATE TABLE clean.regions AS
    SELECT * REPLACE (clean_city(hq_city) AS hq_city) FROM raw.regions;

CREATE TABLE clean.warehouses AS
    SELECT * REPLACE (clean_city(city) AS city) FROM raw.warehouses;

CREATE TABLE clean.routes AS SELECT * FROM raw.routes;
CREATE TABLE clean.salespeople AS SELECT * FROM raw.salespeople;
CREATE TABLE clean.products AS SELECT * FROM raw.products;
CREATE TABLE clean.product_price_history AS SELECT * FROM raw.product_price_history;
CREATE TABLE clean.promotions AS SELECT * FROM raw.promotions;
CREATE TABLE clean.inventory_snapshots AS SELECT * FROM raw.inventory_snapshots;
