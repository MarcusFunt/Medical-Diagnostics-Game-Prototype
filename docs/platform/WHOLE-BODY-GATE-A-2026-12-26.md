# Whole-body Gate A integration

## Scope

Three immutable whole-body case versions exist. Two are generated through the
clinical generation API; the third is replayed only. Use the route matching the
desired case family.

| Route | Case version | Purpose |
|---|---|---|
| none (retired) | `adult-whole-body-v16` | Original five-pattern contract, replayed only. Saved encounters still open; no new case is authored from it. |
| `new-whole-body` | `adult-whole-body-v18` | Expanded upstream whole-body catalogue |
| `new-whole-body-focused` | `adult-whole-body-v19` | Five focused patterns using the corrected physiology graph |

Each contract pins a `PatientSpec`, a graph version and a rubric version.
`adult-whole-body-v16` pins `whole-body-gate-a/1` and
`whole-body-gate-a-rubric/1`; `adult-whole-body-v19` pins
`whole-body-gate-a/2` and `whole-body-gate-a-rubric/2`. Seed selection is
deterministic. Existing model versions and their capabilities remain
unchanged.

The original v16 whole-body graph is retained for replay only. A frozen copy
receives no further physiological correction, so it must not author new
patients; the same five patterns are generated on the corrected graph as
`adult-whole-body-v19`. The corrected graph adds a specific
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
Recovery checks sample and observation bindings. A case on the live graph
(`adult-whole-body-v19`, and the `adult-whole-body-v18` catalogue) stores with
the save everything the encounter has produced: the patient's values, each
released result, each recorded examination and every answer the patient has
given. All of it is verified on load through its own hashes and bindings
rather than rebuilt from the model, so a later correction to the physiology
cannot block an encounter that is already under way. Rebuilding was what made
one corrected vital sign, or one symptom crossing its threshold the other way,
turn a saved encounter into `restore_blocked`.

What a stored save still has to show for each observation is that the item
hashes to what the authority recorded, that the event or dialogue turn which
produced it agrees, and that its private grading annotations (`supports` and
`roles`, which the player never sees) hash to what was recorded beside the
item. That last digest covers the item's own digest too, so a rewritten
finding or answer is visible even when the item and its event have both been
rehashed. This is tamper evidence rather than proof: anyone who can write to
the database can rewrite a chain that lives inside it. An observation recorded
before that digest existed is still checked against the model, so an older
save opens exactly as it did before.

The retired `adult-whole-body-v16` is re-evaluated instead, which is safe
because its graph is frozen: `body_model_v16.py` does not follow later
corrections.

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
