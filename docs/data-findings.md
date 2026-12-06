# Data findings

What the data does, verified against `kestrel_ops.db` (as of 2026-06-30). IDs refer to the
decision tracker; "new" marks something found while building; KP-numbers are the client's
issue log. F-47 to F-53 are findings found while building that are on the panel, numbered from
the next free F-number (to add to the tracker); rows still marked "new" are not on the panel.
The `/data-quality` panel recomputes its findings from the data on every request and groups
them by impact: money at stake, affects numbers on this page, blocks metrics not shown, and
handled in cleaning, each with what we did.

## Major findings (front-page panel)

Each was verified on the **clean** data (test outlets excluded). "Tracker figure" is the number
I was given; where mine differs, the reason is noted rather than the figure copied. Most
differences are the 3 test outlets: the tracker figures match the raw tables exactly.

| ID | Finding | Tracker figure | Clean count (panel) | Why they differ | Handling |
|---|---|---|---|---|---|
| F-01 | No order line is ever delivered in full. | in-full ≈1% at 95% | 0 of 501,116 lines delivered in full; in-full 0.96% at 95%. DELIVERED and PARTIAL orders have the same fill profile (mean 85%). | — | OTIF shown at 80/85/90/95% tolerance. `order_status` is not evidence of a full delivery. |
| F-02 | Arrival timestamps are unreliable. | ~5,671 arrive before dispatch | 5,651 of 76,649 arrive before dispatch; 67,000 disagree with `delay_minutes` by >5 min. Formats differ by vendor (A `2025-01-04 10:24:00`, B `03-Jan-2025 12:43 PM`); all parse. | Raw: 5,671 | On-time uses `delay_minutes` (D-05). |
| F-02 | `delay_minutes` agrees with the failure codes. | 19,473 exact | 19,413, 0 mismatches | Raw: 19,473 | Real-data test on raw and clean. |
| F-08 | Closed and deleted outlets keep ordering. | 2,493; deleted up to 30 Jun 2026 | 2,493 orders after closing (all 55 closed outlets); 4,812 orders from all 42 deleted outlets, the last on 30 Jun 2026. | — | Kept in totals and flagged (D-03); excluded from the lowest-fill outlet ranking. |
| F-09 | PARTNER_API net value = 1.085 × (gross − discount + tax). | every order, ~₹18.8 cr | 8,233 of 8,233 PARTNER_API orders; ₹18.45 cr overstated. ERP_WEB and SFA_MOBILE are exact. | Raw: ₹18.79 cr | No metric uses net value. This is the real defect behind KP-2301 (gross does reconcile to lines). |
| F-15 | Frozen goods are banded, shipped and stored as chilled. | peak above −10 °C; stored ~5 °C | 40 of 40 frozen SKUs banded `CHILLED`; all 37,908 frozen loads peak above −10 °C (median 5.5 °C, coldest −7.4 °C); frozen stock held at 5.0 °C on average (2–8 °C). | — | Frozen counts as chilled for excursions. A frozen band is a master-data fix. |
| F-16 | The excursion flag disagrees with temperature. | ~16,100 above 8 °C unflagged | 16,051 trips above 8 °C unflagged (12,436 of them chilled loads); 89 flagged trips stayed below 0 °C. | Raw: 16,100 | Excursions use the flag as recorded; tile marked indicative. |
| F-17 | The excursion rate is ~3% whatever the load. | ~3% for every load type | Chilled 3.12%, ambient-only 2.95%, reefer route 3.16%, non-reefer 3.06%. Includes 524 flags on 17,736 deliveries that carried nothing chilled. | — | Ambient-only flags not counted. With F-16, the flag does not look like a cold-chain signal. |
| F-21 | Credit-note values are implausibly low. | ~₹0.96 cr vs ~₹11.9 cr; ~25% rejected, ~25% pending | ₹0.94 cr credited vs ₹11.66 cr of returned goods at order price; 25.3% REJECTED, 25.1% PENDING, 49.6% APPROVED. | Raw: ₹0.96 cr vs ₹11.94 cr | Returns reported as counts; values carry a caveat (D-10). |
| F-37 | Order lines carry today's list price. | ~49,204 lines before a later price change | 48,164 lines ordered before a later price change. **Every** line (501,116) is priced at today's list price × case pack. | Raw: 49,204 | Historical values unreliable; service metrics use quantities only. |
| F-38 | Expiry dates contradict shelf life. | ~98% Bakery, ~95% Dairy | 97.4% of Bakery and 94.3% of Dairy batches have **more** days left than their whole shelf life (34,934 of 36,460). | Comparison, not data: the tracker counts days left **≥** shelf life (98.0% / 94.7%). Exactly equal means made that day, which is plausible, so I count strictly more. | Near-expiry not reported until fixed. |
| F-40 | The two return sources do not reconcile. | ~31,415 vs ~42,348; ~1,133 in both | `deliveries.returned_cases` 31,332 vs 41,371 case-equivalents in credit notes; only 1,121 of 12,561 credit-noted orders appear in both. | Raw: 31,415 / 42,348 / 1,133 | Returns come from credit notes only. |

## Other findings

