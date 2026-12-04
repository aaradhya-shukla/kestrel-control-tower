# Kestrel Control Tower

One governed definition per supply-chain metric (fill rate, OTIF, excursions, freight per case),
shown on one front page and reachable through plain-English questions, with data-quality
problems surfaced rather than hidden. Read [`DECISIONS.md`](DECISIONS.md) first.

> **Status:** scaffold only. Sections marked *(pending)* are filled in as each step lands.

## Prerequisites

- Docker with Compose (documented path), **or** for the non-Docker path:
  [uv](https://docs.astral.sh/uv/) (installs Python 3.12 itself), `make`, and Node 20+ for the frontend.
- The assignment pack, unzipped anywhere on disk. It is **not** in this repo.

## Where the pack goes

Set `PACK_PATH` to the pack's root folder, the one containing `data/kestrel_ops.db` and
`partner_api/server.py`:

```bash
cp .env.example .env
# then edit .env, e.g.
PACK_PATH=/Users/you/Downloads/FDE_Assignment_Pack_Kestrel_v1.1
```

The pack is mounted read-only. The app copies `kestrel_ops.db` into its own data folder
before building, and never writes to the original. If `PACK_PATH` is unset or wrong, the app
stops at startup and names the file it expected.

The build writes to `DATA_DIR` (default `./data`, gitignored): a copy of the SQLite file,
`kestrel.duckdb` (the analytical store) and `ingest.sqlite` (run log). The first build downloads
DuckDB's `sqlite` extension once, so it needs network access that one time.

## Partner API key

The mock carrier billing API ships with the pack. Its key is printed in the pack, in
`partner_api/server.py` (module docstring and the `API_KEY` constant) and in
`03_External_Sources.md` under "Auth". Copy it into `.env` as `PARTNER_API_KEY`.
Without it the app still opens; the freight tile says the key is missing.

`ANTHROPIC_API_KEY` is optional. Without it the ask screen shows the committed answers in
`docs/transcripts/`.

## Run

```bash
docker compose up    # (pending) partner API + app on http://localhost:8000
make dev             # non-Docker: API with reload on :8000
make build           # copy the DB and build the DuckDB store (~1 s)
make test            # ruff + unit + golden (+ realdata checks when the DB is present)
```

## Repo map

| Path | What |
|---|---|
| `backend/pipeline/` | DB copy, DuckDB build (`raw → clean → marts` SQL), freight ingest |
| `backend/app/metrics/` | `registry.yaml` + one SQL template per metric/analysis |
| `backend/app/` | FastAPI routes, scope enforcement, ask-anything (LLM tools + grounding) |
| `backend/tests/` | `unit/`, `golden/` (hand-computed fixtures), `realdata/`, `evals/` |
| `frontend/` | React + Vite front page and ask screen *(pending)* |
| `docs/` | data findings, architecture, price-scraper design, time log, transcripts |
