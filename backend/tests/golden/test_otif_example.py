"""Hand-computed golden cases (CLAUDE.md section 7).

Five orders, one CASE line each, all on 2026-06-22:
    A on time      20/20  fill 1.00
    B on time      18/20  fill 0.90
    C 3 h late     10/10  fill 1.00
    D 15 min early 48/50  fill 0.96
    E 3 h late     24/30  fill 0.80
On time: A, B, D = 3/5 = 60%.  Fill: 120/130 = 92.3%.
OTIF at 0.95: A, D = 40%.  At 0.90: A, B, D = 60%.  At 0.80 and 0.85: also A, B, D = 60%.
"""

import pytest

from app.services.metric_service import compute_metric, compute_sensitivity

OUTLETS = [{"outlet_id": 1, "outlet_code": "OUT00001", "region_id": 1, "status": "ACTIVE"}]
PRODUCTS = [{"product_id": 1, "category": "Staples", "is_chilled": 0}]
DAY = "2026-06-22"
ORDERS = {  # name: (order_id, delay_minutes, ordered_cases, delivered_cases)
    "A": (1, 0, 20, 20),
    "B": (2, 30, 20, 18),
    "C": (3, 180, 10, 10),
    "D": (4, -15, 50, 48),
    "E": (5, 180, 30, 24),
}


def rows_for(orders: dict, uom: str = "CASE", pack: int = 12) -> dict:
    scale = 1 if uom == "CASE" else pack
    return {
        "regions": [{"region_id": 1, "region_code": "WST", "region_name": "West"}],
        "outlets": OUTLETS,
        "products": PRODUCTS,
        "orders": [
            {"order_id": oid, "outlet_id": 1, "region_id": 1, "order_date": DAY,
             "order_status": "DELIVERED" if got == want else "PARTIAL"}
            for oid, _, want, got in orders.values()
        ],
        "order_lines": [
            {"order_line_id": oid, "order_id": oid, "product_id": 1, "qty_uom": uom,
             "case_pack_at_order": pack, "ordered_qty": want * scale,
             "delivered_qty": got * scale}
            for oid, _, want, got in orders.values()
        ],
        "deliveries": [
            {"delivery_id": oid, "order_id": oid, "telematics_vendor": "TELEMATICS_A",
             "dispatch_datetime": f"{DAY} 06:00:00", "delay_minutes": delay,
             "temperature_excursion_flag": 0}
            for oid, delay, _, _ in orders.values()
        ],
    }  # fmt: skip


@pytest.fixture
def con(built):
    return built(rows_for(ORDERS))


def total(con, metric, **params):
    return compute_metric(con, metric, period="all_time", params=params or None).total


def test_otif_40_percent_at_95(con):
    t = total(con, "otif_rate")
    assert (t.numerator, t.denominator) == (2, 5)
    assert t.formatted == "40.0%"


def test_otif_60_percent_at_90(con):
    assert total(con, "otif_rate", tolerance=0.90).value == pytest.approx(0.60)


def test_otif_sensitivity_table(con):
    table = {tol: row.value for tol, row in compute_sensitivity(con, "otif_rate")}
    assert table == pytest.approx({0.80: 0.60, 0.85: 0.60, 0.90: 0.60, 0.95: 0.40})


def test_fill_120_of_130(con):
    t = total(con, "fill_rate_cases")
    assert (t.numerator, t.denominator) == (120, 130)
    assert t.formatted == "92.3%"


def test_on_time_60_percent(con):
    t = total(con, "on_time_rate")
    assert (t.numerator, t.denominator) == (3, 5)


def test_in_full_at_95(con):
    assert total(con, "in_full_rate").value == pytest.approx(3 / 5)  # A, C, D


@pytest.mark.parametrize("uom", ["CASE", "EACH"])
def test_boundary_19_of_20_passes_at_95(built, uom):
    con = built(rows_for({"X": (1, 0, 20, 19)}, uom=uom))
    assert total(con, "in_full_rate").value == 1.0
    assert total(con, "otif_rate").value == 1.0
    assert total(con, "in_full_rate", tolerance=0.951).value == 0.0
