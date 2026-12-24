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

## Final 100-encounter scaling exercise (19:10 CET, ae99eb6)

The identical benchmark was run on the verified overnight revision with 100 saved fictional encounters per profile. Ten steady-state bootstrap samples at each of four checkpoints, 80 samples total, each loaded exactly one authority snapshot and preserved database identity, selected revision and completion counts. Both completed without invariant findings. No application database, network, external model, native provider or real clinical data.

| Profile | Saved/completed | Median (ms) | Min-max (ms) | Main DB bytes | Response bytes |
|---|---:|---:|---:|---:|---:|
| Short | 25/12 | 303.14 | 263.88-378.01 | 1,089,536 | 31,443 |
| Short | 50/25 | 455.78 | 395.42-530.26 | 2,093,056 | 44,149 |
| Short | 75/37 | 691.87 | 657.68-757.09 | 3,104,768 | 46,467 |
| Short | 100/50 | 832.18 | 770.34-908.05 | 4,112,384 | 58,967 |
| Long | 25/12 | 429.87 | 365.19-525.66 | 1,802,240 | 36,147 |
| Long | 50/25 | 591.68 | 519.06-664.86 | 3,518,464 | 53,232 |
| Long | 75/37 | 834.83 | 796.02-955.62 | 5,242,880 | 51,143 |
| Long | 100/50 | 1105.75 | 992.99-1286.92 | 6,975,488 | 68,055 |

Short 550 sampled commands, long 1,490 sampled commands; maximum sampled command 369.47 ms. Increasing saved-workspace size raises bootstrap latency despite one state load. The roughly 1.1-second long-workload median at 100 saved cases suggests profiling validation and summary generation if the library grows further, not sacrificing current restore/ownership checks. Timings are local in-process, not user-perceived, network, browser render or clinical performance. Main SQLite size excludes sidecars. Do not extrapolate beyond the measured 100-case budget.

Exact aggregate-only evidence: [short JSON](evidence/2026-12-24-workspace-scale-short.json) SHA-256 5b865ca110aeb2731fa43f280735cb4f336bb1d7e6c4559af3c0168a6eca2c7e; [long JSON](evidence/2026-12-24-workspace-scale-long.json) SHA-256 00718275f02367bf85bd2afcc57159c365b58e1d5fe2453ed3b1775afc15203e. Reproduce with the documented CLI using --checkpoints 25 50 75 100 --repeats 10 and a fresh output path.
