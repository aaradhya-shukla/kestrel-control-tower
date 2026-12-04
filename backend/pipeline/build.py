"""Copy the ops DB out of the pack, build DuckDB into a new versioned file, then publish it.

Each build writes `store_<timestamp>.duckdb` and atomically repoints `current_store` at it
(see app/core/db.py for why the path must change on every build). Readers of the previous
store keep their snapshot; the next request opens the new one.
"""

import os
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

import duckdb

from app.core import db as store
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


def build_duckdb(
    sqlite_path: Path, data_dir: Path, grace_seconds: float = store.GRACE_SECONDS
) -> BuildResult:
    """Build a new store, publish it as live, then clean up long-superseded stores."""
    started = time.perf_counter()
    data_dir.mkdir(parents=True, exist_ok=True)
    for leftover in data_dir.glob(f"{store.STORE_PREFIX}*{store.BUILDING_SUFFIX}*"):
        leftover.unlink()  # from a build that crashed; never live
    final = data_dir / store.new_store_name()
    tmp = final.with_name(final.stem + store.BUILDING_SUFFIX + store.STORE_SUFFIX)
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
    os.replace(tmp, final)
    store.publish(data_dir, final)
    store.cleanup(data_dir, grace_seconds)
    return BuildResult(final, time.perf_counter() - started, raw_rows)


def build(pack_path: str | None, data_dir: Path, shown_as: str | None = None) -> BuildResult:
    """Full build. Config errors are raised before anything is logged or written."""
    source = source_db_path(pack_path, shown_as)
    started = time.perf_counter()
    with record_run(data_dir, "ops_db") as run:
        result = build_duckdb(copy_source(source, data_dir), data_dir)
        run.rows = result.raw_rows
    return BuildResult(result.path, time.perf_counter() - started, result.raw_rows)
