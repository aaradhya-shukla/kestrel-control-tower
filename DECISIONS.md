# Decisions

Total time: about 25 hours over four days: ~8 learning the domain and the brief, ~5 planning and
design reviews, ~11 building and verifying with Claude Code, then a final polish
([time log](docs/time-log.md)). The brief suggests six focused hours: that buys the spine and the
front page (fill rate, OTIF with the sensitivity table, data-quality panel). Built with Claude
Code (Opus 5.5), Claude Fable 5.2 as independent reviewer; I made the decisions and checked them
against the data.

## What I built

One `docker compose up` (24 s from a fresh clone on an M3, base images already pulled) opens a
control tower with **one governed definition per metric**:
- **Front page:** Q1 FY27 vs Q1 FY26, case and each fill, on-time, OTIF with its tolerance
  table, excursions, worst-first lists under one ranking rule, freight per case, data quality.
- **Ask-anything:** the LLM only calls governed tools; the server applies the view and refuses
  out-of-scope requests. Grounding checks each number appears in a tool output, not that it
  belongs to the right entity (number-free answers are unchecked). Live evals not run (no API
  key, for cost); CI tests the harness with a scripted model.
- **Freight:** a resumable partner-API ingest that rebuilds the store live; typically about
  100 s, though one full walk took 946 s (cause not identified).

Real-data checks pin numbers I derived from the data, not numbers from the brief
([architecture](docs/architecture.md)).

## What I deliberately did not build

**Returns and near-expiry KPIs** (source data wrong: F-21, F-38, F-40; on the data-quality
panel); **competitor prices** (designed only); **access control** (a region view is a filter, not
identity); free text-to-SQL, forecasting, alerts, cloud deploy.

## What I assumed where the brief was unclear or contradicted itself

- **Cases vs eaches:** case fill is the headline, eaches beside it: 84.5% vs 84.2%.
- **In full:** no order line is ever delivered in full, so strict OTIF is 0.7%; OTIF is shown at
  80/85/90/95% tolerance.
- **Order set:** delivered, partial and no-stock cancellations (zero delivered); periods end 30 Jun 2026.
- **Region** is the outlet's; every warehouse serves every region, so freight is national.
- **On-time** uses `delay_minutes`; arrival timestamps disagree with it on 87% of deliveries.
- **Excursions** count only deliveries carrying a chilled SKU.
- **Disputed invoices** (about 20%) count in freight per case, shown beside it.

Evidence: [data findings](docs/data-findings.md); client questions, with the assumption used until
answered: [open questions](docs/open-questions.md).

## What I would do next with two more weeks

(1) A key and `make evals`; tune the prompt. (2) Fix source data with the client; add returns and
near-expiry. (3) Identity for region views. (4) Price scraper. (5) Incremental freight.
[Roadmap](docs/roadmap.md).

## What breaks first in production

(1) **Full reloads:** every freight load re-walks all invoices and rebuilds the whole store; at
100 times the volume, hours. (2) **Anyone can read any region.** (3) **The LLM is unmeasured:**
cost, latency, false blocks. (4) **One machine, one store file:** no replicas or backups.
Detail: [architecture](docs/architecture.md#production-target).
