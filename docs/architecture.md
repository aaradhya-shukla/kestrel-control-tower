# Architecture

How the system is put together, in more detail than [`DECISIONS.md`](../DECISIONS.md). Numbers
are from an Apple M3 laptop; timings are in [`time-log.md`](time-log.md), data facts in
[`data-findings.md`](data-findings.md).

## Pipeline and store

- `kestrel build` copies `kestrel_ops.db` out of the pack (the pack is mounted read-only; the
  original is never written) and builds DuckDB in layers: **raw** (the 13 tables, plus freight
  from `ingest.sqlite`), **clean** (units, exclusions, flags), **marts** (the governed order set).
  About 4 s end to end, offline: the SQLite file is read with Python's `sqlite3` and loaded
  through typed CSVs, verified identical to a load through DuckDB's sqlite extension.
- **Versioned store.** Each build writes `store_<timestamp>.duckdb` and atomically repoints a
  small `current_store` file at it; every request reads the pointer and opens a fresh read-only
  connection. Renaming a new file over one path is not enough: DuckDB reuses its in-process
  instance for a path while any connection is open, so the running API kept reading the old data
  (reproduced and tested). Superseded stores are deleted after a 10-minute grace period; a
  failed build leaves the previous store serving.
- **Ingest state** (run log, freight invoices, carriers, cursor) lives in `ingest.sqlite`, outside
  the store, so a rebuild never erases it.
- **As-of date and data start** are derived at build from the order dates (30 June 2026 and
  1 January 2025 for the pack) and recorded in the store; `KESTREL_AS_OF` / `KESTREL_DATA_START`
  override them.

## Clean layer

- Every order line is converted to cases and to eaches before anything sums it (F-04, F-34).
- Test outlets and everything attached to them are excluded; closed and deleted outlets stay in
  totals with flags (D-03).
- **Personal data is never loaded**, raw included: outlet contact name, phone, email and GST
  number, driver names, salesperson names and reporting lines, warehouse and regional manager
  names. The GST number survives only as a duplicate-outlet flag computed at load. A source
  rename of any of these columns fails the build.
- Cities are canonicalised; arrival timestamps are parsed per telematics vendor for the
  data-quality panel only; return quantities are made positive and converted with the line's
  case pack.

## Metrics and analyses

- `backend/app/metrics/registry.yaml` holds each definition (description, unit, date basis,
  breakdowns, parameters, owner) with one SQL template; the descriptions are also the LLM tool
  descriptions. Six metrics (fill rate in cases and eaches, on-time, in-full, OTIF with an
  80/85/90/95% tolerance table, excursions per 100 chilled deliveries) and governed analyses:
  three rankings (outlets, warehouses, routes), OTIF by region, excursions by month, returns by
  category and reason, late routes, discontinued SKUs, and freight cost per case (network and by
  warehouse).
- **One ranking rule** (D-07): only entities with 5+ orders in the period are ranked; every list
  says "ranked among N of M", shows the view's average, and says when a period is too short.
- **explain_change** compares a period with the previous one against a noise floor of 2 x the
  sample standard deviation of the metric's weekly values (complete weeks only); above it, it
  decomposes the change additively by order status, warehouse and route, never by short-reason
  code (F-14), and says whether it is concentrated or spread.
- **Freight cost per case** = invoice cost (by service date, as given) / delivered cases (by
  dispatch date), base and all-in separately, rupees. Disputed invoices are included, with their
  amount and share shown beside the rate. National only: an invoice names a warehouse and route,
  not the outlet's region, and every warehouse serves every region.

## Scope

`region` on a request sets the **view**. The server resolves it and injects it into every query
and every LLM tool call; the LLM has no scope argument. Asking for another region (or one of its
outlets) inside a view is refused with "out of scope: this view is limited to <region>", never
answered with the view's numbers. Warehouse and route filters from any region are allowed and only
narrow the view's orders. This is a view filter, **not access control**: anyone can request any
view. `/data-quality` and freight are national.

## Ask-anything

- The model can only call tools generated from the registry (no free SQL). The server validates
  every argument against JSON schemas with enums (metrics, real regions, periods in the data).
- An out-of-scope call ends the answer as **refused** at once; an unknown region or a question no
  tool covers gets a server-written reply and goes to `data/question_log.jsonl`; other bad
  arguments go back to the model, at most twice.
