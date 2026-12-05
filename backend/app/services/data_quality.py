"""Data-quality findings for the front-page panel, counted from the clean store on every request.

Each finding's SQL returns one row; its first two columns are `count` and `out_of`, and the
summary (which always states the count) is formatted from all named columns. The panel reads as a
briefing: findings are grouped by impact (GROUPS, in panel order), each with what we did about it.
Counts exclude test outlets, so several are slightly below figures computed on raw tables;
docs/data-findings.md records both where they differ.
"""

from dataclasses import dataclass

import duckdb

# Panel sections, in order: (key, label).
GROUPS = [
    ("money", "Money at stake"),
    ("page", "Affects numbers on this page"),
    ("blocked", "Blocks metrics not shown"),
    ("cleaning", "Handled in cleaning"),
]
_ORDER = {key: i for i, (key, _) in enumerate(GROUPS)}
_LABEL = dict(GROUPS)

# Deliveries with what they actually carried (a line with delivered_qty > 0) and route type.
_LOADS = """
    SELECT d.*, r.is_reefer,
        EXISTS (SELECT 1 FROM clean.order_lines l JOIN clean.products p USING (product_id)
                WHERE l.order_id = d.order_id AND l.delivered_qty > 0
                  AND p.category = 'Frozen') AS carries_frozen,
        EXISTS (SELECT 1 FROM clean.order_lines l JOIN clean.products p USING (product_id)
                WHERE l.order_id = d.order_id AND l.delivered_qty > 0
                  AND p.is_chilled = 1) AS carries_chilled
    FROM clean.deliveries d LEFT JOIN clean.routes r USING (route_id)
"""


@dataclass(frozen=True)
class Finding:
    id: str
    title: str
    sql: str
    summary: str
    handling: str
    group: str  # one of GROUPS: where the finding sits in the panel
    empty: str | None = None  # summary when there is nothing to count yet (out_of == 0)


