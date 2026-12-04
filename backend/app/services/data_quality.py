"""Data-quality findings for the front-page panel, counted from the built store on every request.

Each finding's SQL returns (count, out_of). The wording says what is wrong and how the metrics
handle it; docs/data-findings.md has the full evidence.
"""

from dataclasses import dataclass

import duckdb


@dataclass(frozen=True)
class Finding:
    id: str
    title: str
    sql: str
    summary: str  # formatted with count and out_of
    handling: str


FINDINGS = [
    Finding(
        "F-02",
        "Arrival timestamps disagree with the recorded delay",
        """SELECT count(*) FILTER (WHERE abs(date_diff('minute', planned_arrival_ts,
                   actual_arrival_ts) - delay_minutes) > 5), count(*)
           FROM clean.deliveries""",
        "{count:,} of {out_of:,} deliveries off by more than 5 minutes",
        "On-time uses delay_minutes only. The two telematics vendors also use different "
        "timestamp formats.",
    ),
    Finding(
        "F-02",
        "Deliveries that 'arrive' before they were dispatched",
        "SELECT count(*) FILTER (WHERE actual_arrival_ts < dispatch_ts), count(*) "
        "FROM clean.deliveries",
        "{count:,} of {out_of:,} deliveries",
        "Further evidence the arrival timestamps cannot be used for on-time.",
    ),
    Finding(
        "new",
        "No order is ever delivered in full, whatever its status",
        "SELECT count(*) FILTER (WHERE case_fill >= 1), count(*) FROM marts.service_orders",
        "{count:,} of {out_of:,} orders at 100% case fill",
        "Strict in-full is near zero, so OTIF is shown at 80/85/90/95% tolerance.",
    ),
    Finding(
        "F-04",
        "Order quantities booked in mixed units",
        "SELECT count(*) FILTER (WHERE qty_uom = 'EACH'), count(*) FROM clean.order_lines",
        "{count:,} of {out_of:,} lines booked in eaches",
        "Every line is converted to cases and eaches before summing. Adding raw quantities "
        "would overstate fill (88.1% instead of 85.9% on delivered orders).",
    ),
    Finding(
        "F-14",
        "Short-reason codes carry no signal",
        """SELECT count(DISTINCT short_reason_code), count(*) FILTER (WHERE short_reason_code
                   IS NOT NULL) FROM clean.order_lines""",
        "{count} codes, each on about a fifth of {out_of:,} short lines with the same average fill",
        "Not used to explain changes in fill rate.",
    ),
    Finding(
        "KP-2377",
        "Test outlets in production data",
        "SELECT count(*), (SELECT count(*) FROM raw.outlets) FROM raw.outlets "
        "WHERE outlet_code LIKE 'TST%'",
        "{count:,} of {out_of:,} outlets",
        "Excluded everywhere, with all their orders.",
    ),
    Finding(
        "new",
        "Closed outlets still ordering after their closing date",
        """SELECT count(*), (SELECT count(*) FROM clean.orders)
           FROM clean.orders o JOIN clean.outlets t USING (outlet_id)
           WHERE t.is_closed AND o.order_date > CAST(t.closed_date AS DATE)""",
        "{count:,} of {out_of:,} orders",
        "Kept in totals and flagged; excluded from the lowest-fill outlet ranking.",
    ),
    Finding(
        "new",
        "Deleted outlets with orders",
        """SELECT count(*), (SELECT count(*) FROM clean.orders)
           FROM clean.orders o JOIN clean.outlets t USING (outlet_id) WHERE t.is_deleted""",
        "{count:,} of {out_of:,} orders",
        "Kept in totals and flagged (direct SQL ignores the soft-delete flag).",
    ),
    Finding(
        "KP-2402",
        "Return quantities with the wrong sign",
        "SELECT count(*) FILTER (WHERE return_qty_was_negative), count(*) FROM clean.returns",
        "{count:,} of {out_of:,} credit-note lines negative",
        "Absolute quantities are used, converted with the line's case pack.",
    ),
    Finding(
        "new",
        "Returns against lines that delivered nothing",
        """SELECT count(*) FILTER (WHERE l.delivered_qty = 0), count(*)
           FROM clean.returns r JOIN clean.order_lines l USING (order_line_id)""",
        "{count:,} of {out_of:,} credit-note lines",
        "Return values are shown with a caveat.",
    ),
    Finding(
        "new",
        "Credit-note approval date never populated",
        "SELECT count(*) FILTER (WHERE approval_date IS NULL), count(*) FROM clean.returns",
        "{count:,} of {out_of:,} credit-note lines without an approval date",
        "Approval timing cannot be reported.",
    ),
    Finding(
        "new",
        "Excursion flags on deliveries carrying no chilled SKU",
        """SELECT count(*) FILTER (WHERE temperature_excursion_flag = 1), count(*)
           FROM marts.service_deliveries WHERE NOT carries_chilled""",
        "{count:,} of {out_of:,} ambient-only deliveries flagged",
        "Not counted: excursions per 100 uses chilled deliveries only.",
    ),
    Finding(
        "new",
        "Warehouses serve every region",
        """SELECT count(*) FILTER (WHERE w.region_id <> o.region_id), count(*)
           FROM clean.orders o JOIN clean.warehouses w USING (warehouse_id)""",
        "{count:,} of {out_of:,} orders shipped from another region's warehouse",
        "Region is the outlet's region; regional views can still filter by any warehouse.",
    ),
    Finding(
        "new",
        "Discontinued SKUs ordered after their discontinuation date",
        """SELECT count(*), (SELECT count(*) FROM clean.order_lines)
           FROM clean.order_lines l JOIN clean.orders o USING (order_id)
           JOIN clean.products p USING (product_id)
           WHERE p.discontinued_date IS NOT NULL
             AND o.order_date > CAST(p.discontinued_date AS DATE)""",
        "{count:,} of {out_of:,} order lines",
        "Reported as-is; the product master's dates may be wrong rather than the orders.",
    ),
    Finding(
        "F-07",
        "Same city spelled two ways",
        "SELECT count(*) FILTER (WHERE raw_city <> city), count(*) FROM clean.outlets",
        "{count:,} of {out_of:,} outlets renamed (Bangalore, New Delhi)",
        "Mapped to Bengaluru and Delhi.",
    ),
    Finding(
        "new",
        "Order timestamps formatted differently per source system",
        """SELECT count(DISTINCT regexp_replace(created_at, '[0-9]', '9', 'g')),
                  count(DISTINCT source_system) FROM clean.orders""",
        "{count} formats across {out_of} source systems",
        "Order date is used for periods; created_at is not.",
    ),
]


def findings(con: duckdb.DuckDBPyConnection) -> list[dict]:
    out = []
    for f in FINDINGS:
        count, out_of = con.execute(f.sql).fetchone()
        out.append(
            {
                "id": f.id,
                "title": f.title,
                "count": count,
                "out_of": out_of,
                "summary": f.summary.format(count=count, out_of=out_of),
                "handling": f.handling,
            }
        )
    return out
