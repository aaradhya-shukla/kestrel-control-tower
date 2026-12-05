# CLAUDE.md — Kestrel Control Tower (FDE take-home)

You are building a take-home submission for a Forward Deployed Engineer role. Reviewers read
`DECISIONS.md` first, then the commit history, then the code. They reward **a small, honest,
working system with a clear rationale** over a large half-working one. The interview is a defence
of every choice. Build exactly what this file says, in the order it says, and stop when unsure.

## 0. Ground rules (read first)

1. **Decisions are already made.** IDs like `D-05` (decisions) and `F-21` (data findings) refer
   to a decision tracker you cannot see; they are labels, not something to look up. Everything you
   need is in this file. If the code or the data contradicts this file or an expected number below,
   **stop and report**. Never change a definition silently.
2. **Build order = cut order (D-22).** Finish each step fully (tests pass, app runs, commit,
   docs updated) before starting the next. Do not start add-backs unless asked.
3. **Small, conventional commits on `main`** (`feat:`, `fix:`, `test:`, `docs:`, `chore:`).
   Every commit passes `make test`. No PR process (D-26).
4. **After each step:** update `DECISIONS.md` (one page max), `docs/data-findings.md` if you found
   something, and `docs/time-log.md` (hours spent). Then summarise what you did and stop.
5. **No new dependencies** beyond section 3 without asking.
6. **Never commit** the database, `.duckdb` files, `.env`, or any API key.

## 1. The client problem in one paragraph

Kestrel Provisions (food distributor, 8 warehouses, ~700 outlets, 5 regions) has messy data
across a SQLite ops DB, a carrier billing API and a competitor price site. Divya (Head of Supply
Chain Ops) gets "four different numbers for the same thing". The system's job: **one governed
definition per metric**, shown on one front page and reachable through plain-English questions,
with data-quality problems surfaced honestly rather than hidden.

## 2. Scope (D-22)

**Build, in this order:**
1. **Spine:** load, clean, ~8 metrics with golden tests and real-data checks; one-command start.
2. **Front page:** fill rate (cases + eaches), on-time, in-full sensitivity table, OTIF,
   Q1 FY27 vs Q1 FY26 tile, excursions per 100 chilled deliveries, region filter,
   data-quality panel.
3. **Ask-anything** over those metrics and the governed analyses in section 6, with the West
   question as the showcase.
4. **Freight:** resilient ingest from the partner API + one freight-per-case tile.

**Add back only if asked, in this order:** price scraper (design in `docs/price-design.md`)
→ view-as tokens. (Near-expiry and returns KPIs are blocked until F-21, F-38 and F-40 are
fixed in the source data; they stay in the data-quality panel.)

**Not built, on purpose (D-29):** free text-to-SQL, live API calls on page load, price history
scraping, weather/holiday enrichment, SSO, cloud deploy, forecasting/alerts, evals in CI,
linking returns to excursions.

## 3. Stack (D-30 to D-37)

- Python 3.12, **uv** for dependencies, **ruff** for lint, **pytest** + **respx** for tests.
- **DuckDB** analytical store built from a *local copy* of the client's SQLite file.
- Transformations: plain SQL files in `raw → clean → marts` layers.
- Metric layer: `registry.yaml` (metadata) + one SQL template per metric/analysis. No compiler.
- **FastAPI** backend. **React + Vite + TypeScript** frontend, two screens: front page and ask.
  The built frontend is served by FastAPI as static files (one app container).
- LLM: Anthropic SDK behind a thin wrapper; model from `ANTHROPIC_MODEL`
  (default `claude-sonnet-5-5`); prompts are versioned files.
- **docker compose up** is the one documented command; `make dev` is the non-Docker path.
- GitHub Actions: ruff + pytest (with a fake LLM) on every push.

## 4. Repo layout

