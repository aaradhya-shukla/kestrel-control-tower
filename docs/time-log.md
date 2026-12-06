# Time log

## Author's time

About 25 hours over four days, final polish included:

| Phase | Hours |
|---|---|
| Learning the supply-chain domain and the brief | ~8 |
| Planning and design reviews | ~5 |
| Building and verifying with Claude Code | ~11 |
| Final polish (2026-12-06: logging, UI comprehension fixes, data-quality panel, "What changed last week" panel, tile and axis fixes, `make partner-api`, pre-submission fixes). Claude Code's working time for it, measured: ~0.5 h | (author to fill) |
| **Total** | **~25** |

The per-step rows below are Claude Code's working time. It overlaps with my review time, so the
two are not additive: do not add the rows below to the total above.

## Claude Code's working time per step

Hours spent per step, recorded when each step is committed. Measurements (e.g. DB build time)
are recorded here too.

| Date | Step | Hours | Notes |
|---|---|---|---|
| 2026-12-04 | 1a — scaffold repo | 0.1 | Layout, tooling, CI, doc skeletons. No data logic. |
| 2026-12-04 | 1b — pipeline: build, raw, clean, run log | 0.3 | `kestrel build`, atomic swap, clean layer, ingest run log, unit + real-data tests. No metrics. |
| 2026-12-04 | 1c — metric layer | 1.0 (estimate) | Verified section 7 in SQL first (on-time mismatch reported and resolved), marts, periods, registry + 6 templates, metric service with scope, golden + real-data tests. |
| 2026-12-04 | 1d — chilled redefinition, API, Docker, cold start | 1.0 (estimate) | Routes, data-quality panel, `kestrel serve`, Compose with partner API, cold-start proof from a fresh clone. |
| 2026-12-04 | 1e — panel IDs, store swap safety, CI image build | 1.0 (estimate) | Verified F-01–F-40 on clean data; versioned stores with pointer (stale-handle bug reproduced first); Docker build job in CI. |
| 2026-12-04 | 1f — milestone review fixes | 1.5 (estimate) | Sensitivity window bug, personal data never loaded, offline build, derived as-of, ports, national data-quality, real-data pins, docs. |
| 2026-12-04 | 2 — front page | 2.5 (estimate) | lowest_fill_outlets + tests, weeks:N period, Vite/React/Mantine/Recharts page, Docker frontend stage, CI typecheck/build, cold start. |
| 2026-12-04 | 2a + 3a — shared ranking rule, explain_change | 1.5 (estimate) | min 5 orders for every worst-first list with N-of-M, view average and thin-period messages; explain_change with noise floor, additive decomposition and explicit concentration. |
| 2026-12-04 | 3b — ask-anything part 1 (backend) | 2.5 (estimate) | Five analyses + tests, tool layer, grounding, question log, FakeLLM, /ask with refusal and injection tests. |
| 2026-12-04 | 3c — ask-anything part 2 (no key) | 2.5 (estimate) | Retry cap, stricter grounding, Anthropic client on mocked HTTP, prompt, eval harness, ask screen, transcripts endpoint, partner-api pin fix, cold start. |
| 2026-12-05 | 4 — freight | 3.0 (estimate) | served_by, freight client + resumable ingest, carriers, trigger and rebuild, cost per case + Q7 analysis, billing anomalies, freight tile, full ingest and checks. |

## Measurements

| What | Value | Measured on |
|---|---|---|
| `kestrel build` end to end (copy 99 MB SQLite + raw + clean + marts + swap; blocks startup) | 1.3 s (3 runs, all 1.3 s) | Apple M3, local SSD, 2026-12-04 |
| Built store size | 72 MB DuckDB (raw + clean + marts) | same |
| Before marts (step 1b) | 1.1 s, 24 MB | same |
| Build inside the app container at startup | 1.7–1.8 s | Docker Desktop 28.5.1 on the M3 |
| `kestrel build` after the offline loader (Python `sqlite3` → CSV → DuckDB, no extension) | 3.7–3.8 s (3 runs) | Apple M3, 2026-12-04; the raw load is ~3.0 s of it, identical output to the extension load |
| Build inside the app container, offline loader | 4.7 s | Docker Desktop on the M3, 2026-12-04; `docker compose up --build --wait` healthy in 15 s |

## Freight ingest timings (2026-12-05, partner API in Docker on the M3)

| Run | Time | Notes |
|---|---|---|
| First full walk | 946 s | 41,500 invoices, 208 pages. Slow from the start (~4 s a page); not reproduced, cause not identified. |
| Profile, 40 pages | 24 s | 14.9 s in nine Retry-After/backoff waits, 0.12 s in SQLite writes; pages themselves 0.1–0.3 s. |
| Second full walk (refresh) | 105 s | 240 requests: 26 x 429, 5 x 5xx, 58 s waiting as instructed; still 41,500 held (upsert). Store rebuild 4.0 s. |

## Cold-start proof with the ask screen, no key (2026-12-04)

Fresh clone of `8df4c64`, `.env` from the example with only `PACK_PATH`: `docker compose build
--no-cache` 14 s, `docker compose up -d --wait` 11 s (25 s total). Both containers healthy;
`/health` reports `ask.llm_configured: false`; `POST /ask` returns 503 with how to add a key;
`/ask/transcripts` reports none recorded; the Ask tab shows both messages (screenshot checked).

The first attempt failed: the partner API container was unhealthy because a no-cache build
pulled `opentelemetry-api` 1.46.0, which breaks fastapi 0.165.1 (every request returned 500).
Earlier runs had reused a cached layer. Fixed by pinning all of its dependencies to `uv.lock`
(`8df4c64`).

## Cold-start proof with the front page (2026-12-04)

Same procedure from a fresh clone (`b61ed4c`), now building the React front page in the image:

| Run | Time to healthy | Notes |
|---|---|---|
| `docker compose build --no-cache` + `docker compose up -d --wait` | 24 s (13 s build, 11 s start incl. 4.8 s store build) | No layer cache; base images already local |
| `docker compose up -d --wait` after removing the images | 9 s | Literal one command; cached layers |

`/` served the front page (title and JS bundle 200), `/health` ok (freight "not loaded:
PARTNER_API_KEY not set", window derived from order dates), `/metrics/fill_rate_cases` 84.5%.
A headless-Chrome screenshot of `/?region=West` showed every tile and the 22–28 June drop.

## Cold-start proof, API only (2026-12-04)

Fresh `git clone` into a temp folder, `cp .env.example .env`, set only `PACK_PATH`
(no partner or Anthropic key), then:

| Run | Time to `/health` 200 | Notes |
|---|---|---|
| `docker compose build --no-cache` + `docker compose up -d` | 14 s (11 s build, 3 s start) | No layer cache; base images (python:3.12-slim, node:20-slim, uv) were already on the machine from an earlier build |
| `docker compose up -d --wait` after removing the images | 8 s | Literal one command; builds from cached layers |
| First image build on this machine, base images pulled | ~25 s | From the first `docker compose build` in the working repo |

Both runs returned `/health` 200 (`status: ok`, freight "not loaded: PARTNER_API_KEY not
set") and `/metrics/fill_rate_cases` 200 (84.5%, as of 2026-06-30). A South-scoped request for
outlet OUT00001 returned 403 "out of scope: this view is limited to South". Both containers
reported healthy. On a machine without the base images, add their download time.

The first build on a fresh machine also downloads DuckDB's `sqlite` extension once (not timed above).
