# Source-backed serial laboratory coverage

Developer-only public MIMIC-IV demonstration audit. Uses the same strict source dictionary, linked specimen/admission/subject, exact units, chart timestamp and duplicate handling as the [paired panel audit](PAIRED-LAB-AUDIT.md). It does not interpret real patient trajectories or model clinical progression.

~~~powershell
python -m tools.mimic_iv serial-audit --database .local/mimic-iv-demo.sqlite3 --panel cbc --baseline-hours 24 --min-gap-hours 6 --max-gap-hours 24 --output .local/cbc-serial.json
~~~

Optional repeated ICD prefixes select coded admissions, not a confirmed active disease. Earliest unambiguous complete baseline within the baseline window after admission; earliest unambiguous distinct eligible follow-up in the same admission within the inclusive gap window. Never pair cross-admission samples. Ties are excluded rather than selecting arbitrary identifiers. Choose one earliest unambiguous paired admission per distinct subject. Source read-only/transaction and same-specimen rules carry over.

For each required or optional analyte, baseline, follow-up and follow-up-minus-baseline quartiles summarize the same subjects with a valid pair; optional baseline-only/follow-up-only/neither counts retained. Missing observations are never zero-filled. All numerical summaries below ten paired distinct subjects are suppressed. Median paired change need not equal difference of marginal medians. Elapsed-time distribution is included with the same small-group guard. Positive/negative changes are descriptive hospital observations, not estimates of untreated physiological progression or evidence of a clinical cause.

## Public demonstration coverage (24 December 2026)

Default windows: baseline within 24 hours of hospital admission, selected follow-up 6–24 hours after baseline. Actual aggregate audit:

| Scope | Paired admissions | Distinct selected paired subjects | Summary fields |
|---|---:|---:|---:|
| CBC, all linked admissions | 137 | 73 | 9 |
| Chemistry, all linked admissions | 131 | 68 | 8 |
| CBC, example D50/280-coded cohort | 11 | 8 | 0 (suppressed) |
| Chemistry, example N17/584-coded cohort | 51 | 30 | 8 |

This exposed materially smaller paired coverage than single-draw coverage (96 subjects each). The coded CBC group has too few paired subjects to summarize. The selected draws may reflect treatment, illness progression, recording frequency, clinical decision-making and changing sample context. Do not equate any source trajectory with a fictional diagnosis or assume a causal, untreated time course. No patient row, ID, chart timestamp or numerical observation is published. Exact local report hashes: CBC all 5bd499c2a3a69f280859e91b90bcca11c42bee6217e0e5b1371f486e033d9184; chemistry all d07e64c5d3eac9dbf8d801ddf6fbd4f954182f6fa2d0733c52a9acc79b38fbe0; CBC coded c70983a5c233cb3937422fec5babff297cf4c4f36d863471713a70bb05140e52; chemistry coded 1727f19a993572dce8514545c0f35864dcb2c4d4ca3a917b66f1ffb5756eca51. Source database SHA-256 unchanged.

The shared selector was extracted without changing any of the four existing paired report bytes; all four final paired audit hashes replayed exactly. Six synthetic serial regression tests cover same admission, repeated subjects, ties, actual paired deltas, optional missingness, small cohorts, timing bounds and exclusive output.

Source: [MIMIC-IV Clinical Database Demo v2.2](https://physionet.org/content/mimic-iv-demo/2.2/), DOI 10.13026/dp1f-ex47, ODbL v1.0; [official labevents semantics](https://mimic.mit.edu/docs/iv/modules/hosp/labevents.html). Data and numeric aggregates remain local.