```
kestrel-control-tower/
├── CLAUDE.md · README.md · DECISIONS.md · Makefile · docker-compose.yml · .env.example · .gitignore
├── .github/workflows/ci.yml
├── backend/
│   ├── pyproject.toml
│   ├── app/
│   │   ├── main.py
│   │   ├── api/routes/      metrics.py · analyses.py · ask.py · data_quality.py · health.py
│   │   ├── auth/scope.py    region validation + scope injection (D-28)
│   │   ├── services/        metric_service.py · explain_service.py · ask_service.py
│   │   ├── metrics/         registry.yaml · sql/<metric_or_analysis>.sql
│   │   ├── llm/             client.py · tools.py · grounding.py · prompts/system_v1.md
│   │   └── core/            config.py · logging.py · db.py
│   ├── pipeline/
│   │   ├── cli.py           `kestrel build`, `kestrel ingest freight`
│   │   ├── build.py         copy DB → build DuckDB into a new file → atomic swap
│   │   ├── ingest/          freight_client.py
│   │   └── sql/             raw/ · clean/ · marts/
│   └── tests/               unit/ · golden/ · realdata/ · fixtures/ · evals/
├── docker/                  partner-api.Dockerfile · app.Dockerfile (multi-stage: frontend build → backend)
├── frontend/                Vite React TS (front page + ask)
└── docs/                    architecture.md · data-findings.md · price-design.md · time-log.md · runbook.md
    ├── evals/               tool-dry-run.md: scripted tool calls + real tool outputs, no model
    └── transcripts/         written by `make evals` against the real model; empty until it runs
```

## 5. Data rules

**Sources** live in the assignment pack, mounted read-only at `$PACK_PATH`:
`data/kestrel_ops.db`, `partner_api/server.py`, `bazaarpulse_site/` (unused until add-back).

**Build (D-31, D-38):**
- Copy `kestrel_ops.db` from the pack into the app's data volume first (queries over a mounted
  folder were observed to time out). Never write to the source file.
- Build DuckDB into a new file, then atomically rename over the live one. The API opens a fresh
  **read-only** connection per request, so a swap never leaves a stale handle.
- The DB build **blocks** startup (measure it; record the time in `docs/time-log.md`).
  Freight ingest runs **in the background** after startup.

**Missing configuration:**
- `PACK_PATH` unset or wrong → fail fast at startup with one clear message naming the variable
  and the expected file (`<PACK_PATH>/data/kestrel_ops.db`). No stack trace.
