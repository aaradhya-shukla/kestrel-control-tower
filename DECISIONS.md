# Decisions

One page. Updated at the end of every build step.

## What I built

So far: the pipeline, the metric layer, the API and the front page, started by one
`docker compose up` (about 24 s from a fresh clone). No ask screen or freight yet.
- Front page (Mantine, Recharts, no custom design): quarter vs a year earlier, fill in cases
  and eaches, on-time, OTIF with its tolerance table, excursions (indicative), 13 weeks of
  case fill, worst-first warehouses/routes/outlets with order counts, data-quality panel.
- `kestrel build` copies the client's SQLite file out of the pack and builds DuckDB
  (`raw → clean → marts`) into a new **versioned** file, then atomically repoints a small
  pointer file at it; a failed build leaves the previous store serving. 3.8 s on an M3, offline:
  the SQLite file is read with Python's `sqlite3`, not a downloaded DuckDB extension.
  Versioned because the store is rebuilt while the API serves: a successful freight ingest
  (step 4) will trigger a rebuild that pulls invoices from `ingest.sqlite` into the store. A
  file renamed over one path stays invisible to the running API (DuckDB reuses its in-process
  instance; reproduced and tested); a new path per build is seen by the next request. Old
  stores are deleted after a 10-minute grace period.
- Clean converts every order line to cases and eaches, removes test outlets and everything
  attached to them, flags closed/deleted outlets, canonicalises cities. Personal data (contact
  details, GST number, driver, salesperson and manager names) is never loaded, raw included;
  the GST number survives only as a duplicate-outlet flag.
- Six governed metrics in `registry.yaml`, one SQL template each: fill rate (cases, headline;
  eaches beside it), on-time, in-full, OTIF with an 80–95% tolerance sensitivity table, and
  excursions per 100 chilled deliveries. One service applies period, scope, filters and one
  breakdown; every number comes back with its definition, counts, `as_of` and build time.
- Ask-anything (backend): the LLM can only call tools generated from the registry (no free
  SQL); the server runs them in the view's scope and refuses anything outside it; every number
  in an answer must match a tool output or the answer is blocked. Unanswerable questions get a
  server-written reply and go to a question log. Claude (`claude-sonnet-5-5`) behind a small
  interface, tested on mocked HTTP and a scripted model; not yet run against the real model
  (no key), so `docs/evals/results.md` and the transcripts do not exist yet.
- Freight: a resumable, upserting cursor walk of the partner API into `ingest.sqlite`,
  in the background after startup; a successful load rebuilds the store. Cost per case is base
  and all-in separately, disputed invoices included with their share shown beside the rate,
  national only (invoices carry no region).
- Region scope is a **server-checked view filter**: the server resolves it and injects it into
  every query, and the LLM cannot change it. Asking outside it is refused, never answered with
  another region's numbers. It is **not access control**: any caller may ask for any region
  (identity is the view-as add-back). The data-quality panel is national.
- `/data-quality` counts 21 findings from the data on every request, the 11 major ones
  first; `/health` reports build time, data-through dates, ingest runs and why freight is
  not loaded.

## What I deliberately did not build

- **Returns and near-expiry KPIs, until the source data is fixed.** Credit-note values are a
  tenth of the goods returned and half the notes are rejected or pending (F-21); the two return
  sources do not reconcile (F-40); most Bakery and Dairy batches have more days to expiry than
  their whole shelf life (F-38). A KPI on these would be a governed wrong number. They stay in
  the data-quality panel with counts, and come back once the client fixes the sources.

## What I assumed where the brief was unclear or contradicted itself

- **Cases vs eaches.** Divya commits on cases, Rakesh's customers count eaches. Case fill is
  the headline; each fill sits beside it, both from one order set (84.5% vs 84.2%).
- **Order set.** Delivered and partial orders plus no-stock cancellations (as zero delivered);
  open orders and other cancellations excluded. "Delivered orders" means DELIVERED + PARTIAL.
- **In-full needs a tolerance.** No order in the data is ever filled 100%, whatever its status,
  so strict in-full is ~1% and OTIF 0.7%. I show OTIF at 80/85/90/95% instead of one number.
- **Periods end at the as-of date**, derived at build as the latest order date (30 June 2026;
  overridable), each on its metric's own date: OTIF by order date,
  on-time and excursions by dispatch date (so 270 July dispatches fall outside on-time).
- **Region = the order's (outlet's) region.** Every warehouse serves every region, so a
  regional view may filter by any warehouse or route, but only ever sees its own orders.
- **Chilled delivery = a chilled line was actually delivered** (delivered quantity above zero).
  A truck only carries what was delivered; excursions are 3.12 per 100 on that basis. The
  excursion flag itself is weak (flat ~3% on every load type, 16k warm trips unflagged), so
  the front-page tile is marked indicative, with the caveat (F-16/F-17) under the number.
- **Arrival timestamps are not used for on-time.** They disagree with `delay_minutes` on
  ~87% of deliveries and some precede dispatch; `delay_minutes` is used instead.
- **Ingest state lives outside the analytical store** (a small SQLite file), so rebuilding
  DuckDB never erases the run log or, later, freight invoices.

## What I would do next with two more weeks

*(pending)*

## What breaks first in production

*(pending)*
