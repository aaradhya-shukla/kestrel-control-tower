import pytest
from fastapi.testclient import TestClient

from app.main import app
from pipeline.build import build
from tests.conftest import make_pack
from tests.unit.test_metric_service import ROWS


@pytest.fixture
def client(tmp_path, monkeypatch):
    data = tmp_path / "data"
    build(str(make_pack(tmp_path / "pack", ROWS)), data)
    monkeypatch.setenv("DATA_DIR", str(data))
    for key in ("PARTNER_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    return TestClient(app)


def test_health_reports_build_ingest_runs_and_freshness(client):
    r = client.get("/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["as_of"] == "2026-06-30"
    assert body["build_seconds"] >= 0 and body["data_built_at"]
    assert body["store"].startswith("store_") and body["store"].endswith(".duckdb")
    assert body["data_through"]["orders"] == "2026-06-22"
    assert [(run["source"], run["status"]) for run in body["ingest_runs"]] == [
        ("ops_db", "succeeded")
    ]


def test_health_without_partner_key_still_ok_and_says_why(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["freight"] == {
        "loaded": False,
        "message": "freight not loaded: PARTNER_API_KEY not set",
    }
    assert body["ask"] == {"llm_configured": False}


def test_health_without_store_is_503_with_reason(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "empty"))
    r = TestClient(app).get("/health")
    assert r.status_code == 503
    assert r.json()["status"] == "no_store"
    assert "kestrel build" in r.json()["message"]


def test_metric_with_scope_period_breakdown(client):
    r = client.get(
        "/metrics/fill_rate_cases",
        params={"region": "South", "period": "last_week", "breakdown": "week"},
    )
    assert r.status_code == 200
    body = r.json()
    assert body["scope"] == {"region_id": 2, "label": "South"}
    assert body["total"]["value"] == 15 / 20
    assert body["period"]["start"] == "2026-06-22"
    assert body["rows"][0]["key"] == "2026-06-22"
    assert body["as_of"] == "2026-06-30" and body["data_built_at"]


@pytest.mark.parametrize(
    "params", [{"filter_region": "West"}, {"outlet": "OUT00001"}, {"filter_region": "WST"}]
)
def test_out_of_scope_refused_never_rewritten(client, params):
    r = client.get("/metrics/fill_rate_cases", params={"region": "South", **params})
    assert r.status_code == 403
    assert r.json() == {
        "error": "out_of_scope",
        "message": "out of scope: this view is limited to South",
        "as_of": "2026-06-30",
    }


def test_other_region_warehouse_allowed_but_only_scoped_orders(client):
    r = client.get("/metrics/fill_rate_cases", params={"region": "South", "warehouse": "WH01"})
    assert r.status_code == 200
    assert (r.json()["total"]["numerator"], r.json()["total"]["count"]) == (10, 1)


@pytest.mark.parametrize(
    ("url", "status", "error"),
    [
        ("/metrics/profit", 404, "not_found"),
        ("/metrics/fill_rate_cases?region=Antarctica", 400, "invalid_request"),
        ("/metrics/fill_rate_cases?period=Q2%20FY27", 400, "invalid_request"),
        ("/metrics/on_time_rate?breakdown=category", 400, "invalid_request"),
    ],
)
def test_bad_requests_have_clear_errors(client, url, status, error):
    r = client.get(url)
    assert r.status_code == status
    assert r.json()["error"] == error and r.json()["message"]


def test_otif_sensitivity_table(client):
    body = client.get("/metrics/otif_rate/sensitivity").json()
    assert [row["tolerance"] for row in body["sensitivity"]] == [0.80, 0.85, 0.90, 0.95]


def test_metric_list_exposes_definitions(client):
    names = [m["name"] for m in client.get("/metrics").json()["metrics"]]
    assert names[0] == "fill_rate_cases" and len(names) == 6


def test_data_quality_findings_counted_from_db(client):
    body = client.get("/data-quality").json()
    by_id = {f["id"]: f for f in body["findings"]}
    assert (by_id["F-01"]["count"], by_id["F-01"]["out_of"]) == (1, 3)  # line 2 is 10/10
    assert all(f["summary"] and f["handling"] for f in body["findings"])
    assert body["as_of"] == "2026-06-30"


def test_data_quality_major_findings_lead_in_panel_order(client):
    findings = client.get("/data-quality").json()["findings"]
    major = [f["id"] for f in findings if f["major"]]
    assert major == ["F-01", "F-02", "F-08", "F-09", "F-15", "F-16", "F-17", "F-21",
                     "F-37", "F-38", "F-40"]  # fmt: skip
    assert [f["major"] for f in findings] == sorted((f["major"] for f in findings), reverse=True)


def test_data_quality_missing_values_render_as_na(client):
    f15 = next(f for f in client.get("/data-quality").json()["findings"] if f["id"] == "F-15")
    assert "held at n/a °C" in f15["summary"]  # fixture has no inventory snapshots


def test_excursion_tile_marked_indicative_with_caveat(client):
    body = client.get("/metrics/excursions_per_100_chilled").json()
    assert body["indicative"] is True
    assert body["caveat"]["findings"] == ["F-16", "F-17"]
    assert client.get("/metrics/fill_rate_cases").json()["indicative"] is False
