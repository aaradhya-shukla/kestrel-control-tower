"""lowest_fill_outlets on the real data, checked against an independent query on clean tables
(not the marts) and pinned for June 2026."""

import pytest

from app.auth.scope import resolve_scope
from app.services.analysis_service import run_ranking


@pytest.fixture(scope="module")
def west(db):
    return resolve_scope(db, "West")


def lowest_fill_outlets(db, **kwargs):
    return run_ranking(db, "lowest_fill_outlets", **kwargs)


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
    assert r["qualifying"] == len(expected) == 459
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
    assert r["excluded"] == {"closed_or_deleted": 96}
    assert r["considered"] == 459 + 165  # outlets with any order; 165 have fewer than 5


def test_west_view_only_west_outlets(db):
    r = lowest_fill_outlets(db, scope=resolve_scope(db, "West"))
    codes = [x["outlet_code"] for x in r["rows"]]
    regions = db.execute(
        "SELECT DISTINCT region_id FROM clean.outlets WHERE outlet_code IN (SELECT unnest(?))",
        [codes],
    ).fetchall()
    assert regions == [(1,)] and r["qualifying"] == 85


# --- the shared ranking rule on West (D-07) ---


def test_west_last_week_route_with_two_orders_is_not_ranked(db, west):
    r = run_ranking(db, "lowest_fill_routes", scope=west, period="last_week", params={"n": 50})
    labels = [x["label"] for x in r["rows"]]
    assert "RT0052" not in labels  # 2 orders, one a no-stock cancellation: 13.6%
    assert all(x["orders"] >= 5 for x in r["rows"])
    assert r["ranked_among"] == "Ranked among 12 of 67 routes with 5+ orders in this period"
    assert r["view_average"]["formatted"] == "81.9%"


def test_west_last_week_only_three_outlets_qualify(db, west):
    r = lowest_fill_outlets(db, scope=west, period="last_week")
    assert r["qualifying"] == 3
    assert r["rows"][0]["outlet_code"] == "OUT00268"  # Royal Mart 84.2%, above West's 81.9%
    assert "choose a longer period for a meaningful ranking" in r["message"]


def test_west_last_month_outlets(db, west):
    r = lowest_fill_outlets(db, scope=west, period="last_month")
    assert r["qualifying"] == 85 and r["message"] is None
    top = r["rows"][0]
    assert (top["outlet_code"], top["outlet_name"], top["formatted"]) == (
        "OUT00272",
        "Sri Stores",
        "52.3%",
    )


def test_warehouse_and_route_lists_match_the_metric_breakdown(db, west):
    from app.services.metric_service import compute_metric

    for name, by in (("lowest_fill_warehouses", "warehouse"), ("lowest_fill_routes", "route")):
        r = run_ranking(db, name, scope=west, period="last_month", params={"n": 50})
        metric = {
            x.label: x.formatted
            for x in compute_metric(
                db, "fill_rate_cases", scope=west, period="last_month", breakdown=by
            ).rows
        }
        assert all(metric[x["label"]] == x["formatted"] for x in r["rows"])
