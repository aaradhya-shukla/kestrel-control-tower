from datetime import date, datetime

import pytest

OUTLETS = [
    {"outlet_id": 1, "outlet_code": "OUT00001", "city": "Bangalore", "status": "ACTIVE",
     "is_deleted": 0, "contact_name": "A", "contact_phone": "9", "contact_email": "a@x",
     "gst_number": "G"},
    {"outlet_id": 2, "outlet_code": "OUT00002", "city": "New Delhi ", "status": "CLOSED",
     "is_deleted": 0},
    {"outlet_id": 3, "outlet_code": "OUT00003", "city": "Pune", "status": "DELETED",
     "is_deleted": 1},
    {"outlet_id": 9, "outlet_code": "TST00001", "city": "Pune", "status": "ACTIVE",
     "is_deleted": 0},
]  # fmt: skip
ORDERS = [
    {"order_id": 10, "outlet_id": 1, "order_date": "2026-06-22"},
    {"order_id": 90, "outlet_id": 9, "order_date": "2026-06-22"},
]


def delivery(delivery_id, vendor, actual, order_id=10):
    return {
        "delivery_id": delivery_id,
        "order_id": order_id,
        "telematics_vendor": vendor,
        "dispatch_datetime": "2026-06-22 06:00:00",
        "planned_arrival": "2026-06-22 11:00:00",
        "actual_arrival": actual,
        "delay_minutes": 0,
        "driver_name": "Ravi",
    }


def line(line_id, qty_uom, ordered, delivered, pack=12, order_id=10):
    return {
        "order_line_id": line_id,
        "order_id": order_id,
        "product_id": 1,
        "qty_uom": qty_uom,
        "ordered_qty": ordered,
        "allocated_qty": ordered,
        "delivered_qty": delivered,
        "case_pack_at_order": pack,
    }


def columns(con, table):
    return {
        c
        for (c,) in con.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = 'clean' AND table_name = ?",
            [table],
        ).fetchall()
    }


# --- timestamp parsers (per telematics vendor) ---


@pytest.mark.parametrize(
    ("vendor", "raw", "expected"),
    [
        ("TELEMATICS_A", "2025-01-04 10:24:00", datetime(2025, 1, 4, 10, 24)),
        ("TELEMATICS_A", "2026-06-30 23:59:59", datetime(2026, 6, 30, 23, 59, 59)),
        ("TELEMATICS_B", "03-Jan-2025 12:43 PM", datetime(2025, 1, 3, 12, 43)),
        ("TELEMATICS_B", "03-Jan-2025 12:05 AM", datetime(2025, 1, 3, 0, 5)),
        ("TELEMATICS_B", "31-Oct-2025 01:00 PM", datetime(2025, 10, 31, 13, 0)),
        ("TELEMATICS_B", "04-Jan-2025 09:00 AM", datetime(2025, 1, 4, 9, 0)),
    ],
)
def test_actual_arrival_parsed_per_vendor(built, vendor, raw, expected):
    con = built({"orders": ORDERS, "outlets": OUTLETS, "deliveries": [delivery(1, vendor, raw)]})
    assert con.execute("SELECT actual_arrival_ts FROM clean.deliveries").fetchone() == (expected,)


@pytest.mark.parametrize(
    ("vendor", "raw"),
    [
        ("TELEMATICS_A", "03-Jan-2025 12:43 PM"),  # other vendor's format
        ("TELEMATICS_B", "2025-01-04 10:24:00"),
        ("TELEMATICS_B", "garbage"),
        ("TELEMATICS_C", "2025-01-04 10:24:00"),  # unknown vendor
    ],
)
def test_unparseable_arrival_is_null_not_a_failed_build(built, vendor, raw):
    con = built({"orders": ORDERS, "outlets": OUTLETS, "deliveries": [delivery(1, vendor, raw)]})
    assert con.execute("SELECT actual_arrival_ts FROM clean.deliveries").fetchone() == (None,)


