"""Application logging: requests, builds, ingest and ask produce log lines, and no key or
header value ever reaches the logs."""

import logging

import httpx
import pytest
import respx
from fastapi.testclient import TestClient

from app.core.logging import RedactSecrets
from app.llm.client import get_llm
from app.llm.fake import FakeLLM
from app.main import app
from pipeline.build import build
from pipeline.ingest.freight import ingest_freight
from pipeline.ingest.freight_client import FreightClient
from tests.conftest import make_pack
from tests.unit.test_freight_ingest import BASE, CARRIERS, invoice, page
from tests.unit.test_metric_service import ROWS

FAKE_ANTHROPIC = "sk-ant-fake-0123456789abcdef"
FAKE_PARTNER = "kp_fake_partner_key_0123456789"


@pytest.fixture
def data(tmp_path, monkeypatch, caplog):
    caplog.set_level(logging.DEBUG)
    monkeypatch.setenv("ANTHROPIC_API_KEY", FAKE_ANTHROPIC)
    monkeypatch.setenv("PARTNER_API_KEY", FAKE_PARTNER)
    d = tmp_path / "data"
    build(str(make_pack(tmp_path / "pack", ROWS)), d)
    monkeypatch.setenv("DATA_DIR", str(d))
    yield d
    app.dependency_overrides.clear()


def request_lines(caplog):
    return [r for r in caplog.records if r.name == "kestrel.request"]


def test_a_request_produces_one_line_with_path_status_and_region_only(data, caplog):
    caplog.clear()
    r = TestClient(app).get(
        "/metrics/fill_rate_cases", params={"region": "South", "period": "last_week"}
    )
    assert r.status_code == 200
    [line] = request_lines(caplog)
    msg = line.getMessage()
    assert line.levelno == logging.INFO
    assert msg.startswith("GET /metrics/fill_rate_cases status=200 duration_ms=")
    assert "region='South'" in msg
    assert "last_week" not in msg and "period" not in msg  # only region among query values


def test_out_of_scope_is_a_warning_and_other_4xx_info(data, caplog):
    caplog.clear()
    client = TestClient(app)
    client.get("/metrics/fill_rate_cases", params={"region": "South", "filter_region": "West"})
    client.get("/metrics/no_such_metric")
    refused, missing = request_lines(caplog)
    assert refused.levelno == logging.WARNING and "status=403" in refused.getMessage()
    assert "error=out_of_scope" in refused.getMessage()
    assert missing.levelno == logging.INFO and "status=404" in missing.getMessage()


def test_build_logs_mart_row_counts_and_the_store_file(data, caplog):
    setup = caplog.get_records("setup")  # the fixture ran the build
    build_lines = [r.getMessage() for r in setup if r.name == "kestrel.build"]
    assert any(m.startswith("mart marts.") and "rows=" in m for m in build_lines)
    assert any(m.startswith("build finished file=store_") for m in build_lines)


@respx.mock
def test_configured_keys_never_appear_in_the_logs(data, caplog):
    caplog.clear()
    client = TestClient(app)
    client.get("/health")

    # ask: tool calls, model latency, grounding, served_by; never the question's text
    fake = FakeLLM([[("on_time_rate", {})], lambda r: "On time, per the tool."])
    app.dependency_overrides[get_llm] = lambda: fake
    question = "How is on-time doing? secret-question-marker"
    assert client.post("/ask", json={"question": question}).status_code == 200

    # freight: a 429 retry, then a page; the key travels only in the X-API-Key header
    respx.get(f"{BASE}/v1/carriers").mock(side_effect=[
        httpx.Response(429, headers={"Retry-After": "0"}),
        httpx.Response(200, json={"data": CARRIERS}),
    ])  # fmt: skip
    respx.get(f"{BASE}/v1/freight_invoices").mock(return_value=page([invoice(1)], None))
    fc = FreightClient(BASE, FAKE_PARTNER, client=httpx.Client(), sleep=lambda s: None)
    ingest_freight(data, fc)

    text = caplog.text
    names = {r.name for r in caplog.records}
    assert {"kestrel.request", "kestrel.ask", "kestrel.freight"} <= names
    assert "tool call on_time_rate" in text and "grounding=" in text
    assert "retry /v1/carriers" in text and "freight run" in text
    assert FAKE_ANTHROPIC not in text and FAKE_PARTNER not in text
    assert "X-API-Key" not in text and "x-api-key" not in text
    assert "secret-question-marker" not in text and f"question_chars={len(question)}" in text


def test_redaction_filter_masks_a_key_that_slips_into_a_message(monkeypatch):
    monkeypatch.setenv("PARTNER_API_KEY", FAKE_PARTNER)
    record = logging.LogRecord("x", logging.ERROR, __file__, 1, "got %s", (FAKE_PARTNER,), None)
    RedactSecrets().filter(record)
    assert FAKE_PARTNER not in record.getMessage() and "[redacted]" in record.getMessage()
