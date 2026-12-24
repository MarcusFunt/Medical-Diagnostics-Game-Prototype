# Platform engineering records

- [Baseline and fresh regression results](BASELINE.md)
- [Shared contracts and state ownership](ADR-001-contracts-and-state.md)
- [Stage 1 shared patient model](patient-model/README.md)
- [Shared patient and full blood count implementation](SHARED-PATIENT-CBC.md)
- [Clinical shell framework decision](ADR-002-shell-framework.md)
- [First work packet validation](VALIDATION-2026-12-16.md)
- [Pulse capability report](../../research/platform-components/2026-12-16-pulse-capabilities.md)

The records describe the initial engineering packet. The existing player
remains the production entry point. The shell spike is an isolated preview.
- [Gap closure and verification](GAP-CLOSURE-2026-12-16.md)

- [Provider dispatch and waveform storage](ADR-003-provider-dispatch-and-waveforms.md)
- [Waveform candidate evaluation](../../research/platform-components/2026-12-18-waveform-candidates.md)

- [Incremental investigation capabilities](ADR-005-investigation-modalities.md)
- [Extended investigation fixtures](ADR-006-extended-investigations.md)
- [Native Pulse condition investigations and data sources](ADR-007-pulse-condition-investigations.md)
- [Pulse condition validation](VALIDATION-2026-12-21-pulse-conditions.md)

- [Simulated reference data and measurement tools](ADR-008-reference-data-and-measurements.md)
- [Reference data and measurement validation](VALIDATION-2026-12-21-reference-data.md)

## Overnight development, 24 December 2026

- [Summary and manual review boundary](OVERNIGHT-SUMMARY-20261224.md)
- [Full checkpoint log](OVERNIGHT-DEVELOPMENT.md)
- [Exact fictional case capabilities](CASE-CAPABILITY-MATRIX.md)
- [Population audit](POPULATION-AUDIT-20261224.md) and [rubric audit](RUBRIC-AUDIT-JUDGMENT-20261224.md)
- [Reproduction queue](RUBRIC-REPRODUCTION-20261224.md) and [ambiguity review](AMBIGUOUS-CASE-REVIEW-20261224.md)
- [Fictional validation and aggregate comparison](FICTIONAL-VALIDATION.md)
- [High-bound seed stress review](EXTREME-SEED-REVIEW.md)

## Christmas afternoon development, 24 December 2026

- [Verified checkpoint log](CHRISTMAS-DEVELOPMENT.md)
- [Adrenal assessment](ADRENAL-ASSESSMENT.md), [thyroid assessment](THYROID-ASSESSMENT.md), [nutritional assessment](NUTRITION-ASSESSMENT.md)
- [Focused evidence-bound judgment](FOCUSED-JUDGMENT.md)
- [Fictional workspace performance audit](WORKSPACE-PERFORMANCE.md)
- [Overnight branch CI coverage](OVERNIGHT-CI.md)
- [Manual preview review and remaining release gates](MANUAL-PREVIEW-REVIEW.md)

The capability matrix is generated from code: run `python experiments/gate-a/clinical_capability_matrix.py --check` from the repository root. Historical overnight counts remain historical; the Christmas log records subsequent exact verification.

## Evening development, 24 December 2026

- [Source-backed paired laboratory coverage audit](PAIRED-LAB-AUDIT.md)
- [Explicit unapproved source-to-fictional reference mapping drafts](REFERENCE-MAPPING-DRAFTS.md)
- [Source-backed serial laboratory coverage](SERIAL-LAB-AUDIT.md)
- [Fictional trajectory and measurement-variation audit](FICTIONAL-TRAJECTORY-AUDIT.md)
- [Exact observed sample comparison and authored time boundary](SAMPLE-COMPARISON.md)
- [Completed-case longitudinal review and local study exports](STUDY-REVIEW.md)
- [Patient-subject and exposure integrity](INTERVIEW-SUBJECT-SCOPE.md)
- [Large case-library navigation and exact identity](LIBRARY-SCALE.md)
- [Targeted seven-family overlap practice](OVERLAP-PRACTICE.md)
- [Shared-menu request availability and blind learning limits](AVAILABILITY-AUDIT.md)
- [Shared fictional state-field inventory and mechanism priorities](SHARED-FIELD-AUDIT.md)
- [Final Christmas evening development handover](EVENING-HANDOVER-20261224.md)
