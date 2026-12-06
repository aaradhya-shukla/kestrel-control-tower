"""explain_change (D-24) on a hand-built series. One outlet in West, 10 orders a week, one line of
10 cases each (CASE units, so cases = quantities).

    weeks 27 Apr – 15 Jun (8 weeks): fill alternates 91%, 89%   (15 Jun week: 89%)
    week 22 Jun: 2 no-stock cancellations + 8 orders at 9/10   -> 72/100 = 72%
Change: 72 - 89 = -17 pts. Weekly values 91,89,91,89,91,89,91,89,72: mean 88,
sample SD = sqrt(296 / 8) = 6.08, noise floor = 12.17 pts, so the change is meaningful.
"""

from datetime import date, timedelta

import pytest

from app.auth.scope import resolve_scope
from app.core.errors import InvalidRequest
from app.services.explain_service import explain_change

FIRST = date(2026, 4, 27)


def week_orders(week: int, delivered: list[int | None], places: list[tuple[int, int]]):
    """delivered: cases per order (None = no-stock cancellation); places: (warehouse, route)."""
    monday = FIRST + timedelta(weeks=week)
    orders, lines = [], []
    for k, (got, (wh, route)) in enumerate(zip(delivered, places, strict=True)):
        oid = week * 100 + k
        cancel = got is None
        orders.append(
            {
                "order_id": oid,
                "outlet_id": 1,
                "region_id": 1,
                "warehouse_id": wh,
                "route_id": route,
                "order_date": monday.isoformat(),
                "order_status": "CANCELLED" if cancel else "PARTIAL",
                "cancelled_reason_code": "CR03_NO_STOCK" if cancel else None,
            }
        )
        lines.append(
            {
                "order_line_id": oid,
                "order_id": oid,
                "product_id": 1 + k % 3,
                "qty_uom": "CASE",
                "case_pack_at_order": 12,
                "ordered_qty": 10,
                "delivered_qty": 0 if cancel else got,
            }
        )
    return orders, lines


def series(cancel_places: list[tuple[int, int]]):
    orders, lines = [], []
    for week in range(8):  # 91% then 89%, alternating
        got = [9] * 9 + [10 if week % 2 == 0 else 8]
        o, line = week_orders(week, got, [(3, 3)] * 10)
        orders += o
        lines += line
    o, line = week_orders(8, [None, None] + [9] * 8, cancel_places + [(3, 3)] * 8)
    return {
        "regions": [{"region_id": 1, "region_name": "West"}],
        "warehouses": [{"warehouse_id": w, "warehouse_code": f"W{w}", "warehouse_name": "DC"}
                       for w in (1, 2, 3)],
        "routes": [{"route_id": r, "route_code": f"R{r}"} for r in (1, 2, 3)],
        "outlets": [{"outlet_id": 1, "outlet_code": "OUT00001", "region_id": 1}],
        "products": [{"product_id": p, "sku_code": f"SKU{p}", "category": "Staples",
                      "is_chilled": 0} for p in (1, 2, 3)],
        "orders": orders + o,
        "order_lines": lines + line,
    }  # fmt: skip


@pytest.fixture
def spread(built):
    con = built(series([(1, 1), (2, 2)]))  # the two cancellations in different places
    return con, resolve_scope(con, "West")


def test_change_noise_floor_and_verdict(spread):
    con, west = spread
    r = explain_change(con, "fill_rate_cases", scope=west, period="last_week")
    assert (r["before"]["formatted"], r["now"]["formatted"]) == ("89.0%", "72.0%")
    assert r["change"]["value"] == pytest.approx(-17.0)
    assert r["noise_floor"]["weeks"] == 9
    assert r["noise_floor"]["value"] == pytest.approx(2 * (296 / 8) ** 0.5)
    assert r["meaningful"] is True
    assert r["verdict"] == "Beyond normal variation (±12.2 pts)."
    assert r["headline"] == r["summary"][0]
    assert r["headline"].endswith("→ 72.0% (22 Jun 2026 – 28 Jun 2026), −17.0 pts.")


def test_decomposition_lists_each_dimension_in_order_with_its_drivers(spread):
    con, west = spread
    r = explain_change(con, "fill_rate_cases", scope=west, period="last_week")
    assert [(d["dimension"], d["label"]) for d in r["decomposition"]] == [
        ("order_status", "Order status"), ("warehouse", "Warehouse"), ("route", "Route")
    ]  # fmt: skip
    for d in r["decomposition"]:
        assert d["drivers"] == r["drivers"][d["dimension"]]
        assert all(e["formatted"].endswith(" pts") for e in d["drivers"])


def test_contributions_add_up_exactly_to_the_change(spread):
    con, west = spread
    r = explain_change(con, "fill_rate_cases", scope=west, period="last_week")
    status = {e["label"]: e["contribution_pts"] for e in r["drivers"]["order_status"]}
    # cancelled: (0 - 0.89 * 20) / 100 - 0 = -17.8 pts; partial: (72 - 0.89 * 80) / 100 - 0 = +0.8
    assert status == {"CANCELLED": pytest.approx(-17.8)}
    assert r["no_stock_cancellations"]["now"] == 2 and r["no_stock_cancellations"]["before"] == 0


def test_spread_is_said_explicitly(spread):
    con, west = spread
    r = explain_change(con, "fill_rate_cases", scope=west, period="last_week")
    ns = r["no_stock_cancellations"]
    assert ns["concentrated"] is False
    assert ns["text"] == (
        "The 2 no-stock cancellations are spread, with no clear concentration: they span "
        "2 warehouses (W1 1, W2 1) and 2 routes, and no SKU appears on more than 1 of them."
    )
    assert ns["text"] in r["summary"]


def test_concentrated_when_one_warehouse_holds_most(built):
    con = built(series([(1, 1), (1, 2)]))  # both cancellations at W1
    r = explain_change(con, "fill_rate_cases", scope=resolve_scope(con, "West"), period="last_week")
    ns = r["no_stock_cancellations"]
    assert ns["concentrated"] is True
    assert ns["text"] == "The 2 no-stock cancellations are concentrated: warehouse W1 (2 of 2)."


def test_below_the_floor_is_no_meaningful_change(spread):
    con, west = spread
    r = explain_change(con, "fill_rate_cases", scope=west, period="week:2026-06-15")
    assert r["change"]["value"] == pytest.approx(-2.0)  # 91% -> 89%
    assert r["meaningful"] is False and r["drivers"] == {} and r["decomposition"] == []
    assert r["verdict"] == "Within normal variation (±12.2 pts): no change to explain."
    assert r["summary"][-1] == (
        "No meaningful change: the movement is within normal week-to-week variation."
    )


def test_never_decomposes_by_short_reason_code(spread):
    con, west = spread
    r = explain_change(con, "fill_rate_cases", scope=west, period="last_week")
    assert set(r["drivers"]) == {"order_status", "warehouse", "route"}


def test_needs_a_previous_period(spread):
    con, west = spread
    with pytest.raises(InvalidRequest):
        explain_change(con, "fill_rate_cases", scope=west, period="all_time")