- `PARTNER_API_KEY` unset, or the partner API unreachable → the app still opens; the freight tile
  says why ("freight not loaded: PARTNER_API_KEY not set" / "partner API unreachable, last
  attempt <time>"), and `/health` reports it.
- `ANTHROPIC_API_KEY` unset → see section 10.

**Clean layer:**
- **Units (F-04, F-34):** convert every order line to cases and to eaches *before* summing.
  `cases = qty` if `qty_uom='CASE'` else `qty / case_pack_at_order`;
  `eaches = qty` if `qty_uom='EACH'` else `qty * case_pack_at_order`.
- **Exclusions (D-03):** test outlets (`outlet_code LIKE 'TST%'`) are excluded everywhere.
  Closed and deleted outlets **stay in totals**, flagged (`is_closed`, `is_deleted` columns).
- **Personal data (D-20, F-46):** never loaded into the store, not even into raw: the loader
  does not select `contact_name`, `contact_phone`, `contact_email`, `gst_number` (outlets),
  `driver_name` (deliveries), `full_name`, `reports_to` (salespeople), `manager_name`
  (warehouses) or `regional_manager` (regions). The GST number survives only as the
  `shares_gst_number` flag (another real outlet has the same GST number; test outlets left out),
  computed at load. A source rename of any of these columns fails the build.
- **Cities (F-07):** canonical mapping (Bangalore→Bengaluru, New Delhi→Delhi).
- **On-time (D-05):** use `delay_minutes`. Do **not** use arrival timestamps for on-time;
  they are unreliable (F-02). Still parse them per vendor for the data-quality panel.
- **Returns:** take `abs(return_qty)` and convert units; keep `credit_note_value_inr` as a
  separate "credited" value (D-10, F-21, F-22).
- **Region** of an order = `orders.region_id` (equals the outlet's region on 100% of orders) (D-04).
- **Channel** from `orders.channel`, never `source_system` (D-19).

**Dates (D-18):** as-of date is **2026-06-30**. Orders by `order_date`, deliveries by dispatch
date, returns by `return_date`. Financial year runs April–March: Q1 FY27 = 2026-04-01..2026-06-30,
Q1 FY26 = 2025-04-01..2025-06-30. **"Last week"** = the last complete Monday–Sunday week before
the as-of date (2026-06-22..2026-06-28), compared with the week before.
**Every period ends at the as-of date on each metric's own date basis.** 270 deliveries were
dispatched 1–3 July 2026 for orders placed by 30 June: they fall outside every period for
dispatch-dated metrics (on-time, excursions) but count in OTIF, which is dated by the order.

## 6. Metric and analysis definitions

Each lives in `registry.yaml` (description, unit, date basis, allowed breakdowns, filters, owner)
with one SQL template. The descriptions in the YAML **are** the LLM tool descriptions.

**Order set for service metrics (D-03):** orders with status `DELIVERED` or `PARTIAL`, **plus**
`CANCELLED` orders with `cancelled_reason_code = 'CR03_NO_STOCK'` counted as **zero delivered**.
Exclude `OPEN` orders, all other cancellations, and test outlets.

| Metric | Definition |
|---|---|
| `fill_rate_cases` (headline) | Σ delivered cases / Σ ordered cases over the order set |
| `fill_rate_eaches` | Same in eaches |
| `on_time_rate` | deliveries with `delay_minutes ≤ 60` / deliveries (window configurable); by dispatch date |
| `in_full_rate` | orders whose case fill ≥ tolerance (default 0.95, configurable) / orders. CR03 cancels fail; by order date |
| `otif_rate` | orders both on time and in full / orders. CR03 cancels fail. **By order date** (it mixes order and delivery facts, so the order decides the period). Expose a sensitivity table at 0.80/0.85/0.90/0.95 |
| `excursions_per_100_chilled` | Σ `temperature_excursion_flag` over deliveries carrying ≥1 chilled SKU (a chilled line with `delivered_qty > 0`) / those same deliveries × 100, by dispatch month. **Both** numerator and denominator are restricted to chilled deliveries (excursion flags on ambient-only deliveries are a data-quality finding, not counted) |
| `freight_cost_per_case` | Σ invoice cost / Σ delivered cases, per warehouse and period. Show **base** (`amount`) and **all-in** (base × (1 + `fuel_surcharge_pct`/100) + `detention_charge`) separately. Paise ÷ 100. Assign each invoice to a period by its `service_date` as given (a plain date; no timezone conversion). Disputed invoices shown separately (D-11) |

Breakdowns: region, warehouse, route, outlet, channel, category, week, month, quarter.

**Governed analyses (D-23)** cover the sample questions:
- `lowest_fill_outlets(period, n, min_orders=5)` — rank by rate under the shared ranking rule
  below; exclude closed and deleted outlets for this analysis (D-07). (Q1)
- `lowest_fill_warehouses(period, n)` · `lowest_fill_routes(period, n)` — the front page's
  worst-first lists, under the same rule.
- `otif_by_region(period)` (Q2) · `excursions_by_month` (Q4)
- `returns_by_category_reason(period)` — credit-note **counts** and leading reason per category;
  values shown with a data-quality caveat (Q3)
- `routes_late(threshold_min=120, share=0.10)` — share of deliveries over the threshold per route;
  must report when every route breaches (it does: 20–31%) (Q5)
- `freight_per_case_by_warehouse(period)` (Q7)
- `discontinued_after_date()` — outlets ordering a SKU after its `discontinued_date` (Q8)
- Q6 (price) → honest "not built yet; first add-back" answer.

**Rankings (D-07):** keep the rule to what can be defended. One shared rule for **every**
worst-first ranking (outlets, warehouses, routes): rank only entities with **≥5 orders** in the
period (min_orders=5), so a 2-order route with one no-stock cancellation cannot top a list.
Every ranking shows each entity's order count (and cases short) beside its rate; says "ranked
among N of M <entities> with 5+ orders in this period"; shows the view's average for the period
beside the list; adds "choose a longer period for a meaningful ranking" when fewer than 5
entities qualify, and says so plainly when none do; and carries a fixed note that small entities
vary a lot from sample size alone. When **every** entity breaches a threshold (as all routes do
in Q5), say so explicitly instead of presenting a "worst" list. Do not invent a statistical
separation test.

**explain_change(metric, scope, period) (D-24):** compare the period with the previous one.
The noise floor is **2 × the sample standard deviation of that metric's weekly values for that
scope, over complete Monday–Sunday weeks only** (exclude partial first and last weeks).
Below the floor → "no meaningful change". Above → decompose the change by order status
(incl. CR03 no-stock cancellations), warehouse and route, and return the top contributors with
numbers. **Do not decompose by short reason code:** those codes are uniformly distributed noise
(F-14) and would be cited as false drivers.

## 7. Real-data checks (D-27)

`tests/realdata/` runs only when the DB is present (pytest marker `realdata`). Tolerance ±0.05 pts.
**If any check fails, stop and report — do not adjust the definition to make it pass.**

| Check | Expected |
|---|---|
| National `fill_rate_cases` (D-03 order set) | 84.53% |
| National `fill_rate_eaches` | 84.23% |
| Case fill, delivered orders only (`DELIVERED` + `PARTIAL`) | 85.88% |
| Naive mixed-unit sum on delivered orders (anti-test: must NOT be used) | 88.07% |
| Q1 FY26 / Q1 FY27 case fill | 84.58% / 84.36% |
| West (region_id 1) week of 2026-06-15 / 2026-06-22 | 85.30% / 81.94% |
| West CR03 cancellations in those weeks | 1 / 6 |
| West weekly case-fill sample standard deviation (77 complete Monday–Sunday weeks, 2025-01-06 to 2026-06-28) | ≈1.19 pts (1.18 population) |
| `excursions_per_100_chilled`, all time | 3.12 (a delivery carries a chilled SKU only if a chilled line has `delivered_qty > 0`; a truck only carries what was delivered. Counting ordered lines gave 3.13) |
| On-time (`delay_minutes ≤ 60`), all time on the clean definition (test outlets excluded, dispatched ≤ as-of) | 72.74% (the original ≈72.8 was computed on raw deliveries including test outlets) |
| Rows with `delay_minutes > 120` ⇔ `failure_reason_code` present | 19,473, exact match |
| Test outlets / their orders | 3 / 260 |

**Golden tests** use tiny hand-computed fixtures. Must include the 5-order OTIF example:
A on time 20→20 cases, B on time 18/20, C 3 h late 10/10, D 15 min early 48/50, E 3 h late 24/30
→ OTIF 40% at 95%, 60% at 90%; fill 120/130 = 92.3%; on-time 60%. Plus the boundary case
19/20 = 95% passes at 0.95 (≥, not >).

## 8. Freight client (D-11, D-39)

- `GET /v1/freight_invoices`, header `X-API-Key` from `PARTNER_API_KEY` (never hard-coded;
  README tells the reviewer where to find the mock key). Base URL from `PARTNER_API_URL`.
- Cursor walk to the end (~208 pages). Retry 429 honouring `Retry-After`; retry 503 with
  exponential backoff and jitter; cap attempts; first page is slow (raise timeout).
- **Resumable:** persist the last good cursor; a rerun continues from it. Write invoices with an
  **upsert keyed on `invoice_id`**, so a resumed or repeated walk can never double-count.
- The API's `from`/`to` filter `invoice_date`, not `service_date` (F-45): walk everything, then
  filter by `service_date`.
- Write an **ingest run log** row per run: source, rows, started, finished, status, error.
- Tests with respx: 429 with Retry-After, 503 then success, cursor resume, paise conversion.

## 9. API and scope (D-28, D-34)

- Routes: `/metrics/{name}`, `/analyses/{name}`, `/explain`, `/ask`, `/data-quality`, `/health`.
- `region` is an optional query parameter validated against the regions table.
  The server resolves the request's scope and **injects it into every query and every LLM tool
  call**. The LLM never chooses scope.
- **Out-of-scope requests are refused, never silently rewritten.** If a request scoped to South
  asks for West (directly or through an LLM tool call), return a clear "out of scope: this view is
  limited to South" error; the ask screen shows that message. Never answer with South's numbers.
  Test this for both the API and the ask path.
- `/health` reports DB build time, last ingest runs and data freshness.
- Every response carries `as_of` and a freshness stamp.

## 10. Ask-anything (D-23 to D-25)

- Tools are generated from `registry.yaml`: one tool per metric/analysis plus `explain_change`.
  Read-only, parameters validated against enums (metric names, real regions, periods).
- Tools return **formatted values and pre-computed changes** alongside raw numbers.
- **Grounding check:** extract the numbers from the answer; each must match a tool-output number
  after normalisation (fraction ↔ percent, rounding to the shown precision). **Exempt** dates and
  date ranges ("22–28 June 2026"), period labels ("Q1 FY27", "FY26", "week 26"), and any number
  that appears in the user's question (thresholds, top-N counts). Fail → block the answer and say
  so. Unit-test both directions: a correct rounded answer passes, an invented number is blocked.
- Out-of-registry questions: answer "I can't answer that yet" with the closest available metric,
  and append the question to a question log (`data/question_log.jsonl`).
- **No `ANTHROPIC_API_KEY`:** the ask screen says how to add a key and shows any transcripts
  committed in `docs/transcripts/`. **None are committed yet:** live evals have not been run (no
  key, for cost reasons), so the screen says plainly that none have been recorded. Transcripts are
  only ever written by `make evals`, never by hand. The rest of the app works.
- Evals (`tests/evals/`): the 8 sample questions, the West question, refusals ("what's our
  profit?", "fill rate in Antarctica"), and an injection attempt. Run locally with
  `make evals` once a key exists (the first next step); commit its results and transcripts.
  CI runs tool-routing and grounding tests against a **fake LLM** only.

## 11. Front page (D-37)

Q1 FY27 vs Q1 FY26 tile first; then fill (cases headline, eaches beside), on-time, OTIF with the
sensitivity table, excursions per 100 chilled deliveries, worst-first lists (with "does not
separate" messages), freight tile ("first load in progress" until the first ingest finishes),
and the **data-quality panel** listing the major findings with counts (F-01, F-02, F-08, F-09,
F-15–F-17, F-21, F-37, F-38, F-40). Every tile shows its definition on hover and its freshness.
Keep it lean: a ready-made component library and Recharts, no custom design work.

## 12. Run

```bash
cp .env.example .env      # set PACK_PATH; add PARTNER_API_KEY (see README); ANTHROPIC_API_KEY optional
docker compose up         # partner-api + app; app copies DB, builds DuckDB, serves on :8000
make dev                  # non-Docker path
make test                 # ruff + unit + golden (+ realdata if the DB is present)
```

Compose services:
- `partner-api`: built from a small `docker/partner-api.Dockerfile` (python:3.12-slim +
  `pip install fastapi uvicorn`), mounting `$PACK_PATH` read-only and running
  `python /pack/partner_api/server.py` on 8088. Add a healthcheck on `/v1/health`.
- `app`: copies the DB, builds DuckDB, serves API + frontend on 8000. Inside Docker it reaches the
  partner API at `http://partner-api:8088`, not localhost. It must not wait for the partner API to
  be healthy before opening (freight is background work).
