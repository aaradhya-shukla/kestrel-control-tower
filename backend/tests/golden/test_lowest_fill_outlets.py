"""Hand-computed ranking for lowest_fill_outlets (D-07), all orders in June 2026.

outlet  status   orders  cases        fill   expected
O1      active   5       5 x 6/10     60%    rank 2
O2      active   5       5 x 5/10     50%    rank 1
O3      CLOSED   5       5 x 1/10     10%    excluded (closed)
O4      deleted  5       5 x 2/10     20%    excluded (deleted)
O5      active   4       4 x 0/10      0%    excluded (4 orders < 5)
O6      active   6       6 x 8/10     80%    rank 3
O7      South    5       5 x 3/10     30%    only in the South view
"""

import pytest

from app.auth.scope import resolve_scope
from app.core.errors import InvalidRequest
from app.services.analysis_service import run_ranking

OUTLETS = {  # outlet_id: (code, region, status, is_deleted, n_orders, delivered per 10)
    1: ("OUT00001", 1, "ACTIVE", 0, 5, 6),
    2: ("OUT00002", 1, "ACTIVE", 0, 5, 5),
    3: ("OUT00003", 1, "CLOSED", 0, 5, 1),
    4: ("OUT00004", 1, "DELETED", 1, 5, 2),
    5: ("OUT00005", 1, "ACTIVE", 0, 4, 0),
    6: ("OUT00006", 1, "ACTIVE", 0, 6, 8),
    7: ("OUT00007", 2, "ACTIVE", 0, 5, 3),
}


def rows():
    orders, lines, outlets = [], [], []
    for oid, (code, region, status, deleted, n, got) in OUTLETS.items():
        outlets.append(
            {
                "outlet_id": oid,
                "outlet_code": code,
                "outlet_name": code,
                "region_id": region,
                "status": status,
                "is_deleted": deleted,
            }
        )
        for k in range(n):
            order_id = oid * 100 + k
            orders.append(
                {
                    "order_id": order_id,
                    "outlet_id": oid,
                    "region_id": region,
                    "order_date": f"2026-06-{k + 2:02d}",
                    "order_status": "PARTIAL",
                }
            )
            lines.append(
                {
                    "order_line_id": order_id,
                    "order_id": order_id,
                    "product_id": 1,
                    "qty_uom": "CASE",
                    "case_pack_at_order": 12,
                    "ordered_qty": 10,
                    "delivered_qty": got,
                }
            )
    return {
        "regions": [{"region_id": 1, "region_name": "West"},
                    {"region_id": 2, "region_name": "South"}],
        "outlets": outlets,
        "products": [{"product_id": 1, "category": "Staples", "is_chilled": 0}],
        "orders": orders,
        "order_lines": lines,
    }  # fmt: skip


def lowest_fill_outlets(con, **kwargs):
    return run_ranking(con, "lowest_fill_outlets", **kwargs)


@pytest.fixture
def con(built):
    return built(rows())


def test_ranking_excludes_closed_deleted_and_small_outlets(con):
    west = resolve_scope(con, "West")
    r = lowest_fill_outlets(con, scope=west)
    assert [(x["rank"], x["outlet_code"], x["orders"], x["formatted"], x["cases_short"])
            for x in r["rows"]] == [
        (1, "OUT00002", 5, "50.0%", 25),
        (2, "OUT00001", 5, "60.0%", 20),
        (3, "OUT00006", 6, "80.0%", 12),
    ]  # fmt: skip
    assert (r["qualifying"], r["considered"]) == (3, 4)  # O5 has too few orders
    assert r["excluded"] == {"closed_or_deleted": 2}
    assert r["ranked_among"] == "Ranked among 3 of 4 outlets with 5+ orders in this period"
    assert r["period"]["label"] == "June 2026"
    assert "sample size" in r["note"]
    assert r["message"].startswith("Only 3 outlets have 5+ orders in this period")
    assert r["view_average"]["label"] == "West average"


def test_national_view_includes_other_regions(con):
    r = lowest_fill_outlets(con, params={"n": 2})
    assert [x["outlet_code"] for x in r["rows"]] == ["OUT00007", "OUT00002"]
    assert r["params"] == {"n": 2, "min_orders": 5}


def test_min_orders_is_a_parameter(con):
    r = lowest_fill_outlets(con, params={"min_orders": 4})
    assert r["rows"][0]["outlet_code"] == "OUT00005"  # 4 orders, 0% fill


def test_bad_parameters_rejected(con):
    with pytest.raises(InvalidRequest, match="n must be between"):
        lowest_fill_outlets(con, params={"n": 0})
