# Kestrel Control Tower

One governed definition per supply-chain metric (fill rate, OTIF, excursions, freight per case),
shown on one front page and reachable through plain-English questions, with data-quality
problems surfaced rather than hidden. Read [`DECISIONS.md`](DECISIONS.md) first.

> **Status:** the front page, ask screen, API, metrics, data-quality findings and freight ingest
> run end to end. Ask-anything needs an Anthropic API key; no answers have been recorded against
> the real model yet.

## Cold start (one command)

Needs Docker with Docker Compose 2.24 or later (`env_file` with `required: false` needs it), and the assignment pack unzipped anywhere on disk (it is **not** in
this repo).

```bash
git clone <this repo> && cd kestrel-control-tower
cp .env.example .env
# edit .env:
#   PACK_PATH=/absolute/path/to/FDE_Assignment_Pack_Kestrel_v1.1      (required; no ~)
#   PARTNER_API_KEY=<mock key from the pack: partner_api/server.py, the API_KEY constant>
#                                       (needed for freight; without it the app opens, no freight)
#   ANTHROPIC_API_KEY=...               (optional; without it the Ask tab explains how to add one)
docker compose up
```

Then open <http://localhost:8000> for the front page (`?region=West` opens the West view),
<http://localhost:8000/health> for status, or <http://localhost:8000/docs> for the API.

Timings, all measured on an Apple M3 laptop with Docker Desktop and the base images
(`python:3.12-slim`, `node:20-slim`, uv) **already pulled**; on a machine without them, add their
download time (see `docs/time-log.md`):
- **24 s** from a fresh clone to a healthy app with no Docker layer cache (13 s to build both
  images, front page included; 11 s to start).
- **9 s** with the layers cached.
- Inside that start, the app copies the database and builds its store (about 5 s) before it
  serves. Freight loads afterwards, in the background (see below).

## The ask screen

The **Ask** tab (`?screen=ask`, or `?screen=ask&q=...` to ask a question from a link) sends the
question with the current view. The model can only call the governed tools; the server applies
the view and refuses anything outside it. The grounding check blocks an answer containing a
number that appears in no tool output. It checks only that each number appears somewhere in the
tool outputs, not that it belongs to the right entity (a warehouse's rate quoted for another
warehouse would pass), and an answer without numbers is not checked at all. Each answer shows
its status, the numbers that were checked, and every tool call with its full output. Questions
it cannot answer go to `data/question_log.jsonl`.

## The front page

One screen, for the selected view (all regions, or one region sent to the server as its scope):
- the latest complete quarter against the same quarter a year earlier (Q1 FY27 vs Q1 FY26), in
  case fill with the change in points;
- case fill with eaches beside it, on-time, OTIF with its 80/85/90/95% tolerance table, and
  excursions per 100 chilled deliveries, marked indicative with its caveat;
- what changed last week: case fill against the week before, its noise floor and, beyond it,
  the drivers by order status, warehouse and route (from `/explain`; no language model);
- weekly case fill over the last 13 complete weeks;
- worst-first warehouses, routes and outlets (last month by default), each with order counts,
  cases short and a note on small samples;
- the freight tile (cost per case by warehouse once loaded, otherwise why not) and the national
  data-quality panel.

Hover a tile's title for its governed definition; each tile shows its data date and when the
store was built. An error from the API (for example out of scope) shows as its message.

**Ports.** The app is published on host port 8000 and the partner API on 8088. If either is
taken, set `APP_PORT` / `PARTNER_API_PORT` in `.env` (e.g. `APP_PORT=8010`) and use that port in
the URLs. Inside Compose the app always reaches the partner API at `partner-api:8088`.

## Where the pack goes

`PACK_PATH` is the pack's root folder, the one containing `data/kestrel_ops.db` and
`partner_api/server.py`. Use an absolute path. The pack is mounted read-only; the app copies
`kestrel_ops.db` into its own data volume and never writes to the original.

If something is wrong, startup stops with one line:
- unset: `required variable PACK_PATH is missing a value: Set PACK_PATH in .env ...`
- a folder without the database: `kestrel: PACK_PATH is set to '<path>', but it has no data/kestrel_ops.db (expected ...)`
- a path that does not exist: Docker Desktop refuses the mount ("path is not shared"); fix
  the path in `.env`.

## Partner API key

