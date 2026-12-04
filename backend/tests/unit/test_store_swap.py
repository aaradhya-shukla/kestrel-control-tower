"""A rebuild must be visible to the running API without a restart (D-38)."""

from datetime import UTC, datetime, timedelta

import duckdb
import pytest
from fastapi.testclient import TestClient

from app.core import db
from app.main import app
from pipeline.build import build
from tests.conftest import make_pack
from tests.unit.test_metric_service import ROWS


def fill(client):
    return client.get("/metrics/fill_rate_cases").json()["total"]


def test_duckdb_reuses_its_instance_for_a_renamed_path(tmp_path):
    """Why stores are versioned: an atomic rename over the same path is not enough."""
    live = tmp_path / "live.duckdb"
    for path, v in ((live, 1), (tmp_path / "new.duckdb", 2)):
        con = duckdb.connect(str(path))
        con.execute(f"CREATE TABLE t AS SELECT {v} AS v")
        con.close()
    held = duckdb.connect(str(live), read_only=True)
    (tmp_path / "new.duckdb").replace(live)
    fresh = duckdb.connect(str(live), read_only=True)
    assert fresh.execute("SELECT v FROM t").fetchone() == (1,)  # stale while `held` is open
    fresh.close()
    held.close()


def test_rebuild_is_visible_to_the_running_api_without_restart(tmp_path, monkeypatch):
    data = tmp_path / "data"
    build(str(make_pack(tmp_path / "pack1", ROWS)), data)
    monkeypatch.setenv("DATA_DIR", str(data))
    client = TestClient(app)
    assert fill(client)["numerator"] == 23  # orders 1–3 deliver 8 + 10 + 5 cases

    held = db.connect()  # a request still in flight on the old store
    built_before = client.get("/health").json()["data_built_at"]

    changed = dict(ROWS, order_lines=[{**line, "delivered_qty": line["ordered_qty"]}
                                      for line in ROWS["order_lines"]])  # fmt: skip
    build(str(make_pack(tmp_path / "pack2", changed)), data)

    assert fill(client)["numerator"] == 30  # next request: new data, same process
    assert client.get("/health").json()["data_built_at"] != built_before
    assert held.execute("SELECT sum(delivered_cases) FROM marts.service_lines").fetchone() == (23,)
    held.close()


def _store(data, when):
    path = data / db.new_store_name(when)
    duckdb.connect(str(path)).close()
    return path


def test_cleanup_waits_for_the_grace_period_and_never_removes_live(tmp_path):
    t0 = datetime(2026, 12, 1, tzinfo=UTC)
    old = _store(tmp_path, t0)
    previous = _store(tmp_path, t0 + timedelta(minutes=30))
    live = _store(tmp_path, t0 + timedelta(minutes=55))
    db.publish(tmp_path, live)
    now = (t0 + timedelta(minutes=60)).timestamp()

    removed = db.cleanup(tmp_path, grace_seconds=600, now=now)

    # `old` was superseded 30 min ago (> 10 min grace); `previous` only 5 min ago
    assert removed == [old.name]
    assert previous.exists() and live.exists()
    assert db.cleanup(tmp_path, grace_seconds=0, now=now + 1e6) == [previous.name]
    assert live.exists() and db.live_store(tmp_path) == live


def test_live_store_kept_even_if_pointer_names_an_older_one(tmp_path):
    t0 = datetime(2026, 12, 1, tzinfo=UTC)
    pinned = _store(tmp_path, t0)
    _store(tmp_path, t0 + timedelta(minutes=1))  # e.g. built, then crashed before publishing
    db.publish(tmp_path, pinned)
    assert db.cleanup(tmp_path, grace_seconds=0, now=t0.timestamp() + 1e6) == []


def test_no_pointer_means_store_not_ready(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    with pytest.raises(db.StoreNotReady, match="run `kestrel build`"):
        db.connect()
