"""Raw layer: copy the 13 source tables from the local SQLite copy into DuckDB, offline.

Read with Python's sqlite3 (no DuckDB extension download), streamed through a temporary CSV per
table with explicit column types, which DuckDB bulk-loads natively. NULL is written as \\N so it
stays distinct from an empty string. Verified identical (counts, nulls, distinct values and a
hash per column) to a load through DuckDB's sqlite extension.
"""

import csv
import sqlite3
from pathlib import Path

import duckdb

# Listed explicitly so a missing or renamed source table fails the build.
TABLES = (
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
)

_TYPES = {"INTEGER": "BIGINT", "REAL": "DOUBLE", "TEXT": "VARCHAR", "": "VARCHAR"}
_NULL = "\\N"


class SourceError(Exception):
    """The source file does not look like the ops DB."""


def _columns(src: sqlite3.Connection, table: str) -> list[tuple[str, str]]:
    cols = [(name, _TYPES.get(decl.upper(), "VARCHAR")) for _, name, decl, *_ in
            src.execute(f'PRAGMA table_info("{table}")')]  # fmt: skip
    if not cols:
        raise SourceError(f"source table {table!r} is missing from the ops DB")
    return cols


def load_raw(con: duckdb.DuckDBPyConnection, sqlite_path: Path, work_dir: Path) -> int:
    """Create raw.<table> for every source table. Returns the total row count."""
    src = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
    total = 0
    try:
        for table in TABLES:
            cols = _columns(src, table)
            names = ", ".join(f'"{c}"' for c, _ in cols)
            path = work_dir / f"{table}.load.csv"
            try:
                with path.open("w", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow([c for c, _ in cols])
                    cur = src.execute(f'SELECT {names} FROM "{table}"')
                    while rows := cur.fetchmany(20_000):
                        writer.writerows([[_NULL if v is None else v for v in r] for r in rows])
                spec = ", ".join(f"'{c}': '{t}'" for c, t in cols)
                con.execute(
                    f"CREATE TABLE raw.{table} AS SELECT * FROM read_csv("
                    f"'{path}', header = true, auto_detect = false, columns = {{{spec}}}, "
                    f"nullstr = '{_NULL}', quote = '\"', escape = '\"')"
                )
            finally:
                path.unlink(missing_ok=True)
            total += con.execute(f"SELECT count(*) FROM raw.{table}").fetchone()[0]
    finally:
        src.close()
    return total
