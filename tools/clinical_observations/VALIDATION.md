# Import verification

The 22 December 2026 verification used all rows from the supported eICU demo
2.0.1 tables and the VitalDB cases and labs snapshot, plus three native
VitalDB recordings. The remaining VitalDB recordings were not downloaded.
VitalDB API contents can change, so later snapshots may produce different
counts. The source manifest records the exact input hashes.

| Result | eICU | VitalDB |
| --- | ---: | ---: |
| Episodes | 2,520 | 6,388 |
| Observation rows | 6,479,360 | 1,002,765 |
| Normalized numeric rows | 6,372,126 | 986,325 |
| Screened exact rows | 6,368,245 | 985,073 |
| Chart label rows | 32,556 | 6,388 |
| Labels with a mapping | 10,592 | 2,724 |
| Labels with multiple candidate groups | 118 | 0 |

VitalDB contributed 928,448 lab rows and 74,317 decoded numeric monitor
samples. SQLite quick and foreign-key checks passed. All 38 repository tests
passed, including synthetic tests for unit conversion, time origins,
provenance, conflicting evidence and atomic failure handling.

The 35 mapping groups are developer-curated and remain unadjudicated.
These checks establish import behavior and coverage. They do not establish
clinical validity, label accuracy or suitability for training a diagnostic
model. Review the unmapped and ambiguous labels before using them.
