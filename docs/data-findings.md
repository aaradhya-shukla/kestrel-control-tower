# Data findings

What the data does, verified against `kestrel_ops.db` (as-of 2026-06-30). IDs refer to the
decision tracker; "new" marks something found while building. Counts are over the raw tables
unless stated.

| ID | Finding | Evidence | Handling |
|---|---|---|---|
| F-02 | Arrival timestamps are unreliable and formatted differently per telematics vendor. | Vendor A `2025-01-04 10:24:00` (50,082 rows), vendor B `03-Jan-2025 12:43 PM` (26,807). All parse. Only 12.7% of parsed arrivals agree with `delay_minutes` within 5 min; 5,651 clean deliveries "arrive" before dispatch. | On-time uses `delay_minutes` (D-05). Parsed arrivals kept for the data-quality panel only. |
| F-04 / F-34 | Quantity unit is per line. | `order_lines.qty_uom`: 398,741 CASE, 112,775 EACH; `case_pack_at_order` 6–30, never null. | Every line converted to cases and eaches before summing. |
| F-07 | Same city, two spellings. | Outlets: Bangalore 16 / Bengaluru 28; New Delhi 11 / Delhi 27. | Canonical mapping in clean; raw value kept as `raw_city`. |
| KP-2377 | Test outlets in production. | 3 outlets `TST00001–3`, 260 orders. | Excluded everywhere (D-03). |
| KP-2402 | Return quantity sign is inconsistent. | 900 of 14,000 credit-note lines negative (683 CASE, 217 EACH). | `abs()` then unit conversion; `return_qty_was_negative` kept. |
| new | The ">120 min late ⇔ failure code" rule is exact. | 19,473 deliveries both ways, 0 mismatches; 19,413 after excluding test outlets, still 0 mismatches. | Real-data test on both raw and clean. |
| new | Referential integrity holds. | No orphan orders, lines, deliveries or returns; every return joins to its order line with the same UOM, product and order. | Returns use the line's `case_pack_at_order`. |
