# Overnight development — 24 December 2026

Worktree: D:\projects\Medical-Diagnostics-Game-Overnight-20261224
Branch: pip/overnight-20261224. Original main and its six dirty files preserved.
No production service, normal save database, credentials, or remote branch changed.

## Checkpoint 0

`ebb052c`: exact copy of the six local grounding/acute-rubric/registry fixes over 851e36e.
Pinned native environment: Gate A 233 tests, 2 optional WFDB skips, no failures or expected failures; platform 26 passes.

## Checkpoint 1: evidence-specific anaemia debrief

New adult-anaemia-composition-rubric/2 for newly submitted v4 encounters (unmarked historical submissions replay under /1).
- Missing evidence refers to the submitted diagnoses, not the hidden reference diagnosis.
- Grading derives relevant roles from visible, finite, unit-checked lab measurements and the positive authored history statement.
- Separate minimal investigation workup checks: CBC, appropriate iron study/ferritin, CRP if inflammation, and additional receptor test in the bounded mixed/indeterminate-ferritin teaching pathway.
- Full workup is not equivalent to sufficient cited evidence. These are illustrative rubric pathways, not real clinical requirements.
- Red-first five tests: four failures on prior rubric; legacy recovery passed. All five green after implementation.
- Full Gate A 238 tests, 2 optional skips, platform Python 26 and contract JS 58 passed. Player Python 18 and Node 42 passed. Generated contract check passed. No live model or browser rerun in this checkpoint.

## Next milestone: varied anaemia cases without changing v4

A separate v5 model is being explored, with independent deterministic severity/baseline draws, overlapping iron and inflammation markers, variable patient history, and bounded anaemic phenotypes. Preserve v1–v4 model behavior and request replay. Current tests specify deterministic generation, CBC/iron-panel consistency, imperfect marker separation, data capture/recovery, and appropriate uncertainty. Tests failed against the pre-v5 code as expected. Add explicit new-generation route rather than change an existing replay-sensitive action. This is a pedagogical distribution, not a population prediction or estimate of diagnostic accuracy.

Qualitative sources for the planned variation:
- Skikne et al., prospective multicenter study (2011), PMID 21812017, https://pubmed.ncbi.nlm.nih.gov/21812017/ — receptor measurements discriminate imperfectly; combining markers improved detection in the study, not a validation of our thresholds.
- PMID 38224988, tertiary rheumatology cohort, https://pubmed.ncbi.nlm.nih.gov/38224988/ — reported variation and association between receptor and inflammatory markers. Search abstract reviewed; direct page returned a CAPTCHA, not bypassed.
- PMID 16435056, microcytic anaemia series, https://pubmed.ncbi.nlm.nih.gov/16435056/ — groups had broad overlapping receptor concentrations; selection and assay limit generalization. Search abstract reviewed; direct page returned CAPTCHA.
- Existing qualitative mechanism references in PATHOLOGY-COMPOSITION.md. No coefficient or draw range is fitted to any of these studies.

## Next iteration proposal: acute composition (not implemented)

Prioritize a new versioned acute model for volume depletion and hyperglycaemia.
Keep existing v3 cases and v4/v5 anaemia immutable. Start with reusable,
unit-checked states: a bounded deficit drive, excess glucose, a glycosuria/
osmotic-water-loss proxy, and a renal-perfusion proxy. Both causes can feed a
shared deficit; project circulation and chemistry from the same state. Keep
the currently bounded non-ketotic scope and do not infer diabetes type or
invent unsupported chemistry. Distinguish an independent intake deficit from
secondary glucose-related loss; diagnostic reference and generated findings
must remain internally coherent. Use safe illustrative coefficients and
sensitivity checks, not clinical parameter estimates.

