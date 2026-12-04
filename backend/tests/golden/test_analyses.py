"""Hand-computed fixtures for the governed analyses (D-23). All dates in June 2026 unless noted."""

import pytest

from app.auth.scope import resolve_scope
from app.services.analysis_service import run_analysis

REGIONS = [{"region_id": 1, "region_name": "West"}, {"region_id": 2, "region_name": "South"}]
OUTLETS = [{"outlet_id": i, "outlet_code": f"OUT0000{i}", "outlet_name": f"O{i}", "region_id": i}
           for i in (1, 2)]  # fmt: skip
PRODUCTS = [
    {"product_id": 1, "sku_code": "SKU1", "category": "Dairy", "is_chilled": 1},
    {"product_id": 2, "sku_code": "SKU2", "category": "Staples", "is_chilled": 0},
    {"product_id": 3, "sku_code": "SKU3", "category": "Snacks", "is_chilled": 0,
     "discontinued_date": "2026-03-01", "status": "DISCONTINUED"},
]  # fmt: skip


def order(oid, region, day, product=2, ordered=10, delivered=10, delay=0, flag=0, route=1,
          status="PARTIAL", dispatch=None):  # fmt: skip
    return (
        {"order_id": oid, "outlet_id": region, "region_id": region, "route_id": route,
         "order_date": day, "order_status": status},
        {"order_line_id": oid, "order_id": oid, "product_id": product, "qty_uom": "CASE",
         "case_pack_at_order": 12, "ordered_qty": ordered, "delivered_qty": delivered},
        {"delivery_id": oid, "order_id": oid, "route_id": route,
         "telematics_vendor": "TELEMATICS_A", "dispatch_datetime": f"{dispatch or day} 06:00:00",
         "delay_minutes": delay, "temperature_excursion_flag": flag},
    )  # fmt: skip


def store(built, specs, returns=()):
    orders, lines, deliveries = zip(*specs, strict=True) if specs else ((), (), ())
    return built({
        "regions": REGIONS, "outlets": OUTLETS, "products": PRODUCTS,
        "routes": [{"route_id": r, "route_code": f"R{r}"} for r in (1, 2, 3)],
        "orders": list(orders), "order_lines": list(lines), "deliveries": list(deliveries),
        "returns_credit_notes": list(returns),
    })  # fmt: skip


# --- otif_by_region (breakdown with the tolerance table) ---


def test_otif_by_region_with_sensitivity(built):
    # West: 10/10 on time, 9/10 on time, 8/10 on time -> OTIF 1/3 at 95%, 2/3 at 90%, 3/3 at 80%
    # South: 10/10 three hours late -> 0 at every tolerance
    con = store(built, [
        order(1, 1, "2026-04-10"), order(2, 1, "2026-05-10", delivered=9),
        order(3, 1, "2026-06-10", delivered=8), order(4, 2, "2026-06-10", delay=180),
    ])  # fmt: skip
    r = run_analysis(con, "otif_by_region")
    assert r["period"]["label"] == "Q1 FY27"
    rows = {x["label"]: x for x in r["rows"]}
    assert rows["West"]["formatted"] == "33.3%" and rows["West"]["count"] == 3
    assert rows["West"]["sensitivity"] == {"0.80": "100.0%", "0.85": "66.7%", "0.90": "66.7%",
                                           "0.95": "33.3%"}  # fmt: skip
    assert rows["South"]["sensitivity"]["0.80"] == "0.0%"


# --- excursions_by_month (breakdown, indicative) ---


def test_excursions_by_month(built):
    # May: 2 chilled deliveries, 1 flagged -> 50.00; June: 4 chilled, 1 flagged -> 25.00;
    # an ambient-only flagged delivery in June is not counted
    con = store(built, [
        order(1, 1, "2026-05-04", product=1, flag=1), order(2, 1, "2026-05-05", product=1),
        *[order(10 + k, 1, "2026-06-02", product=1, flag=int(k == 0)) for k in range(4)],
        order(20, 1, "2026-06-03", product=2, flag=1),
    ])  # fmt: skip
    r = run_analysis(con, "excursions_by_month")
    assert [(x["key"], x["formatted"], x["count"]) for x in r["rows"]] == [
        ("2026-05", "50.00", 2), ("2026-06", "25.00", 4),
    ]  # fmt: skip
    assert r["caveat"]["findings"] == ["F-16", "F-17"]


# --- returns_by_category_reason ---


def note(rid, product, reason, value, status="APPROVED", day="2026-06-15", region=1):
    return {"return_id": rid, "order_id": region * 1000, "order_line_id": region * 1000,
            "outlet_id": region, "product_id": product, "return_date": day, "return_qty": 1,
            "qty_uom": "CASE", "return_reason_code": reason, "credit_note_value_inr": value,
            "status": status}  # fmt: skip


