"""Ingest run log: one row per build or ingest run.

Kept in its own SQLite file, not in the DuckDB store: every build swaps the DuckDB file out,
which would wipe the history, and SQLite lets the background ingest write while API requests
read. Freight ingest state (cursor, invoices) will live alongside it for the same reasons.
"""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

INGEST_DB_NAME = "ingest.sqlite"

SCHEMA = """
CREATE TABLE IF NOT EXISTS ingest_runs (
    run_id      INTEGER PRIMARY KEY AUTOINCREMENT,
    source      TEXT NOT NULL,
    started_at  TEXT NOT NULL,
    finished_at TEXT,
    status      TEXT NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
    rows        INTEGER,
    error       TEXT
);
"""


@dataclass
class Run:
    run_id: int
    rows: int | None = None


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def connect(data_dir: Path) -> sqlite3.Connection:
    data_dir.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(data_dir / INGEST_DB_NAME)
    con.execute("PRAGMA journal_mode=WAL")
    con.executescript(SCHEMA)
    return con


@contextmanager
def record_run(data_dir: Path, source: str) -> Iterator[Run]:
    """Log a run: 'running' on entry, then 'succeeded' or 'failed' with the error message."""
    con = connect(data_dir)
    try:
        with con:
            cur = con.execute(
                "INSERT INTO ingest_runs (source, started_at, status) VALUES (?, ?, 'running')",
                (source, _now()),
            )
        run = Run(cur.lastrowid)
        try:
            yield run
        except BaseException as e:
            with con:
                con.execute(
                    "UPDATE ingest_runs SET status = 'failed', finished_at = ?, rows = ?, "
                    "error = ? WHERE run_id = ?",
                    (_now(), run.rows, f"{type(e).__name__}: {e}", run.run_id),
                )
            raise
        with con:
            con.execute(
                "UPDATE ingest_runs SET status = 'succeeded', finished_at = ?, rows = ? "
                "WHERE run_id = ?",
                (_now(), run.rows, run.run_id),
            )
    finally:
        con.close()


def last_runs(data_dir: Path, limit: int = 10) -> list[dict]:
    con = connect(data_dir)
    con.row_factory = sqlite3.Row
    try:
        rows = con.execute(
            "SELECT * FROM ingest_runs ORDER BY run_id DESC LIMIT ?", (limit,)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        con.close()
