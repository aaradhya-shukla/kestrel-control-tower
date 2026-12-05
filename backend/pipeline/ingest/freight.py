"""Freight ingest (D-11, D-39): carriers and a resumable cursor walk of every invoice into
DATA_DIR/ingest.sqlite.

- Upsert keyed on invoice_id, so a resumed or repeated walk can never double-count.
- After every page, the invoices and the next cursor are committed together; a rerun after a
  failure continues from the last good cursor. A completed walk starts the next run from the top
  (a refresh: invoices can change status).
- Amounts arrive in paise and are stored as both paise (as sent) and rupees.
- The walk covers everything: the API's from/to filter on invoice_date, not service_date (F-45),
  so periods are applied later on service_date.
- One run-log row per run (source "freight").
"""

import json
import logging
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pipeline.ingest.freight_client import FreightClient
from pipeline.ingest.run_log import connect as connect_ingest
from pipeline.ingest.run_log import record_run

SCHEMA = """
CREATE TABLE IF NOT EXISTS freight_invoices (
    invoice_id TEXT PRIMARY KEY,
    carrier_id TEXT NOT NULL,
    carrier_name TEXT,
    warehouse_code TEXT,
    route_code TEXT,
    invoice_date TEXT,
    service_date TEXT,
    amount_paise INTEGER NOT NULL,
    amount_inr REAL NOT NULL,
    currency TEXT,
    fuel_surcharge_pct REAL,
    detention_paise INTEGER,
    detention_inr REAL,
    distance_km REAL,
    weight_kg REAL,
    temperature_controlled INTEGER,
    status TEXT,
    created_at_utc TEXT,
    ingested_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS carriers (
    carrier_id TEXT PRIMARY KEY,
    name TEXT,
    mode TEXT,
    reefer_capable INTEGER,
    sla_hours INTEGER,
    regions TEXT,  -- JSON list of region names
    ingested_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS freight_cursor (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    cursor TEXT,
    complete INTEGER NOT NULL DEFAULT 0,
    updated_at TEXT
);
"""

UPSERT_INVOICE = """
INSERT INTO freight_invoices VALUES (
    :invoice_id, :carrier_id, :carrier_name, :warehouse_code, :route_code, :invoice_date,
    :service_date, :amount_paise, :amount_inr, :currency, :fuel_surcharge_pct, :detention_paise,
    :detention_inr, :distance_km, :weight_kg, :temperature_controlled, :status, :created_at_utc,
    :ingested_at)
ON CONFLICT (invoice_id) DO UPDATE SET
    carrier_id = excluded.carrier_id, carrier_name = excluded.carrier_name,
    warehouse_code = excluded.warehouse_code, route_code = excluded.route_code,
    invoice_date = excluded.invoice_date, service_date = excluded.service_date,
    amount_paise = excluded.amount_paise, amount_inr = excluded.amount_inr,
    currency = excluded.currency, fuel_surcharge_pct = excluded.fuel_surcharge_pct,
    detention_paise = excluded.detention_paise, detention_inr = excluded.detention_inr,
    distance_km = excluded.distance_km, weight_kg = excluded.weight_kg,
    temperature_controlled = excluded.temperature_controlled, status = excluded.status,
    created_at_utc = excluded.created_at_utc, ingested_at = excluded.ingested_at
"""

UPSERT_CARRIER = """
INSERT INTO carriers VALUES (:carrier_id, :name, :mode, :reefer_capable, :sla_hours, :regions,
                             :ingested_at)
ON CONFLICT (carrier_id) DO UPDATE SET
    name = excluded.name, mode = excluded.mode, reefer_capable = excluded.reefer_capable,
    sla_hours = excluded.sla_hours, regions = excluded.regions, ingested_at = excluded.ingested_at
"""


@dataclass(frozen=True)
class IngestResult:
    pages: int
    invoices: int  # rows upserted this run
    total: int  # invoices held after the run
    resumed_from: str | None
    requests: int = 0  # HTTP attempts, retries included
    retries: dict | None = None
    waited_seconds: float = 0.0


log = logging.getLogger("kestrel.freight")


