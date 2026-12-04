import duckdb
import pytest

from app.core.db import live_store
from pipeline import build as build_mod
from pipeline.build import BuildError, build, source_db_path
from pipeline.cli import main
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


def test_failed_build_keeps_previous_live_file(tmp_path, monkeypatch):
    pack = make_pack(tmp_path / "pack")
    data = tmp_path / "data"
    first = build(str(pack), data)
    live_before = first.path.read_bytes()

    monkeypatch.setattr(build_mod, "LAYERS", ("raw",))
    monkeypatch.setattr(build_mod, "SQL_DIR", tmp_path / "broken_sql")
    (tmp_path / "broken_sql" / "raw").mkdir(parents=True)
    (tmp_path / "broken_sql" / "raw" / "01.sql").write_text("SELECT * FROM no_such_table;")
    with pytest.raises(duckdb.Error):
        build(str(pack), data)

    assert first.path.read_bytes() == live_before
    assert live_store(data) == first.path
    assert files(data) == ["current_store", "ingest.sqlite", "kestrel_ops.db", "store_*"]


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