FINDINGS = [
    Finding(
        "F-01",
        "No order line is ever delivered in full",
        """SELECT count(*) FILTER (WHERE delivered_qty >= ordered_qty) AS count,
                  count(*) AS out_of,
                  (SELECT 100 * avg((case_fill >= 0.95 - 1e-9)::INT)
                   FROM marts.service_orders) AS in_full_pct
           FROM clean.order_lines""",
        "{count:,} of {out_of:,} order lines delivered in full; in-full at 95% is "
        "{in_full_pct:.1f}%",
        "OTIF is shown at 80/85/90/95% tolerance instead of one near-zero number. Order status "
        "DELIVERED does not mean delivered in full.",
        group="page",
    ),
    Finding(
        "F-02",
        "Arrival timestamps are unreliable",
        """SELECT count(*) FILTER (WHERE actual_arrival_ts < dispatch_ts) AS count,
                  count(*) AS out_of,
                  count(*) FILTER (WHERE abs(date_diff('minute', planned_arrival_ts,
                      actual_arrival_ts) - delay_minutes) > 5) AS disagree,
                  count(*) FILTER (WHERE (delay_minutes > 120)
                      <> (failure_reason_code IS NOT NULL)) AS delay_code_mismatch
           FROM clean.deliveries""",
        "{count:,} of {out_of:,} trucks 'arrive' before dispatch; {disagree:,} timestamps "
        "disagree with the recorded delay. delay_minutes agrees with the failure codes "
        "({delay_code_mismatch} mismatches)",
        "On-time uses delay_minutes only; timestamps are parsed per vendor for this panel.",
        group="page",
    ),
    Finding(
        "F-08",
        "Closed and deleted outlets keep ordering",
        """SELECT count(*) FILTER (WHERE t.is_closed AND o.order_date > CAST(t.closed_date AS DATE))
                      AS count,
                  count(*) AS out_of,
                  count(*) FILTER (WHERE t.is_deleted) AS deleted_orders,
                  strftime(max(o.order_date) FILTER (WHERE t.is_deleted), '%d %b %Y')
                      AS deleted_last
           FROM clean.orders o JOIN clean.outlets t USING (outlet_id)""",
        "{count:,} of {out_of:,} orders placed after the outlet closed; deleted outlets placed "
        "{deleted_orders:,} orders, the last on {deleted_last}",
        "Kept in totals and flagged (D-03); excluded from the lowest-fill outlet ranking.",
        group="page",
    ),
    Finding(
        "F-09",
        "PARTNER_API orders overstate net value by 8.5%",
        """SELECT count(*) FILTER (WHERE abs(order_value_net_inr - 1.085 * (order_value_gross_inr
                      - discount_amount_inr + tax_amount_inr)) < 1) AS count,
                  count(*) AS out_of,
                  sum(order_value_net_inr - (order_value_gross_inr - discount_amount_inr
                      + tax_amount_inr)) / 1e7 AS excess_cr
           FROM clean.orders WHERE source_system = 'PARTNER_API'""",
        "{count:,} of {out_of:,} PARTNER_API orders have net = 1.085 × (gross − discount + tax); "
        "₹{excess_cr:.2f} cr overstated",
        "No metric uses order net value. This, not gross vs lines, is the defect behind KP-2301.",
        group="money",
    ),
    Finding(
        "F-15",
        "Frozen goods are banded, shipped and stored as chilled",
        f"""SELECT (SELECT count(*) FROM clean.products
                    WHERE category = 'Frozen' AND storage_temp_band = 'CHILLED') AS count,
                   (SELECT count(*) FROM clean.products WHERE category = 'Frozen') AS out_of,
                   (SELECT count(*) FILTER (WHERE max_temp_celsius > -10)
                    FROM ({_LOADS}) WHERE carries_frozen) AS warm_frozen_loads,
                   (SELECT count(*) FROM ({_LOADS}) WHERE carries_frozen) AS frozen_loads,
                   (SELECT avg(i.storage_temp_celsius) FROM clean.inventory_snapshots i
                    JOIN clean.products p USING (product_id)
                    WHERE p.category = 'Frozen') AS frozen_store_c""",
        "{count} of {out_of} frozen SKUs banded CHILLED; {warm_frozen_loads:,} of "
        "{frozen_loads:,} frozen loads peak above −10 °C; frozen stock held at "
        "{frozen_store_c:.1f} °C on average",
        "Frozen counts as chilled for excursions. A real frozen band is a master-data fix.",
        group="page",
    ),
    Finding(
        "F-16",
        "The excursion flag disagrees with the recorded temperature",
        """SELECT count(*) FILTER (WHERE max_temp_celsius > 8
                      AND temperature_excursion_flag = 0) AS count,
                  count(*) AS out_of,
                  count(*) FILTER (WHERE temperature_excursion_flag = 1
                      AND max_temp_celsius < 0) AS flagged_below_zero
           FROM clean.deliveries""",
        "{count:,} of {out_of:,} trips peaked above 8 °C without a flag; "
        "{flagged_below_zero} flagged trips stayed below 0 °C",
        "Excursions per 100 uses the flag as recorded; treat it as indicative, not exact.",
        group="page",
    ),
    Finding(
        "F-17",
        "The excursion rate is about 3% whatever the load",
        f"""SELECT count(*) FILTER (WHERE NOT carries_chilled
                      AND temperature_excursion_flag = 1) AS count,
                  count(*) FILTER (WHERE NOT carries_chilled) AS out_of,
                  100 * avg(temperature_excursion_flag) FILTER (WHERE carries_chilled) AS chilled,
                  100 * avg(temperature_excursion_flag) FILTER (WHERE NOT carries_chilled)
                      AS ambient,
                  100 * avg(temperature_excursion_flag) FILTER (WHERE is_reefer = 1) AS reefer,
                  100 * avg(temperature_excursion_flag) FILTER (WHERE is_reefer = 0)
                      AS non_reefer
           FROM ({_LOADS})""",
        "Chilled {chilled:.2f}%, ambient-only {ambient:.2f}%, reefer {reefer:.2f}%, "
        "non-reefer {non_reefer:.2f}%; {count:,} of {out_of:,} ambient-only trips flagged",
        "Ambient-only flags are not counted. A flat rate across load types suggests the flag "
        "is not measuring cold-chain risk.",
        group="page",
    ),
    Finding(
        "F-21",
        "Credit-note values are implausibly low",
        """SELECT count(*) FILTER (WHERE r.status = 'REJECTED') AS count,
                  count(*) AS out_of,
                  count(*) FILTER (WHERE r.status = 'PENDING') AS pending,
                  sum(r.credit_note_value_inr) / 1e7 AS credited_cr,
                  sum(abs(r.return_qty) * l.unit_price_inr) / 1e7 AS goods_cr
           FROM clean.returns r JOIN clean.order_lines l USING (order_line_id)""",
        "₹{credited_cr:.2f} cr credited against ₹{goods_cr:.2f} cr of returned goods at order "
        "price; {count:,} of {out_of:,} credit notes REJECTED and {pending:,} PENDING",
        "Returns are reported as counts; values carry a caveat (D-10).",
        group="money",
    ),
    Finding(
        "F-37",
        "Order lines carry today's list price",
        """SELECT count(*) FILTER (WHERE EXISTS (
                      SELECT 1 FROM clean.product_price_history h
                      WHERE h.product_id = l.product_id
                        AND CAST(h.effective_from AS DATE) > o.order_date)) AS count,
                  count(*) AS out_of,
                  count(*) FILTER (WHERE abs(l.unit_price_inr - p.list_price_inr
                      * CASE WHEN l.qty_uom = 'CASE' THEN l.case_pack_at_order ELSE 1 END)
                      < 0.01) AS at_today
           FROM clean.order_lines l JOIN clean.orders o USING (order_id)
           JOIN clean.products p USING (product_id)""",
        "{count:,} of {out_of:,} lines were ordered before a later price change; "
        "{at_today:,} lines are priced at today's list price",
        "Historical order values are unreliable; service metrics use quantities only.",
        group="blocked",
    ),
    Finding(
        "F-38",
        "Expiry dates contradict shelf life",
        """SELECT count(*) FILTER (WHERE p.category IN ('Bakery', 'Dairy')
                      AND i.expiry_date::DATE - i.snapshot_date::DATE > p.shelf_life_days)
                      AS count,
                  count(*) FILTER (WHERE p.category IN ('Bakery', 'Dairy')) AS out_of,
                  100 * avg((i.expiry_date::DATE - i.snapshot_date::DATE > p.shelf_life_days)::INT)
                      FILTER (WHERE p.category = 'Bakery') AS bakery,
                  100 * avg((i.expiry_date::DATE - i.snapshot_date::DATE > p.shelf_life_days)::INT)
                      FILTER (WHERE p.category = 'Dairy') AS dairy
           FROM clean.inventory_snapshots i JOIN clean.products p USING (product_id)""",
        "{bakery:.1f}% of Bakery and {dairy:.1f}% of Dairy batches show more days left than "
        "their whole shelf life ({count:,} of {out_of:,})",
        "Near-expiry is not reported until expiry or shelf-life data is fixed.",
        group="blocked",
    ),
    Finding(
        "F-40",
        "The two return sources do not reconcile",
        """SELECT (SELECT count(*) FROM (SELECT order_id FROM clean.deliveries
                   WHERE returned_cases > 0 INTERSECT SELECT order_id FROM clean.returns))
                      AS count,
                  (SELECT count(DISTINCT order_id) FROM clean.returns) AS out_of,
                  (SELECT sum(returned_cases) FROM clean.deliveries) AS delivery_cases,
                  (SELECT sum(return_cases) FROM clean.returns) AS credit_cases""",
        "Deliveries record {delivery_cases:,.0f} returned cases, credit notes "
        "{credit_cases:,.0f} case-equivalents; only {count:,} of {out_of:,} credit-noted orders "
        "appear in both",
        "Returns come from credit notes only; the delivery field is not used.",
        group="blocked",
    ),
    Finding(
        "F-47",
        "Carriers billing outside their service regions",
        """SELECT count(*) FILTER (WHERE NOT list_contains(c.regions, g.region_name)) AS count,
                  count(*) AS out_of,
                  count(DISTINCT i.carrier_id) FILTER (
                      WHERE NOT list_contains(c.regions, g.region_name)) AS carriers
           FROM clean.freight_invoices i
           JOIN clean.carriers c USING (carrier_id)
           JOIN clean.warehouses w ON w.warehouse_id = i.warehouse_id
           JOIN clean.regions g ON g.region_id = w.region_id""",
        "{count:,} of {out_of:,} freight invoices come from a carrier that does not serve the "
        "region of the warehouse it shipped from (carriers involved: {carriers})",
        "Flagged for billing review; the invoices still count in freight cost per case.",
        group="money",
        empty="Freight not loaded yet: counted once invoices are ingested.",
    ),
    Finding(
        "F-48",
        "Temperature-controlled loads billed by carriers without reefer trucks",
        """SELECT count(*) FILTER (WHERE NOT c.reefer_capable) AS count, count(*) AS out_of
           FROM clean.freight_invoices i JOIN clean.carriers c USING (carrier_id)
           WHERE i.temperature_controlled""",
        "{count:,} of {out_of:,} temperature-controlled loads were billed by a carrier with no "
        "reefer capability",
        "Flagged for billing review: either the load was not cold-chain or the carrier could not "
        "have kept it cold.",
        group="money",
        empty="Freight not loaded yet: counted once invoices are ingested.",
    ),
    Finding(
        "F-04",
        "Order quantities booked in mixed units",
        "SELECT count(*) FILTER (WHERE qty_uom = 'EACH'), count(*) FROM clean.order_lines",
        "{count:,} of {out_of:,} lines booked in eaches",
        "Every line is converted to cases and eaches before summing. Adding raw quantities "
        "would overstate fill (88.1% instead of 85.9% on delivered orders).",
        group="cleaning",
    ),
    Finding(
        "F-14",
        "Short-reason codes carry no signal",
        """SELECT count(DISTINCT short_reason_code),
                  count(*) FILTER (WHERE short_reason_code IS NOT NULL) FROM clean.order_lines""",
        "{count} codes, each on about a fifth of {out_of:,} short lines with the same average fill",
        "Not used to explain changes in fill rate.",
        group="cleaning",
    ),
    Finding(
        "KP-2377",
        "Test outlets in production data",
        "SELECT count(*), (SELECT count(*) FROM raw.outlets) FROM raw.outlets "
        "WHERE outlet_code LIKE 'TST%'",
        "{count:,} of {out_of:,} outlets",
        "Excluded everywhere, with all their orders.",
        group="cleaning",
    ),
    Finding(
        "KP-2211",
        "Duplicate outlets sharing a GST number",
        """SELECT count(*) FILTER (WHERE shares_gst_number), count(*),
                  count(*) FILTER (WHERE shares_gst_number AND is_deleted) AS deleted
           FROM clean.outlets""",
        "{count} of {out_of:,} outlets share a GST number with another ({deleted} deleted)",
        "Kept as separate outlets; only the duplicate flag is stored, not the GST number.",
        group="cleaning",
    ),
    Finding(
        "KP-2402",
        "Return quantities with the wrong sign",
        "SELECT count(*) FILTER (WHERE return_qty_was_negative), count(*) FROM clean.returns",
        "{count:,} of {out_of:,} credit-note lines negative",
        "Absolute quantities are used, converted with the line's case pack.",
        group="cleaning",
    ),
    Finding(
        "F-49",
        "Returns against lines that delivered nothing",
        """SELECT count(*) FILTER (WHERE l.delivered_qty = 0), count(*)
           FROM clean.returns r JOIN clean.order_lines l USING (order_line_id)""",
        "{count:,} of {out_of:,} credit-note lines",
        "Return values are shown with a caveat.",
        group="blocked",
    ),
    Finding(
        "F-50",
        "Credit-note approval date never populated",
        "SELECT count(*) FILTER (WHERE approval_date IS NULL), count(*) FROM clean.returns",
        "{count:,} of {out_of:,} credit-note lines without an approval date",
        "Approval timing cannot be reported.",
        group="blocked",
    ),
    Finding(
        "F-51",
        "Warehouses serve every region",
        """SELECT count(*) FILTER (WHERE w.region_id <> o.region_id), count(*)
           FROM clean.orders o JOIN clean.warehouses w USING (warehouse_id)""",
        "{count:,} of {out_of:,} orders shipped from another region's warehouse",
        "Region is the outlet's region; regional views can still filter by any warehouse.",
        group="page",
    ),
    Finding(
        "F-52",
        "Discontinued SKUs ordered after their discontinuation date",
        """SELECT count(*), (SELECT count(*) FROM clean.order_lines)
           FROM clean.order_lines l JOIN clean.orders o USING (order_id)
           JOIN clean.products p USING (product_id)
           WHERE p.discontinued_date IS NOT NULL
             AND o.order_date > CAST(p.discontinued_date AS DATE)""",
        "{count:,} of {out_of:,} order lines",
        "Reported as-is; the product master's dates may be wrong rather than the orders.",
        group="cleaning",
    ),
    Finding(
        "F-07",
        "Same city spelled two ways",
        "SELECT count(*) FILTER (WHERE raw_city <> city), count(*) FROM clean.outlets",
        "{count:,} of {out_of:,} outlets renamed (Bangalore, New Delhi)",
        "Mapped to Bengaluru and Delhi.",
        group="cleaning",
    ),
    Finding(
        "F-53",
        "Order timestamps formatted differently per source system",
        """SELECT count(DISTINCT regexp_replace(created_at, '[0-9]', '9', 'g')),
                  count(DISTINCT source_system) FROM clean.orders""",
        "{count} formats across {out_of} source systems",
        "Order date is used for periods; created_at is not.",
        group="cleaning",
    ),
]


class _Missing:
    """Formats as "n/a" under any format spec (an average over no rows is NULL)."""

    def __format__(self, spec: str) -> str:
        return "n/a"


def findings(con: duckdb.DuckDBPyConnection) -> list[dict]:
    """Every finding, in panel order: by group, then as listed."""
    out = []
    for f in sorted(FINDINGS, key=lambda f: _ORDER[f.group]):
        cur = con.execute(f.sql)
        names = ["count", "out_of"] + [d[0] for d in cur.description[2:]]
        values = dict(zip(names, cur.fetchone(), strict=True))
        shown = {k: _Missing() if v is None else v for k, v in values.items()}
        out.append(
            {
                "id": f.id,
                "title": f.title,
                "group": f.group,
                "group_label": _LABEL[f.group],
                "count": values["count"],
                "out_of": values["out_of"],
                "summary": f.empty
                if f.empty and not values["out_of"]
                else f.summary.format(**shown),
                "handling": f.handling,
            }
        )
    return out
