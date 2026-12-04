# Time log

Hours spent per step, recorded when each step is committed. Measurements (e.g. DB build time)
are recorded here too.

| Date | Step | Hours | Notes |
|---|---|---|---|
| 2026-12-04 | 1a — scaffold repo | 0.1 | Layout, tooling, CI, doc skeletons. No data logic. |
| 2026-12-04 | 1b — pipeline: build, raw, clean, run log | 0.3 | `kestrel build`, atomic swap, clean layer, ingest run log, unit + real-data tests. No metrics. |

## Measurements

| What | Value | Measured on |
|---|---|---|
| `kestrel build` end to end (copy 99 MB SQLite + raw + clean + swap; blocks startup) | 1.1 s (3 runs, all 1.1 s) | Apple M3, local SSD, 2026-12-04 |
| Built store size | 24 MB DuckDB for 818,901 raw rows | same |

The first build on a fresh machine also downloads DuckDB's `sqlite` extension once (not timed above).
