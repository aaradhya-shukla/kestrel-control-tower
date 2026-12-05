"""Freight after a full ingest. Invariants only: the expected values were not given in the brief,
so the observed numbers are reported in docs/data-findings.md rather than pinned here."""

import pytest

from app.services.analysis_service import run_analysis
from app.services.data_quality import findings


@pytest.fixture(scope="module")
def loaded(db):
    (n,) = db.execute("SELECT count(*) FROM clean.freight_invoices").fetchone()
    if not n:
        pytest.skip("no freight ingested; run `kestrel ingest freight` with PARTNER_API_KEY")
    return db


def test_every_invoice_once_and_matched(loaded):
    total, unique, no_wh, no_route = loaded.execute(
        "SELECT count(*), count(DISTINCT invoice_id), count(*) FILTER (WHERE warehouse_id IS NULL),"
        " count(*) FILTER (WHERE route_id IS NULL) FROM clean.freight_invoices"
    ).fetchone()
    assert total == unique and (no_wh, no_route) == (0, 0)


def test_statuses_and_their_shares(loaded):
    rows = dict(loaded.execute(
        "SELECT status, count(*) FROM clean.freight_invoices GROUP BY 1").fetchall())  # fmt: skip
    assert set(rows) == {"PAID", "DISPUTED", "PENDING"}
    assert sum(rows.values()) == loaded.execute(
        "SELECT count(*) FROM clean.freight_invoices").fetchone()[0]  # fmt: skip


def test_paise_convert_exactly(loaded):
    assert loaded.execute(
        "SELECT count(*) FROM clean.freight_invoices "
        "WHERE abs(base_inr * 100 - amount_paise) > 1e-6"
    ).fetchone() == (0,)


def test_anomaly_counts_are_bounded(loaded):
    panel = {f["title"]: f for f in findings(loaded)}
    region = panel["Carriers billing outside their service regions"]
    reefer = panel["Temperature-controlled loads billed by carriers without reefer trucks"]
    (total,) = loaded.execute("SELECT count(*) FROM clean.freight_invoices").fetchone()
    (cold,) = loaded.execute(
        "SELECT count(*) FROM clean.freight_invoices WHERE temperature_controlled"
    ).fetchone()
    assert region["out_of"] == total and 0 <= region["count"] <= total
    assert reefer["out_of"] == cold and 0 <= reefer["count"] <= cold


def test_every_warehouse_has_a_rate_last_quarter_and_all_in_exceeds_base(loaded):
    r = run_analysis(loaded, "freight_per_case_by_warehouse", period="last_quarter")
    assert r["loaded"] and len(r["rows"]) == 8
    for w in r["rows"]:
        assert w["delivered_cases"] > 0 and w["invoices"] > 0
        assert w["all_in_per_case"] >= w["base_per_case"] > 0
    total = run_analysis(loaded, "freight_cost_per_case", period="last_quarter")
    assert total["invoices"] == sum(w["invoices"] for w in r["rows"])
