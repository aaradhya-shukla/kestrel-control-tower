"""Freight cost per case, hand-computed (section 6, D-11). Amounts in paise as the API sends them.

Q1 FY27 (Apr-Jun 2026), invoices by service date:
    WH01  INV-1  PAID      base 10,000.00  fuel 10%  detention 500.00  all-in 11,500.00
          INV-2  PENDING   base  5,000.00  fuel  0%  detention   0.00  all-in  5,000.00
          INV-3  DISPUTED  base  2,000.00  fuel 50%  detention   0.00  all-in  3,000.00
          INV-4  PAID      service date 31 Mar 2026: previous quarter, not counted
    WH02  no invoices
Delivered cases dispatched in Q1 FY27: WH01 150 (100 + 50), WH02 40.
Disputed invoices are included in the rates (they are what carriers billed) and shown beside them:
WH01: base (10,000 + 5,000 + 2,000) / 150 = 113.33 per case;
      all-in (11,500 + 5,000 + 3,000) / 150 = 130.00 per case;
      disputed: 1 invoice, 3,000.00 all-in = 15.4% of WH01's 19,500.00 all-in bill.
"""

import sqlite3

import pytest

from app.auth.scope import resolve_scope
from app.core.errors import InvalidRequest
from app.services.analysis_service import run_analysis
from pipeline.ingest.freight import connect as connect_freight
from pipeline.ingest.freight import invoice_row


def api_invoice(iid, wh, service_date, amount, fuel, detention, status):
    return {"invoice_id": iid, "carrier_id": "CR-101", "warehouse_code": wh, "route_code": "RT0001",
            "invoice_date": service_date, "service_date": service_date, "amount": amount,
            "fuel_surcharge_pct": fuel, "detention_charge": detention, "status": status,
            "temperature_controlled": False}  # fmt: skip


INVOICES = [
    api_invoice("INV-1", "WH01", "2026-04-10", 10_000_00, 10.0, 500_00, "PAID"),
    api_invoice("INV-2", "WH01", "2026-06-30", 5_000_00, 0.0, 0, "PENDING"),
    api_invoice("INV-3", "WH01", "2026-05-01", 2_000_00, 50.0, 0, "DISPUTED"),
    api_invoice("INV-4", "WH01", "2026-03-31", 9_999_00, 0.0, 0, "PAID"),
]


def ops_rows():
    orders, lines, deliveries = [], [], []
    for oid, wh, cases, day in (
        (1, 1, 100, "2026-04-02"),
        (2, 1, 50, "2026-06-15"),
        (3, 2, 40, "2026-05-05"),
        (4, 1, 70, "2026-03-20"),
    ):
        orders.append(
            {
                "order_id": oid,
                "outlet_id": 1,
                "region_id": 1,
                "warehouse_id": wh,
                "order_date": day,
                "order_status": "DELIVERED",
            }
        )
        lines.append(
            {
                "order_line_id": oid,
                "order_id": oid,
                "product_id": 1,
                "qty_uom": "CASE",
                "case_pack_at_order": 12,
                "ordered_qty": cases,
                "delivered_qty": cases,
            }
        )
        deliveries.append(
            {
                "delivery_id": oid,
                "order_id": oid,
                "warehouse_id": wh,
                "telematics_vendor": "TELEMATICS_A",
                "dispatch_datetime": f"{day} 06:00:00",
                "delay_minutes": 0,
            }
        )
    return {
        "regions": [{"region_id": 1, "region_name": "West"}],
        "warehouses": [{"warehouse_id": 1, "warehouse_code": "WH01",
                        "warehouse_name": "Bhiwandi DC",
                        "region_id": 1},
                       {"warehouse_id": 2, "warehouse_code": "WH02", "warehouse_name": "Chakan DC",
                        "region_id": 1}],
        "outlets": [{"outlet_id": 1, "outlet_code": "OUT00001", "region_id": 1}],
        "products": [{"product_id": 1, "category": "Staples", "is_chilled": 0}],
        "orders": orders, "order_lines": lines, "deliveries": deliveries,
    }  # fmt: skip


@pytest.fixture
def con(built, tmp_path):
    ingest = connect_freight(tmp_path / "data")
    ingest.executemany(
        "INSERT INTO freight_invoices VALUES (:invoice_id, :carrier_id, :carrier_name, "
        ":warehouse_code, :route_code, :invoice_date, :service_date, :amount_paise, :amount_inr, "
        ":currency, :fuel_surcharge_pct, :detention_paise, :detention_inr, :distance_km, "
        ":weight_kg, :temperature_controlled, :status, :created_at_utc, :ingested_at)",
        [invoice_row(i, "now") for i in INVOICES],
    )
    ingest.commit()
    ingest.close()
    return built(ops_rows())


def test_by_warehouse(con):
    r = run_analysis(con, "freight_per_case_by_warehouse", period="Q1 FY27")
    wh = {x["warehouse_code"]: x for x in r["rows"]}
    w1 = wh["WH01"]
    assert (w1["invoices"], w1["delivered_cases"]) == (3, 150)
    assert (w1["base_per_case_formatted"], w1["all_in_per_case_formatted"]) == (
        "₹113.33",
        "₹130.00",
    )
    assert (w1["disputed_invoices"], w1["disputed_all_in_inr"]) == (1, pytest.approx(3000.0))
    assert w1["disputed_all_in_per_case_formatted"] == "₹20.00"
    assert w1["disputed_share_formatted"] == "15.4%"
    w2 = wh["WH02"]
    assert (w2["invoices"], w2["delivered_cases"], w2["base_per_case_formatted"]) == (
        0,
        40,
        "₹0.00",
    )
    assert w2["disputed_share_formatted"] == "n/a"  # no bill, no share


def test_network_total(con):
    r = run_analysis(con, "freight_cost_per_case", period="Q1 FY27")
    # (10,000 + 5,000 + 2,000) / (150 + 40) = 89.47; (11,500 + 5,000 + 3,000) / 190 = 102.63
    assert (r["base_per_case_formatted"], r["all_in_per_case_formatted"]) == ("₹89.47", "₹102.63")
    assert r["disputed_share_formatted"] == "15.4%"
    assert (r["invoices"], r["disputed_invoices"]) == (3, 1)


def test_service_date_decides_the_period(con):
    r = run_analysis(con, "freight_cost_per_case", period="Q4 FY26")  # Jan-Mar 2026
    assert r["invoices"] == 1 and r["base_inr"] == pytest.approx(9999.0)


def test_a_region_view_is_refused(con):
    with pytest.raises(InvalidRequest, match="national only"):
        run_analysis(con, "freight_cost_per_case", scope=resolve_scope(con, "West"))


def test_not_loaded(built):
    con = built(ops_rows())  # no ingest
    r = run_analysis(con, "freight_per_case_by_warehouse")
    assert r["loaded"] is False and r["message"].startswith("Freight invoices have not been loaded")


def test_paise_are_stored_as_sent(tmp_path):
    ingest = connect_freight(tmp_path)
    row = invoice_row(INVOICES[0], "now")
    assert (row["amount_paise"], row["amount_inr"], row["detention_inr"]) == (
        1_000_000,
        10000.0,
        500.0,
    )
    ingest.close()
    assert sqlite3.connect(tmp_path / "ingest.sqlite").execute(
        "SELECT count(*) FROM freight_invoices").fetchone() == (0,)  # fmt: skip
