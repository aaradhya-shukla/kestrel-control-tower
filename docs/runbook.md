# Runbook

Short procedures for running the control tower. With Docker, run commands inside the app
container (`docker compose exec app ...`, where `DATA_DIR` is `/data`). Without Docker, run them
from `backend/` with `uv run ...` (`DATA_DIR` defaults to `./data`). Check the result at
`/health` each time.

## Logs

Logs go to stdout, one line each: `time level logger message`. With Docker,
`docker compose logs -f app`; with `make dev`, the terminal. Set the level with `LOG_LEVEL` in
`.env` (`DEBUG`, `INFO` (default), `WARNING`, `ERROR`) and recreate the app. Keys, header values
and question text are never logged.

| Looking for | Grep for |
|---|---|
| A failed build | `kestrel.build` and `build failed` / `rebuild failed` (with the traceback); `build not started` for a `PACK_PATH` problem |
| What a build produced | `mart marts.` (row count per mart table), `store built file=` |
| A failed or slow freight ingest | `kestrel.freight`: `freight run N started` / `finished` / `failed`, `freight progress` (every 25 pages, with the cursor), `retry` (429s, 5xx, network) |
| A question that went wrong | `kestrel.ask`: one `ask status=` line per question (tools, grounding pass/fail, argument retries, model latency, `served_by`, `cannot_answer`); `tool call` and `model call` lines before it |
| Requests outside a view | `WARNING kestrel.request` with `error=out_of_scope` (an audit event) |
| Server errors | `ERROR kestrel.request` (with the traceback for an unhandled error), `no store`, `language model call failed` |

`DEBUG` adds one line per freight page and the static front-end requests.

## Rebuild the store

```bash
docker compose exec app kestrel build      # or: cd backend && uv run kestrel build
```

This copies `kestrel_ops.db` from the pack again and builds a new `store_<timestamp>.duckdb`
(about 4–5 s). The running API picks it up on the next request, with no restart. If the build
fails, the previous store keeps serving and the error is in the run log (`/health` →
`ingest_runs`, source `ops_db`). `/health` → `data_built_at` shows which build is live.

## Re-run freight

```bash
docker compose exec app kestrel ingest freight   # or: cd backend && uv run kestrel ingest freight
```

If the last walk failed, the new run resumes from the last good cursor. If it finished, the new
run walks everything again. Invoices are upserted by `invoice_id`, so a re-run never
double-counts. The store is rebuilt at the end and the freight tile updates. A full walk
typically takes about 100 s, but one took 946 s (cause not identified), so a slow run is not by
itself a failure. Watch `/health` → `ingest_runs`.

**Only one freight run at a time.** The app starts a run in the background at startup when
`PARTNER_API_KEY` is set. Wait for it to finish (`/health` → `freight.message`) before starting
one by hand: there is no lock, and two walks would share one cursor.

## A run row stuck at "running"

A run marks itself `succeeded` or `failed` when it ends. If its process is killed first
(container stopped, laptop asleep, Ctrl-C during `make dev`), the row stays `running` for good,
and the freight tile keeps saying "first load in progress" (or "refreshing").

1. Make sure nothing is running: the app was restarted since that run started, or no `kestrel`
   process is alive.
2. Start a new freight run (above). It resumes from the saved cursor, and its row becomes the
   latest one, which is what `/health` and the tile read.
3. Optionally, mark the dead row failed so the history is honest:

```bash
docker compose exec app python -c "import sqlite3; c = sqlite3.connect('/data/ingest.sqlite'); \
c.execute(\"UPDATE ingest_runs SET status='failed', finished_at=datetime('now'), \
error='process ended before the run finished' WHERE status='running'\"); c.commit()"
```

Without Docker, use `data/ingest.sqlite` instead of `/data/ingest.sqlite`. Run it only when no
run is in progress: it marks **every** `running` row failed.

## Missing or wrong keys

| Symptom | Cause | Fix |
|---|---|---|
| Startup stops: `required variable PACK_PATH is missing a value` | `PACK_PATH` unset in `.env` | Set it to the pack's absolute path (no `~`) |
| Startup stops: `PACK_PATH is set to '<path>', but it has no data/kestrel_ops.db` | Wrong folder | Point it at the folder that contains `data/` and `partner_api/` |
| Docker refuses the mount ("path is not shared") | The path does not exist | Fix the path in `.env` |
| Freight tile: `freight not loaded: PARTNER_API_KEY not set` | No key | Copy the mock key from the pack (`partner_api/server.py`, `API_KEY`) into `.env`, then `docker compose up -d` (recreates the app) |
| Freight tile: `partner API rejected PARTNER_API_KEY, last attempt ...` | Wrong key | Fix the key in `.env` and recreate the app |
| Freight tile: `partner API unreachable, last attempt ...` | The `partner-api` service is down or unhealthy | `docker compose ps`; `docker compose logs partner-api`; then re-run freight |
| Ask tab explains how to add a key; `POST /ask` returns 503 `llm_not_configured` | No `ANTHROPIC_API_KEY` | Optional. Add it to `.env` and recreate the app; the rest of the app works without it |

After editing `.env`, run `docker compose up -d`: Compose recreates the app with the new values.
A plain `restart` keeps the old environment.

## Port clashes

`Bind for 0.0.0.0:8000 failed: port is already allocated` (or 8088) means another process holds
the host port. Either stop it (`lsof -i :8000` shows which one) or set another host port in
`.env`:

```bash
APP_PORT=8010
PARTNER_API_PORT=8098
```

Then `docker compose up -d` and use the new port in the URLs. Inside Compose the app always
reaches the partner API at `partner-api:8088`, so changing the host port changes nothing there.
Without Docker, `make dev` serves on `APP_PORT` (default 8000); for freight, run
`make partner-api` in a second terminal (the pack's mock server on 8088, fixed by the pack, so
stop the Docker `partner-api` first if it is running).
