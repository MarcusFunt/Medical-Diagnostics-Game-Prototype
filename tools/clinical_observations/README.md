# Clinical observation imports

Import the public eICU demo and VitalDB into one local SQLite database. The
database preserves source evidence and keeps chart labels separate from case
truth. It does not publish cases or change the game runtime.

## Run

From the repository root with Python 3.11 or later:

~~~powershell
python -m tools.clinical_observations fetch eicu --cache .local/eicu
python -m tools.clinical_observations fetch vitaldb --cache .local/vitaldb
python -m tools.clinical_observations build --eicu .local/eicu --vitaldb .local/vitaldb --output .local/observations.sqlite3
python -m tools.clinical_observations report --database .local/observations.sqlite3
python -m tools.clinical_observations audit --database .local/observations.sqlite3
~~~

Either source can be built independently. The default imports all available
eICU lab and selected vital fields and all VitalDB lab rows. VitalDB monitor
recordings are optional and must be requested separately.

~~~powershell
python -m pip install -r tools/clinical_observations/requirements-native.txt
python -m tools.clinical_observations fetch vitaldb --cache .local/vitaldb --monitor-case-id 1 --monitor-case-id 2
~~~

The fetch command can add recordings to an existing verified cache. The
`--all-monitors` option requests all VitalDB native recordings. This can take
a long time and require well over 100 GB of source storage, plus a much larger
SQLite database. Select individual cases first when exploring. Each completed
recording is checkpointed in the manifest so downloads can resume.

Use `--limit-episodes 20` to take the first 20 episodes in source order for
each dataset. This is a deterministic smoke test and is not a random sample.
Use `--skip-vitals` to omit monitor observations. Existing outputs are
preserved unless `--replace` is supplied. A successful build is published
atomically after integrity checks.

An existing local cache can be recorded with
`snapshot eicu --cache PATH` or `snapshot vitaldb --cache PATH`. eICU files
must match the pinned upstream checksums. A local VitalDB snapshot records
hashes for later integrity checks without independently authenticating the
files. Put native recordings in `monitor/CASEID.vital`.

## Source coverage