def test_dispatch_and_planned_parsed(built):
    con = built(
        {
            "orders": ORDERS,
            "outlets": OUTLETS,
            "deliveries": [delivery(1, "TELEMATICS_A", "2026-06-22 10:00:00")],
        }
    )
    assert con.execute(
        "SELECT dispatch_ts, dispatch_date, planned_arrival_ts FROM clean.deliveries"
    ).fetchone() == (datetime(2026, 6, 22, 6), date(2026, 6, 22), datetime(2026, 6, 22, 11))


# --- unit conversion ---


def test_order_lines_converted_to_cases_and_eaches(built):
    con = built(
        {
            "orders": ORDERS,
            "outlets": OUTLETS,
            "order_lines": [
                line(1, "CASE", 10, 8, pack=12),
                line(2, "EACH", 24, 18, pack=12),
                line(3, "EACH", 5, 5, pack=10),
            ],
        }
    )
    rows = con.execute(
        "SELECT order_line_id, ordered_cases, delivered_cases, allocated_cases, "
        "ordered_eaches, delivered_eaches, allocated_eaches "
        "FROM clean.order_lines ORDER BY 1"
    ).fetchall()
    assert rows == [
        (1, 10, 8, 10, 120, 96, 120),
        (2, 2, 1.5, 2, 24, 18, 24),
        (3, 0.5, 0.5, 0.5, 5, 5, 5),
    ]


def test_unknown_uom_is_null_not_guessed(built):
    con = built({"orders": ORDERS, "outlets": OUTLETS, "order_lines": [line(1, "PALLET", 1, 1)]})
    assert con.execute(
        "SELECT ordered_cases, ordered_eaches FROM clean.order_lines"
    ).fetchone() == (None, None)


def test_returns_absolute_and_converted_with_line_case_pack(built):
    con = built(
        {
            "orders": ORDERS,
            "outlets": OUTLETS,
            "order_lines": [line(1, "CASE", 10, 10, pack=12), line(2, "EACH", 24, 24, pack=12)],
            "returns_credit_notes": [
                {"return_id": 1, "order_id": 10, "order_line_id": 1, "outlet_id": 1,
                 "return_qty": -2, "qty_uom": "CASE", "credit_note_value_inr": 500.0,
                 "return_date": "2026-06-23"},
                {"return_id": 2, "order_id": 10, "order_line_id": 2, "outlet_id": 1,
                 "return_qty": 6, "qty_uom": "EACH", "credit_note_value_inr": 80.0,
                 "return_date": "2026-06-23"},
            ],
        }
    )  # fmt: skip
    rows = con.execute(
        "SELECT return_id, return_cases, return_eaches, return_qty_was_negative, "
        "credit_note_value_inr FROM clean.returns ORDER BY 1"
    ).fetchall()
    assert rows == [(1, 2, 24, True, 500.0), (2, 0.5, 6, False, 80.0)]


# --- exclusions, flags, personal data, cities ---


PERSONAL_COLUMNS = {
    "contact_name", "contact_phone", "contact_email", "gst_number",  # outlets
    "driver_name",  # deliveries
    "full_name", "reports_to",  # salespeople
    "manager_name",  # warehouses
    "regional_manager",  # regions
}  # fmt: skip

PERSONAL_SOURCE = {
    "outlets": OUTLETS,
    "deliveries": [{"delivery_id": 1, "order_id": 10, "telematics_vendor": "TELEMATICS_A",
                    "dispatch_datetime": "2026-06-22 06:00:00", "driver_name": "Ravi"}],
    "salespeople": [{"salesperson_id": 1, "employee_code": "KP2001", "full_name": "Priya Verma",
                     "reports_to": "S Iyer"}],
    "warehouses": [{"warehouse_id": 1, "warehouse_code": "WH01", "manager_name": "V Nair"}],
    "regions": [{"region_id": 1, "region_name": "West", "regional_manager": "D Raghavan"}],
    "orders": ORDERS,
}  # fmt: skip