def _short(cursor: str | None) -> str:
    return "start" if cursor is None else repr(cursor[:24])


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def invoice_row(inv: dict, now: str) -> dict:
    """One API invoice as a row: paise kept as sent, rupees = paise / 100."""
    return {
        "invoice_id": inv["invoice_id"],
        "carrier_id": inv["carrier_id"],
        "carrier_name": inv.get("carrier_name"),
        "warehouse_code": inv.get("warehouse_code"),
        "route_code": inv.get("route_code"),
        "invoice_date": inv.get("invoice_date"),
        "service_date": inv.get("service_date"),
        "amount_paise": int(inv["amount"]),
        "amount_inr": int(inv["amount"]) / 100,
        "currency": inv.get("currency"),
        "fuel_surcharge_pct": inv.get("fuel_surcharge_pct"),
        "detention_paise": int(inv.get("detention_charge") or 0),
        "detention_inr": int(inv.get("detention_charge") or 0) / 100,
        "distance_km": inv.get("distance_km"),
        "weight_kg": inv.get("weight_kg"),
        "temperature_controlled": int(bool(inv.get("temperature_controlled"))),
        "status": inv.get("status"),
        "created_at_utc": inv.get("created_at_utc"),
        "ingested_at": now,
    }


def connect(data_dir: Path) -> sqlite3.Connection:
    con = connect_ingest(data_dir)
    con.executescript(SCHEMA)
    con.execute("INSERT OR IGNORE INTO freight_cursor (id, cursor, complete) VALUES (1, NULL, 0)")
    con.commit()
    return con


def ingest_freight(data_dir: Path, client: FreightClient) -> IngestResult:
    """Fetch carriers, then walk the invoices from the saved cursor to the end."""
    with record_run(data_dir, "freight") as run:
        con = connect(data_dir)
        pages = upserted = 0
        try:
            now = _now()
            carriers = client.carriers()
            with con:
                con.executemany(UPSERT_CARRIER, [
                    {**{k: c.get(k) for k in ("carrier_id", "name", "mode", "sla_hours")},
                     "reefer_capable": int(bool(c.get("reefer_capable"))),
                     "regions": json.dumps(c.get("regions", [])), "ingested_at": now}
                    for c in carriers
                ])  # fmt: skip

            cursor, complete = con.execute(
                "SELECT cursor, complete FROM freight_cursor WHERE id = 1"
            ).fetchone()
            start = None if complete else cursor  # a finished walk refreshes from the top
            log.info(
                "freight run %d started from=%s carriers=%d",
                run.run_id, "resume " + _short(start) if start else "start", len(carriers),
            )  # fmt: skip

            run.rows = 0
            for invoices, next_cursor in client.pages(start):
                with con:  # the page and its cursor are committed together
                    con.executemany(UPSERT_INVOICE, [invoice_row(i, now) for i in invoices])
                    con.execute(
                        "UPDATE freight_cursor SET cursor = ?, complete = ?, updated_at = ? "
                        "WHERE id = 1",
                        (next_cursor, int(next_cursor is None), _now()),
                    )
                pages += 1
                upserted += len(invoices)
                run.rows = upserted
                log.debug(
                    "page %d rows=%d next_cursor=%s", pages, len(invoices), _short(next_cursor)
                )
                if pages % 25 == 0:
                    log.info("freight progress pages=%d rows_upserted=%d cursor=%s",
                             pages, upserted, _short(next_cursor))  # fmt: skip
            (total,) = con.execute("SELECT count(*) FROM freight_invoices").fetchone()
            log.info(
                "freight run %d finished pages=%d rows_upserted=%d held=%d requests=%d "
                "retries=%s waited_s=%.0f",
                run.run_id, pages, upserted, total, client.requests, client.retries, client.waited,
            )  # fmt: skip
            return IngestResult(
                pages, upserted, total, start, client.requests, dict(client.retries), client.waited
            )
        except Exception as e:
            log.error(
                "freight run %d failed after pages=%d: %s: %s (resumes from the saved cursor)",
                run.run_id, pages, type(e).__name__, e,
            )  # fmt: skip
            raise
        finally:
            con.close()