| Source | Imported material | Limits |
| --- | --- | --- |
| [eICU demo 2.0.1](https://physionet.org/content/eicu-crd-demo/2.0.1/) | Patient stays, mapped lab table, periodic and aperiodic vital fields, active and admission diagnosis tables | Public demo only. Custom labs, notes, medications and other tables are outside this adapter. Full eICU has separate access terms. |
| [VitalDB](https://vitaldb.net/dataset/?query=overview) | Clinical case labels, time-stamped lab results and selected numeric tracks from requested native recordings | No waveform samples are imported. Monitor availability varies by case. Preoperative summary fields are omitted because their individual times are unknown and they may duplicate lab results. |

The VitalDB clinical API is unversioned. Each downloaded file is hashed and
recorded in `source-manifest.json`. Native monitor files use the versioned
VitalDB 1.0.1 endpoint and the pinned VitalDB Python decoder. The native
recording header supplies the clock origin. The older per-track CSV interface
is avoided because its timestamps can be misaligned to the case.

## Common schema

| Table or view | Meaning |
| --- | --- |
| `datasets`, `source_files` | Citation, license, source URL, acquisition method, timestamp, file hash and row counts. |
| `episodes` | Dataset-scoped stay or case ID, source person and encounter links when available, raw age and sex. |
| `tests` | Internal test IDs and canonical units. |
| `observations` | Canonical value and unit, comparator, time and origin, source fields, file and row identity, conversion basis and quality flags. |
| `screened_exact_observations` | Numeric, exact, timed observations with no recorded screening flags. This view does not establish clinical validity. |
| `chart_labels` | Original chart label, code list, source status, priority, chart time and source identity. All labels have `truth_status='unverified'`. |
| `pathology_candidates`, `weak_label_candidates` | Evidence linking labels to curated groups, including the match type, mapping version and number of candidate groups. |
| `training_weak_positives` | Deduplicated episode/group/kind/status evidence with one candidate group per source label. Conflicting labels are excluded. These remain weak labels. |

`time_s` is seconds relative to the named `time_origin`. eICU offsets are
converted from minutes relative to ICU unit admission. Lab time represents
collection, while vital times represent charted monitor values. The separate
`revision_s` field retains the lab revision offset when supplied. VitalDB lab
time is the published test offset from case start. Native numeric samples are
aligned using the recording header and the clinical case start. A VitalDB
surgical diagnosis has no documented time, so its time is null. Origins from
different datasets cannot be compared directly. None of these fields proves
when a result became available to a clinician.

For eICU and VitalDB CSV records, `source_row` is the one-based data-row
number. For native recordings it is the one-based decoded sample index within
the named track. The file hash and component identify the source sample.
`source_value` and `source_text` preserve the source result representation
where available. Native values are decoded numeric values and the original
binary is identified by its hash.

Unit conversions are analyte-specific. eICU lab units are taken from the
reported system or interface unit. VitalDB lab units come from the published
parameter dictionary. Native monitor units are used when present, with a
documented dictionary fallback. eICU vital units are supplied by the source
field dictionary. The basis is recorded in `unit_basis`. Missing, unknown or
conflicting units, nonnumeric results, invalid times and broad vital-sign
quality bounds are flagged. Censored values retain their comparator and are
excluded from the exact view. Unknown tests remain in `observations` for
review. No missing value is imputed.

## Pathology curation

Edit `pathologies.json` to review exact code and text mappings. Code matching
preserves leading zeros and accepts dotted or undotted forms. Source-specific
text matching is exact after whitespace and case normalization. There is no
substring matching. A code and an exact text match that point to different
groups are both retained as ambiguous evidence and excluded from the training
view. Mapping groups include some documented syndromes such as gastrointestinal
bleeding. They do not establish an underlying cause.

Run `python -m tools.clinical_observations audit --database .local/observations.sqlite3 --include-source-text --limit 25` to inspect frequent unmapped
labels locally. The output can contain source text and should be handled as
clinical data. Review mappings and bump the mapping version when changing
their meaning. The initial mapping is developer-curated and has not been
independently clinically adjudicated.

Charted diagnoses can be provisional, historical or recorded after the
observation being modeled. An eICU discharge-status field does not prove or
disprove a diagnosis. Absence of a mapped label does not mean absence of a
disease. For model development, choose an explicit time window and label
kind, inspect ambiguity and missingness, split by source person where possible,
and validate on independently adjudicated cases before treating a label as
truth. Do not feed future chart labels into earlier simulated observations.

## Rights and attribution

- Johnson et al., *eICU Collaborative Research Database Demo* 2.0.1,
  [DOI 10.13026/4mxk-na84](https://doi.org/10.13026/4mxk-na84).
  The public demo is distributed under the
  [Open Database License](https://physionet.org/content/eicu-crd-demo/2.0.1/LICENSE.txt).
  Review attribution and share-alike obligations before distributing derivatives.
- Lee et al., *VitalDB, a high-fidelity multi-parameter vital signs database
  in surgical patients*, Scientific Data 9, 279, 2022,
  [DOI 10.1038/s41597-022-01411-5](https://doi.org/10.1038/s41597-022-01411-5).
  The [VitalDB terms](https://vitaldb.net/docs/?documentId=General/Terms_and_Conditions.md)
  specify [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
  Attribute the source and indicate normalization changes.

Keep source caches and databases in the ignored `.local` directory. Do not
commit clinical records or attempt to identify individuals.

## Verification

See [Import verification](VALIDATION.md) for the full-snapshot checks and limits.
The default tests use synthetic fixtures and require no network or optional
decoder.

~~~powershell
python -m unittest discover -s platform_tests -p test_clinical_observations.py -v
~~~
