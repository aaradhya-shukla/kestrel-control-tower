"""Read-only access to the analytical store: a fresh connection per request (D-38), so a rebuild's
atomic swap is picked up by the next request without restarting the API."""

from collections.abc import Iterator
from pathlib import Path

import duckdb

from app.core.config import get_settings

STORE_NAME = "kestrel.duckdb"


class StoreNotReady(RuntimeError):
    pass


def store_path() -> Path:
    return get_settings().data_dir / STORE_NAME


def connect() -> duckdb.DuckDBPyConnection:
    path = store_path()
    if not path.exists():
        raise StoreNotReady(f"analytical store not built yet ({path}); run `kestrel build`")
    return duckdb.connect(str(path), read_only=True)


def get_con() -> Iterator[duckdb.DuckDBPyConnection]:
    """FastAPI dependency."""
    con = connect()
    try:
        yield con
    finally:
        con.close()
