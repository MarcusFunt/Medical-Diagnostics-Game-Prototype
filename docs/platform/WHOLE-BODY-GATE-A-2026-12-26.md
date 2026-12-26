# Whole-body Gate A integration

## Scope

Three immutable whole-body case versions are available through the clinical
generation API. Use the route matching the desired case family.

| Route | Case version | Purpose |
|---|---|---|
| `new-whole-body-v16` | `adult-whole-body-v16` | Original five-pattern contract, retained for saved encounters |
| `new-whole-body` | `adult-whole-body-v18` | Expanded upstream whole-body catalogue |
| `new-whole-body-focused` | `adult-whole-body-v19` | Five focused patterns using the corrected physiology graph |

The focused contracts pin a `PatientSpec`, graph version
`whole-body-gate-a/1` and rubric version `whole-body-gate-a-rubric/1`.
Seed selection is deterministic. Existing model versions and their capabilities
remain unchanged.

The original v16 whole-body graph is retained for replay. The corrected graph adds a specific
cobalamin mechanism and clearance-sensitive MMA and homocysteine projections.
All values are fictional engineering assumptions. They are unsuitable for
clinical decisions or real diagnostic threshold selection.

## Data flow

The authority evaluates the patient at the encounter time. Shared observation
projections supply the interview, examination, vitals and managed laboratory
panels. An investigation captures a snapshot five minutes after ordering.
Release uses the captured body and acquisition identity, including the snapshot
checksum and source revision. Subsequent state changes do not rewrite the
sample. Submission records the released evidence and applies the pinned rubric.
Recovery re-evaluates the pinned case and checks sample and observation bindings.

| Pattern | Core investigations | Main coupling |
|---|---|---|
| Iron deficiency with inflammation | CBC, iron studies, CRP | Iron availability and inflammation jointly affect marrow and iron markers |
| Chronic kidney impairment with anaemia | CBC, chemistry, renal history | Nephron loss reduces modeled erythropoietin support |
| Cardiac dysfunction with renal hypoperfusion | BNP, echo measurements, chemistry | Reduced cardiac output lowers modeled renal clearance |
| Metabolic acidosis with impaired compensation | Chemistry, arterial blood gas | Limited ventilation changes the carbon dioxide response |
| B12 marker abnormalities with renal confounding | CBC, chemistry, B12, functional markers | Cobalamin and renal clearance independently influence functional markers |

All offered panels are available for every pattern. Echo is a written numerical
projection, not an image acquisition. ECG waveforms and other unsupported
modalities are outside this version's scope. A single creatinine measurement
cannot establish chronicity or the cause of renal impairment. Marker patterns
and the scoring gates do not establish clinical diagnoses. Paired marker
gates require collections within a fictional 15-minute window.

## Verification

Run `python -m unittest discover -s experiments/gate-a` from the repository
root. The `test_whole_body*.py` suites check deterministic
inputs, all offered panels across 50 seeds, mechanism directions, source-time
capture, five end-to-end submissions, reload, fabricated observation rejection
and missing or wrong-unit evidence. Earlier version fingerprint and recovery
tests remain in the full suite.
