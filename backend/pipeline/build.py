"""Copy the ops DB out of the pack, build DuckDB into a new versioned file, then publish it.

Each build writes `store_<timestamp>.duckdb` and atomically repoints `current_store` at it
(see app/core/db.py for why the path must change on every build). Readers of the previous
store keep their snapshot; the next request opens the new one.
"""

import logging
import os
import shutil
import time
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import duckdb

from app.core import db as store
from app.core.config import get_settings
from pipeline.ingest.run_log import INGEST_DB_NAME, record_run
from pipeline.load_sqlite import load_ingest, load_raw

log = logging.getLogger("kestrel.build")

SOURCE_NAME = "kestrel_ops.db"
SQL_DIR = Path(__file__).parent / "sql"
LAYERS = ("clean", "marts")  # raw is loaded by load_sqlite; these run as SQL files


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


def _data_dates(con: duckdb.DuckDBPyConnection) -> tuple[date, date, str]:
    """As-of = the latest order date, data start = the earliest (orders, not deliveries or
    returns, which run past the as-of date). KESTREL_AS_OF / KESTREL_DATA_START override."""
    settings = get_settings()
    first, last = con.execute(
        "SELECT min(order_date), max(order_date) FROM clean.orders"
    ).fetchone()
    try:
        as_of = date.fromisoformat(settings.as_of_override) if settings.as_of_override else last
        start = (
            date.fromisoformat(settings.data_start_override)
            if settings.data_start_override
            else first
        )
    except ValueError as e:
        raise BuildError(f"KESTREL_AS_OF / KESTREL_DATA_START must be YYYY-MM-DD ({e})") from None
    if as_of is None or start is None:
        raise BuildError(
            "cannot derive the as-of date: the source has no orders "
            "(set KESTREL_AS_OF and KESTREL_DATA_START)"
        )
    if start > as_of:
        raise BuildError(f"data start {start} is after the as-of date {as_of}")
    overridden = settings.as_of_override or settings.data_start_override
    return as_of, start, "env override" if overridden else "derived from order dates"


def _mart_rows(con: duckdb.DuckDBPyConnection) -> list[tuple[str, int]]:
    tables = con.execute(
        "SELECT table_name FROM information_schema.tables WHERE table_schema = 'marts' "
        "ORDER BY table_name"
    ).fetchall()
    return [
        (f"marts.{t}", con.execute(f'SELECT count(*) FROM marts."{t}"').fetchone()[0])
        for (t,) in tables
    ]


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
        con.execute("CREATE SCHEMA raw")
        raw_rows = load_raw(con, sqlite_path, data_dir)
        load_ingest(con, data_dir / INGEST_DB_NAME, data_dir)  # freight, empty until ingested
        for layer in LAYERS:
            con.execute(f"CREATE SCHEMA {layer}")
            for sql_file in sorted((SQL_DIR / layer).glob("*.sql")):
                con.execute(sql_file.read_text())
        for table, rows in _mart_rows(con):
            log.info("mart %s rows=%d", table, rows)
        as_of, data_start, dates_source = _data_dates(con)
        seconds = time.perf_counter() - started
        con.execute(
            "CREATE TABLE build_info AS SELECT current_timestamp AS built_at, "
            "?::DOUBLE AS build_seconds, ?::BIGINT AS raw_rows, ?::DATE AS as_of, "
            "?::DATE AS data_start, ?::VARCHAR AS dates_source",
            [seconds, raw_rows, as_of, data_start, dates_source],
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
    result = BuildResult(final, time.perf_counter() - started, raw_rows)
    log.info(
        "store built file=%s raw_rows=%d duration_s=%.2f", final.name, raw_rows, result.seconds
    )
    return result


def build(pack_path: str | None, data_dir: Path, shown_as: str | None = None) -> BuildResult:
    """Full build. Config errors are raised before anything is logged or written. On any other
    failure the copied database is removed and the previous store keeps serving."""
    try:
        source = source_db_path(pack_path, shown_as)
    except BuildError as e:
        log.error("build not started: %s", e)
        raise
    started = time.perf_counter()
    log.info("build started source=%s data_dir=%s", SOURCE_NAME, data_dir)
    try:
        with record_run(data_dir, "ops_db") as run:
            copied = copy_source(source, data_dir)
            try:
                result = build_duckdb(copied, data_dir)
            except BaseException:
                copied.unlink(missing_ok=True)
                raise
            run.rows = result.raw_rows
    except Exception:
        log.exception("build failed after %.2fs; the previous store keeps serving",
                      time.perf_counter() - started)  # fmt: skip
        raise
    seconds = time.perf_counter() - started
    log.info("build finished file=%s duration_s=%.2f (copy included)", result.path.name, seconds)
    return BuildResult(result.path, seconds, result.raw_rows)


def rebuild(data_dir: Path) -> BuildResult:
    """Rebuild the store from the database already copied into DATA_DIR, e.g. after a freight
    ingest, so the new invoices reach the running API (versioned store, no restart)."""
    copied = data_dir / SOURCE_NAME
    if not copied.is_file():
        raise BuildError(f"no copied database at {copied}; run `kestrel build` first")
    log.info("rebuild started data_dir=%s", data_dir)
    try:
        with record_run(data_dir, "rebuild") as run:
            result = build_duckdb(copied, data_dir)
            run.rows = result.raw_rows
    except Exception:
        log.exception("rebuild failed; the previous store keeps serving")
        raise
    return result