| ID | Finding | Evidence | Handling |
|---|---|---|---|
| F-04 / F-34 | Quantity unit is per line. | Clean: 110,470 of 501,116 lines in EACH; `case_pack_at_order` 6–30, never null. | Every line converted to cases and eaches before summing (naive sum: 88.07% vs 85.88%). |
| F-07 | Same city, two spellings. | Outlets: Bangalore 16 / Bengaluru 28; New Delhi 11 / Delhi 27. | Canonical mapping in clean; raw value kept as `raw_city`. |
| F-14 | Short-reason codes are noise. | Every line is short; each carries one of 5 codes (~100k each) with the same average fill (75.7–75.9%). | Not used to explain changes. |
| new | Near expiry leads returns in every category. | `RT01_NEAR_EXPIRY` is the leading credit-note reason in all 8 categories, at 32.3–36.7% of each category's notes, with transit damage second (20–23%) everywhere; 13,306 credit notes up to the as-of date. | `returns_by_category_reason` says so instead of implying category-specific causes (Q3); credit-note values stay flagged (F-21, F-40). |
| KP-2211 | Duplicate outlets in the master. | Two GST groups in the source: OUT00018 and OUT90118 (both deleted, a migration duplicate), and OUT00001 with all three test outlets (clones). Counted over real outlets: 2 of 721 share a GST number. | GST number is not stored; a `shares_gst_number` flag is computed at load over real outlets only. |
| KP-2377 | Test outlets in production. | 3 outlets `TST00001–3`, 260 orders. | Excluded everywhere (D-03). |
| KP-2402 | Return quantity sign is inconsistent. | Raw: 900 of 14,000 credit-note lines negative; clean: 870 of 13,686. | `abs()` then unit conversion; `return_qty_was_negative` kept. |
| KP-2301 | Order header value does not reconcile (issue log). | Gross reconciles to lines on every order (0 differ by >₹1). The mismatch is in **net** value for PARTNER_API: see F-09. | Ticket can be re-pointed to F-09. |
| F-51 | Every warehouse serves every region. | On 78% of orders the warehouse's and route's `region_id` differ from the order's; each warehouse ships to all 5 regions in similar volumes. Outlet region equals order region on 100%. | Region = order region (D-04). Scope refuses other-region region/outlet filters but allows warehouse/route filters, which only narrow the scoped region's orders. |
| new | "Carries a chilled SKU" depends on what was delivered. | A chilled line with `delivered_qty > 0` gives 3.12 per 100; any chilled line on the order gives 3.13; counting every flag over chilled deliveries gives 4.01. | Delivered basis (a truck only carries what was delivered), both numerator and denominator chilled-only. |
| new | Deliveries dispatched after the as-of date. | 270 dispatched 1–3 July 2026 for orders placed by 30 June. Returns run to 29 July 2026. | Periods end at 30 June on each metric's date basis: excluded from on-time and excursions, counted in OTIF. |
| new | My first on-time figure (computed before excluding test outlets) includes test outlets. | Raw: 72.75% (≈72.8). Clean, dispatched ≤ as-of: 72.74%. | 72.74% is the governed number. |
| F-49 | Returns against lines that delivered nothing. | 1,267 of 13,686 credit-note lines. | Caveat on return values. |
| F-50 | Credit-note `approval_date` never populated. | 0 of 13,686. | Approval timing not reported. |
| F-52 | Discontinued SKUs ordered after their discontinuation date — by every outlet. | All 721 outlets that ordered ordered at least one of the 24 discontinued SKUs after its `discontinued_date`: 14,095 lines, up to 374 days after the date, and 12,555 of those lines were delivered (a discontinued SKU cannot be delivered). | The product master's discontinuation dates are the likelier error, not 721 outlets: `discontinued_after_date` reports the counts with that caveat rather than a list of offending outlets (Q8). |
| F-53 | `orders.created_at` has one format per source system. | ERP_WEB `dd/mm/yyyy hh:mm`, PARTNER_API ISO with `Z`, SFA_MOBILE `yyyy-mm-dd hh:mm:ss`. | Not used; periods use `order_date`. |
| new | Referential integrity holds. | No orphan orders, lines, deliveries or returns; every return joins to its order line with the same UOM, product and order. | Returns use the line's `case_pack_at_order`. |

## Freight (partner billing API, full ingest 2026-12-05)

Observed after a full walk; reported, not pinned (the brief gives no expected values).

| ID | Finding | Evidence | Handling |
|---|---|---|---|
| new | Invoice statuses. | 41,500 invoices, each once: PAID 24,985 (60.2%), DISPUTED 8,252 (19.9%), PENDING 8,263 (19.9%). | Disputed invoices are included in cost per case (they are what carriers billed) and their amount and share are shown beside it (D-11). |
| F-47 | Carriers billing outside their service regions. | 23,791 of 41,500 invoices (57%) come from a carrier whose service regions do not include the region of the warehouse it shipped from; all 5 carriers do it. | On the data-quality panel for billing review; still counted in cost per case. |
| F-48 | Cold loads billed by carriers without reefer trucks. | 4,896 of 12,389 temperature-controlled loads (40%) were billed by CR-102 or CR-104, which have no reefer capability. | On the data-quality panel for billing review. |
| new | Invoices serviced before the data starts. | 133 invoices have a `service_date` in 29–31 Dec 2024, before the first order (1 Jan 2025). | Outside every period (service date as given), so all-time cost per case counts 41,367 invoices. |
| F-45 | The API filters on invoice date, not service date. | `from`/`to` apply to `invoice_date`; service dates run up to 3 days earlier. | Walk everything, then filter by `service_date`. |
| new | Freight cannot be split by region. | An invoice names a warehouse and route, not the outlet; every warehouse serves every region. | Freight cost per case is national only; a region view is told so. |

Q1 FY27 freight cost per delivered case, disputed invoices included: ₹337.04 base, ₹364.60
all-in for the network, of which disputed invoices are ₹704.0 lakh, 20.1% of the all-in bill; by
warehouse from ₹273.68 / ₹295.86 (WH01 Bhiwandi) to ₹508.02 / ₹549.37 (WH07 Hyderabad), disputed
share 18.0–22.4%. Leaving disputed invoices out would show ₹269.46 / ₹291.45 and hide a fifth of
the bill.
