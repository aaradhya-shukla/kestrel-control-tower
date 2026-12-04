# Time log

Hours spent per step, recorded when each step is committed. Measurements (e.g. DB build time)
are recorded here too.

| Date | Step | Hours | Notes |
|---|---|---|---|
| 2026-12-04 | 1a — scaffold repo | 0.1 | Layout, tooling, CI, doc skeletons. No data logic. |
| 2026-12-04 | 1b — pipeline: build, raw, clean, run log | 0.3 | `kestrel build`, atomic swap, clean layer, ingest run log, unit + real-data tests. No metrics. |
| 2026-12-04 | 1c — metric layer | 1.0 (estimate) | Verified section 7 in SQL first (on-time mismatch reported and resolved), marts, periods, registry + 6 templates, metric service with scope, golden + real-data tests. |

## Measurements

| What | Value | Measured on |
|---|---|---|
| `kestrel build` end to end (copy 99 MB SQLite + raw + clean + marts + swap; blocks startup) | 1.3 s (3 runs, all 1.3 s) | Apple M3, local SSD, 2026-12-04 |
| Built store size | 72 MB DuckDB (raw + clean + marts) | same |
| Before marts (step 1b) | 1.1 s, 24 MB | same |

The first build on a fresh machine also downloads DuckDB's `sqlite` extension once (not timed above).
