"""Freight client and ingest against a mocked partner API (respx)."""

import sqlite3

import httpx
import pytest
import respx

from pipeline.ingest.freight import ingest_freight
from pipeline.ingest.freight_client import (
    FIRST_PAGE_TIMEOUT,
    PAGE_TIMEOUT,
    FreightAuthError,
    FreightClient,
    FreightUnavailable,
)
from pipeline.ingest.run_log import last_runs

BASE = "http://partner.test"
CARRIERS = [
    {"carrier_id": "CR-101", "name": "Bluewheel", "mode": "SURFACE", "reefer_capable": True,
     "sla_hours": 24, "regions": ["West", "Central"]},
    {"carrier_id": "CR-102", "name": "Trident", "mode": "SURFACE", "reefer_capable": False,
     "sla_hours": 36, "regions": ["North"]},
]  # fmt: skip


def invoice(i, amount=18000, detention=500, status="PAID"):
    return {"invoice_id": f"FI-{i:07d}", "carrier_id": "CR-101", "carrier_name": "Bluewheel",
            "warehouse_code": "WH01", "route_code": "RT0001", "invoice_date": "2026-06-10",
            "service_date": "2026-06-08", "amount": amount, "currency": "INR",
            "fuel_surcharge_pct": 5.0, "detention_charge": detention, "distance_km": 10.0,
            "weight_kg": 100.0, "temperature_controlled": False, "status": status,
            "created_at_utc": "2026-06-10T04:00:00Z"}  # fmt: skip


def page(rows, nxt):
    return httpx.Response(200, json={"data": rows, "next_cursor": nxt, "page_size": len(rows)})


class Sleeps:
    def __init__(self):
        self.calls: list[float] = []

    def __call__(self, s: float) -> None:
        self.calls.append(s)


def client(sleeps=None, max_attempts=8):
    return FreightClient(BASE, "kp_test", client=httpx.Client(), sleep=sleeps or Sleeps(),
                         jitter=lambda a, b: 0.25, max_attempts=max_attempts)  # fmt: skip


def invoices_route(mock, responses_by_cursor):
    """responses_by_cursor: {cursor or None: [response, ...]} served in order per cursor."""
    queues = {k: list(v) for k, v in responses_by_cursor.items()}

    def handler(request):
        cursor = request.url.params.get("cursor")
        return queues[cursor].pop(0)

    return mock.get(f"{BASE}/v1/freight_invoices").mock(side_effect=handler)


@respx.mock
def test_429_waits_for_retry_after_then_succeeds():
    route = respx.get(f"{BASE}/v1/carriers").mock(side_effect=[
        httpx.Response(429, headers={"Retry-After": "2"}, json={"error": "rate_limited"}),
        httpx.Response(200, json={"data": CARRIERS, "count": 2}),
    ])  # fmt: skip
    sleeps = Sleeps()
    assert client(sleeps).carriers() == CARRIERS
    assert sleeps.calls == [2.0] and route.call_count == 2


@respx.mock
def test_503_backs_off_exponentially_with_jitter():
    respx.get(f"{BASE}/v1/carriers").mock(side_effect=[
        httpx.Response(503), httpx.Response(503), httpx.Response(200, json={"data": []}),
    ])  # fmt: skip
    sleeps = Sleeps()
    client(sleeps).carriers()
    assert sleeps.calls == [0.5 + 0.25, 1.0 + 0.25]  # base * 2^attempt + jitter


@respx.mock
def test_attempts_are_capped():
    respx.get(f"{BASE}/v1/carriers").mock(return_value=httpx.Response(503))
    with pytest.raises(FreightUnavailable, match="still failing after 3 attempts"):
        client(max_attempts=3).carriers()


@respx.mock
def test_bad_key_is_not_retried():
    route = respx.get(f"{BASE}/v1/carriers").mock(return_value=httpx.Response(401))
    with pytest.raises(FreightAuthError, match="rejected PARTNER_API_KEY"):
        client().carriers()
    assert route.call_count == 1


@respx.mock
def test_first_page_gets_the_longer_timeout_and_the_key_header():
    seen = []

    def handler(request):
        seen.append((request.url.params.get("cursor"), request.extensions["timeout"]["read"],
                     request.headers["X-API-Key"]))  # fmt: skip
        return page([invoice(0)], "cur_1") if len(seen) == 1 else page([invoice(1)], None)

    respx.get(f"{BASE}/v1/freight_invoices").mock(side_effect=handler)
    list(client().pages())
    assert seen == [(None, FIRST_PAGE_TIMEOUT, "kp_test"), ("cur_1", PAGE_TIMEOUT, "kp_test")]


