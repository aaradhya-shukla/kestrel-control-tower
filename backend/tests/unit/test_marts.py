import duckdb
import pytest

OUTLETS = [{"outlet_id": 1, "outlet_code": "OUT00001", "region_id": 1, "status": "ACTIVE"}]
PRODUCTS = [
    {"product_id": 1, "category": "Staples", "is_chilled": 0},
    {"product_id": 2, "category": "Dairy", "is_chilled": 1},
]


def order(order_id, status, reason=None):
    return {
        "order_id": order_id,
        "outlet_id": 1,
        "region_id": 1,
        "order_date": "2026-06-22",
        "order_status": status,
        "cancelled_reason_code": reason,
    }


def line(line_id, order_id, ordered, delivered, product_id=1):
    return {
        "order_line_id": line_id,
        "order_id": order_id,
        "product_id": product_id,
        "qty_uom": "CASE",
        "case_pack_at_order": 12,
        "ordered_qty": ordered,
        "delivered_qty": delivered,
    }


def delivery(delivery_id, order_id, flag=0):
    return {
        "delivery_id": delivery_id,
        "order_id": order_id,
        "telematics_vendor": "TELEMATICS_A",
        "dispatch_datetime": "2026-06-22 06:00:00",
        "delay_minutes": 0,
        "temperature_excursion_flag": flag,
    }


ROWS = {
    "outlets": OUTLETS,
    "products": PRODUCTS,
    "orders": [
        order(1, "DELIVERED"),
        order(2, "PARTIAL"),
        order(3, "CANCELLED", "CR03_NO_STOCK"),
        order(4, "CANCELLED", "CR01_CREDIT"),
        order(5, "OPEN"),
    ],
    "order_lines": [
        line(1, 1, 10, 10),
        line(2, 2, 10, 6, product_id=2),
        line(3, 3, 10, 4),  # source says 4 delivered; a no-stock cancel counts as zero
        line(4, 4, 10, 0),
        line(5, 5, 10, 0),
    ],
    "deliveries": [delivery(1, 1, flag=1), delivery(2, 2, flag=1)],
}


def test_order_set_is_delivered_partial_and_no_stock_cancels(built):
    con = built(ROWS)
    assert con.execute(
        "SELECT order_id, order_status, is_no_stock_cancel, ordered_cases, delivered_cases, "
        "case_fill FROM marts.service_orders ORDER BY 1"
    ).fetchall() == [
        (1, "DELIVERED", False, 10, 10, 1.0),
        (2, "PARTIAL", False, 10, 6, 0.6),
        (3, "CANCELLED", True, 10, 0, 0.0),
    ]
    assert con.execute(
        "SELECT order_line_id, category, delivered_cases FROM marts.service_lines ORDER BY 1"
    ).fetchall() == [(1, "Staples", 10), (2, "Dairy", 6), (3, "Staples", 0)]


def test_deliveries_flag_chilled_from_order_lines(built):
    con = built(ROWS)
    assert con.execute(
        "SELECT delivery_id, carries_chilled FROM marts.service_deliveries ORDER BY 1"
    ).fetchall() == [(1, False), (2, True)]


def test_chilled_line_delivered_zero_does_not_make_a_chilled_delivery(built):
    rows = dict(ROWS, order_lines=[line(1, 1, 10, 10), line(6, 1, 5, 0, product_id=2)])
    con = built(rows)
    assert con.execute(
        "SELECT carries_chilled FROM marts.service_deliveries WHERE delivery_id = 1"
    ).fetchone() == (False,)


def test_build_fails_if_an_order_has_two_deliveries(built):
    rows = dict(ROWS, deliveries=[delivery(1, 1), delivery(2, 1)])
    with pytest.raises(duckdb.Error, match="more than one delivery"):
        built(rows)
