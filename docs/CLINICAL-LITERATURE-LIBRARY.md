# Clinical literature library

Release 1 contains five source-bound case-report extracts. It is a read-only
research library for examining reported findings and testing future mappings.
It is separate from generated patient state, case authority, Gate A and
submission evidence. No library record is automatically used to generate a
patient, reveal a diagnosis or grade a player.

## Inspect

Run from the repository root with Python 3.11 or later.

~~~powershell
python -m tools.clinical_library list
python -m tools.clinical_library list --tag renal
python -m tools.clinical_library show euglycemic-dka --canonical
python -m tools.clinical_library validate
python -m unittest discover -s platform_tests -p "test_clinical_library.py" -v
~~~

The Python interface is `load_library("1")`, `get_record(id, "1")` and
`normalize_observation(fact)` in `tools.clinical_library.core`. Each load
returns independent copies. A canonical view is available only for mapped
numeric observations and never overwrites the reported value. Unmapped
measurements remain visible with their source units. Context phases are broad
descriptions, not exact timestamps. Separate samples and follow-up observations
must not be treated as simultaneous.

| Record | Reported subject |
| --- | --- |
| brash-tmp-smx | BRASH syndrome after TMP/SMX exposure |
| thyroid-storm-agranulocytosis | Thyrotoxicosis and agranulocytosis |
| euglycemic-dka | Euglycemic DKA with pericarditis |
| hhs-limb-ischemia | Hyperosmolar hyperglycemic state with limb ischemia |
| brash-digoxin | BRASH with suspected concomitant digoxin toxicity |

## Provenance and review

The extracts were selected and checked against the pinned
[GTAgentClinic library](https://github.com/eth-medical-ai-lab/GTAgentClinic/tree/6f38822d7bd03d6467b404740923f4a56aa7cbe6/content/library).
Original upstream JSON snapshots are retained in `tools/clinical_library/data/v1/sources`.
Each record identifies the original publication and the upstream file, revision,
SHA-256 and Git blob hash. Every extracted fact has a short quote and an
upstream field locator. Validation checks the snapshot, quote, and numeric
values and units where the upstream field supplies them. The upstream files
also contain augmented values. These are excluded from the extracts.

The records are **source-checked against the upstream extracts** and **have not
received independent clinical review**. They are secondary extracts of case
reports. Quote matching does not establish clinical validity, simultaneity,
causality or suitability for calibration. No population reference intervals,
physiology coefficients or missing values are inferred. Some author-reported
diagnoses are explicitly marked as suspected.

Two records were additionally checked against cached original article XML
and derived text. All selected quotations matched in these checks.

| Record | PMCID | Article XML SHA-256 |
| --- | --- | --- |
| brash-tmp-smx | PMC6682249 | `11f7101935cff6b4c2650296ccd8a3501dd07c40dbdafda1fb28bd7c5aea638e` |
| thyroid-storm-agranulocytosis | PMC10966501 | `bc5caeacb44a98cdd51ffc9c3770134be3381af222bd343d3ce4bd88bd5acc12` |

This is a quotation check. The remaining three records have only the upstream
extract check. No record has independent clinical review.

For an additional check against independently downloaded original articles,
fetch each PMCID with the Europe PMC tool into a local cache, then run

~~~powershell
python -m tools.clinical_library validate --primary-cache .local/europe-pmc
~~~

The optional primary check requires all five cache entries and fails on a
missing entry, license mismatch or unmatched quote. It is not required for
offline validation. The optional test can be enabled by setting
`CLINICAL_LIBRARY_PRIMARY_CACHE` to a complete cache directory.

## Releases

The release manifest binds the record bytes, and the loader pins the manifest
hash. Each record binds the exact upstream snapshot. Preserve the release
files and the pinned hash once published. Add a new version and manifest
for corrections or additional records, retaining previous releases. Review
source permissions and field meaning before publishing a new release. These
checks detect unexpected changes and do not provide cryptographic authorship.

## Attribution and licensing

Cases from [GTAgentClinic](https://github.com/eth-medical-ai-lab/GTAgentClinic),
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The original
publications and citations are recorded per case. The five source reports are
identified as CC BY 4.0 in the upstream records. Extracts here select and
reorganize reported observations, add local identifiers and broad context
labels, and offer separate unit-normalized views. The retained upstream JSON
files are unmodified. See [NOTICE](../tools/clinical_library/NOTICE.md).
Check individual third-party material in publications separately.