The mock carrier billing API ships with the pack and runs as the `partner-api` service. Its key
is printed in the pack, in `partner_api/server.py` (module docstring and the `API_KEY` constant)
and in `03_External_Sources.md` under "Auth". Copy it into `.env` as `PARTNER_API_KEY`.
Without it the app still opens; `/health` says `freight not loaded: PARTNER_API_KEY not set`
and how to add it, and the freight tile shows the same steps (the key itself is never shown).
Inside Compose the app reaches the API at
`http://partner-api:8088`; it never waits for it. With `make dev`, run `make partner-api` in a
second terminal (the pack's mock server on :8088, same pinned versions as its Docker image).

With the key set, the app loads freight in the background after it opens, all 41,500 invoices:
typically about 100 s (105 s measured on a refresh), though one full walk took 946 s and the
cause was not identified (the API rate-limits and fails on purpose; the client waits and retries), then
the store is rebuilt and the freight tile fills in without a restart. A failed load resumes from
where it stopped. To load it by hand outside Docker: `cd backend && uv run kestrel ingest freight`.
Freight cost per case is national only: invoices name a warehouse, not the outlet's region.

`ANTHROPIC_API_KEY` is optional. With it, the **Ask** tab answers plain-English questions
through the governed tools (model from `ANTHROPIC_MODEL`, default `claude-sonnet-5-5`). Without
it, the app still opens and the Ask tab explains how to add a key and shows the answers recorded by
`make evals`; until a run has been recorded it says so plainly.

**Live evals have not been run** (no API key, for cost reasons), so no answer from the real model
is recorded yet. The eval harness itself is tested in CI with a scripted model; `make evals` is
the first step once a key exists.

## API

| Route | What |
|---|---|
| `GET /health` | Build time, rows, data-through dates, ingest runs, freight and LLM status |
| `GET /metrics` | The governed metrics, with definitions, breakdowns and filters |
| `GET /metrics/{name}` | `period` (`all_time`, `last_week`, `Q1 FY27`, `month:2026-06`, ...), `breakdown`, filters (`warehouse`, `route`, `outlet`, `channel`, `category`, `filter_region`), `tolerance`, `on_time_minutes` |
| `GET /metrics/{name}/sensitivity` | OTIF at 80/85/90/95% tolerance |
| `GET /data-quality` | Data-quality findings, counted from the data on each request |
| `GET /analyses/{name}` | Governed analyses: the three rankings, `otif_by_region`, `excursions_by_month`, `returns_by_category_reason`, `routes_late`, `discontinued_after_date`, `freight_cost_per_case`, `freight_per_case_by_warehouse` |
| `GET /explain` | `metric`, `period`: change vs the previous period, noise floor, drivers, concentration |
| `POST /ask` | `{"question": ...}`: answered through the governed tools; 503 with a clear message without `ANTHROPIC_API_KEY` |
| `GET /ask/transcripts` | Answers recorded by `make evals` (none until a run with a key) |

`region` on the metric routes sets the view's scope (e.g. `?region=South`). Asking for another
region or one of its outlets inside that view returns `403 out of scope: this view is limited
to South`, never South's numbers. This is a view filter checked by the server (the ask screen's
LLM cannot change it), not access control. `/data-quality` is national and refuses a `region`.
Any query parameter a route does not take is refused with a 400 that lists the ones it does.

Every response carries `as_of`: the latest order date in the data (2026-06-30 for the pack),
derived at build time; `KESTREL_AS_OF` / `KESTREL_DATA_START` in `.env` override it.

## Without Docker

Needs [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 itself) and `make`.

```bash
make dev     # build the store from PACK_PATH (in .env), then serve on :8000 (APP_PORT) with reload
make build   # build only
make test    # ruff + unit + golden (+ real-data checks when a built store exists)
make evals   # ask-anything evals against the real model: needs ANTHROPIC_API_KEY and make build;
             # writes docs/evals/results.md and docs/transcripts/ (exits with a message without a key)
```

**Tests.** CI (GitHub Actions) runs ruff and the unit and golden tests on every push, and builds
both Docker images. The real-data checks (`backend/tests/realdata/`) pin numbers I derived from
the data, not numbers given in the brief; they guard against regressions, not prove the
definitions right. They need the pack, so they run locally: `make build`, then `make test`. Without a built
store they are skipped, not failed.

For the front page without Docker, build it once with `make frontend` (Node 20+); `make dev`
then serves it on :8000. For live editing, run `npm run dev` in `frontend/` alongside `make dev`
(Vite on :5173 proxies the API).

The build writes to `DATA_DIR` (default `./data`, gitignored): a copy of the SQLite file,
the analytical store as `store_<timestamp>.duckdb` with `current_store` naming the live one,
and `ingest.sqlite` (run log). Rebuilding while the API runs (`kestrel build`) is picked up
by the next request; superseded stores are removed after 10 minutes. The build needs no network: the SQLite file is read with Python's `sqlite3`.

## Repo map

| Path | What |
|---|---|
| `backend/pipeline/` | DB copy, DuckDB build (`raw → clean → marts` SQL), `kestrel` CLI, ingest run log |
| `backend/app/metrics/` | `registry.yaml` + one SQL template per metric |
| `backend/app/` | FastAPI routes, scope enforcement, metric and data-quality services |
| `backend/tests/` | `unit/`, `golden/` (hand-computed fixtures), `realdata/` |
| `docker/`, `docker-compose.yml` | partner API and app images, one-command start |
| `frontend/` | React + Vite + Mantine + Recharts front page and ask screen |
| `docs/` | [architecture](docs/architecture.md), [data findings](docs/data-findings.md), [time log](docs/time-log.md), [runbook](docs/runbook.md), [open questions](docs/open-questions.md), [roadmap](docs/roadmap.md), [price scraper design](docs/price-design.md), [tool dry run](docs/evals/tool-dry-run.md) (tool outputs, no model), eval results and transcripts (written by `make evals`) |
