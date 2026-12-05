# Open questions

The questions I would take to Divya and her team. Each has the assumption the build uses until it
is answered, where it shows, and what changes if the answer differs. Most answers change a
registry default (`backend/app/metrics/registry.yaml`) or one SQL file; finding IDs are in
[data-findings.md](data-findings.md).

## Operations

| # | Question | Assumption until answered | Where it shows | If the answer differs |
|---|---|---|---|---|
| 2 | Is arriving early a miss for MT delivery slots? | Early counts as on time (`delay_minutes ≤ 60`, with no lower bound). | On-time and OTIF cards; `routes_late`. | Add a lower bound to `metrics/sql/on_time_rate.sql` and `otif_rate.sql` (an early-window parameter in the registry). |
| 8 | Is a regional manager accountable for the outlets in their region or the warehouses in it? All 8 warehouses ship orders for every region, including regions with one warehouse of their own (F-51). Is this how Kestrel actually operates, or how `warehouse_id` is recorded? | Outlets: a region's numbers are its outlets' orders. Warehouse region and order region differ on 78.7% of orders. | F-51 on the data-quality panel; the regional "Warehouses that shipped … orders" and "Routes that carried … orders" tables; every regional view. | If warehouses: the order's region comes from the warehouse in `pipeline/sql/marts/02_service_orders.sql` (D-04 changes). If `warehouse_id` is recorded wrongly: fixed at the source, no code change. |
| 12 | By "Q1", do you mean financial Q1 (Apr–Jun) or calendar Q1? | Financial: Q1 FY27 = 1 Apr – 30 Jun 2026. | Q1 FY27 vs Q1 FY26 card; period labels in ask-anything. | `fy_quarter` and the quarter periods in `backend/app/core/periods.py`. |

## Data owners

| # | Question | Assumption until answered | Where it shows | If the answer differs |
|---|---|---|---|---|
| 3 | Is every order really short, or is `delivered_qty` recorded wrongly? | Reported as found: no order line is delivered in full, flagged. | F-01; OTIF card and its tolerance table; fill rate. | If recorded wrongly: fixed at the source, no code change; strict OTIF becomes meaningful and the F-01 line on the OTIF card stops showing. |
| 4 | Which is right for arrival: the telematics timestamps or `delay_minutes`? | `delay_minutes`; the timestamps show trucks arriving before they leave. | F-02; on-time and OTIF cards; `routes_late`. | If timestamps: on-time uses parsed arrival minus planned arrival in `on_time_rate.sql` and `otif_rate.sql`, with per-vendor parsing in `pipeline/sql/clean/05_deliveries.sql`. |
| 5 | Which temperature limits apply to chilled and to frozen goods? | The vendor's excursion flag, shown as indicative with its disagreement with the readings. | F-15, F-16, F-17; excursions card (indicative line). | Count readings above each band's limit in `metrics/sql/excursions_per_100_chilled.sql` instead of the flag; give frozen its own band (master data); drop the caveat in the registry. |
| 6 | For Bakery and Dairy, which is wrong: expiry dates or shelf life? | Near-expiry is not shown until this is answered; F-38. | F-38 under "Blocks metrics not shown". | Once the source is fixed, near-expiry becomes a new registry entry and SQL file (see question 7). |
| 9 | Are closed and deleted outlet statuses reliable, given they keep ordering? | Kept in totals, flagged; left out of the lowest-fill outlet ranking. | F-08; fill and OTIF totals; the outlet ranking. | If unreliable: the flags are corrected in `pipeline/sql/clean/02_outlets.sql`. If closed outlets should leave totals: an exclusion in `pipeline/sql/marts/02_service_orders.sql` (D-03 changes). |

## Commercial

| # | Question | Assumption until answered | Where it shows | If the answer differs |
|---|---|---|---|---|
| 1 | What in-full tolerance and on-time window do your customer contracts use? | 95% and 60 minutes, with the sensitivity table at 80/85/90/95%. | OTIF card and tolerance table; on-time and in-full. | Registry defaults: `tolerance` and `on_time_minutes` on `in_full_rate`, `otif_rate` and `on_time_rate`. |
| 7 | How much remaining shelf life do MT customers require on delivery? | Not built yet. When near-expiry is added, the planned line is 30% of shelf life remaining, to confirm. | Nothing on the page yet; F-38 blocks near-expiry. | **Gap:** no code uses this yet. It becomes the default of a parameter on the near-expiry registry entry when that metric is built. |
| 10 | Does "competitor price" mean retailers' shelf prices for our SKUs, or rival brands? | Retailers' shelf prices for Kestrel's own SKUs. | Ask-anything answers the price question "not built yet"; [price-design.md](price-design.md). | Rival brands need a product-equivalence map rather than name matching; the matching step in the price design changes. |
| 11 | Does "lowest observed" mean today's shelf prices or the lowest ever seen? | Today's in-stock shelf prices. | [price-design.md](price-design.md) (not built). | Lowest ever seen needs the detail pages' price history (about 20 minutes of crawling, out of scope today, D-29) and a history table in the design. |

## Finance

| # | Question | Assumption until answered | Where it shows | If the answer differs |
|---|---|---|---|---|
| 13 | Why is PARTNER_API net value exactly 8.5% above gross − discount + tax? | Report both; no correction. No metric uses order net value. | F-09 under "Money at stake". | If a correction is wanted: one adjusted column in `pipeline/sql/clean/03_orders.sql`; no current metric changes. |
| 14 | Are credit notes issued at full or partial value, and which statuses count? | Show total credited against total returned-goods value, with rejected and pending note counts; F-21. No per-status breakdown yet. | F-21; `returns_by_category_reason` (ask-anything). | Value by status in `metrics/sql/returns_by_category_reason.sql` and the F-21 query; a returns KPI once F-21 and F-40 are fixed. |
| 15 | Does a freight invoice's amount already include the fuel surcharge? | No: base (`amount`) and all-in (base × (1 + surcharge %) + detention) are shown separately. | Freight tile; `freight_per_case_by_warehouse`. | The all-in formula in `pipeline/sql/clean/07_freight.sql`. |
| 16 | Should disputed freight invoices count as cost? | Yes, included, with the disputed amount and share shown beside the rate (D-11). | Freight tile ("Of which disputed"). | A status filter in `metrics/sql/freight_per_case_by_warehouse.sql`; the disputed columns stay. |