def test_personal_data_exists_nowhere_in_the_store(built):
    con = built(PERSONAL_SOURCE)
    leaked = con.execute(
        "SELECT table_schema, table_name, column_name FROM information_schema.columns "
        "WHERE column_name IN (SELECT unnest(?))",
        [sorted(PERSONAL_COLUMNS)],
    ).fetchall()
    assert leaked == []  # raw included
    values = {"Ravi", "Priya Verma", "S Iyer", "V Nair", "D Raghavan", "a@x", "G"}
    for schema, table, column in con.execute(
        "SELECT table_schema, table_name, column_name FROM information_schema.columns "
        "WHERE data_type = 'VARCHAR' AND table_schema IN ('raw', 'clean', 'marts')"
    ).fetchall():
        found = con.execute(
            f'SELECT count(*) FROM {schema}.{table} WHERE "{column}" IN (SELECT unnest(?))',
            [sorted(values)],
        ).fetchone()[0]
        assert found == 0, f"{schema}.{table}.{column} holds personal data"


def test_gst_number_reduced_to_a_duplicate_flag(built):
    outlets = [
        {"outlet_id": 1, "outlet_code": "OUT00001", "gst_number": "27AAA"},
        {"outlet_id": 2, "outlet_code": "OUT00002", "gst_number": "27AAA"},
        {"outlet_id": 3, "outlet_code": "OUT00003", "gst_number": "29BBB"},
        {"outlet_id": 4, "outlet_code": "OUT00004", "gst_number": None},
        {"outlet_id": 5, "outlet_code": "OUT00005", "gst_number": "07CCC"},
        {"outlet_id": 9, "outlet_code": "TST00001", "gst_number": "07CCC"},  # test clone of 5
    ]
    con = built({"outlets": outlets})
    assert con.execute(
        "SELECT outlet_id, shares_gst_number FROM clean.outlets ORDER BY 1"
    ).fetchall() == [(1, True), (2, True), (3, False), (4, False), (5, False)]


def test_test_outlets_and_their_rows_excluded(built):
    con = built(
        {
            "outlets": OUTLETS,
            "orders": ORDERS,
            "order_lines": [line(1, "CASE", 1, 1), line(2, "CASE", 1, 1, order_id=90)],
            "deliveries": [
                delivery(1, "TELEMATICS_A", "2026-06-22 10:00:00"),
                delivery(2, "TELEMATICS_A", "2026-06-22 10:00:00", order_id=90),
            ],
            "returns_credit_notes": [
                {"return_id": 1, "order_id": 90, "order_line_id": 2, "outlet_id": 9,
                 "return_qty": 1, "qty_uom": "CASE", "return_date": "2026-06-23"},
            ],
        }
    )  # fmt: skip
    q = lambda sql: con.execute(sql).fetchall()  # noqa: E731
    assert q("SELECT outlet_id FROM clean.outlets ORDER BY 1") == [(1,), (2,), (3,)]
    assert q("SELECT order_id FROM clean.orders") == [(10,)]
    assert q("SELECT order_id FROM clean.order_lines") == [(10,)]
    assert q("SELECT order_id FROM clean.deliveries") == [(10,)]
    assert q("SELECT count(*) FROM clean.returns") == [(0,)]


def test_closed_and_deleted_outlets_kept_and_flagged(built):
    con = built({"outlets": OUTLETS})
    assert con.execute(
        "SELECT outlet_id, is_closed, is_deleted FROM clean.outlets ORDER BY 1"
    ).fetchall() == [(1, False, False), (2, True, False), (3, False, True)]


def test_cities_canonical(built):
    con = built(
        {
            "outlets": OUTLETS,
            "warehouses": [{"warehouse_id": 1, "city": "Bangalore"}],
            "regions": [{"region_id": 1, "hq_city": "New Delhi"}],
        }
    )
    assert con.execute(
        "SELECT city, raw_city FROM clean.outlets ORDER BY outlet_id"
    ).fetchall() == [
        ("Bengaluru", "Bangalore"),
        ("Delhi", "New Delhi "),
        ("Pune", "Pune"),
    ]
    assert con.execute("SELECT city FROM clean.warehouses").fetchall() == [("Bengaluru",)]
    assert con.execute("SELECT hq_city FROM clean.regions").fetchall() == [("Delhi",)]
