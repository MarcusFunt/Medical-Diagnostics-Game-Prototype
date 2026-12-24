# Explicit, unapproved reference-mapping drafts

This developer-only tool bridges a provenance-bearing **aggregate** source audit to the existing fictional population comparison workflow. It does not approve any mapping, fit a model, infer a clinical threshold, or change the simulated patient. The reference report remains local. A human must independently assess source, selection, treatment, analyte, assay, timing and suitability before changing an approval flag. A matching unit is necessary but not sufficient.

## Reproduce

From the repository root with the pinned Python environment:

~~~powershell
python experiments/gate-a/clinical_population_audit.py --version adult-pathology-v5 --seed-count 120 --time-ms 0 --output .local/fictional-aggregate.json
python experiments/gate-a/clinical_reference_draft.py --audit .local/fictional-aggregate.json --paired .local/cbc-aggregate.json --version adult-pathology-v5 --time-ms 0 --output .local/review-draft.json --inventory .local/review-inventory.json
python experiments/gate-a/clinical_reference_comparison.py --audit .local/fictional-aggregate.json --mapping .local/review-draft.json --output .local/review-gate-check.json
~~~

Both outputs must have new, distinct paths. The draft uses the existing reference-aggregate-comparison/1 schema: every candidate's review.approved is **false**. The unchanged comparison tool therefore rejects the automatic proposal rather than reporting a difference that might look calibrated. The inventory binds the exact supplied aggregate file SHA-256, the fictional aggregate checksum, selected version/time/panel, blocked analytes and the explicit unit conversion rationale. Hash identity does not establish authenticity or clinical applicability.

## Unit crosswalk

The generator validates the public demo version and source-file checksum records against the pinned importer manifest, the exact panel inventory, source units, subject counts and quartile ordering. It refuses to release a suppressed small group or substitute a different fictional version/time/group. It never uses an implicit conversion or combines a similarly named measurement. The source report remains aggregate-only and unmodified.

- CBC: hemoglobin and explicit g/dL MCHC to g/L (×10); hematocrit percent, fL MCV and pg MCH unchanged. Thousand cells per microlitre maps to 10^9/L for WBC and platelets (numerical identity). The source m/uL red count abbreviation is deliberately unresolved until verified as million per microlitre. RDW lacks a matching modeled analyte.
- Chemistry: sodium, potassium and chloride mEq/L map numerically to mmol/L for monovalent ions. Glucose mg/dL to mmol/L uses 10/180.1559; creatinine mg/dL to micromol/L uses 10000/113.1179. Albumin g/dL to g/L uses ×10. Blood urea nitrogen retains mg/dL; not interchangeable with urea mass. The source bicarbonate is not presumed equivalent to modeled serum total CO2. Anion gap definition and correction are unresolved until independently reviewed.
- Molecular mass sources: [NIST Chemistry WebBook glucose](https://webbook.nist.gov/cgi/cbook.cgi?ID=50-99-7) and [creatinine](https://webbook.nist.gov/cgi/cbook.cgi?ID=60-27-5). Source measurements: [MIMIC-IV Clinical Database Demo v2.2](https://physionet.org/content/mimic-iv-demo/2.2/), DOI 10.13026/dp1f-ex47, ODbL. Full provenance: [paired panel coverage audit](PAIRED-LAB-AUDIT.md).

These positive linear conversions transform quartiles, not clinical diagnosis probabilities. They do not address specimen equivalence, measurement bias, population selection or treatment context.

## Actual verification

Four aggregate reports from the read-only public demonstration audit were paired with a developer-only fictional audit of four model versions, 120 seeds each at time zero. All 114 candidates remained explicitly unapproved: 21 CBC/v5, 54 coded CBC/v17, 21 chemistry/v6, 18 coded chemistry/v10. The existing comparison gate classified every row not comparable with explicit_mapping_review_required; no differences were returned. A source aggregate with fewer than ten subjects for a measurement remained blocked. Nothing was calibrated, no numerical reference report or individual patient record was committed. Local test data and exact output hashes remain in the isolated review evidence folder.

The synthetic regression module verifies explicit factors and units, non-equivalent exclusions, source hash and item provenance, malformed or too-small aggregate rejection, exact fictional scope, no automatic approval, source-byte digest and exclusive output.
