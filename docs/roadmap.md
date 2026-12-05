# Roadmap

What comes after the take-home, in order. The production target it builds towards is in
[architecture.md](architecture.md#production-target); the open questions it depends on are in
[open-questions.md](open-questions.md).

## Week 1: make it trusted

- **SSO with a user-to-region map**, so the region view becomes real access control. Today it is
  a view filter the server checks, and anyone can request any region.
- **Run `make evals` live** against the real model and tune the prompt against the grounding
  check; commit the results and transcripts.
- **Scheduled, incremental freight ingest** instead of a full walk on every load.
- **Walk the open questions with the data owners** and fix data at the source (F-01, F-02,
  F-15–F-17, F-38, F-51).
- **Add the price scraper back** (design in [price-design.md](price-design.md)).

## Week 2: make it operated and proactive

- **Deploy** per [architecture.md](architecture.md#production-target): container service,
  secrets manager, log shipping and alerts on the application logs.
- **A Monday-morning alert** when a metric moves beyond its noise floor, with `explain_change`
  attached.
- **A noise band on the weekly chart**, from the same noise floor.
- **Near-expiry and returns** once F-21, F-38 and F-40 are fixed at the source, including
  credit value by note status (open question 14).
- **Review the question log** (`data/question_log.jsonl`) and turn repeated questions into
  governed metrics.

## Beyond: the product

The registry, the clean-layer contract, the noise-floor logic and governed-tool ask-anything are
not Kestrel-specific. A new distributor is onboarded by mapping its data to the clean layer and
writing its metric cards. In the current repo:

| Folder | Generic | Per client |
|---|---|---|
| `backend/app/core`, `api`, `auth` | Config, logging, store access, routes, scope enforcement | — |
| `backend/app/llm` | Client wrapper, tool generation from the registry, grounding check | The system prompt's wording (`prompts/`) |
| `backend/app/services` | Metric, ranking, `explain_change` (noise floor), ask loop, question log | Data-quality findings (`data_quality.py`); the freight analyses |
| `backend/app/metrics` | The registry format and the one-template-per-metric pattern | `registry.yaml` entries and the SQL templates |
| `backend/pipeline` | Build, versioned store swap, run log, CLI | The SQLite loader (`load_sqlite.py`), the partner API client (`ingest/`) |
| `backend/pipeline/sql` | `marts/`, written against the clean-layer contract | `raw/` and `clean/`: the mapping from this client's source |
| `backend/tests` | `unit/`, `golden/` (hand-computed fixtures) | `realdata/` pins and `evals/` cases |
| `frontend` | Tiles, rankings, data-quality panel, ask screen | Which tiles the front page shows |
| `docs` | — | Findings, open questions, price design |
