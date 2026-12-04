"""The analytical store: versioned DuckDB files plus a pointer to the live one (D-38).

Why versioned: DuckDB caches one database instance per path inside a process. After an atomic
rename over the same path, a new connection still gets the cached instance, and the old data,
for as long as any connection to it is open, which under steady traffic is always. Each build
therefore writes a new file, `store_<UTC timestamp>.duckdb`, and atomically repoints
`current_store` at it. Every request reads the pointer and opens a fresh read-only connection
to that path, so the next request after a build sees the new data with no restart.

Superseded stores are deleted by a later build once they have been out of service for the grace
period. A request still reading a deleted file keeps its snapshot (POSIX unlink semantics).
"""

import os
import time
from collections.abc import Iterator
from datetime import UTC, datetime
from functools import cache
from pathlib import Path

import duckdb

from app.core.config import get_settings
from app.core.periods import DataDates

POINTER_NAME = "current_store"
STORE_PREFIX = "store_"
STORE_SUFFIX = ".duckdb"
BUILDING_SUFFIX = ".building"
_STAMP = "%Y%m%dT%H%M%S%fZ"
GRACE_SECONDS = 600


class StoreNotReady(RuntimeError):
    pass


def new_store_name(now: datetime | None = None) -> str:
    return f"{STORE_PREFIX}{(now or datetime.now(UTC)).strftime(_STAMP)}{STORE_SUFFIX}"


def _stamp(name: str) -> float:
    raw = name.removeprefix(STORE_PREFIX).removesuffix(STORE_SUFFIX)
    return datetime.strptime(raw, _STAMP).replace(tzinfo=UTC).timestamp()


def live_store(data_dir: Path) -> Path | None:
    """The store the pointer names, or None if nothing has been published yet."""
    try:
        name = (data_dir / POINTER_NAME).read_text().strip()
    except FileNotFoundError:
        return None
    path = data_dir / name
    return path if path.exists() else None


def publish(data_dir: Path, store: Path) -> None:
    """Atomically point `current_store` at `store`."""
    tmp = data_dir / f"{POINTER_NAME}.tmp"
    tmp.write_text(store.name + "\n")
    os.replace(tmp, data_dir / POINTER_NAME)


def cleanup(
    data_dir: Path, grace_seconds: float = GRACE_SECONDS, now: float | None = None
) -> list[str]:
    """Delete stores superseded more than `grace_seconds` ago. Never the live one.

    A store's time out of service starts when its successor was built (the successor's stamp).
    """
    now = time.time() if now is None else now
    live = live_store(data_dir)
    stores = sorted(
        p.name
        for p in data_dir.glob(f"{STORE_PREFIX}*{STORE_SUFFIX}")
        if not p.name.endswith(BUILDING_SUFFIX + STORE_SUFFIX)
    )
    removed = []
    for name, successor in zip(stores, stores[1:], strict=False):
        if live is not None and name == live.name:
            continue
        if now - _stamp(successor) > grace_seconds:
            for p in (data_dir / name, data_dir / f"{name}.wal"):
                p.unlink(missing_ok=True)
            removed.append(name)
    return removed


def store_path() -> Path:
    data_dir = get_settings().data_dir
    path = live_store(data_dir)
    if path is None:
        raise StoreNotReady(f"analytical store not built yet (in {data_dir}); run `kestrel build`")
    return path


def read_dates(con: duckdb.DuckDBPyConnection) -> DataDates:
    """The as-of date and data start recorded in the store at build time."""
    as_of, data_start = con.execute("SELECT as_of, data_start FROM build_info").fetchone()
    return DataDates(as_of=as_of, data_start=data_start)


@cache
def _dates_of(path: str) -> DataDates:
    con = duckdb.connect(path, read_only=True)  # store files never change once published
    try:
        return read_dates(con)
    finally:
        con.close()


def current_dates() -> DataDates | None:
    """Dates of the live store, or None before the first build (e.g. for error responses)."""
    try:
        return _dates_of(str(store_path()))
    except StoreNotReady:
        return None


def connect() -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(store_path()), read_only=True)


def get_con() -> Iterator[duckdb.DuckDBPyConnection]:
    """FastAPI dependency."""
    con = connect()
    try:
        yield con
    finally:
        con.close()
