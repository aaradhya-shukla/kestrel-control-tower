# Decisions

Total time: about 24 hours over four days: ~8 learning the supply-chain domain and the brief, ~5 on
planning and design reviews, ~11 building and verifying with Claude Code. The brief suggests six
focused hours; most of the extra went into learning the domain and checking numbers against the
data. A six-hour version would have been the spine plus the front page (fill rate, OTIF with the
sensitivity table, and the data-quality panel). Detail: [docs/time-log.md](docs/time-log.md).
Built with Claude Code (Opus 5.5), with Claude Fable 5.2 as an independent reviewer; I made the decisions and checked them against the data.

## What I built

One `docker compose up` (24 s from a fresh clone on an M3, base images already pulled) opens a
control tower with **one governed definition per metric**:
- **Front page:** Q1 FY27 vs Q1 FY26, case and each fill, on-time, OTIF with its tolerance
  table, excursions, worst-first lists under one ranking rule, freight per case, data quality.
- **Ask-anything:** the LLM can only call governed tools; the server applies the view and
  refuses out-of-scope requests. Grounding checks that each number appears in a tool output, not
  that it belongs to the right entity; answers without numbers are not checked. Live evals were
  not run (no API key, for cost); CI tests the harness with a scripted model.
- **Freight:** a resumable ingest of the partner API that rebuilds the store live; typically
  about 100 s, though one full walk took 946 s (cause not identified).

Real-data checks pin numbers I derived from the data, not numbers from the brief. Details:
[docs/architecture.md](docs/architecture.md).

## What I deliberately did not build

- **Returns and near-expiry KPIs:** the source data is wrong (F-21, F-38, F-40); they stay on
  the data-quality panel.
- **Competitor prices:** designed, not built.
- **Access control:** a region view is a filter, not identity.
- Free text-to-SQL, forecasting, alerts, cloud deploy.

## What I assumed where the brief was unclear or contradicted itself

- **Cases vs eaches:** case fill is the headline, eaches beside it: 84.5% vs 84.2%.
- **In full:** no order line is ever delivered in full, so strict OTIF is 0.7%; I show OTIF at
  80/85/90/95% tolerance instead of one number.
- **Order set:** delivered, partial and no-stock cancellations (as zero delivered); periods end
  30 June 2026.
- **Region** is the outlet's; every warehouse serves every region, so freight is national.
- **On-time** uses `delay_minutes`; arrival timestamps disagree with it on 87% of deliveries.
- **Excursions** count only deliveries carrying a chilled SKU.
- **Disputed invoices** count in freight per case (what carriers bill, about 20%), shown beside it.

Evidence: [docs/data-findings.md](docs/data-findings.md). Questions for the client, each with the
assumption used until answered: [docs/open-questions.md](docs/open-questions.md).

## What I would do next with two more weeks

1. Add a key and run `make evals` (the first step); tune the prompt on the failures.
2. Fix the source data with the client; add returns and near-expiry.
3. Identity behind the region views.
4. The competitor price scraper.
5. Incremental freight.

Full plan: [docs/roadmap.md](docs/roadmap.md).

## What breaks first in production

1. **Full reloads:** every freight load re-walks all invoices and rebuilds the whole store; at
   100 times the volume, hours.
2. **Anyone can read any region.**
3. **The LLM is unmeasured:** cost, latency, false blocks.
4. **One machine, one store file:** no replicas or backups.

Detail: [docs/architecture.md](docs/architecture.md#production-target).
