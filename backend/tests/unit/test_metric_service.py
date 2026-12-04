from datetime import date

import pytest

from app.auth.scope import NATIONAL, resolve_scope
from app.core.errors import InvalidRequest, OutOfScope
from app.services.metric_service import compute_metric

REGIONS = [
    {"region_id": 1, "region_code": "WST", "region_name": "West"},
    {"region_id": 2, "region_code": "STH", "region_name": "South"},
]
WAREHOUSES = [
    {"warehouse_id": 1, "warehouse_code": "WH01", "warehouse_name": "Bhiwandi DC", "region_id": 1},
    {"warehouse_id": 2, "warehouse_code": "WH03", "warehouse_name": "Hoskote DC", "region_id": 2},
]
OUTLETS = [
    {"outlet_id": 1, "outlet_code": "OUT00001", "outlet_name": "W", "region_id": 1},
    {"outlet_id": 2, "outlet_code": "OUT00002", "outlet_name": "S", "region_id": 2},
]
PRODUCTS = [
    {"product_id": 1, "category": "Staples", "is_chilled": 0},
    {"product_id": 2, "category": "Dairy", "is_chilled": 1},
]


def order(oid, outlet, warehouse, status="DELIVERED", reason=None, day="2026-06-22"):
    region = outlet  # outlet 1 is West, outlet 2 is South
    return {"order_id": oid, "outlet_id": outlet, "region_id": region, "warehouse_id": warehouse,
            "route_id": warehouse, "channel": "GT", "order_date": day, "order_status": status,
            "cancelled_reason_code": reason}  # fmt: skip


def line(oid, ordered, delivered, product=1):
    return {"order_line_id": oid * 10 + product, "order_id": oid, "product_id": product,
            "qty_uom": "CASE", "case_pack_at_order": 12, "ordered_qty": ordered,
            "delivered_qty": delivered}  # fmt: skip


def delivery(oid, warehouse, delay=0, flag=0, dispatch="2026-06-22 06:00:00"):
    return {"delivery_id": oid, "order_id": oid, "warehouse_id": warehouse, "route_id": warehouse,
            "telematics_vendor": "TELEMATICS_A", "dispatch_datetime": dispatch,
            "delay_minutes": delay, "temperature_excursion_flag": flag}  # fmt: skip


BASE = {
    "regions": REGIONS,
    "warehouses": WAREHOUSES,
    "routes": [{"route_id": 1, "route_code": "RT0001"}, {"route_id": 2, "route_code": "RT0002"}],
    "outlets": OUTLETS,
    "products": PRODUCTS,
}

# West outlet served from the South warehouse and vice versa: warehouses serve every region.
ROWS = {
    **BASE,
    "orders": [order(1, 1, 2), order(2, 2, 1), order(3, 2, 2)],
    "order_lines": [line(1, 10, 8), line(2, 10, 10), line(3, 10, 5)],
    "deliveries": [delivery(1, 2), delivery(2, 1), delivery(3, 2)],
}


@pytest.fixture
def con(built):
    return built(ROWS)


# --- scope (D-28): refused, never rewritten ---


def test_scope_limits_every_number_to_its_region(con):
    south = resolve_scope(con, "south")
    assert compute_metric(con, "fill_rate_cases", scope=south).total.value == 15 / 20
    assert compute_metric(con, "fill_rate_cases", scope=NATIONAL).total.value == 23 / 30


@pytest.mark.parametrize("filters", [{"region": "West"}, {"region": 1}, {"outlet": "OUT00001"}])
def test_out_of_scope_region_or_outlet_refused(con, filters):
    south = resolve_scope(con, "STH")
    with pytest.raises(OutOfScope, match="^out of scope: this view is limited to South$"):
        compute_metric(con, "fill_rate_cases", scope=south, filters=filters)


def test_in_scope_region_and_outlet_filters_allowed(con):
    south = resolve_scope(con, "South")
    assert (
        compute_metric(con, "fill_rate_cases", scope=south, filters={"region": "South"}).total.value
        == 15 / 20
    )
    assert (
        compute_metric(
            con, "fill_rate_cases", scope=south, filters={"outlet": "OUT00002"}
        ).total.value
        == 15 / 20
    )


def test_other_region_warehouse_filter_narrows_to_scoped_orders(con):
    # WH01 is a West warehouse but serves South order 2 (10/10); West's orders never leak in
    south = resolve_scope(con, "South")
    r = compute_metric(con, "fill_rate_cases", scope=south, filters={"warehouse": "WH01"})
    assert (r.total.numerator, r.total.denominator, r.total.count) == (10, 10, 1)
    r = compute_metric(con, "on_time_rate", scope=south, filters={"route": "RT0002"})
    assert r.total.count == 1  # order 3 only; West order 1 on the same route is excluded


