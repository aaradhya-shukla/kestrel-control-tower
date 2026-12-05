"""Billing anomalies from ingested freight, hand-computed.

Carriers: CR-1 serves West and is reefer-capable; CR-2 serves North, no reefer.
Warehouses: WH01 in West.
Invoices (all WH01):  A CR-1 cold  -> fine
                      B CR-2 cold  -> outside its regions AND cold without a reefer
                      C CR-2 ambient -> outside its regions
                      D CR-1 ambient -> fine
=> outside service regions: 2 of 4 invoices (1 carrier); cold without reefer: 1 of 2 cold loads.
"""

import json

import pytest

from app.services.data_quality import findings
from pipeline.ingest.freight import connect as connect_freight
from pipeline.ingest.freight import invoice_row
from tests.golden.test_freight import ops_rows

TITLES = {
    "region": "Carriers billing outside their service regions",
    "reefer": "Temperature-controlled loads billed by carriers without reefer trucks",
}


def inv(iid, carrier, cold):
    return {"invoice_id": iid, "carrier_id": carrier, "warehouse_code": "WH01",
            "route_code": "RT0001", "invoice_date": "2026-05-01", "service_date": "2026-05-01",
            "amount": 100_00, "fuel_surcharge_pct": 0.0, "detention_charge": 0, "status": "PAID",
            "temperature_controlled": cold}  # fmt: skip


@pytest.fixture
def panel(built, tmp_path):
    ingest = connect_freight(tmp_path / "data")
    ingest.executemany(
        "INSERT INTO carriers VALUES (?, ?, 'SURFACE', ?, 24, ?, 'now')",
        [("CR-1", "One", 1, json.dumps(["West"])), ("CR-2", "Two", 0, json.dumps(["North"]))],
    )
    rows = [invoice_row(i, "now") for i in
            (inv("A", "CR-1", True), inv("B", "CR-2", True), inv("C", "CR-2", False),
             inv("D", "CR-1", False))]  # fmt: skip
    ingest.executemany(
        "INSERT INTO freight_invoices VALUES (:invoice_id, :carrier_id, :carrier_name, "
        ":warehouse_code, :route_code, :invoice_date, :service_date, :amount_paise, :amount_inr, "
        ":currency, :fuel_surcharge_pct, :detention_paise, :detention_inr, :distance_km, "
        ":weight_kg, :temperature_controlled, :status, :created_at_utc, :ingested_at)",
        rows,
    )
    ingest.commit()
    ingest.close()
    return {f["title"]: f for f in findings(built(ops_rows()))}


def test_carrier_outside_its_service_regions(panel):
    f = panel[TITLES["region"]]
    assert (f["count"], f["out_of"]) == (2, 4)
    assert f["summary"].endswith("of the warehouse it shipped from (carriers involved: 1)")


def test_cold_load_billed_by_a_carrier_without_reefer(panel):
    f = panel[TITLES["reefer"]]
    assert (f["count"], f["out_of"]) == (1, 2)
    assert f["summary"].startswith("1 of 2 temperature-controlled loads")
    assert (f["id"], f["group"]) == ("F-48", "money")


def test_before_any_ingest_says_not_loaded(built):
    panel = {f["title"]: f for f in findings(built(ops_rows()))}
    for title in TITLES.values():
        assert (
            panel[title]["summary"] == "Freight not loaded yet: counted once invoices are ingested."
        )
        assert (panel[title]["count"], panel[title]["out_of"]) == (0, 0)
