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


## Strict paired arterial blood-gas coverage audit

The `arterial-audit` command is deliberately different from a single-item
cohort lookup. It checks the complete matched specimen and its provenance,
not separate first values that could come from different draws. Example for
a local, already-authorized demo database (the current overnight automated
tests use **only synthetic fixtures**):

~~~powershell
python -m tools.mimic_iv arterial-audit --database .local/mimic-iv-demo.sqlite3 --prefix 9:486 --prefix 10:J18 --hours 24
~~~

Repeat `--prefix VERSION:CODE` for alternative ICD prefixes; codes are
normalized without decimal points and the cohort uses their union. The
admission window is inclusive, 1–168 hours. The audit opens the SQLite
DB read-only and uses one consistent read transaction. Source import metadata
and relevant source-file checksum records are reported; this is not a new
verification of the entire database file's contents.

Selection requires linked diagnosis/admission/subject, valid source timestamp,
positive specimen identity, exactly one explicit arterial type (52033 ART.),
exactly one pH (50820 units), pCO2 (50818 mm Hg) and pO2 (50821 mm Hg) from
that same specimen and chart time. Missing, duplicate, nonfinite,
out-of-sanity-range or incompatible-unit values are excluded with recorded
reasons; no separate measurements are paired across draws. The first valid,
complete specimen per admission is used. Simultaneous earliest complete
specimens are ambiguous and that admission is excluded rather than selecting
an arbitrary database ID. Coded admissions and distinct subjects are counted
separately because repeat admissions are not independent patients.

Optional calculated bicarbonate (50803 mEq/L), oxygen percentage (50816 %),
O2 flow (50815 L/min), and presence of an intubation field (50812) also require
one same-specimen, same-time record. Missing, duplicate, mismatched-time and
invalid-value/units are classified separately; none become normal or zero.
Numeric guards are very broad data sanity checks, not clinical cutoffs.
An observed oxygen percentage of 21 alone does **not** establish room air;
an intubation field's presence does not establish intubation, its absence
does not exclude it. Charted oxygen devices and timing are not yet joined.

Output includes counts and min/median/max only for three or more validated
values, plus source units and missingness. No subject, admission or specimen
identifiers, timestamps or raw rows are output. These hospital-coded cohorts
may be small, selected, treated, overlapping or unrelated to the active cause.
Do not treat results as a clinical target distribution or fit a patient model
without further evidence. Keep acquired data outside the repository and
respect the dataset's ODbL attribution and sharing terms.

Validation: `python -m unittest discover -s platform_tests -p test_mimic_arterial_audit.py -v`
uses fictional synthetic SQLite and gzip CSV fixtures; it exercises selection,
wrong subject/units, invalid dates/numerics, duplicates, nonarterial and
ambiguous specimens, missing oxygen context, small-cell suppression,
concurrent DB modification isolation, CLI and import provenance. No real
patient data is required or included.

## Same-specimen CBC and chemistry coverage

The read-only paired-audit command selects one earliest unambiguous linked panel per distinct subject and reports aggregate-only coverage, exact original units, optional missingness, quartiles and paired correlations. It checks specimen uniqueness even for linked duplicate observations outside the admission window. Numerical summaries are suppressed below ten subjects. See [the paired coverage audit](../../docs/platform/PAIRED-LAB-AUDIT.md) for reproduction and explicitly limited public-demo results. Source data and numerical reference reports stay local; no automatic game calibration.
