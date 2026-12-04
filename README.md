# Kestrel Control Tower

One governed definition per supply-chain metric (fill rate, OTIF, excursions, freight per case),
shown on one front page and reachable through plain-English questions, with data-quality
problems surfaced rather than hidden. Read [`DECISIONS.md`](DECISIONS.md) first.

> **Status:** the API, metrics and data-quality findings run end to end. The front page and
> ask screen are next; until then `http://localhost:8000` shows a placeholder and `/docs` the API.

## Cold start (one command)

Needs Docker with Compose, and the assignment pack unzipped anywhere on disk (it is **not** in
this repo).

```bash
git clone <this repo> && cd kestrel-control-tower
cp .env.example .env
# edit .env: PACK_PATH=/absolute/path/to/FDE_Assignment_Pack_Kestrel_v1.1   (no ~)
docker compose up
```

Then open <http://localhost:8000/health>, or try
<http://localhost:8000/metrics/fill_rate_cases?period=Q1%20FY27&breakdown=region>.

Measured from a fresh clone on an M3 laptop: about **14 s** to a healthy `/health` with no
Docker layer cache, 8 s when layers are cached (base images already pulled; see
`docs/time-log.md`). The app copies the database and builds its store (about 2 s) before it
starts serving.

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
Without it the app still opens; `/health` (and later the freight tile) says
`freight not loaded: PARTNER_API_KEY not set`. Inside Compose the app reaches the API at
`http://partner-api:8088`; it never waits for it.

`ANTHROPIC_API_KEY` is optional. Without it the ask screen will show the committed answers in
`docs/transcripts/`.

## API

| Route | What |
|---|---|
| `GET /health` | Build time, rows, data-through dates, ingest runs, freight and LLM status |
| `GET /metrics` | The governed metrics, with definitions, breakdowns and filters |
| `GET /metrics/{name}` | `period` (`all_time`, `last_week`, `Q1 FY27`, `month:2026-06`, ...), `breakdown`, filters (`warehouse`, `route`, `outlet`, `channel`, `category`, `filter_region`), `tolerance`, `on_time_minutes` |
| `GET /metrics/{name}/sensitivity` | OTIF at 80/85/90/95% tolerance |
| `GET /data-quality` | Data-quality findings, counted from the data on each request |

`region` on the metric routes sets the view's scope (e.g. `?region=South`). Asking for another
region or one of its outlets inside that view returns `403 out of scope: this view is limited
to South`, never South's numbers. This is a view filter checked by the server (the ask screen's
LLM cannot change it), not access control. `/data-quality` is national and refuses a `region`.

Every response carries `as_of`: the latest order date in the data (2026-06-30 for the pack),
derived at build time; `KESTREL_AS_OF` / `KESTREL_DATA_START` in `.env` override it.

## Without Docker

Needs [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 itself) and `make`.

```bash
make dev     # build the store from PACK_PATH (in .env), then serve on :8000 (APP_PORT) with reload
make build   # build only
make test    # ruff + unit + golden (+ real-data checks when a built store exists)
```

**Tests.** CI (GitHub Actions) runs ruff and the unit and golden tests on every push, and builds
both Docker images. The real-data checks (`backend/tests/realdata/`, the expected numbers from
the brief) need the pack, so they run locally: `make build`, then `make test`. Without a built
store they are skipped, not failed.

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
| `frontend/` | React + Vite front page and ask screen *(next)* |
| `docs/` | data findings, time log |
