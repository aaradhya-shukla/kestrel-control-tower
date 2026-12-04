"""Raw layer: copy the 13 source tables from the local SQLite copy into DuckDB, offline.

Read with Python's sqlite3 (no DuckDB extension download), streamed through a temporary CSV per
table with explicit column types, which DuckDB bulk-loads natively. NULL is written as \\N so it
stays distinct from an empty string. Verified identical (counts, nulls, distinct values and a
hash per column) to a load through DuckDB's sqlite extension, for every column loaded.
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

# Personal data never leaves the source file (D-20, F-46): these columns are not selected, so
# they exist nowhere in the store, raw included.
PERSONAL = {
    "outlets": ("contact_name", "contact_phone", "contact_email", "gst_number"),
    "deliveries": ("driver_name",),
    "salespeople": ("full_name", "reports_to"),
    "warehouses": ("manager_name",),
    "regions": ("regional_manager",),
}

# Derived at load time from a personal column, so only the derived value is stored.
# shares_gst_number: 1 if another real outlet has the same GST number, the duplicate-outlet
# signal from KP-2211. Test outlets are left out (D-03): they are clones of OUT00001's GST
# number and would make a real outlet look duplicated.
DERIVED = {
    "outlets": (
        (
            "shares_gst_number",
            "BIGINT",
            "CASE WHEN gst_number IN (SELECT gst_number FROM outlets WHERE gst_number IS NOT NULL"
            " AND outlet_code NOT LIKE 'TST%' GROUP BY gst_number HAVING count(*) > 1)"
            " THEN 1 ELSE 0 END",
        ),
    ),
}

_TYPES = {"INTEGER": "BIGINT", "REAL": "DOUBLE", "TEXT": "VARCHAR", "": "VARCHAR"}
_NULL = "\\N"


class SourceError(Exception):
    """The source file does not look like the ops DB."""


def _columns(src: sqlite3.Connection, table: str) -> list[tuple[str, str, str]]:
    """(name, DuckDB type, SQLite select expression) for every column we load."""
    source = [(name, _TYPES.get(decl.upper(), "VARCHAR")) for _, name, decl, *_ in
              src.execute(f'PRAGMA table_info("{table}")')]  # fmt: skip
    if not source:
        raise SourceError(f"source table {table!r} is missing from the ops DB")
    dropped = PERSONAL.get(table, ())
    missing = set(dropped) - {name for name, _ in source}
    if missing:  # a renamed personal column must not slip through under its new name
        raise SourceError(f"{table} no longer has personal column(s) {sorted(missing)}")
    cols = [(name, t, f'"{name}"') for name, t in source if name not in dropped]
    return cols + list(DERIVED.get(table, ()))


# Ingested sources (DATA_DIR/ingest.sqlite), loaded into raw on every build; may be empty.
INGEST_TABLES = ("freight_invoices", "carriers")


def load_raw(con: duckdb.DuckDBPyConnection, sqlite_path: Path, work_dir: Path) -> int:
    """Create raw.<table> for every source table. Returns the total row count."""
    return load_tables(con, sqlite_path, TABLES, work_dir)


def load_ingest(con: duckdb.DuckDBPyConnection, ingest_path: Path, work_dir: Path) -> int:
    """Create raw.freight_invoices and raw.carriers from ingest.sqlite (empty before the first
    freight ingest). The ingest schema is created first if the file has never held freight."""
    from pipeline.ingest.freight import connect as connect_freight

    connect_freight(ingest_path.parent).close()  # ensures the tables exist, empty or not
    return load_tables(con, ingest_path, INGEST_TABLES, work_dir)


def load_tables(
    con: duckdb.DuckDBPyConnection, sqlite_path: Path, tables: tuple[str, ...], work_dir: Path
) -> int:
    src = sqlite3.connect(f"file:{sqlite_path}?mode=ro", uri=True)
    total = 0
    try:
        for table in tables:
            cols = _columns(src, table)
            select = ", ".join(f'{expr} AS "{c}"' for c, _, expr in cols)
            path = work_dir / f"{table}.load.csv"
            try:
                with path.open("w", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow([c for c, _, _ in cols])
                    cur = src.execute(f'SELECT {select} FROM "{table}"')
                    while rows := cur.fetchmany(20_000):
                        writer.writerows([[_NULL if v is None else v for v in r] for r in rows])
                spec = ", ".join(f"'{c}': '{t}'" for c, t, _ in cols)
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
