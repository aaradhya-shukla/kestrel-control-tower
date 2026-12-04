"""Shared fixtures: tiny ops DBs built from the real source schema (no client data)."""

import sqlite3
from collections.abc import Callable
from pathlib import Path

import duckdb
import pytest

from pipeline.build import build_duckdb

SCHEMA = Path(__file__).parent / "fixtures" / "ops_schema.sql"

Rows = dict[str, list[dict]]


def write_ops_db(path: Path, rows: Rows) -> Path:
    """Create a SQLite file with all 13 source tables; columns not given are NULL."""
    con = sqlite3.connect(path)
    con.executescript(SCHEMA.read_text())
    for table, records in rows.items():
        for rec in records:
            cols = ", ".join(rec)
            marks = ", ".join("?" * len(rec))
            con.execute(f"INSERT INTO {table} ({cols}) VALUES ({marks})", list(rec.values()))
    con.commit()
    con.close()
    return path


def make_pack(root: Path, rows: Rows | None = None) -> Path:
    (root / "data").mkdir(parents=True)
    write_ops_db(root / "data" / "kestrel_ops.db", rows or {})
    return root


@pytest.fixture(autouse=True)
def brief_dates(monkeypatch):
    """Fixture stores hold a handful of orders whose dates don't define a meaningful window,
    so unit tests build with the brief's window via the env override. Derivation from the data
    is tested on its own (test_build.py) and on the real store (tests/realdata)."""
    monkeypatch.setenv("KESTREL_AS_OF", "2026-06-30")
    monkeypatch.setenv("KESTREL_DATA_START", "2025-01-01")


@pytest.fixture
def built(tmp_path: Path) -> Callable[[Rows], duckdb.DuckDBPyConnection]:
    """Build DuckDB from the given rows and return a read-only connection to it."""
    cons = []

    def _build(rows: Rows) -> duckdb.DuckDBPyConnection:
        src = write_ops_db(tmp_path / "ops.db", rows)
        result = build_duckdb(src, tmp_path / "data")
        con = duckdb.connect(str(result.path), read_only=True)
        cons.append(con)
        return con

    yield _build
    for con in cons:
        con.close()
