-- Raw layer: the 13 source tables copied as-is from the local SQLite copy (attached as `src`).
-- Listed explicitly so a missing or renamed source table fails the build.
CREATE TABLE raw.regions               AS SELECT * FROM src.regions;
CREATE TABLE raw.warehouses            AS SELECT * FROM src.warehouses;
CREATE TABLE raw.routes                AS SELECT * FROM src.routes;
CREATE TABLE raw.salespeople           AS SELECT * FROM src.salespeople;
CREATE TABLE raw.outlets               AS SELECT * FROM src.outlets;
CREATE TABLE raw.products              AS SELECT * FROM src.products;
CREATE TABLE raw.product_price_history AS SELECT * FROM src.product_price_history;
CREATE TABLE raw.promotions            AS SELECT * FROM src.promotions;
CREATE TABLE raw.orders                AS SELECT * FROM src.orders;
CREATE TABLE raw.order_lines           AS SELECT * FROM src.order_lines;
CREATE TABLE raw.deliveries            AS SELECT * FROM src.deliveries;
CREATE TABLE raw.inventory_snapshots   AS SELECT * FROM src.inventory_snapshots;
CREATE TABLE raw.returns_credit_notes  AS SELECT * FROM src.returns_credit_notes;
