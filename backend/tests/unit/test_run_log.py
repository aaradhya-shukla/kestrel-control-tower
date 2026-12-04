import pytest

from pipeline.build import BuildError, build
from pipeline.ingest.run_log import last_runs, record_run
from tests.conftest import make_pack


def test_successful_run_logged_with_rows(tmp_path):
    with record_run(tmp_path, "freight") as run:
        run.rows = 42
    [row] = last_runs(tmp_path)
    assert row["source"] == "freight"
    assert row["status"] == "succeeded"
    assert row["rows"] == 42
    assert row["started_at"] <= row["finished_at"]
    assert row["error"] is None


def test_failed_run_logged_with_error_and_reraised(tmp_path):
    with pytest.raises(ConnectionError), record_run(tmp_path, "freight") as run:
        run.rows = 7
        raise ConnectionError("partner API unreachable")
    [row] = last_runs(tmp_path)
    assert row["status"] == "failed"
    assert row["rows"] == 7
    assert row["error"] == "ConnectionError: partner API unreachable"
    assert row["finished_at"] is not None


def test_runs_listed_newest_first(tmp_path):
    for source in ("ops_db", "freight"):
        with record_run(tmp_path, source):
            pass
    assert [r["source"] for r in last_runs(tmp_path)] == ["freight", "ops_db"]


def test_build_writes_a_run_row(tmp_path):
    pack = make_pack(tmp_path / "pack", {"regions": [{"region_id": 1}]})
    build(str(pack), tmp_path / "data")
    [row] = last_runs(tmp_path / "data")
    assert (row["source"], row["status"], row["rows"]) == ("ops_db", "succeeded", 1)


def test_config_error_writes_nothing(tmp_path):
    with pytest.raises(BuildError):
        build(None, tmp_path / "data")
    assert not (tmp_path / "data").exists()