Evidence leads (primary studies; qualitative, context-limited, not fitted):
- [PMID 32386325](https://pubmed.ncbi.nlm.nih.gov/32386325/) hyperglycaemia/
  fluid kinetics study: glucose accelerated diuresis in a small patient
  sample under fluid infusion. Do not copy intervention doses or quantitative
  relationships into this fictional untreated encounter.
- [PMID 8925818](https://pubmed.ncbi.nlm.nih.gov/8925818/) experimental
  dehydration study: renal water handling and fluid-regulating hormones
  respond to a hydration deficit; exercised healthy participants differ
  from acute clinical patients.
- [PMID 39267587](https://pubmed.ncbi.nlm.nih.gov/39267587/) dehydration
  experiment in healthy young adults: central systolic changes, not a basis
  for a universal pressure reduction or fixed heart rate.

Acceptance: test monotonic mechanism changes at fixed baseline, actual
interaction (combined state differs from each isolated state), valid bounds/
units and no duplicate owner; single/mixed case generation, measured shared
vitals and labs, time-bound release and saved-state recovery; correctly mark
unavailable/insufficient evidence; no new model affects previously saved
encounters. Add an explicit generation route, not a silent existing route
retarget. Once the new acute model is proven, compose with chronic anaemia
through shared blood-concentration and circulation rules. Do not introduce
clinical treatment or claim clinical validation.

## 01:33 CET checkpoint handoff (local worktree)

V5 is implemented and playable through a separate recoverable generation
action. See [VARIED-ANAEMIA.md](VARIED-ANAEMIA.md) for the qualitative source
basis, synthetic cohort sweep and limitations. The candidate design revealed
an age modulo shortcut and disjoint CRP ranges; both were fixed before this
new version was published or used in the ordinary game. Five focused tests
passed on the final model. Prior v5 candidate native 242 tests (2 skips),
platform 26 + 58, player 19 + 42, React build and 61 frontend tests passed;
real clinical browser workflow passed again on the final demographics/CRP
revision. No clinical assertion about the synthetic distributions.

The acute mechanism is implemented but NOT yet connected to a playable model.
See [ACUTE-COMPOSITION.md](ACUTE-COMPOSITION.md). Seven focused mechanism tests
and twelve existing pathology tests passed, including fail-closed pressure
and extreme-number regressions. Current full regression verification uses
the durable .local/overnight-verify-003 directory (stdout.log, stderr.log,
RESULT.txt). Run 002 is INVALID (argument-binding bug launched a REPL, not
tests); the original invalid helper was stopped. A transient executor reset
lost the preceding interactive native run, so do not claim its outcome.
The run 003 started before adding the last three acute boundary tests;
those tests passed separately. Final non-native Gate A: 250 tests run, 26 optional/native skips, no failures. Invalid helper and its two verified orphaned Python children were stopped.

If resuming while 003 is still running, do not edit production source during
its verification. Inspect RESULT.txt and both logs. Finish the checkpoint with
explicit file staging, preserving the original main and normal database.
Next: integrate the current acute model in a new v6 version, not alongside
secret truth or as a replacement for v3/v4/v5.

## Verified overnight checkpoints, 01:35 CET

V5 commit: 5ed02fc. New varied anaemia cases, source-backed qualitative mechanism
assumptions, independent demographics/marker variability, explicit generation
route, actual browser replay, recovery and 1,200-profile analysis.
The acute foundation is next: separate module, not yet available to the player.

Durable verifier 003 completed PASS at 01:35:26 CET. Gate A native 247 run
(2 skipped), platform Python 26 and JS 58, player Python 19 and JS 42,
workspace tests 61, generated contract check, React build and clinical
browser all passed. Native discovery occurred before the final three acute
boundary checks were added; all seven final acute tests and all twelve
existing pathology tests passed separately; final non-native Gate A ran
250 with 26 optional/native skips, no failures. The full native verification
did cover final v5. No live SIWC inference or clinical validation was done.
Original main at 851e36e and the six original dirty files were verified
unchanged (hashes match checkpoint ebb052c). No deployment or push.

Next wake: integrate the existing acute mechanism as a new v6 selectable
case family, with strict shared state, evidence, versions, and recoverable
start. Read ACUTE-COMPOSITION.md and the preceding acceptance plan.

## 01:53 CET handoff: v6 candidate and next composition

The new metabolic family is selectable through its own start route. See
[METABOLIC-CASES.md](METABOLIC-CASES.md) for assumptions, trajectory, sources
and synthetic cohort checks. Verifier 004 passed native Gate A (256 run, 2
skipped), platform Python (26), contract JS (58), player Python (20), player
JS (42), production build and workspace JS (62). The clinical browser run
passed submission and observed the v6 feedback, but timed out after reload
because the test did not navigate back to the Reasoning section. The test
was corrected to open that section, and the browser rerun must pass before
committing this candidate. No production source changed after those tests.

### Next: combine chronic and acute mechanisms, without clobbering them

Use a new adult-multisystem-v7 model, preserving v1-v6 and their replay
identities. Start with six combinations: iron deficiency, inflammation or
both, each with a separate primary intake-deficit or non-ketotic glucose
drive. Two or three reference diagnoses fit the existing submission contract.
Draw independent pinned chronic and acute profiles with one demographic
identity. Reuse the chronic phenotype to compute red-cell quantity and
baseline compensated heart rate before applying the acute volume mechanism.
Project a single shared bounded plasma-volume shift into CBC, haematocrit,
plasma proteins and, if modeled, compatible iron biomarkers; keep the
iron/transferrin saturation identity rather than independently perturbing
its numerator and denominator. Do not equate concentration change with
increased production or assume every hydration change alters plasma volume.
Use one time horizon, and avoid layering competing owners for pulse or CBC.

Primary research supporting this qualitative distinction (not a coefficient
fit): PMID 10367716 (controlled dehydration/hyperhydration and plasma
volume), PMID 38786740 (fluid-intake crossover study, hydration-dependent
Hb/Hct dilution), PMID 39420215 (mild fasting-related hydration changes did
not change Hb/Hct in that experiment, demonstrating important scope limits),
PMID 21812017 (overlap of iron markers). All model coefficients remain
illustrative. No claim of clinical validity, actual disease prediction or
management guidance.

Tests should cover replay-safe generation, two/three diagnoses, common
snapshot and waveform pulse, CBC/iron-panel identities, relative
hemoconcentration without a change in chronic marrow drive, independent
severity and demographic overlap, compound history, visible evidence only,
wrong diagnosis versus partial evidence, masked low Hb versus unestablished
cause, repeat timed acquisition and reload. Add explicit new start route.

### Final v6 verification
The corrected clinical browser workflow passed (including reopening Reasoning
after reload, observing the saved debrief). All other 004 suites passed on
the identical production source. No failed test is being treated as a pass;
004's failed browser check is retained separately from the successful rerun.