def test_returns_ranked_by_count_with_leading_reason(built):
    returns = [
        note(1, 1, "RT01", 100.0), note(2, 1, "RT01", 100.0), note(3, 1, "RT06", 5000.0),
        note(4, 2, "RT01", 900.0, status="REJECTED"), note(5, 2, "RT04", 10.0, status="PENDING"),
        note(6, 2, "RT01", 10.0),
    ]  # fmt: skip
    con = store(built, [order(1000, 1, "2026-06-01")], returns=returns)
    r = run_analysis(con, "returns_by_category_reason")
    got = [(x["category"], x["notes"], x["leading_reason"], x["leading_share_formatted"])
           for x in r["rows"]]  # fmt: skip
    assert got == [("Dairy", 3, "RT01", "66.7%"), ("Staples", 3, "RT01", "66.7%")]
    staples = r["rows"][1]
    assert (staples["rejected"], staples["pending"], staples["credited_inr"]) == (1, 1, 920.0)
    assert (
        r["message"]
        == "RT01 is the leading reason in every category (66.7%–66.7% of credit notes)."
    )
    assert r["caveat"]["findings"] == ["F-21", "F-40"] and r["total_notes"] == 6


# --- routes_late ---


def deliveries_on(route, n, late, start=0):
    return [order(route * 100 + start + k, 1, "2026-06-10", route=route,
                  delay=180 if k < late else 0) for k in range(n)]  # fmt: skip


def test_every_route_breaching_is_said_instead_of_a_worst_list(built):
    # R1 2/10 late (20%), R2 3/10 (30%); R3 has 4 deliveries, all late, but too few to compare
    con = store(built, deliveries_on(1, 10, 2) + deliveries_on(2, 10, 3) + deliveries_on(3, 4, 4))
    r = run_analysis(con, "routes_late")
    assert r["every_route_breaches"] is True and r["rows"] == []
    assert (r["routes_compared"], r["routes_below_min_deliveries"]) == (2, 1)
    assert r["message"] == (
        "Every route (2 of 2 with 5+ deliveries) has more than 10% of deliveries over 120 minutes "
        "late (20.0%–30.0%), so there is no 'worst' list: lateness is network-wide, not "
        "route-specific."
    )


def test_some_routes_breaching_are_listed_worst_first(built):
    con = store(built, deliveries_on(1, 10, 2) + deliveries_on(2, 10, 3))
    r = run_analysis(con, "routes_late", params={"share": 0.25})
    assert [(x["label"], x["share_formatted"]) for x in r["rows"]] == [("R2", "30.0%")]
    assert r["message"] == "1 of 2 routes have more than 25% of deliveries over 120 minutes late."


def test_routes_late_threshold_is_a_parameter(built):
    con = store(built, deliveries_on(1, 10, 2))
    assert run_analysis(con, "routes_late", params={"threshold_min": 200})["routes_breaching"] == 0


# --- discontinued_after_date ---


def test_discontinued_after_date(built):
    # SKU3 discontinued 1 Mar 2026: West orders it on 10 Jun (delivered) and 1 Feb (before:
    # not counted); South orders it on 12 Jun but nothing is delivered
    con = store(built, [
        order(1, 1, "2026-06-10", product=3), order(2, 1, "2026-02-01", product=3),
        order(3, 2, "2026-06-12", product=3, delivered=0, status="CANCELLED"),
        order(4, 2, "2026-06-12", product=2),
    ])  # fmt: skip
    r = run_analysis(con, "discontinued_after_date")
    assert (r["outlets"], r["outlets_ordering"], r["lines"], r["delivered_lines"], r["skus"]) == (
        2, 2, 2, 1, 1)  # fmt: skip
    assert r["max_days_after"] == 103  # 12 Jun - 1 Mar
    assert r["message"].startswith("Nearly every outlet that ordered in this period (2 of 2)")
    west = run_analysis(con, "discontinued_after_date", scope=resolve_scope(con, "West"))
    assert (west["outlets"], west["lines"]) == (1, 1)


@pytest.mark.parametrize("name", ["otif_by_region", "excursions_by_month",
                                  "returns_by_category_reason", "routes_late",
                                  "discontinued_after_date"])  # fmt: skip
def test_every_analysis_carries_scope_period_and_freshness(built, name):
    con = store(built, [order(1, 1, "2026-06-10")])
    r = run_analysis(con, name, scope=resolve_scope(con, "West"))
    assert r["scope"]["label"] == "West" and r["as_of"] == "2026-06-30" and r["data_built_at"]
