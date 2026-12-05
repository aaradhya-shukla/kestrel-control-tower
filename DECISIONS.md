# Decisions

Total time: **[__] hours** (per step: [docs/time-log.md](docs/time-log.md)).
Built with Claude Code (Opus 5.5), with Claude Fable 5.2 as an independent reviewer; I made the decisions and checked them against the data.

## What I built

One `docker compose up` (about 25 s from a fresh clone) opens a control tower with **one governed
definition per metric**:
- **Front page:** Q1 FY27 vs Q1 FY26, case fill with eaches beside it, on-time, OTIF with its
  tolerance table, excursions (marked indicative), 13 weeks of case fill, worst-first outlets,
  warehouses and routes under one ranking rule, freight cost per case, and a national
  data-quality panel.
- **Ask-anything:** the LLM can only call governed tools; the server applies the view, refuses
  out-of-scope requests, and blocks any answer whose numbers the tools did not return.
- **Freight:** a resumable ingest of the partner API that rebuilds the store live.

Real-data checks pin the brief's numbers. Details: [docs/architecture.md](docs/architecture.md).

## What I deliberately did not build

- **Returns and near-expiry KPIs:** the source data is wrong (F-21, F-38, F-40). They stay on the
  data-quality panel until the client fixes them.
- **Competitor prices:** the first add-back, not started.
- **Access control:** a region view is a server-checked filter, not identity.
- Free text-to-SQL, live API calls on page load, forecasting, alerts and cloud deploy.

## What I assumed where the brief was unclear or contradicted itself

- **Cases vs eaches:** case fill is the headline (how Divya commits), eaches beside it (how
  Rakesh's customers measure): 84.5% vs 84.2%.
- **In full:** no order line is ever delivered in full, so strict OTIF is 0.7%; I show OTIF at
  80/85/90/95% tolerance instead of one number.
- **Order set:** delivered, partial and no-stock cancellations (as zero delivered).
- **Periods** end at the latest order date, 30 June 2026.
- **Region** is the outlet's region: every warehouse serves every region, so freight is national.
- **On-time** uses `delay_minutes`; arrival timestamps disagree with it on 87% of deliveries.
- **Excursions** count only deliveries that carried a chilled SKU; the flag itself is weak.
- **Disputed invoices** count in freight cost per case (they are what carriers bill, about 20%)
  and are shown beside the rate.

Evidence: [docs/data-findings.md](docs/data-findings.md).

## What I would do next with two more weeks

1. Run `make evals` against the real model, publish the transcripts and tune the prompt on the
   failures.
2. Fix the source data with the client, then add returns and near-expiry.
3. Add identity behind the region views for the regional managers.
4. Build the competitor price scraper.
5. Make freight incremental.

## What breaks first in production

1. **Full reloads.** Every freight load re-walks all 41,500 invoices (the API filters on invoice
   date, not service date) and every load rebuilds the whole store in about 4 s. At 100 times the
   volume, both take hours. They need incremental loads.
2. **Anyone can read any region**, because views are not identity.
3. **The LLM is unmeasured.** No eval has run against the real model, so cost, latency and how
   often grounding blocks a good answer are unknown.
4. **One machine, one store file:** no replicas or backups, and a failed rebuild keeps the store
   stale.
