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
| new | Every warehouse serves every region. | On 78% of orders the warehouse's and route's `region_id` differ from the order's; each of the 8 warehouses ships to all 5 regions in similar volumes (e.g. Mumbai DC → Delhi outlets). Outlet region equals order region on 100%. | Region = order region (D-04). Scope refuses other-region region/outlet filters but allows warehouse/route filters, which only narrow the scoped region's orders. |
| new | No order is ever delivered in full, whatever its status. | 0 of 77,870 orders in the service set reach 100% case fill. DELIVERED and PARTIAL orders have the same profile: mean fill 85%, ~1% at ≥95%, ~18% at ≥90%, ~86% at ≥80%. | In-full is 1.0% and OTIF 0.7% at the 95% tolerance. Shown with the 80/85/90/95% sensitivity table rather than a single number. `order_status` is not evidence of a full delivery. |
| new | Deliveries dispatched after the as-of date. | 270 deliveries dispatched 1–3 July 2026 for orders placed by 30 June. | Periods end at 30 June on each metric's date basis: excluded from on-time and excursions, counted in OTIF (order-dated). |
| new | The brief's on-time figure includes test outlets. | Raw deliveries: 72.75% (≈72.8). Clean, dispatched ≤ as-of: 72.74%. | 72.74% is the governed number and the real-data check. |
| new | Excursion flags on deliveries that carried no chilled SKU. | 524 of 17,736 such deliveries carry `temperature_excursion_flag = 1` (2,364 flags in all; 1,840 on chilled deliveries). | Not counted: excursions per 100 uses chilled deliveries in numerator and denominator (3.12). Counting every flag over chilled deliveries would give 4.01. |
| new | "Carries a chilled SKU" depends on whether the chilled line was delivered. | A chilled line (`is_chilled = 1`: Dairy, Frozen) with `delivered_qty > 0` gives 3.12 per 100; any chilled line on the order gives 3.13. | Delivered basis: a truck only carries what was delivered. Frozen products are flagged chilled (band `CHILLED`); there is no separate frozen band. |
| new | Every order line is short. | All 501,116 lines have `delivered_qty < ordered_qty`; each line carries one of 5 short-reason codes (~100k each) with the same average fill (75.7–75.9%). | Why no order reaches full fill. Reason codes are not used to explain changes (F-14). |
| new | Closed outlets keep ordering after their closing date. | 2,493 orders across all 55 closed outlets. | Kept in totals and flagged (D-03); excluded from the lowest-fill outlet ranking. |
| new | Deleted outlets have orders. | 4,812 orders across all 42 deleted outlets. | Kept in totals and flagged (D-03). |
| new | Returns against lines that delivered nothing. | 1,267 of 13,686 credit-note lines; all of them exceed the delivered quantity. | Shown with a caveat on return values. |
| new | Credit-note `approval_date` is never populated. | 0 of 13,686. | Approval timing not reported. |
| new | Discontinued SKUs ordered after their discontinuation date. | 14,095 lines, 721 outlets, 24 SKUs. | Reported as-is (Q8); the product master's dates may be the error. |
| new | `orders.created_at` has one format per source system. | ERP_WEB `dd/mm/yyyy hh:mm`, PARTNER_API ISO with `Z`, SFA_MOBILE `yyyy-mm-dd hh:mm:ss`. | Not used; periods use `order_date`. |
| new | Returns and dispatches dated after the as-of date. | Returns run to 2026-07-29 and dispatches to 2026-07-03. | Shown under "data through" on `/health`; periods stop at 30 June. |
| KP-2301 | Order header value does not reconcile to line values (issue log). | **Not reproduced:** 0 orders differ from the sum of `line_value_inr` by more than ₹1, in any source system. | No handling needed; listed so the ticket can be closed. |
