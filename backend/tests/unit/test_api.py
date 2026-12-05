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
    freight = body["freight"]
    assert (freight["loaded"], freight["reason"]) == (False, "no_key")
    assert freight["message"].startswith("freight not loaded: PARTNER_API_KEY not set.")
    assert ".env" in freight["message"] and "docker compose up -d" in freight["message"]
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
    # the count is in the sentence (there is no separate Count column)
    assert by_id["F-01"]["summary"].startswith("1 of 3 order lines")
    count = by_id["F-14"]["count"]
    assert by_id["F-14"]["summary"].startswith(f"{count} codes, each on")
    assert body["as_of"] == "2026-06-30"


def test_data_quality_grouped_by_impact_in_panel_order(client):
    findings = client.get("/data-quality").json()["findings"]
    groups = [f["group_label"] for f in findings]
    order = ["Money at stake", "Affects numbers on this page", "Blocks metrics not shown",
             "Handled in cleaning"]  # fmt: skip
    assert list(dict.fromkeys(groups)) == order  # each group once, in this order
    by_group = {g: [f["id"] for f in findings if f["group_label"] == g] for g in order}
    assert by_group["Money at stake"] == ["F-09", "F-21", "F-47", "F-48"]
    assert by_group["Affects numbers on this page"] == [
        "F-01", "F-02", "F-08", "F-15", "F-16", "F-17", "F-51"]  # fmt: skip
    assert by_group["Blocks metrics not shown"] == ["F-37", "F-38", "F-40", "F-49", "F-50"]
    assert {"F-04", "F-14", "F-07", "KP-2377"} <= set(by_group["Handled in cleaning"])


def test_every_finding_has_a_stable_unique_id(client):
    ids = [f["id"] for f in client.get("/data-quality").json()["findings"]]
    assert "new" not in ids and len(ids) == len(set(ids))


def test_data_quality_missing_values_render_as_na(client):
    f15 = next(f for f in client.get("/data-quality").json()["findings"] if f["id"] == "F-15")
    assert "held at n/a °C" in f15["summary"]  # fixture has no inventory snapshots


def test_excursion_tile_marked_indicative_with_caveat(client):
    body = client.get("/metrics/excursions_per_100_chilled").json()
    assert body["indicative"] is True
    assert body["caveat"]["findings"] == ["F-16", "F-17"]
    assert client.get("/metrics/fill_rate_cases").json()["indicative"] is False


def test_sensitivity_uses_the_requested_on_time_window(tmp_path, monkeypatch):
    # two fully filled orders, one 45 min late: on time at the 60-min default, late at 30
    rows = {
        "outlets": [{"outlet_id": 1, "outlet_code": "OUT00001", "region_id": 1}],
        "products": [{"product_id": 1, "category": "Staples", "is_chilled": 0}],
        "orders": [
            {"order_id": i, "outlet_id": 1, "region_id": 1, "order_date": "2026-06-22",
             "order_status": "DELIVERED"} for i in (1, 2)
        ],
        "order_lines": [
            {"order_line_id": i, "order_id": i, "product_id": 1, "qty_uom": "CASE",
             "case_pack_at_order": 12, "ordered_qty": 10, "delivered_qty": 10} for i in (1, 2)
        ],
        "deliveries": [
            {"delivery_id": i, "order_id": i, "telematics_vendor": "TELEMATICS_A",
             "dispatch_datetime": "2026-06-22 06:00:00", "delay_minutes": delay}
            for i, delay in ((1, 45), (2, 0))
        ],
    }  # fmt: skip
    data = tmp_path / "data"
    build(str(make_pack(tmp_path / "pack", rows)), data)
    monkeypatch.setenv("DATA_DIR", str(data))
    client = TestClient(app)

    body = client.get("/metrics/otif_rate/sensitivity", params={"on_time_minutes": 30}).json()
    at_95 = next(r for r in body["sensitivity"] if r["tolerance"] == 0.95)
    assert body["params"] == {"tolerance": 0.95, "on_time_minutes": 30}
    assert body["total"]["value"] == at_95["value"] == 0.5
    default = client.get("/metrics/otif_rate/sensitivity").json()
    assert default["total"]["value"] == 1.0


def test_data_quality_is_national_and_refuses_a_region(client):
    assert client.get("/data-quality").json()["scope"] == "national"
    r = client.get("/data-quality", params={"region": "South"})
    assert r.status_code == 400
    assert r.json()["message"] == "/data-quality is national and does not take a region scope"


def test_lowest_fill_outlets_route_scoped(client):
    r = client.get("/analyses/lowest_fill_outlets", params={"region": "South", "min_orders": 1})
    assert r.status_code == 200
    body = r.json()
    assert body["scope"]["label"] == "South"
    assert {row["outlet_code"] for row in body["rows"]} == {"OUT00002"}
    assert client.get("/analyses/profit").status_code == 404
    for name in ("lowest_fill_warehouses", "lowest_fill_routes"):
        r = client.get(f"/analyses/{name}", params={"region": "South", "min_orders": 1})
        assert r.status_code == 200 and r.json()["view_average"]["label"] == "South average"


def test_explain_route_scoped_and_refuses_unknown_region(client):
    r = client.get("/explain", params={"region": "South", "period": "last_week"})
    assert r.status_code == 400  # the fixture has no South orders in the week before
    assert r.json()["message"] == "Fill rate (cases) has no data in one of the two periods in South"
    assert client.get("/explain", params={"region": "Antarctica"}).status_code == 400


# Unknown query parameters are refused with a 400, never silently ignored (final review).


def test_explain_with_unknown_filter_region_is_400_not_souths_numbers(client):
    r = client.get("/explain", params={"region": "South", "filter_region": "West"})
    assert r.status_code == 400
    body = r.json()
    assert body["error"] == "invalid_request"
    assert body["message"].startswith("/explain does not take ['filter_region']")
    assert body["as_of"] == "2026-06-30"


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("get", "/health", None),
        ("get", "/metrics", None),
        ("get", "/metrics/fill_rate_cases", None),
        ("get", "/metrics/otif_rate/sensitivity", None),
        ("get", "/explain", None),
        ("get", "/data-quality", None),
        ("get", "/ask/transcripts", None),
        ("post", "/ask", {"question": "fill rate?"}),
    ],
)
def test_every_route_rejects_unknown_query_params(client, method, path, body):
    kwargs = {"params": {"regoin": "West"}}
    if body is not None:
        kwargs["json"] = body
    r = getattr(client, method)(path, **kwargs)
    assert r.status_code == 400, r.text
    assert "['regoin']" in r.json()["message"]


def test_analysis_typo_param_rejected_by_registry(client):
    r = client.get("/analyses/lowest_fill_outlets", params={"min_order": 3})
    assert r.status_code == 400
    assert "min_order" in r.json()["message"]


@pytest.mark.parametrize(
    ("path", "params"),
    [
        ("/metrics/fill_rate_cases", {"breakdown": "region"}),
        (
            "/metrics/fill_rate_cases",
            {"region": "South", "period": "weeks:13", "breakdown": "week"},
        ),
        ("/metrics/otif_rate/sensitivity", {"region": "South", "period": "all_time"}),
        ("/metrics/on_time_rate", {"on_time_minutes": 30, "warehouse": "WH01"}),
        ("/analyses/lowest_fill_routes", {"region": "South", "period": "all_time", "n": 5}),
    ],
)
def test_declared_params_still_accepted(client, path, params):
    assert client.get(path, params=params).status_code == 200
