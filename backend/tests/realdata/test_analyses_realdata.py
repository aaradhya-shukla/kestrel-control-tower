"""lowest_fill_outlets on the real data, checked against an independent query on clean tables
(not the marts) and pinned for June 2026."""

from app.auth.scope import resolve_scope
from app.services.analysis_service import lowest_fill_outlets

INDEPENDENT = """
    WITH lines AS (
        SELECT o.outlet_id, o.order_id, l.ordered_cases,
               CASE WHEN o.order_status = 'CANCELLED' THEN 0 ELSE l.delivered_cases END AS got
        FROM clean.orders o JOIN clean.order_lines l USING (order_id)
        WHERE o.order_date BETWEEN '2026-06-01' AND '2026-06-30'
          AND (o.order_status IN ('DELIVERED', 'PARTIAL')
               OR o.cancelled_reason_code = 'CR03_NO_STOCK')
    )
    SELECT t.outlet_code, count(DISTINCT order_id) AS orders, sum(got) / sum(ordered_cases) AS fill
    FROM lines JOIN clean.outlets t USING (outlet_id)
    WHERE t.status = 'ACTIVE'
    GROUP BY t.outlet_code HAVING count(DISTINCT order_id) >= 5
    ORDER BY fill, t.outlet_code
"""


def test_matches_an_independent_query(db):
    expected = db.execute(INDEPENDENT).fetchall()
    r = lowest_fill_outlets(db, period="last_month", params={"n": 50})
    assert r["eligible_outlets"] == len(expected) == 459
    got = [(x["outlet_code"], x["orders"]) for x in r["rows"]]
    assert got == [(code, orders) for code, orders, _ in expected[:50]]


def test_june_2026_worst_five_pinned(db):
    r = lowest_fill_outlets(db)
    assert [(x["outlet_code"], x["orders"], x["formatted"]) for x in r["rows"]] == [
        ("OUT00565", 5, "41.5%"),
        ("OUT00272", 6, "52.3%"),
        ("OUT00102", 6, "56.5%"),
        ("OUT00599", 5, "62.9%"),
        ("OUT00537", 8, "63.0%"),
    ]
    assert r["excluded_outlets"] == {"closed_or_deleted": 96, "below_min_orders": 165}


def test_west_view_only_west_outlets(db):
    r = lowest_fill_outlets(db, scope=resolve_scope(db, "West"))
    codes = [x["outlet_code"] for x in r["rows"]]
    regions = db.execute(
        "SELECT DISTINCT region_id FROM clean.outlets WHERE outlet_code IN (SELECT unnest(?))",
        [codes],
    ).fetchall()
    assert regions == [(1,)] and r["eligible_outlets"] == 85
