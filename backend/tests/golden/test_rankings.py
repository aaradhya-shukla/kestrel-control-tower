"""The shared ranking rule (D-07) on routes and warehouses, hand-computed. All orders in June 2026.

    route  warehouse  orders                         fill    ranked?
    R1     W1         2: one 10/10, one no-stock cancel  10/20 = 50%   no (2 orders)
    R2     W1         5 x 7/10                       70%     yes, rank 1
    R3     W2         6 x 9/10                       90%     yes, rank 2
View average: (10 + 35 + 54) / (20 + 50 + 60) = 99/130 = 76.2%.
"""

import pytest

from app.services.analysis_service import run_ranking

ROUTES = {1: (1, [10, None]), 2: (1, [7] * 5), 3: (2, [9] * 6)}  # route: (warehouse, deliveries)


def rows():
    orders, lines = [], []
    for route, (wh, delivered) in ROUTES.items():
        for k, got in enumerate(delivered):
            oid = route * 100 + k
            cancel = got is None
            orders.append(
                {
                    "order_id": oid,
                    "outlet_id": 1,
                    "region_id": 1,
                    "route_id": route,
                    "warehouse_id": wh,
                    "order_date": f"2026-06-{k + 2:02d}",
                    "order_status": "CANCELLED" if cancel else "PARTIAL",
                    "cancelled_reason_code": "CR03_NO_STOCK" if cancel else None,
                }
            )
            lines.append(
                {
                    "order_line_id": oid,
                    "order_id": oid,
                    "product_id": 1,
                    "qty_uom": "CASE",
                    "case_pack_at_order": 12,
                    "ordered_qty": 10,
                    "delivered_qty": 0 if cancel else got,
                }
            )
    return {
        "regions": [{"region_id": 1, "region_name": "West"}],
        "routes": [{"route_id": r, "route_code": f"R{r}"} for r in ROUTES],
        "warehouses": [{"warehouse_id": w, "warehouse_code": f"W{w}", "warehouse_name": "DC"}
                       for w in (1, 2)],
        "outlets": [{"outlet_id": 1, "outlet_code": "OUT00001", "region_id": 1}],
        "products": [{"product_id": 1, "category": "Staples", "is_chilled": 0}],
        "orders": orders,
        "order_lines": lines,
    }  # fmt: skip


@pytest.fixture
def con(built):
    return built(rows())


def test_route_with_too_few_orders_is_not_ranked(con):
    r = run_ranking(con, "lowest_fill_routes")
    assert [(x["rank"], x["label"], x["orders"], x["formatted"]) for x in r["rows"]] == [
        (1, "R2", 5, "70.0%"),
        (2, "R3", 6, "90.0%"),
    ]
    assert r["ranked_among"] == "Ranked among 2 of 3 routes with 5+ orders in this period"
    assert r["view_average"]["formatted"] == "76.2%"
    assert r["message"].startswith("Only 2 routes have 5+ orders in this period")
    assert r["message"].endswith("choose a longer period for a meaningful ranking.")


def test_warehouses_follow_the_same_rule(con):
    r = run_ranking(con, "lowest_fill_warehouses")
    # W1 = R1 + R2: 7 orders, (10 + 35) / 70 = 64.3%; W2 = R3: 6 orders, 90%
    assert [(x["label"], x["orders"], x["formatted"]) for x in r["rows"]] == [
        ("W1 DC", 7, "64.3%"),
        ("W2 DC", 6, "90.0%"),
    ]
    assert r["view_average"]["formatted"] == "76.2%"


def test_nothing_qualifies_is_said_plainly(con):
    r = run_ranking(con, "lowest_fill_routes", params={"min_orders": 7})
    assert r["rows"] == [] and r["qualifying"] == 0
    assert r["message"] == (
        "No route in the national view has 7+ orders in this period (1 Jun 2026 – 30 Jun 2026), "
        "so there is nothing to rank."
    )


def test_one_qualifying_entity_singular(con):
    r = run_ranking(con, "lowest_fill_routes", params={"min_orders": 6})
    assert r["message"].startswith("Only 1 route has 6+ orders")
