# Public MIMIC-IV demo importer

This tool imports selected tables from the public MIMIC-IV Clinical Database
Demo v2.2 into a local SQLite database. It uses only Python's standard library.
The demo contains 100 de-identified patients and is suitable for testing the
pipeline. It is too small to validate a clinical model.

## Run

From the repository root in PowerShell, using Python 3.11 or later

~~~powershell
python -m tools.mimic_iv fetch --cache .local/mimic-iv-demo-2.2
python -m tools.mimic_iv build --source .local/mimic-iv-demo-2.2 --output .local/mimic-iv-demo.sqlite3
python -m tools.mimic_iv report --database .local/mimic-iv-demo.sqlite3
~~~

The fetch command downloads only the public, version-pinned files in
`manifest.json`. Every file is checked against its upstream SHA-256. Build
works offline and verifies the files again. An existing database is preserved
unless `--replace` is supplied. Replacement is published only after a complete
successful build. Cache and database files should remain under the ignored
`.local` directory.

To explore a coded cohort, first find a laboratory item in SQLite's
`lab_items` table, then run a summary such as

~~~powershell
python -m tools.mimic_iv cohort --database .local/mimic-iv-demo.sqlite3 --code J18.9 --version 10 --item-id 51222 --hours 24
~~~

The command selects admissions with the specified ICD code, then takes the
first numeric result for the item within the window after admission. Units are
summarized separately. Results with no admission link or no valid chart time
are excluded. Missing results are counted, never filled with normal values.
The example may have no matching admissions in this small demo.

## Imported data

| SQLite table | Source and meaning |
| --- | --- |
| `patients`, `admissions` | Patient and hospital admission identifiers and selected demographics and times |
| `diagnoses`, `diagnosis_dictionary` | ICD codes, sequence numbers and descriptions |
| `lab_events`, `lab_items` | Laboratory values, units, reference ranges, flags and item definitions |
| `microbiology_events` | Specimen, organism, test and susceptibility fields |
| `icu_stays`, `chart_events`, `chart_items` | ICU stays and charted measurements with item definitions |
| `linked_lab_results` | Read-only view joining labs to item definitions and matching admissions |
| `metadata`, `source_files` | Source version, license, checksums and imported row counts |

Identifiers and timestamps retain their source meaning. Dates are shifted by
MIMIC. Chart and store times are separate and do not necessarily establish
when a game result would be available. A lab with no `hadm_id` remains
unlinked. ICD codes are administrative diagnoses and may not be independently
confirmed. Free-text notes, radiology reports, patient dialogue and physical
examination narratives are absent from this demo. Provider IDs and free-text
comments are deliberately omitted.

The importer does not publish cases or change the game runtime. The resulting
database supports exploratory analysis and future model fitting. Avoid treating
these selected observations as representative clinical probabilities.

## Verification

~~~powershell
python -m unittest discover -s platform_tests -p test_mimic_iv_importer.py -v
~~~

The tests use synthetic fixtures and require no network access.

## Source and rights

Johnson A, Bulgarelli L, Pollard T, Horng S, Celi LA, Mark R. *MIMIC-IV
Clinical Database Demo*, version 2.2. PhysioNet, 2023.
[DOI](https://doi.org/10.13026/dp1f-ex47) ·
[Dataset](https://physionet.org/content/mimic-iv-demo/2.2/) ·
[Upstream checksums](https://physionet.org/files/mimic-iv-demo/2.2/SHA256SUMS.txt) ·
[Upstream license](https://physionet.org/files/mimic-iv-demo/2.2/LICENSE.txt)

The public demo is distributed under the Open Database License v1.0. Review its
attribution and share-alike requirements before distributing derived databases.
Full MIMIC-IV is separately credentialed and has different access terms. This
tool pins the public demo only.
