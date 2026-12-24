# Source-backed paired CBC and chemistry coverage audit

This is a developer-only data-quality tool for the existing MIMIC-IV Clinical Database **Demo** v2.2 importer, not a medical model or source of patient-specific information. It selects linked paired observations to determine whether measurements have adequate shared specimen provenance for later model review. No patient-level record, date, diagnosis label, identifier or raw row is output or published. The demo is deidentified, small and selected; the coded cohort is not independent clinical ground truth.

## Reproduce locally

From the repository root, an existing imported demo database can be read with:

~~~powershell
python -m tools.mimic_iv paired-audit --database .local/mimic-iv-demo.sqlite3 --panel cbc --hours 24 --output .local/cbc-aggregate.json
python -m tools.mimic_iv paired-audit --database .local/mimic-iv-demo.sqlite3 --panel chemistry --prefix 10:N17 --prefix 9:584 --hours 24 --output .local/chemistry-coded-aggregate.json
~~~

Omit prefixes for all linked hospital admissions. Prefixes use the imported code version and normalized administrative code; repeated codes do not duplicate admissions. Each output must be a new path. Original data are read in one SQLite read transaction; the input database is not changed. The item dictionary must exactly match the version-pinned label, Blood fluid and Hematology or Chemistry category. The report retains imported source-file hashes and metadata.

## Selection and statistical guardrails

- Required CBC panel: hemoglobin 51222 g/dL; hematocrit 51221 %; red cells 51279 m/uL; MCV 51250 fL; white cells 51301 K/uL; platelets 51265 K/uL. Optional MCH 51248 pg, MCHC 51249 g/dL and RDW 51277 %.
- Required chemistry panel: sodium 50983, potassium 50971, chloride 50902, bicarbonate 50882 (mEq/L); creatinine 50912, urea nitrogen 51006, glucose 50931 (mg/dL). Optional anion gap 50868 mEq/L and albumin 50862 g/dL.
- Require linked subject and admission, positive specimen identity, one unambiguous required observation per item with identical chart timestamp, within the inclusive 1–168-hour configurable window after hospital admission. A specimen reused across selected admissions is ambiguous. Linked invalid or out-of-window observations cannot create an eligible sample but count against uniqueness; filtering out an outside-window duplicate must not manufacture a valid draw. Never pair separate specimens just because their times match.
- Earliest unambiguous complete sample per admission; then earliest unambiguous eligible sample per subject. Ties are excluded rather than broken by arbitrary database identity. Admission and distinct-subject counts remain separate.
- Keep original units; MCHC % is not silently equated with g/dL. Missing, mismatched-time, duplicated, nonfinite or incompatible optional values remain unknown. Broad nonnegative numerical guards are corruption guards only, not medical reference intervals.
- Retain marginal aggregate quartiles and paired Pearson correlations only with at least ten distinct selected subjects. Constant inputs yield no correlation. Correlations reflect selected paired observations and may capture mechanically derived indices, not independent evidence. These descriptive outputs do not establish clinical diagnostic thresholds, causality, population representativeness or clinically calibrated distributions.

## Actual local public-demo coverage, 24 December

Four relevant compressed archives (admissions, diagnoses, laboratory dictionary and measurements) independently matched the pinned source SHA-256 values, and the imported source-file metadata matched those pins. A SHA-256 check of the actual local SQLite file before and after the audit confirmed the source was unchanged. These are provenance checks, not a proof of every database row.

| Panel/cohort (first 24 hours) | Admissions | Distinct subjects | Complete candidate specimens | Eligible admissions | Selected distinct subjects |
|---|---:|---:|---:|---:|---:|
| CBC, all linked admissions | 275 | 100 | 375 | 222 | 96 |
| Chemistry, all linked admissions | 275 | 100 | 376 | 222 | 96 |
| CBC, ICD-10 D50 / ICD-9 280 prefixes | 17 | 10 | 23 | 15 | 10 |
| Chemistry, ICD-10 N17 / ICD-9 584 prefixes | 70 | 35 | 143 | 66 | 35 |

The all-admission CBC audit rejected 39 candidate specimens (37 missing required items, two incompatible value/units); chemistry rejected 53 (51 missing required items, two incompatible value/units). Only 31 of the 96 selected CBC subjects had MCHC in the exact accepted g/dL unit; 65 were deliberately kept unknown. Albumin was available on the selected chemistry draw for 19 of 96 subjects. The two example diagnosis-coded cohorts are too small, selected, treated and potentially overlapping to validate the game's physiology or rubrics; their suppressed values were not released. These are coverage/selection findings only.

Four exact aggregate reports retained locally: CBC-all SHA-256 8f3dc11669a343d2d11ec61810598c27bac3d2fe93b3169d5bd73a7ed14b8fa7; chemistry-all fba34c2c3eb612c007da7862fd782cba577f9f590e380d71f60c62d356471b7d; CBC-coded b408861c754c170ecd0bcdbA604d47bede909a559b580b9805fc7b6a06ecb6aa; chemistry-coded 4e26a4320892fda741efb68e200a472b5139e28417587ff2c38f2e239630ff89. Numerical reference outputs and source database stay outside Git.

## Evidence and limits

- [MIMIC-IV Clinical Database Demo v2.2](https://physionet.org/content/mimic-iv-demo/2.2/), Johnson et al., PhysioNet, DOI [10.13026/dp1f-ex47](https://doi.org/10.13026/dp1f-ex47), Open Data Commons Open Database License (ODbL) v1.0.
- [Official MIMIC-IV labevents schema](https://mimic.mit.edu/docs/iv/modules/hosp/labevents.html): specimen, admission and charttime fields have separate semantics; an unlinked event is not automatically an admission sample.

The demonstrated data provide useful measurement-pair coverage, not clinical targets. The next step is explicit reviewed source-unit and fictional-analyte mappings with no automatic model fitting, while preserving differences in timing, method, selection and treatment context. Do not mix this audit with the live game or publish individual data.

Synthetic test module: python -m unittest platform_tests.test_mimic_paired_audit -v. Eleven tests cover malformed linkage and units, time-window duplicates, cross-admission specimen collisions, repeated subjects, ties, actual same-row correlations, suppression, optional unknowns and non-overwriting CLI.
