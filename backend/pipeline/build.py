"""Copy the ops DB out of the pack, build DuckDB into a new file, then atomically swap it in.

The API opens a fresh read-only connection per request, so readers holding the old file
keep reading the old inode until they close; new requests see the new file.
"""

import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

import duckdb

from app.core.db import STORE_NAME as LIVE_NAME
from pipeline.ingest.run_log import record_run

SOURCE_NAME = "kestrel_ops.db"
SQL_DIR = Path(__file__).parent / "sql"
LAYERS = ("raw", "clean", "marts")


class BuildError(Exception):
    """A configuration problem, reported to the user as one line without a stack trace."""


@dataclass(frozen=True)
class BuildResult:
    path: Path
    seconds: float
    raw_rows: int


def source_db_path(pack_path: str | None, shown_as: str | None = None) -> Path:
    """`shown_as` is the path the user set, when it differs from ours (e.g. mounted in Docker)."""
    if not pack_path:
        raise BuildError(
            "PACK_PATH is not set. Set it to the assignment pack folder "
            f"(expected file: <PACK_PATH>/data/{SOURCE_NAME})."
        )
    path = Path(pack_path).expanduser() / "data" / SOURCE_NAME
    if not path.is_file():
        where = shown_as or pack_path
        raise BuildError(
            f"PACK_PATH is set to {where!r}, but it has no data/{SOURCE_NAME} "
            f"(expected {Path(where) / 'data' / SOURCE_NAME})."
        )
    return path


def copy_source(source: Path, data_dir: Path) -> Path:
    """Copy the SQLite file into the data folder. The source is only ever read."""
    data_dir.mkdir(parents=True, exist_ok=True)
    dest = data_dir / SOURCE_NAME
    tmp = data_dir / f"{SOURCE_NAME}.copying"
    shutil.copyfile(source, tmp)
    os.replace(tmp, dest)
    return dest


def _remove(path: Path) -> None:
    for p in (path, path.with_name(path.name + ".wal")):
        p.unlink(missing_ok=True)


def build_duckdb(sqlite_path: Path, live_path: Path) -> BuildResult:
    started = time.perf_counter()
    tmp = live_path.with_name(f"{live_path.stem}.building.duckdb")
    _remove(tmp)
    con = duckdb.connect(str(tmp))
    try:
        con.execute("INSTALL sqlite; LOAD sqlite;")
        quoted = str(sqlite_path).replace("'", "''")
        con.execute(f"ATTACH '{quoted}' AS src (TYPE sqlite, READ_ONLY)")
        for layer in LAYERS:
            con.execute(f"CREATE SCHEMA {layer}")
            for sql_file in sorted((SQL_DIR / layer).glob("*.sql")):
                con.execute(sql_file.read_text())
        con.execute("DETACH src")
        raw_rows = sum(
            con.execute(f"SELECT count(*) FROM raw.{t}").fetchone()[0]
            for (t,) in con.execute(
                "SELECT table_name FROM information_schema.tables WHERE table_schema = 'raw'"
            ).fetchall()
        )
        seconds = time.perf_counter() - started
        con.execute(
            "CREATE TABLE build_info AS SELECT current_timestamp AS built_at, "
            "?::DOUBLE AS build_seconds, ?::BIGINT AS raw_rows",
            [seconds, raw_rows],
        )
        con.execute("CHECKPOINT")
    except BaseException:
        con.close()
        _remove(tmp)
        raise
    con.close()
    os.replace(tmp, live_path)
    return BuildResult(live_path, time.perf_counter() - started, raw_rows)


def build(pack_path: str | None, data_dir: Path, shown_as: str | None = None) -> BuildResult:
    """Full build. Config errors are raised before anything is logged or written."""
    source = source_db_path(pack_path, shown_as)
    started = time.perf_counter()
    with record_run(data_dir, "ops_db") as run:
        result = build_duckdb(copy_source(source, data_dir), data_dir / LIVE_NAME)
        run.rows = result.raw_rows
    return BuildResult(result.path, time.perf_counter() - started, result.raw_rows)
