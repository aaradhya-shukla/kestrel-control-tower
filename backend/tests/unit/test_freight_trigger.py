"""A successful freight ingest rebuilds the store; the running API sees the invoices at once."""

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.api.routes.health import freight_status
from app.core import db
from app.main import app
from pipeline.build import build
from pipeline.cli import ingest_and_rebuild
from pipeline.ingest.freight_client import FreightClient
from tests.conftest import make_pack
from tests.unit.test_freight_ingest import CARRIERS, invoice, page
from tests.unit.test_metric_service import ROWS

BASE = "http://partner.test"


@pytest.fixture
def running(tmp_path, monkeypatch):
    data = tmp_path / "data"
    build(str(make_pack(tmp_path / "pack", ROWS)), data)
    monkeypatch.setenv("DATA_DIR", str(data))
    monkeypatch.setenv("PARTNER_API_KEY", "kp_test")
    monkeypatch.setenv("PARTNER_API_URL", BASE)
    return TestClient(app)


def invoices_held() -> int:
    con = db.connect()
    try:
        return con.execute("SELECT count(*) FROM clean.freight_invoices").fetchone()[0]
    finally:
        con.close()


@respx.mock
def test_ingest_rebuilds_and_the_running_api_sees_it(running):
    before = running.get("/health").json()
    assert before["freight"]["message"] == "freight not loaded: no ingest has run yet"
    assert invoices_held() == 0
    held = db.connect()  # a request in flight on the old store

    respx.get(f"{BASE}/v1/carriers").mock(return_value=httpx.Response(200, json={"data": CARRIERS}))
    respx.get(f"{BASE}/v1/freight_invoices").mock(
        return_value=page([invoice(0), invoice(1, status="DISPUTED")], None)
    )
    client = FreightClient(BASE, "kp_test", client=httpx.Client(), sleep=lambda s: None)
    assert ingest_and_rebuild(client) is True

    after = running.get("/health").json()  # same app, no restart
    assert after["store"] != before["store"]
    assert after["freight"]["loaded"] is True and after["freight"]["rows"] == 2
    assert invoices_held() == 2
    assert held.execute("SELECT count(*) FROM clean.freight_invoices").fetchone() == (0,)
    held.close()


@respx.mock
def test_a_failed_ingest_keeps_the_store_and_says_why(running, capsys):
    respx.get(f"{BASE}/v1/carriers").mock(return_value=httpx.Response(401))
    store = running.get("/health").json()["store"]
    client = FreightClient(BASE, "kp_bad", client=httpx.Client(), sleep=lambda s: None)
    assert ingest_and_rebuild(client) is False
    assert "rejected PARTNER_API_KEY" in capsys.readouterr().err
    body = running.get("/health").json()
    assert body["store"] == store
    assert body["freight"]["message"].startswith(
        "partner API rejected PARTNER_API_KEY, last attempt"
    )


def run(status, started="2026-12-05T10:00:00+00:00", finished=None, error=None, rows=None):
    return {"source": "freight", "status": status, "started_at": started,
            "finished_at": finished, "error": error, "rows": rows}  # fmt: skip


@pytest.mark.parametrize(
    ("runs", "loaded", "message"),
    [
        ([], False, "freight not loaded: no ingest has run yet"),
        ([run("running")], False, "first load in progress"),
        ([run("running"), run("succeeded", finished="T1", rows=5)], True, "loaded T1; refreshing"),
        ([run("failed", error="FreightUnavailable: ...")], False,
         "partner API unreachable, last attempt 2026-12-05T10:00:00+00:00"),
        ([run("failed", error="x"), run("succeeded", finished="T1", rows=5)], True,
         "partner API unreachable, last attempt 2026-12-05T10:00:00+00:00; showing the load "
         "from T1"),
    ],
)  # fmt: skip
def test_freight_status_messages(runs, loaded, message):
    s = freight_status("kp", runs)
    assert (s["loaded"], s["message"]) == (loaded, message)


def test_no_key_message_says_what_to_do_without_the_key():
    s = freight_status(None, [])
    assert s["reason"] == "no_key"
    assert s["message"].startswith("freight not loaded: PARTNER_API_KEY not set.")
    for hint in ('README, "Partner API key"', ".env", "docker compose up -d", "make dev"):
        assert hint in s["message"]


def test_no_ingest_yet_is_unchanged():
    assert freight_status("k", [])["message"] == "freight not loaded: no ingest has run yet"