@respx.mock
def test_ingest_stores_paise_and_rupees_and_carriers(tmp_path):
    respx.get(f"{BASE}/v1/carriers").mock(return_value=httpx.Response(200, json={"data": CARRIERS}))
    invoices_route(respx, {None: [page([invoice(0, amount=18000, detention=32000)], None)]})
    result = ingest_freight(tmp_path, client())
    con = sqlite3.connect(tmp_path / "ingest.sqlite")
    row = con.execute("SELECT amount_paise, amount_inr, detention_paise, detention_inr "
                      "FROM freight_invoices").fetchone()  # fmt: skip
    assert row == (18000, 180.0, 32000, 320.0)  # paise / 100
    assert con.execute("SELECT carrier_id, reefer_capable, regions FROM carriers ORDER BY 1"
                       ).fetchall() == [("CR-101", 1, '["West", "Central"]'),
                                        ("CR-102", 0, '["North"]')]  # fmt: skip
    assert (result.pages, result.invoices, result.total) == (1, 1, 1)
    [run] = last_runs(tmp_path)
    assert (run["source"], run["status"], run["rows"]) == ("freight", "succeeded", 1)


@respx.mock
def test_a_failed_walk_resumes_from_the_last_good_cursor_without_double_counting(tmp_path):
    respx.get(f"{BASE}/v1/carriers").mock(return_value=httpx.Response(200, json={"data": CARRIERS}))
    route = invoices_route(respx, {
        None: [page([invoice(0), invoice(1)], "cur_2")],
        "cur_2": [httpx.Response(503)] * 3 + [page([invoice(2)], "cur_3")],
        "cur_3": [page([invoice(3)], None)],
    })  # fmt: skip
    with pytest.raises(FreightUnavailable):
        ingest_freight(tmp_path, client(max_attempts=3))  # page 2 fails three times
    con = sqlite3.connect(tmp_path / "ingest.sqlite")
    assert con.execute("SELECT cursor, complete FROM freight_cursor").fetchone() == ("cur_2", 0)
    assert con.execute("SELECT count(*) FROM freight_invoices").fetchone() == (2,)
    failed = last_runs(tmp_path)[0]
    assert (failed["status"], failed["rows"]) == ("failed", 2)

    result = ingest_freight(tmp_path, client())  # resumes at cur_2, not the start
    assert result.resumed_from == "cur_2" and result.invoices == 2 and result.total == 4
    cursors = [c.request.url.params.get("cursor") for c in route.calls]
    assert cursors == [None, "cur_2", "cur_2", "cur_2", "cur_2", "cur_3"]
    assert con.execute("SELECT cursor, complete FROM freight_cursor").fetchone() == (None, 1)


@respx.mock
def test_a_repeated_full_walk_upserts(tmp_path):
    respx.get(f"{BASE}/v1/carriers").mock(return_value=httpx.Response(200, json={"data": CARRIERS}))
    refreshed = [invoice(0, status="DISPUTED"), invoice(1)]
    invoices_route(respx, {None: [page([invoice(0), invoice(1)], None), page(refreshed, None)]})
    ingest_freight(tmp_path, client())
    second = ingest_freight(tmp_path, client())  # complete walk -> refresh from the top
    assert second.resumed_from is None and second.total == 2
    con = sqlite3.connect(tmp_path / "ingest.sqlite")
    assert con.execute("SELECT status FROM freight_invoices WHERE invoice_id = 'FI-0000000'"
                       ).fetchone() == ("DISPUTED",)  # fmt: skip


@respx.mock
def test_retries_and_waits_are_counted():
    respx.get(f"{BASE}/v1/carriers").mock(side_effect=[
        httpx.Response(429, headers={"Retry-After": "2"}), httpx.Response(503),
        httpx.Response(200, json={"data": []}),
    ])  # fmt: skip
    c = client()
    c.carriers()
    assert (c.requests, c.retries) == (3, {"429": 1, "5xx": 1, "network": 0})
    assert c.waited == pytest.approx(2.0 + 0.5 * 2 + 0.25)  # Retry-After; backoff at attempt 1
