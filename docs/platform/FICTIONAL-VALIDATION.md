# Fictional clinical validation and developer review

These tools are for software and authored-mechanism quality assurance.
The game is a fictional educational simulation, not a medical device,
clinical diagnostic system, calibrated physiology engine, clinical
decision aid or source of patient-specific advice. The reported counts and
distributions are not data from actual patients. Review any empirical
source, matching and intended use separately before calibration.

## Reproducible checks

Run the standard existing Gate A, platform and player test suites and
workspace production build. Use the existing pinned Python and native
Pulse/PME environment. For detailed syntax and environment, see the
project's existing reproduction documentation.

From the repository root, a developer can generate synthetic aggregate
reports without a running game or persistent player database:

```powershell
# Default all focused model versions; 0, 2 and 6 h selected by default.
python experiments/gate-a/clinical_population_audit.py --seed-count 100 --output fictional-population.json

# A separate practice protocol; add other --version flags explicitly.
python experiments/gate-a/clinical_population_audit.py --version mixed-practice/5 --seed-count 100 --output fictional-practice5.json

# Offline inspectable distribution charts at the selected collection time.
python experiments/gate-a/clinical_population_html.py --audit fictional-population.json --time-ms 0 --output fictional-population.html

# Actual fictional authority cases, alternate diagnosis choices, citation and restart invariants.
python experiments/gate-a/clinical_rubric_audit.py --seed-count 8 --comprehensive-history --output fictional-rubric-audit.json

# In-process lightweight synthetic workspace restoration scaling.
python experiments/playable-slice/benchmark_workspace.py --size 10 --size 30 --size 60 --repeats 5 --output fictional-bootstrap-benchmark.json
```

All report output files are exclusive-create; choose fresh paths and keep
previous results for comparison. No individual patient records or real
player data are included. The rubric audit creates and discards its own
temporary SQLite database for each case. The workspace benchmark likewise
overrides the database with a temporary synthetic one and disables native
providers; it measures backend bootstrap rather than browser/network
latency. Neither test calls a real model API.

### Population distributions

Reports retain the exact simulation version, latent model/reference
component group, measurement panel, acquisition method, timing and unit.
Statistics include count, minimum/maximum, percentiles, median, mean and
sample SD. Historical chart availability is separate from current
specimens. Constant measurements and descriptive group-range overlap are
review hints, not clinical performance estimates. Written/artifact
context does not validate waveform generation or actual instrumentation.

The HTML report is self-contained and local. Its interval plots use the
same axis only for matching model/panel/method/analyte/unit groups, with
sample counts and text alternatives.

### Grading and uncertainty

The rubric audit compares correct selected references with no citations,
correct references with released evidence cited, unrelated labels, and
all other public alternatives. It tests that unavailable evidence is
rejected and that committed feedback survives restart exactly. The
optional standardized interview adds cited subjective observations to the
same released test results. Correct reference classification and
observable evidence sufficiency remain separate, because some authored
cases deliberately overlap. A supported competing conclusion does not
necessarily assert the hidden reference, and uncertainty can be
appropriate. The audit is a code/rubric invariant check, not a clinician
performance or clinical model validation study.

Historical completed rubric versions are restored unchanged, even if a
later rubric corrects a known defect. New submissions use the applicable
versioned rubric. Do not compare non-equivalent historical evidence or
test-selection status as though it measured the revised rubric.

### External aggregate comparison

The comparison command accepts **only aggregate statistics** with
a consciously reviewed mapping, never patient rows. Exact matching is
required for the simulation version, underlying model, diagnosis group,
source, panel, whether measurement was managed, method, collection time,
analyte, and unit. A missing or mismatched context is not silently
converted or pooled.

```powershell
python experiments/gate-a/clinical_reference_comparison.py --audit fictional-population.json --mapping reviewed-aggregate-mapping.json --output comparison.json
```

The mapping schema is `reference-aggregate-comparison/1` with an array of
`mappings`. Each has a unique ID, exact `selection` copied from an audit
group and measurement, `reference` with title, citation, population,
measurement context, unit, count and interquartile statistics (p25,
median, p75), and `review` with approved=true and a meaningful review
note. This review flag is caller-provided, not independent endorsement.
The report gives descriptive median difference and IQR overlap only. It
does not fit or change the model, infer a clinical threshold, or establish
that the selected clinical cohort and fictional states are equivalent.
No real reference cohort was assumed to match during overnight synthetic
development.

## Next clinical work

Prioritize manually verified population/sample matching, measurement
context (including treatment and timing), meaningful uncertainty and
consistency between interviews, examinations, serial observations and
feedback. Any evidence-based tuning must preserve versioned prior cases
and distinguish observed structure/measurement from authored behavior.
The benchmark and aggregate tools are designed to make future changes
inspectable; successful software tests do not confer clinical validity.


### Reproduce inconclusive cases

The optional `--include-review-candidates` flag on
`clinical_rubric_audit.py` includes exact generated version/seed coordinates,
missing and supported reference labels, available uncertainty/partial status
and invariant findings. Default aggregate schema and values are unchanged.
The report is developer-only, never an active gameplay projection. Use the
version and seed to recreate a fictional encounter in a disposable database.
See [reproduction queue](RUBRIC-REPRODUCTION-20261224.md) and
[focused ambiguity review](AMBIGUOUS-CASE-REVIEW-20261224.md). Do not tune a
model simply to make every hidden diagnosis inferable, or treat authored
certainty as a clinical diagnostic-performance estimate.
