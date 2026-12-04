# Decisions

One page. Updated at the end of every build step.

## What I built

So far, the data pipeline only (no metrics yet).
- `kestrel build` copies the client's SQLite file out of the pack, builds DuckDB into a new
  file and atomically swaps it in. A failed build leaves the previous store serving.
  Takes 1.1 s end to end on an M3.
- Layers `raw → clean`: raw is the 13 tables as-is. Clean converts every line to cases
  and eaches, removes test outlets and everything attached to them, flags closed and deleted
  outlets, drops personal data, canonicalises cities, and turns returns into absolute quantities.
- An ingest run log (one row per build or ingest run).

## What I deliberately did not build

*(pending)*

## What I assumed where the brief was unclear or contradicted itself

- **Arrival timestamps are not used for on-time.** They disagree with `delay_minutes` on
  ~87% of deliveries, and some arrive before dispatch. `delay_minutes` is used instead.
- **Personal data never leaves the raw layer.** Outlet contacts, GST number and driver name
  are not needed for any metric.
- **Ingest state lives outside the analytical store.** The run log (and later freight
  invoices and cursor) is a small SQLite file. Rebuilding DuckDB replaces the whole file,
  which would erase the run history.

## What I would do next with two more weeks

*(pending)*

## What breaks first in production

*(pending)*