def test_unknown_region_rejected_with_known_list(con):
    with pytest.raises(
        InvalidRequest, match="unknown region 'Antarctica'; known regions: South, West"
    ):
        resolve_scope(con, "Antarctica")


# --- order set (D-03) ---


def test_no_stock_cancel_counts_zero_and_others_excluded(built):
    con = built({
        **BASE,
        "orders": [order(1, 1, 1), order(2, 1, 1, "CANCELLED", "CR03_NO_STOCK"),
                   order(3, 1, 1, "CANCELLED", "CR01_CREDIT"), order(4, 1, 1, "OPEN")],
        "order_lines": [line(1, 10, 10), line(2, 10, 10), line(3, 10, 0), line(4, 10, 0)],
        "deliveries": [delivery(1, 1)],
    })  # fmt: skip
    fill = compute_metric(con, "fill_rate_cases").total
    assert (fill.numerator, fill.denominator, fill.count) == (10, 20, 2)
    assert compute_metric(con, "in_full_rate").total.value == 0.5
    assert compute_metric(con, "otif_rate").total.value == 0.5
    statuses = compute_metric(con, "fill_rate_cases", breakdown="order_status").rows
    assert [(r.key, r.count, r.formatted) for r in statuses] == [
        ("CANCELLED", 1, "0.0%"),
        ("DELIVERED", 1, "100.0%"),
    ]


# --- excursions: chilled deliveries only, top and bottom ---


def test_excursions_count_only_chilled_deliveries(built):
    con = built({
        **BASE,
        "orders": [order(1, 1, 1), order(2, 1, 1), order(3, 1, 1)],
        "order_lines": [line(1, 1, 1, product=2), line(2, 1, 1, product=2), line(3, 1, 1)],
        "deliveries": [delivery(1, 1, flag=1), delivery(2, 1), delivery(3, 1, flag=1)],
    })  # fmt: skip
    t = compute_metric(con, "excursions_per_100_chilled").total
    assert (t.numerator, t.denominator, t.value, t.formatted) == (1, 2, 50.0, "50.00")


# --- date bases and the as-of cutoff ---


def test_dispatch_after_as_of_counts_in_otif_not_on_time(built):
    con = built({
        **BASE,
        "orders": [order(1, 1, 1, day="2026-06-30")],
        "order_lines": [line(1, 10, 10)],
        "deliveries": [delivery(1, 1, dispatch="2026-07-01 06:00:00")],
    })  # fmt: skip
    assert compute_metric(con, "otif_rate").total.denominator == 1
    assert compute_metric(con, "on_time_rate").total.denominator is None
    assert compute_metric(con, "on_time_rate").total.formatted == "n/a"


def test_period_and_week_breakdown(built):
    con = built({
        **BASE,
        "orders": [order(1, 1, 1, day="2026-06-15"), order(2, 1, 1, day="2026-06-22")],
        "order_lines": [line(1, 10, 10), line(2, 10, 5)],
    })  # fmt: skip
    assert compute_metric(con, "fill_rate_cases", period="last_week").total.value == 0.5
    weeks = compute_metric(con, "fill_rate_cases", breakdown="week").rows
    assert [(r.key, r.value) for r in weeks] == [(date(2026, 6, 15), 1.0), (date(2026, 6, 22), 0.5)]


# --- validation ---


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"name": "profit"}, "unknown metric 'profit'"),
        ({"name": "on_time_rate", "breakdown": "category"}, "cannot be broken down by 'category'"),
        ({"name": "on_time_rate", "filters": {"category": "Dairy"}}, "cannot be filtered by"),
        ({"name": "otif_rate", "params": {"tolerance": 1.5}}, "tolerance must be between"),
        ({"name": "fill_rate_cases", "params": {"tolerance": 0.9}}, "does not take"),
        ({"name": "fill_rate_cases", "filters": {"outlet": "TST00001"}}, "unknown outlet"),
        ({"name": "fill_rate_cases", "period": "Q2 FY27"}, "after the as-of date"),
    ],
)
def test_invalid_requests_rejected(con, kwargs, message):
    name = kwargs.pop("name")
    with pytest.raises(InvalidRequest, match=message):
        compute_metric(con, name, **kwargs)


def test_result_carries_as_of_and_freshness(con):
    d = compute_metric(con, "fill_rate_cases", breakdown="region").to_dict()
    assert d["as_of"] == "2026-06-30"
    assert d["data_built_at"]
    assert d["definition"].startswith("Headline fill rate")
    assert [r["label"] for r in d["rows"]] == ["West", "South"]
