import sqlite3

import duckdb
import pytest

from app.core.db import live_store
from pipeline import build as build_mod
from pipeline.build import BuildError, build, source_db_path
from pipeline.cli import main
from pipeline.ingest.run_log import last_runs
from tests.conftest import make_pack

RAW_TABLES = {
    "regions",
    "warehouses",
    "routes",
    "salespeople",
    "outlets",
    "products",
    "product_price_history",
    "promotions",
    "orders",
    "order_lines",
    "deliveries",
    "inventory_snapshots",
    "returns_credit_notes",
    "freight_invoices",  # from ingest.sqlite, empty before the first freight ingest
    "carriers",
}


def test_pack_path_unset_names_variable_and_file():
    with pytest.raises(BuildError, match=r"PACK_PATH is not set.*<PACK_PATH>/data/kestrel_ops\.db"):
        source_db_path(None)


def test_pack_path_wrong_names_expected_file(tmp_path):
    with pytest.raises(BuildError, match=r"has no data/kestrel_ops\.db"):
        source_db_path(str(tmp_path))


def test_cli_reports_missing_pack_path_without_traceback(monkeypatch, capsys):
    monkeypatch.delenv("PACK_PATH", raising=False)
    assert main(["build"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("kestrel: PACK_PATH is not set")
    assert "Traceback" not in err


def test_build_copies_source_and_creates_all_raw_tables(tmp_path):
    pack = make_pack(tmp_path / "pack", {"regions": [{"region_id": 1, "region_name": "West"}]})
    source = pack / "data" / "kestrel_ops.db"
    before = source.read_bytes()

    result = build(str(pack), tmp_path / "data")

    assert (tmp_path / "data" / "kestrel_ops.db").read_bytes() == before
    assert source.read_bytes() == before
    con = duckdb.connect(str(result.path), read_only=True)
    tables = {
        t
        for (t,) in con.execute(
            "SELECT table_name FROM information_schema.tables WHERE table_schema = 'raw'"
        ).fetchall()
    }
    assert tables == RAW_TABLES
    assert con.execute("SELECT raw_rows FROM build_info").fetchone() == (1,)
    con.close()


def files(data):
    return sorted("store_*" if p.name.startswith("store_") else p.name for p in data.iterdir())


def test_build_publishes_a_new_store_and_leaves_no_temp_files(tmp_path):
    pack = make_pack(tmp_path / "pack")
    data = tmp_path / "data"
    first = build(str(pack), data)
    second = build(str(pack), data)
    assert first.path != second.path
    assert live_store(data) == second.path
    # the previous store stays for the grace period; nothing half-built is left behind
    assert files(data) == ["current_store", "ingest.sqlite", "kestrel_ops.db", "store_*", "store_*"]


def _break_clean_layer(tmp_path, monkeypatch):
    monkeypatch.setattr(build_mod, "LAYERS", ("clean",))
    monkeypatch.setattr(build_mod, "SQL_DIR", tmp_path / "broken_sql")
    (tmp_path / "broken_sql" / "clean").mkdir(parents=True)
    (tmp_path / "broken_sql" / "clean" / "01.sql").write_text("SELECT * FROM no_such_table;")


def test_failed_build_keeps_previous_store_and_removes_the_copy(tmp_path, monkeypatch):
    pack = make_pack(tmp_path / "pack")
    data = tmp_path / "data"
    first = build(str(pack), data)
    live_before = first.path.read_bytes()

    _break_clean_layer(tmp_path, monkeypatch)
    with pytest.raises(duckdb.Error):
        build(str(pack), data)

    assert first.path.read_bytes() == live_before
    assert live_store(data) == first.path
    assert files(data) == ["current_store", "ingest.sqlite", "store_*"]
    [failed, _] = last_runs(data, limit=2)
    assert failed["status"] == "failed" and "no_such_table" in failed["error"]


def test_cli_build_failure_is_one_line_without_traceback(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PACK_PATH", str(make_pack(tmp_path / "pack")))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    _break_clean_layer(tmp_path, monkeypatch)
    assert main(["build"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("kestrel: build failed: CatalogException: ")
    assert err.count("\n") == 1 and "Traceback" not in err
    assert not (tmp_path / "data" / "kestrel_ops.db").exists()


def test_missing_source_table_fails_clearly(tmp_path, capsys, monkeypatch):
    pack = make_pack(tmp_path / "pack")
    con = sqlite3.connect(pack / "data" / "kestrel_ops.db")
    con.execute("DROP TABLE promotions")
    con.commit()
    con.close()
    monkeypatch.setenv("PACK_PATH", str(pack))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    assert main(["build"]) == 1
    assert "source table 'promotions' is missing" in capsys.readouterr().err


def test_build_needs_no_extension_download(tmp_path, monkeypatch):
    """Offline: any attempt to fetch a DuckDB extension would hit a dead repository."""
    real_connect = duckdb.connect

    def offline_connect(database=":memory:", *args, **kwargs):
        config = {
            "extension_directory": str(tmp_path / "no_extensions"),
            "custom_extension_repository": "http://127.0.0.1:9",
            "autoinstall_known_extensions": False,
            "autoload_known_extensions": False,
        }
        return real_connect(database, *args, config=config, **kwargs)

    monkeypatch.setattr(build_mod.duckdb, "connect", offline_connect)
    result = build(
        str(make_pack(tmp_path / "pack", {"regions": [{"region_id": 1}]})), tmp_path / "d"
    )
    assert result.raw_rows == 1


def test_wrong_pack_path_message_names_the_users_path(tmp_path):
    with pytest.raises(
        BuildError, match=r"PACK_PATH is set to '/Users/me/pack'.*/Users/me/pack/data"
    ):
        source_db_path(str(tmp_path), shown_as="/Users/me/pack")


def test_serve_with_missing_pack_path_exits_cleanly(monkeypatch, capsys):
    monkeypatch.delenv("PACK_PATH", raising=False)
    assert main(["serve"]) == 1
    err = capsys.readouterr().err
    assert err.startswith("kestrel: PACK_PATH is not set") and "Traceback" not in err


ORDERS = {
    "orders": [
        {"order_id": 1, "outlet_id": 1, "order_date": "2025-03-04"},
        {"order_id": 2, "outlet_id": 1, "order_date": "2026-05-17"},
    ]
}


def _build_info(result):
    con = duckdb.connect(str(result.path), read_only=True)
    try:
        return con.execute("SELECT as_of, data_start, dates_source FROM build_info").fetchone()
    finally:
        con.close()


def test_dates_derived_from_order_dates_without_override(tmp_path, monkeypatch):
    monkeypatch.delenv("KESTREL_AS_OF")
    monkeypatch.delenv("KESTREL_DATA_START")
    result = build(str(make_pack(tmp_path / "pack", ORDERS)), tmp_path / "data")
    as_of, start, source = _build_info(result)
    assert (as_of.isoformat(), start.isoformat(), source) == (
        "2026-05-17",
        "2025-03-04",
        "derived from order dates",
    )


def test_env_override_recorded(tmp_path, monkeypatch):
    monkeypatch.setenv("KESTREL_AS_OF", "2026-04-30")
    monkeypatch.delenv("KESTREL_DATA_START")
    result = build(str(make_pack(tmp_path / "pack", ORDERS)), tmp_path / "data")
    as_of, start, source = _build_info(result)
    assert (as_of.isoformat(), start.isoformat(), source) == (
        "2026-04-30",
        "2025-03-04",
        "env override",
    )


@pytest.mark.parametrize(
    ("env", "message"),
    [
        ({"KESTREL_AS_OF": "30/06/2026"}, "must be YYYY-MM-DD"),
        ({"KESTREL_AS_OF": "2024-01-01"}, "is after the as-of date"),
        ({}, "the source has no orders"),
    ],
)
def test_bad_dates_fail_in_one_line(tmp_path, monkeypatch, capsys, env, message):
    monkeypatch.delenv("KESTREL_AS_OF")
    monkeypatch.delenv("KESTREL_DATA_START")
    for k, v in env.items():
        monkeypatch.setenv(k, v)
    rows = ORDERS if env else {}
    monkeypatch.setenv("PACK_PATH", str(make_pack(tmp_path / "pack", rows)))
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "data"))
    assert main(["build"]) == 1
    err = capsys.readouterr().err
    assert message in err and err.count("\n") == 1