- **Grounding:** every number in the answer must be a value a tool formatted, or a raw tool value
  at the same or finer precision than the tool showed it ("2.4 pts" shown: "2.4" and "2.38" pass,
  "2" fails). Dates, period labels and numbers from the question are exempt. Otherwise the answer
  is **blocked**. Limits: a number only has to appear somewhere in the tool outputs, not belong
  to the entity the sentence names, and an answer with no numbers is not checked.
- Claude (`claude-sonnet-5-5`, from `ANTHROPIC_MODEL`) behind a small interface, with server-side
  refusal fallback; each answer records which model actually answered. The prompt is versioned
  (`backend/app/llm/prompts/system_v1.md`).
- Tested with a scripted model in CI and on mocked HTTP. `make evals` runs the 8 sample questions,
  the West question, two refusals and an injection attempt against the real model and writes
  `docs/evals/results.md` and `docs/transcripts/`; it has not been run yet (no key).

## Freight ingest

- Cursor walk of `/v1/freight_invoices` (208 pages, 41,500 invoices) with `X-API-Key`:
  `Retry-After` on 429, exponential backoff with jitter on 503, capped attempts, a 30 s timeout
  for the slow first page. Each page and its cursor are committed together, so a failed walk
  resumes from the last good cursor; invoices are upserted by `invoice_id`, so a repeat never
  double-counts. Also `/v1/carriers` (reefer capability, service regions).
- Runs in the background after startup when `PARTNER_API_KEY` is set; the app opens first and the
  freight tile says "first load in progress". A successful load rebuilds the store, which the
  running API picks up without a restart. A full walk typically takes about 100 s (the measured
  refresh took 105 s: 26 rate limits, 5 server errors, 58 s spent waiting as told). The first
  full walk took 946 s, slow from the first page; it was not reproduced and the cause was not
  identified.
- The API's `from`/`to` filter on invoice date, not service date (F-45), so every run walks
  everything and filters by service date afterwards.

## Runtime

One `docker compose up`: the partner API (pinned to the app's dependency versions) and the app
(FastAPI serving the API and the built React front end). `/health` reports the live store, build
time, data window, data-through dates, ingest runs and why freight or the LLM is not available.
Operating it: [runbook.md](runbook.md).

## Production target

What this would become for Kestrel, not what is built. The take-home runs on one laptop.

- **Hosting:** the one app image on a managed container service behind a load balancer, two or
  more instances, with the partner API replaced by the carrier's real endpoint.
- **A managed warehouse at scale:** while the data fits on one machine, DuckDB files built by a
  job and served read-only are enough. Past that, the same `raw → clean → marts` SQL moves to a
  managed warehouse, and the registry's templates query it instead of a local file.
- **Scheduled ingest:** an orchestrator or scheduler runs the ops-DB copy, freight and (once built)
  prices on a timetable, incrementally, with the run log as its record. Nothing runs on page load.
- **Secrets manager:** `PARTNER_API_KEY` and `ANTHROPIC_API_KEY` come from a secrets manager
  and are rotated, never from a `.env` on disk.
- **SSO in front:** the client's identity provider in front of the app, and the region view
  derived from who the user is (regional managers see their region), replacing today's
  view-as-a-filter.
- **Monitoring and alerting:** alert on a failed or stuck ingest run, on data older than a day,
  on `/health` failing, and on ask-anything cost, latency and how often grounding blocks an answer.
- **Backups:** the store can be rebuilt from the sources, but the ingest state (freight invoices,
  cursor, run log) and the question log cannot. Back them up daily and test a restore.

### What breaks first at 100 times the data, in order

Rough linear extrapolations from the M3 measurements in [time-log.md](time-log.md), not tests.

1. **Freight full walk.** 41,500 → about 4 million invoices: roughly 3 hours at the measured
   rate, more under rate limits, and every run walks everything because the API filters on
   invoice date, not service date (F-45). Fix: walk incrementally by invoice date with a
   look-back window for late service dates.
2. **Full store rebuild.** About 4 s and 72 MB today, so several minutes and several GB, run
   after every load, while a 10 GB SQLite copy comes first. Fix: incremental models in the
   warehouse.
3. **Queries on every request.** Each front-page tile and the data-quality panel query the
   whole store on each request. Fine at 72 MB; slow at 100 times. Fix: pre-computed marts per
   period and a cache keyed on the store version.
4. **One machine, one store file.** No replicas, and a crash during a rebuild leaves the previous
   store serving, but stale. Fix: the managed warehouse and two app instances.
