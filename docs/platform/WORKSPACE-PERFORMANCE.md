# Fictional workspace performance and persistence audit

The developer benchmark exercises the actual local backend with versioned fictional clinical cases. It creates a new disposable SQLite database, disables native runtime and model calls, uses reproducible route/seed/command identities, records aggregates only, and validates selected revision, exact active/completed counts, database identity and a single authority state load per steady-state bootstrap. It never uses the normal application database. Existing reports cannot be overwritten.

## Run

From the repository root with its configured Python environment:

```powershell
python experiments/playable-slice/workspace_performance.py --profile short --checkpoints 10 30 60 --repeats 5 --output short-run.json
python experiments/playable-slice/workspace_performance.py --profile long --checkpoints 5 15 30 --repeats 5 --output long-run.json
```

Use a new report path for each run, and place TEMP/TMP on a suitable drive for larger workloads. The short profile asks one history question, performs one available examination, orders one available investigation and waits. The long profile asks eight fixed questions, performs all offered examinations, orders up to two investigations and waits. Both complete every second encounter with a fixed public nondeferral label and cite recorded observations; this is a workload, not a medical assessment or evaluation of diagnostic quality.

## Measured baseline (Marcus Computer, 24 December 2026)

The prototype ran while the preceding game integration's browser checks were active. The table shows five in-process bootstrap repeats per checkpoint, not network, browser render or user-perceived latency. Main SQLite file sizes omit transient sidecars. No actual medical records or model API calls were involved.

| Profile | Saved / completed | Median (ms) | Min-max (ms) | Main DB bytes | Response bytes |
|---|---:|---:|---:|---:|---:|
| Short | 10 / 5 | 249.25 | 237.84-276.88 | 491,520 | 31,899 |
| Short | 30 / 15 | 415.02 | 350.03-449.88 | 1,290,240 | 37,934 |
| Short | 60 / 30 | 645.59 | 589.83-653.95 | 2,502,656 | 47,199 |
| Long | 5 / 2 | 257.31 | 248.99-287.41 | 421,888 | 28,540 |
| Long | 15 / 7 | 321.54 | 316.24-349.28 | 1,110,016 | 33,143 |
| Long | 30 / 15 | 505.30 | 461.51-524.75 | 2,150,400 | 47,029 |

All 30 measured bootstrap reads used exactly one authority state load. Command medians ranged from 100.53 to 107.69 ms in the short run (330 timed commands total), and 73.62 to 94.42 ms in the long run (447 timed commands total). The longest sampled command was 277.59 ms in the long run. No invariant failed. The timing difference between short and long command medians is not a controlled comparison: concurrent machine activity, different saved-case counts and different workloads vary between runs.

Reports: short SHA-256 `f1180162b80d47a086bf60e9361727b001c9294aed2dcf5f9eb1ba0d1c350ce9`; long SHA-256 `9018aabe08483e9512cd4af4ec032518b2effd1dd39289c8717b7af5114c90b4`. The raw aggregates were retained locally. A final input-validation and byte-count limitation clarification does not change the measured workload. Two isolated Python regression tests verify the original DB is untouched, the report is aggregate-only, repeated reads preserve counts, no existing report is overwritten, and invalid budgets are rejected before the backend executes.

## Architecture recommendation

Retain the one-snapshot authority read and its ownership and continuation validation. The measured response sizes and latencies do not justify weakening restoration checks or rewriting the SQLite storage architecture now. If larger or artifact-heavy collections become slow, first benchmark cold boot, network round-trips, native traces and profile per-phase CPU cost; then consider paginated *validated* summaries or an explicitly invalidated projection cache. Do not assume a selected-session-only read is equivalent to validating the entire learning aggregate. Preserve the current corruption and authorization behavior when evaluating future optimizations.
