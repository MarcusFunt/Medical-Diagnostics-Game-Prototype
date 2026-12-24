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


## Next respiratory physiology milestone (research, not yet implemented)

Explore a new versioned respiratory family rather than extending v3's fixed
pneumonia switch. Separate infectious V/Q impairment, airway obstruction,
ventilatory reserve and respiratory drive. Later expose pneumonia, an asthma
pattern and coexistence; use a room-air, non-ventilated, bounded fictional
assessment. Avoid simulating clinical management or severe unsupported
respiratory failure. Derive PaCO2 from an explicitly bounded effective
ventilation proxy; derive PaO2 from inspired oxygen and a separate A-a
mismatch proxy; compute saturation from the published reference dissociation
curve and pH/total CO2 from consistent bicarbonate and PaCO2. Do not equate
wheeze, obstruction, oxygenation and dyspnoea; allow independent response
variation and overlapping values. Add respiratory rate and pulse responses
and later ensure ABG, displayed SpO2 and ECG share the same state and capture
time. Existing v1-v7 must remain unchanged, and no new values may be claimed
as clinically calibrated. Explicitly document neglected pH/temperature
shifts of the saturation curve and artificial coefficient bounds.

Qualitative primary evidence:
- [PMID 1952203](https://pubmed.ncbi.nlm.nih.gov/1952203/) examined 23
  pneumonia inpatients, finding shunt and V/Q mismatch with different
  contributions in spontaneous and ventilated groups; supports separation,
  not transfer of intervention effect sizes.
- [PMID 9523367](https://pubmed.ncbi.nlm.nih.gov/9523367/) measured mild asthma
  and controls; ventilation heterogeneity did not map simply to spirometry.
- [PMID 8442590](https://pubmed.ncbi.nlm.nih.gov/8442590/) followed V/Q mismatch
  and airway obstruction in 18 acute severe asthma patients. Distinct axes
  are useful; severe treated patients are not the planned population.
- [PMID 8129218](https://pubmed.ncbi.nlm.nih.gov/8129218/) prospective 83 acute
  asthma episodes; dyspnoea can reflect different abnormalities in the same
  patient. Do not use one symptom-to-gas equation as clinical truth.
- [PMID 22677348](https://pubmed.ncbi.nlm.nih.gov/22677348/) retrospective CAP
  cohort had both low and high PaCO2. No outcome predictions should be ported.
- [PMID 35496](https://pubmed.ncbi.nlm.nih.gov/35496/) Severinghaus published
  a reference blood oxygen dissociation expression. Use at reference
  conditions, not as a patient-specific pulse-ox model.

### Local public MIMIC-IV Demo v2.2 coverage check, 02:01 CET

Read-only aggregate query of the existing imported SQLite database on
Marcus-Computer, no records copied into the overnight branch. ICD-9 486*
/ ICD-10 J18* gave 15 distinct pneumonia-coded admissions; ICD-9 493*
/ ICD-10 J45* gave 24 asthma-coded admissions (possibly overlapping).
Selected the first specimen per admission within 24 hours after admission
having matching specimen ID, explicitly arterial `Specimen Type=ART.`
(item 52033), numeric pH (50820), pCO2 (50818 mm Hg) and pO2 (50821 mm Hg).
Only 5 and 7 admissions respectively had that complete arterial triple.

| Coded cohort | Complete | pH min/median/max | CO2 (mmHg) | O2 (mmHg) | Oxygen % field present | >21% | O2 flow field | Intubated field |
|---|---:|---|---|---|---:|---:|---:|---:|
| Pneumonia | 5/15 | 7.17/7.42/7.46 | 27/39/40 | 73/84/122 | 3 | 3 | 1 | 2 |
| Asthma | 7/24 | 7.19/7.43/7.53 | 20/32/42 | 72/168/498 | 0 | 0 | 1 | 3 |

Calculated whole-blood bicarbonate item 50803 was missing in every selected
specimen. Chart event 223835 (Inspired O2 Fraction) has 1,746 entries in the
full demo with unit missing and range 0–100; requires provenance/normalization
and nearest-time pairing before use. Presence of an intubation field is not
proof of intubation; no absence of treatment may be inferred from missing
fields. This is hospital-coded, not necessarily causal or active pathology;
first specimen may follow treatment, and almost no explicitly room-air
context is present. The small public demo therefore cannot fit the room-air
case models or train a diagnostic classifier. It is useful for data-pipeline
validation and demonstrating the importance of correct specimen identity,
units, context, missingness and non-independent admissions. A reproducible
aggregate script may be worth adding later. Dataset: PhysioNet MIMIC-IV Demo
2.2 (DOI 10.13026/dp1f-ex47; ODbL), no raw patient rows retained or distributed.

## 02:05 CET checkpoint: mixed v7 family

[Mixed-system case documentation](MULTISYSTEM-CASES.md) records 2,400 profiles,
six patterns, shared blood quantity/concentration, iron panel identities,
acute circulation and ECG, and uncertainty if the model masks low Hb.
The frontend previously could submit only one concurrent condition despite
the backend supporting two; both now survive draft storage, revision-bound
review, submission, and reload. Eight native-independent focused tests passed.
Full durable verifier 005: PASS at 02:05:01 CET. Gate A native 264 run
(two optional skips), platform Python 26 and contract JS 58, player Python
21 and JS 42, production build and workspace JS 65, plus actual browser
workflow passed. The browser exercised the new mixed case, three diagnosis
slots, persisted draft, review, feedback and reload. No real patient or live
SIWC testing. The original main and normal database were not changed.

Next: implement the respiratory gas exchange foundation described above.
## 02:08 CET respiratory mechanism checkpoint

[RESPIRATORY-COMPOSITION.md](RESPIRATORY-COMPOSITION.md) documents the new
mechanism-only module, reference equations, source limits and 12,000 synthetic
sensitivity profiles. Six focused tests (red before module, green afterward)
cover separate oxygen mismatch and ventilatory reserve, overlapping drives,
boundary grid, ABG algebra/rounding, saturation reference points, invalid
inputs and effort versus effective ventilation. Full non-native Gate A ran
270 tests with 26 optional/native skips, no failures. Existing playable v7
remains unchanged; this foundation is not selectable in the game yet.
Next: build pinned respiratory profiles with independently varied symptoms,
exam/radiograph findings and bounded course; integrate as an explicit new
case family only after focused tests and end-to-end verification.
## 02:12 CET respiratory profile checkpoint

Pinned, independently varied respiratory profiles now exist as a standalone
module (not playable yet). 1,200 profiles and 25 time samples per profile
(30,000 evaluations), all 39 ages in each pattern, no gas-envelope violations;
independent exam, symptom and opacity flags and overlapping CRP/WBC. Four
focused tests passed after red-first missing-module failure. Full non-native
Gate A 274 run, 26 optional/native skips, no failures. Detailed results and
specific integration acceptance are in RESPIRATORY-COMPOSITION.md. Next:
wire the new profile to the shared patient, authored dialogue and a separate
visible-evidence rubric, then verify the actual generation workflow.

## 02:16 CET handoff: playable respiratory v8 candidate

The new shared-state respiratory model is integrated, with explicit version,
new generation route, version-scoped wheeze/history recognition, CRP managed
capture, distinct written radiograph and exam, shared ABG/chemistry/ECG,
and a new visible-evidence rubric. See RESPIRATORY-COMPOSITION.md for the
model limits, source basis and integration scope. Seven focused Gate A case
tests, 15 client tests, 7 player backend tests and the build passed. Red-first
case and route tests failed on the previous code as expected. Actual browser
workflow is extended to exercise v8 after v7 (including new route, history,
ABG, chemistry, CRP, wrong diagnosis and reload).

Full verifier 006 was launched at 02:15:49 CET, PID 1806896, logs in
.local/overnight-verify-006. It is the same known-good supervisor as 005.
Do not change source while it is running. On the next wake, inspect
RESULT.txt, stdout.log and stderr.log. Expected Gate A native 281 tests (274 previous total plus 7 v8 integration tests; rely on actual logs), platform Python 26 and JS 58, player Python 22 and JS 42, workspace
66, build and browser. If a browser timeout occurs, diagnose exact line;
source unchanged since verifier launch, only docs added. Record actual test
counts and outcome, explicitly stage only v8 source/test/docs, commit locally
if verified. Original main remains the six unchanged pre-existing files; no
push or deployment, normal database untouched. Current verified HEAD is
f0f4c3b (profile only), v8 playable work is intentionally uncommitted pending
verification. The latest Activity item is “Integrate respiratory clinical
case family.”

### Suggested next coherent milestone after v8 verification

Turn the read-only public MIMIC demo arterial specimen coverage exploration
into a reusable, testable aggregate audit tool so future physiology calibration
can reason over matching measured panels instead of independently selected
items. Study tools/mimic_iv/importer.py and its synthetic fixtures. Parameterize
ICD-9/10 prefix cohorts and admission-hour window, require same admission,
subject, specimen identity, explicitly arterial marker (52033 ART.), exact
numeric units (pH 50820 units, pCO2 50818 and pO2 50821 mm Hg), complete
triple. Fail closed on ambiguous duplicates, missing identity, conflicting
specimen-type records and invalid value/units; do not impute normal values.
Choose first valid complete arterial specimen per admission, count missing
cohort admissions and distinct subjects, summarize results without any record
IDs. Preserve context only from matched specimen: calculated bicarbonate
50803 mEq/L, oxygen 50816 %, flow 50815 L/min, intubation field 50812 (presence
is not intubation). Unknown support remains unknown; even 21% alone is not
proof of no treatment. Explicitly document cohort coding vs actual disease,
post-admission treatment, selection and small size. Test wrong units,
venous samples, duplicate/conflicting events, sparse oxygen context,
missing specimen and out-of-window results, synthetic fixtures only. Run
against existing imported public demo read-only on canonical main path
and compare with the manual exploratory summaries above; never copy raw
patient records or database into the repo. No fitted clinical claims.

Then use the proven data pipeline to select a next educational case family
(e.g., acid-base disorders with lactate, ketones, bicarbonate, electrolyte
and respiratory-compensation evidence) after a primary-source pass and clear
scope. Preserve prior versions. Prioritize a complete playable workflow
with coherent observations over adding many disconnected labels.

Follow-up read-only MIMIC identity audit at 02:17 CET: 15 pneumonia-coded
admissions from 15 distinct subjects; 24 asthma-coded admissions from only
13 subjects, so admissions are not independent patients. Within the first
24 h and matched admission/subject/specimen, selected relevant blood-gas
events grouped into 26 / 40 specimens, of which 16 / 28 were explicitly
arterial. All 16 / 28 had one recorded pH, CO2 and O2 item and one common
chart time, with no duplicate triple items or conflicting specimen types in
this narrow slice. This is an identity/coverage check only, not numeric/unit
validation. It strengthens the case for preserving subject-level aggregation
and first eligible specimen per admission, and for testing ambiguous cases
with synthetic fixtures rather than assuming any cohort is clean.
## 02:25 CET verified v8 checkpoint

Verifier 006 native Gate A 281 tests (2 optional skips), platform Python 26
and JS 58, player Python 22 and JS 42, production build and workspace JS 66
passed. Browser run failed because the new test asked for ASCII PaCO2 rather
than the existing PaCO₂ row and similarly needed CO₂ in the chemistry label.
The two test selectors were corrected; the entire clinical browser rerun
passed, including all earlier versions plus v8. The failed run is retained;
production source was unchanged between full suite and passing browser rerun.
The original six dirty main files were checked again against ebb052c and all
matched; original main still 851e36e. No live patient/model or deployment.
Next: build strict aggregate ABG audit using synthetic fixtures only (do not
copy or use real patient rows in any test), then research/implement an
additional well-scoped acid-base mechanism if time permits.
## 02:31 CET data-quality checkpoint

Added `python -m tools.mimic_iv arterial-audit` (tools/mimic_iv/arterial.py)
with parameterized ICD prefix union, consistent read-only SQLite snapshot,
strict matched admission/subject/specimen/time, explicit arterial type, exact
units, duplicate/missing/invalid reasons, first unambiguous complete sample
per admission, distinct subject counts, oxygen-context unknowns and tiny-group
summary suppression. No patient IDs, raw rows or timestamps are exported.
Optional fields remain missing when incompatible and 21 percent does not
establish room air. Source metadata and relevant file hashes accompany
aggregate report. README documents CLI, scope and limitations.

Eight synthetic tests include malformed and venous specimens, duplicate
records and time conflicts, wrong subjects/units, invalid extreme values and
dates, simultaneous earliest samples, optional context quality, cohort
normalization, CLI, concurrent database update, and real synthetic gzip
CSV -> imported SQLite -> audit with source hashes. Red-first concurrency
showed a mixed read snapshot; fixed with one read transaction. The synthetic
test then exposed a Windows SQLite writer cleanup lock and the actual importer
rejected empty mandatory tables in the round trip, both fixed in fixtures.
Final platform Python suite: 34 run, all passed. CLI help verified. No actual
patient rows were used for this implementation/test; previous read-only
aggregate exploratory counts are documented separately. New audit has not
yet been run on the public demo DB, and no data fit is claimed.

Next research/implementation: bounded acid-base composition with independent
ketotic and lactate-associated acid burdens, overlapping lactate and glucose,
shared serum total CO2/anion gap/arterial pH and empirical respiratory
compensation (not treatment). Preserve the earlier non-ketotic model.
## 02:35 CET acid-base mechanism checkpoint

[ACID-BASE-COMPOSITION.md](ACID-BASE-COMPOSITION.md) documents new separate
ketotic and lactate-associated acid-burden composition with shared
bicarbonate, pCO2 compensation, pH, dissolved CO2, sodium/chloride/gap,
albumin adjustment, blood ketone, lactate and reference oxygenation. The
observed anion gap is not a unique marker of lactate and lactate may be
raised within a ketotic-only mechanism. Six focused tests (red then green)
cover reference and rounded identities, independent contributions, albumin
and variable ketone-acid coupling, range checks and low observed gap despite
high lactate. 12,000 synthetic sensitivity draws documented. Full non-native
Gate A 287 tests run, 26 optional/native skips, no failures. No treatment,
actual clinical data/diagnosis or calibration claim; not yet playable.
Next: pinned bounded profiles and case-version-specific syndrome labels;
do not penalize clinically defensible lactate contribution in a ketotic
case if the model does not establish a separate cause.
## 02:40 CET acid-base profile checkpoint

Pinned acid-base profiles now select a narrow educational envelope without
clamping blood gases. Observable lactate-associated contribution is pinned
separately from the hidden independent pathway: 76 of 400 ketotic-only
mechanism draws also have the modeled lactate marker, so the learner is not
asked to identify a separate cause from it. 1,200 profiles, 30,000 simulated
time points checked across six hours, all 39 ages each pattern, no envelope
or marker-stability violations. Three focused red-first tests and full
non-native Gate A (290 tests run, 26 optional/native skips) passed. See
ACID-BASE-COMPOSITION.md for distributions, scientific bounds and detailed
playable integration contract. New profile is not yet a playable case.
Next: v9 version-specific shared patient, managed ketone/lactate/gap analysis,
scoped diagnosis catalog and evidence/uncertainty rubric.

## 02:44 CET handoff: v9 candidate

New acid-base playable candidate integrated. Ten focused case tests, 22
focused client/clinical draft tests, 8 player backend tests and build passed.
Red-first found new-version missing behavior, then malformed subnormal PaCO2
could divide by zero in the evidence parser; corrected and retested. New
blood ketone/lactate methods and versioned expanded chemistry, case-scoped
new diagnoses, old label rejection, evidence uncertainty (including
secondary lactate), timed acquisition/replay, and explicit unavailable
urinalysis are verified by the focused suite. See ACID-BASE-COMPOSITION.md.
Durable verifier 007 started about 02:43 CET, PID 1808388, logs in
.local/overnight-verify-007. Source unchanged during the run, docs only.
Inspect actual RESULT/stdout/stderr; expected native Gate A 300 total (290
previous total plus 10 v9 integration), platform Python 34, JS 58, player
Python 23/JS 42, workspace 68 plus build and browser. Keep exact counts and
record any browser failure and corrected rerun. Latest verified HEAD is
3f20a4b (profiles); v9 playable source/tests intentionally uncommitted pending
verification. Original main and normal DB/services remain untouched.

### Suggested next coherent milestone: mixed-case practice

Now that v5–v9 offer varied cases, direct family-labeled generation can be a
diagnostic giveaway. Add an explicit **Mixed-case practice** mode as a
new replay-safe start action (not replacing any existing family action).
Select among verified families with a domain-separated deterministic hash
of the request seed instead of seed modulo, so family and internal pathogen
pattern are not coupled. Consider a top-level practice case marker and
separate opaque case/case-version ID, deterministic reconstruction in
validate_state (leave old make_case identities unchanged); public catalog
and presentation should use a generic practice label, not a family name.
Internally retain pinned true model version and capture method provenance.
The practice diagnosis catalog may expose the union of all labels, with
version-appropriate grade handling of out-of-family choices (no KeyError,
no borrowed evidence). Explicitly note that modeled investigation
availability and capture metadata can still hint at family: do not claim
fully blind mode or invent false-normal panels to hide that. Preserve
unsupported modality messages, raw capture, original explicit generation
routes, replay identity, regular authority and player isolation.
Test distribution across families/diagnoses, stable replay, separate case
identity from focused versions, older catalogs untouched, out-of-family
wrong submissions, persisted case after restart, browser start action and
feedback. If time permits, make the mixed-case action prominent while
keeping focused practice options discoverable. Avoid new clinical
relationships in that pass; focus on the actual learner experience.

## 02:51 CET verified v9 checkpoint

Durable verifier 007 PASS: native Gate A 300 run (2 optional skips), Python
platform 34, contract JS 58, player Python 23 and JS 42, production build,
workspace JS 68, actual browser flow all passed. Browser tested new v9 route,
no false urine test, captured ABG/chemistry/BHB/lactate, case-scoped diagnosis,
draft reload, justified uncertainty debrief and restored result. No live
clinical data or LLM, deployment, merge or push. Next: generic mixed practice
selection with replay-safe route, no family label in the active menu, and
explicit disclosure of remaining panel-availability hints.

## 02:57 CET mixed-practice verification handoff

New explicit **Start mixed-case practice** action, deterministic domain-
separated family selection among v5-v9, separate generic case identity,
common diagnosis catalog, active family label withheld and actual version
shown after submission. No new clinical coefficients and no false normal
investigation panels; actual test availability is still a potential family
hint, explicitly disclosed. See [MIXED-PRACTICE.md](MIXED-PRACTICE.md) for
1,000-seed distribution and scope. Three focused Gate A tests, 17 client
checks, 9 player backend checks and build passed; additional route conflict
and generic projection checks passed. Browser test extends actual v9 flow
with new mixed practice action, union label, submission and reload.
Durable verifier 008 launched around 02:56 CET, PID 1821656, logs in
.local/overnight-verify-008. Do not edit source until finished. Expected
Gate A native 303 (2 optional skips), Python platform 34, JS 58, player
Python 24/JS42, workspace 69 plus build/browser; use actual counts. Current
verified HEAD 8778218 (v9); mixed-practice candidate intentionally uncommitted
pending full suite. On next wake inspect RESULT/stdout/stderr, fix any actual
failure or test-only selector failure accurately, record results and commit
explicit source/test/docs locally only. User has not authorized deployment
or publication. Activity item: Add mixed-case practice mode.

### Next high-value milestone after practice verification

Develop a **versioned synthetic measurement uncertainty adapter** rather than
adding more disease labels immediately. Current data have coherent underlying
state but almost perfectly deterministic instruments. Design independent
domain-separated deterministic draws bound to acquisition identity and source
time; repeat/reload must reproduce the same capture exactly, separate repeat
orders may vary within documented illustrative bounds. Keep old v1-v9 and
mixed-practice/1 identical. Start with a standalone tested adapter; scope any
actual case integration to an explicit new model/method version.

- CBC: bounded variations in independently measured Hb, RBC and MCV, then
  recompute Hct, MCH, MCHC from the same rounded measured values. Do not add
  independent noise to derived quantities. Keep WBC/platelets bounded.
- Blood gas: measured pH and PaCO2 perturbed within small illustrative bounds,
  calculate HCO3 from same measurements; PaO2 independently bounded and
  reference saturation consistently derived. Do not use exact chemistry
  total CO2 as a second independent perfect measure; if later modeled,
  relate it to shared state and clearly document separate analytical error.
- Chemistry: measured Na, Cl, total CO2 and albumin determine the reported
  anion gap and adjusted gap, not separately randomized derived results.
  Lactate, BHB and independent lab analytes use explicitly documented small
  illustrative variation, no noise fabricated for unavailable data.
- Scope and evidence: source-backed qualitative measurement uncertainty,
  not claims of particular analyzers or clinical validation. No real patient
  data or treatment. Distinguish biological variation, analytic error and
  modeled patient state. Do not export hidden truth through patient projection.
  Preserve capture binding, source time, measurement method, round-trip
  recovery and immutable results. Test identity algebra, deterministic replay,
  variation across independent orders, bounded ranges, invalid input and
  appropriate uncertainty of borderline measurements. Next after that:
  reduce case-specific branching through a metadata registry and golden
  compatibility fixtures, or add additional fictional diagnostic modalities.


### Measurement uncertainty research leads (02:56 CET)

Primary sources, qualitative only; none are a calibration dataset for the
game's fictional instruments:
- [PMID 28980399](https://pubmed.ncbi.nlm.nih.gov/28980399/) compared XN3000
  and DxH800 automated CBC; within-run/between-day variability exists and
  depends on analyte. [PMID 12755270](https://pubmed.ncbi.nlm.nih.gov/12755270/)
  compared six analyzer types, illustrating method differences. Do not copy
  their coefficient of variation as a uniform distribution or universal limit.
- [PMID 29339078](https://pubmed.ncbi.nlm.nih.gov/29339078/) compared cartridge
  blood gas analyzers and recorded differing agreement for some analytes;
  [PMID 35692983](https://pubmed.ncbi.nlm.nih.gov/35692983/) long-term same-type
  analyzer monitoring highlights method/lot variability. Model fixed
  encounter/instrument offset separately from per-acquisition repeat noise.
- [PMID 20614722](https://pubmed.ncbi.nlm.nih.gov/20614722/) compared 1,820
  simultaneously drawn venous measured total CO2 and arterial pH/pCO2-derived
  bicarbonate. Agreement is imperfect, particularly at low values. Treat
  these as related but distinct report quantities; no forced equality.
- [PMID 27836621](https://pubmed.ncbi.nlm.nih.gov/27836621/) comparison of
  whole-blood POC lactate vs plasma methods demonstrated method-dependent
  imprecision and bias. [PMID 20731618](https://pubmed.ncbi.nlm.nih.gov/20731618/)
  BHB POC and LC-MS comparison likewise illustrates method specificity.
  Neither supports universal measured accuracy or patient-level predictions.

Suggested foundation: separate deterministic seed domains for a bounded
encounter-level instrument offset and order-level repeat variation, keyed
by protocol version, playthrough/case version, order/capture ID, source time,
panel/analyte; no global RNG or model-state mutation. Perturb only observed
independent analytes, compute derived RBC indices, ABG bicarbonate and
chemistry gap from the released rounded primitive readings. For ABG, pH and
PaCO2 are independently measured; bicarbonate = 0.03*PaCO2*10^(pH-6.1).
A separate chemistry total CO2 is a related measurement of the underlying
shared state, not forcibly equal to the reported ABG calculation. Capture
method/source hash/immutable body remain separate. Use synthetic fixtures
with small explicitly illustrative bounds (not manufacturer CVs), test
repeatability across reload, same/independent orders, invalid/unsupported
values, all derived identities and uncertainty crossing a teaching marker.

If later integrating across families, use new explicit mixed-practice/2 or
other newly versioned measurement profile; preserve mixed-practice/1 and
all earlier cases. Clinical capture validation must use the actual measured
body for supported findings, not separately report hidden noiseless truth.
Protocol selection should be pinned to the authoritative case contract,
never inferred from an arbitrary user-supplied label. Do not change any
source while current mixed-practice verifier is running.

Concrete acquisition boundary inspected: authority._process_clinical first
calls clinical.report from shared patient, then clinical_laboratory.capture
and requires body equality; validate_state later compares expected supports
from noiseless report as well as reconstructed acquisition. A future noise
protocol must change this **only for the newly versioned contract**: use
capture's measured body as the authoritative released result and recompute
supports from those visible measured results (not latent truth), validating
both on restore from the same source snapshot. Keep the existing equality
and support checks for all prior contracts. Bind protocol to authoritative
private case metadata (e.g. new practice mode/version) and source snapshot,
not caller-supplied arbitrary seed/label. Recompute immutable acquisition
body/checksum/method accordingly; old acquisition methods must stay exactly
unchanged. Existing clinical_ecg capture is independent and should not be
randomized by a lab adapter. Start with standalone adapter and focused
synthetic fixtures before deciding on integration.
At 02:57:29 CET verifier 008 native Gate A completed: 303 tests run, two
optional skips, no failures. Generated contracts passed. Remaining platform,
player, build and actual clinical browser checks are still running. The
supervisor's exact local start log is 02:53:51 CET (PID 1821656); keep it
running into the next wake, do not start a duplicate. Once finished, record
and commit mixed-practice candidate only if verified. The current verified
branch HEAD remains 8778218; all six original main dirty file hashes
reconfirmed against ebb052c at 02:56 CET, main 851e36e unchanged.
### Mixed practice verification complete (03:01 CET)

Verifier 008 completed at 03:01:21 CET. Native Gate A: 303 tests run, 2 optional skips, zero failures; generated contracts passed. Platform Python 34, JS 58; player Python 24, JS 42; workspace 69; production build and actual Chromium clinical-browser workflow all passed, including mixed practice, union catalog, submission and reload. The branch retains all earlier focused model contracts; case family is withheld until feedback, but available investigations may hint at the family. No actual medical or clinical validation. Next: standalone deterministic measurement uncertainty, then consider integration under a separate versioned practice contract.

### Synthetic laboratory uncertainty foundation (03:05 CET)

Added standalone fictional-lab-variation/1 adapter. It separates bounded
analyte-specific encounter bias (stable across panels for the same analyte)
from independent order/time/panel variation using domain-separated SHA-256;
does not mutate latent patient state. Exact panel schema, units, references,
finite values and identity are checked. It recalculates haematocrit, MCH,
MCHC, ABG bicarbonate and reference saturation, iron saturation and
chemistry gap/albumin adjustment from released rounded measurements.
Chemistry total CO2 is independently measured, not forced equal to ABG
bicarbonate. Qualitative urine, imaging, ECG and older models are explicitly
not supported by this adapter. Numerical bounds are illustrative authored
values, not clinical precision estimates; the research notes immediately
above explain the qualitative evidence. No treatment or diagnostic
recommendations are implied.

Test-first import failure observed before implementation. Fixed test-only
Unicode labels after initial run. Seven focused tests pass: exact replay,
domain separation, identities, visible derived arithmetic, borderline
ferritin marker crossing, malformed data rejection and all five synthetic
model families. Complete non-native Gate A ran 310 tests with 26 optional
skips and zero failures (102.5 s). Additional synthetic sweep: 1,200 model
profiles at three times, 18,720 eligible panels (CBC/ABG/chemistry 3,600
each, CRP 2,160, ferritin/iron studies/sTfR 1,440 each, lactate/BHB 720 each),
no errors. No real data used.

This foundation is not yet connected to the player. Next: explicit
mixed-practice/2 contract using the same private patient as practice/1 for
the same seed, but distinct case identity and capture method. Compute
supports from immutable measured bodies and revalidate on restore; never
silently change existing practice/1/legacy measurements or ECG/urinalysis.
Add actual browser workflow and prove borderline evidence behavior.

### Measured practice verified (03:15 CET)

The separate mixed-practice/2 route is now playable. It keeps exactly the
same underlying case/profile as mixed-practice/1 for the same seed, but
uses distinct case identity and explicitly pinned fictional-lab-variation/1
capture method for eligible quantitative panels. Acquisition is reconstructed
on restore; captured observations, evidence roles and support binding all
refer to the released measurements. Prior mode, older focused cases, urine
and ECG retain their old contracts. In the synthetic seed 54 regression,
ideal ferritin 29.6 became measured 31.3 in illustrative units; the low
ferritin role disappeared, and the grader did not claim the hidden marker.
Tests also reject corrupted capture body and assessment on restore.

Verifier 009 passed at 03:15:32 CET: native Gate A 315 tests (2 optional
skips), platform Python 34, platform JS 58, player Python 25, player JS 42,
workspace 70, generated contracts, production build and actual Chromium
clinical browser workflow all passed, including measured mode CBC release
and reload. An earlier command used the nonexistent build:workspace script;
the correct npm run build and comprehensive build passed. No clinical
validation or actual patient data. Original main 851e36e and six preexisting
dirty source hashes reconfirmed unchanged at 03:10 CET.

Next: freeze old case capability allowlists and snapshot/acquisition replay
fingerprints so new investigations cannot leak into prior saved cases.
Then add a bounded fictional renal filtration/accumulation mechanism.

### Immutable case capabilities and historical replay fixtures (03:19 CET)

Reproduced a structural bug: registering a hypothetical new global
investigation automatically exposed it in all nine existing model versions;
an unknown model could also inherit generic reports. New examinations were
likewise not scoped. Added frozen per-version capability contracts with
explicit ordered investigations, managed panel set, examination allowlist,
shared patient requirement, ECG waveform support and modality-gap display.
Authority commands, projections, lab management and restore requirements
consult the same contract. This is intentionally behavior-preserving for
all old versions; a future new model can expose only what it actually
models instead of inheriting ABG, ECG, urine or unrelated written reports.

Six focused tests pass, including the red-first leak reproduction and
explicit nine-version capability lists. Eleven pre-refactor SHA-256 golden
fingerprints cover 37 fictional cases (three seeds for each of v1-v9 and
five seeds each for mixed-practice/1 and /2), 111 snapshots at 0/2/6 h,
594 managed lab captures. All match exactly after refactor; the golden
metadata fingerprint also pins the old ordered labels, timings and
diagnosis catalogs. These fingerprints detect incompatible changes; do
not casually regenerate them for new case versions. Existing timings still
live in global specs, so an intentional timing or label change requires a
versioned design or deliberate migration, not an unnoticed edit.

Full non-native Gate A ran 320 tests with 26 optional skips and no failures
(105.3 s) before the additional metadata-only regression; all 10 player
clinical tests passed. Metadata-only focused rerun passed. Native and
browser last passed on preceding measured-practice commit, so do not claim
those suites were rerun for this refactor. Next: renal filtration and
creatinine kinetics as a standalone synthetic model. Preserve case versions
and both practice-family selections; add renal case explicitly, never
append it to the old practice family tuple.

### Renal filtration / creatinine kinetics foundation (03:21 CET)

Research (primary publications, qualitative relationship only):
- [Waikar and Bonventre, creatinine kinetics, PMID 19244578](https://pubmed.ncbi.nlm.nih.gov/19244578/) modeled delayed creatinine response to clearance loss. [Chen, PMID 23704286](https://pubmed.ncbi.nlm.nih.gov/23704286/) derives kinetic relationships from initial content, distribution volume, production and clearance. [PMID 33710029](https://pubmed.ncbi.nlm.nih.gov/33710029/) compared kinetic GFR equations against iohexol clearance in patients with shock; agreement was imperfect. Thus the fictional effective clearance is private, not reported as measured/eGFR.
- [PMID 21712492](https://pubmed.ncbi.nlm.nih.gov/21712492/) and [PMID 21716258](https://pubmed.ncbi.nlm.nih.gov/21716258/) observed urine-output and creatinine criteria can identify different groups. [PMID 422344](https://pubmed.ncbi.nlm.nih.gov/422344/) described nonoliguric renal injury. Do not equate urine flow with filtration.
- [PMID 28545421](https://pubmed.ncbi.nlm.nih.gov/28545421/) evaluated BUN:creatinine ratio for prerenal versus intrinsic AKI; it was not a reliable solitary discriminator. [PMID 17900456](https://pubmed.ncbi.nlm.nih.gov/17900456/) compared fractional excretion markers with and without diuretics, highlighting limited differentiation. No FENa is invented without the requisite matched measurements.
- [PMID 18784207](https://pubmed.ncbi.nlm.nih.gov/18784207/) studied urinary sediment in hospitalized AKI (casts and renal tubular cells associated with tubular injury, context-dependent). [PMID 36756083](https://pubmed.ncbi.nlm.nih.gov/36756083/) observed electrolyte/acid-base associations in a community-acquired AKI cohort; [PMID 1753922](https://pubmed.ncbi.nlm.nih.gov/1753922/) observed electrolyte differences before and after acute renal failure. Neither gives the simulator universal individual-patient predictions.

Added a unit-checked renal pathway using the existing composition engine.
Remaining filtration capacity combines independent hypoperfusion and tubular
impairment multiplicatively. A one-compartment constant-clearance analytic
solution (dC/dt=(production-clearance*C)/volume) models delayed creatinine
and distinct urea accumulation, including exact zero-clearance and
subnormal limits. Urine flow is a separate instantaneous illustrative proxy
with independent reserve; no clinical eGFR, diagnosis stage, treatment,
dynamic fluid balance or medication dosing is simulated. Potassium and
serum total CO2 use modest bounded authored retention proxies, not fitted
clinical coefficients. The coefficient values and baseline ranges are
teaching assumptions only.

Test-first missing-module failure observed; fixed a literal newline in
initial implementation. Seven focused tests pass: analytic solution,
steady/zero clearance, separate effects, lag/nonoliguric behavior, overlapping
urea/creatinine, invalid inputs, exact corners, 1,200 profiles x five
times. Additional 12,000 synthetic profiles: 4,000 per pathway pattern,
no model-envelope violations; observed creatinine ranges overlap
(55.3-218.3, 58.0-251.3, 55.8-443.0 in modeled units respectively).
Illustrative urine-flow proxy below 0.5 in 924/4000 hypoperfusion,
130/4000 tubular, 2510/4000 combined. These are simulation choices,
not clinical prevalences or validated cutoffs. Full non-native Gate A
328 tests run, 26 optional skips, zero failures, 104.4 s.

Next: pin varied renal profiles with overlapping subjective intake/urine
reports and sediment findings; include retrieved prior creatinine as a
separate historical record or explicitly unavailable; keep latent clearance
and instantaneous urine proxy private. Then create a new scoped v10
playable case with explicit CBC/chemistry and written sediment/prior-record
reports; do not inherit unmodeled ABG/ECG/urine chemistry or other normal
results just because they exist globally. Do not change old practice
selection or prior case contracts.

### Pinned renal population (03:24 CET)

Added deterministic adult-renal-v10 profiles with independent severity,
sex/age, baseline filtration, distinct urea clearance, urine reserve,
pre-presentation exposure (4-40 h), background CBC/chemistry and subjective
history, sediment and examination variation. Blood-cell indices are derived
from shared RBC/Hb/MCV and one illustrative plasma-concentration shift;
kinetics use fixed distribution volume (no fluid intervention). The prior
creatinine result is an explicit historical record with age in days, or
unavailable, never a new normal reading. No unmodeled clinical history is
authored. The urine-output proxy is private and not a timed clinical
measurement; the population contains no ABG or urine ketone state.

Test-first missing-module failure observed. Four focused population tests
passed, 1,200 profiles with all 39 ages in each pathway group and overlapping
marker/subjective distributions. 30,000 state-time points at 15 min intervals
over six hours; all finite, monotonically nondecreasing modeled creatinine
and urea. For hypoperfusion, tubular and combined, respectively: 400
profiles each, arrival creatinine 71.7-191.4, 68.1-229.3, 81.0-328.0;
prior record available 296,288,308; patient reports low urine 190,155,249;
several granular casts 75,157,173. This is authored synthetic variation,
not patient-cohort statistics or marker calibration. Non-native Gate A
332 tests run, 26 optional skips, zero failures (104.7 s). Next integrate
a strictly scoped playable renal case, with visible evidence-based
uncertainty, prior-record provenance and immutable written report restore.

### Renal integration verifier and real browser finding (03:38 CET)

Native 010 passed Gate A 338 tests (2 optional skips), generated contracts,
platform Python 34 / JS 58, player Python 26 / JS 42, production build and
workspace 71 tests. Actual browser reached the new scenario, orders, CBC/
chemistry/sediment/prior-chart retrieval, but failed at Confirm submission:
new renal diagnosis could not be persisted by the browser's hardcoded
draft catalog. This was an actual source bug, not simply a test selector.
Reproduced red in new test. Draft storage now validates bounded identifier
syntax instead of duplicating the authority's diagnosis catalog; actual
review and server submission still require membership in the current
versioned catalog. Malformed, whitespace or oversized IDs are rejected.
Two new focused tests pass, full workspace 73 JS tests and production build
pass on the repaired frontend. Browser test now explicitly verifies the
renal diagnosis survives draft save/reload before confirming.

Browser-only durable rerun is launching in .local/overnight-verify-010-browser-retry.
Do not commit this candidate before it passes. Native/other backend source
unchanged since full native 010 pass; only frontend draft and test changed.
The original main and six dirty source hashes were reverified unchanged
at 03:32 CET. Branch verified HEAD remains 6fa2137 until browser passes.

Follow-on tasks:
1. Add read-only repeat laboratory comparison in workspace: group exact
   analyte+unit from public released evidence, exclude future/invalid/
   duplicate IDs, sort by actual source time, keep prior chart record
   separate and deduplicate re-retrieval. Explicit prior creatinine mapping
   only; no unit conversions. Show table with source/method/evidence IDs
   and unconnected scatter points over current collection-time axis only.
   No inferred trajectory, diagnosis, or missing-as-zero. Scope to current
   encounter. Review submission should also label historical chart checks
   as retrieval, not acquisition. Test grouping/time/method/invalid/same-time
   semantics, then actual Chromium repeated CBC/chemistry display and reload.
2. Consider explicit mixed-practice/3 expanded six-family practice,
   with renal CBC/chemistry variation and union diagnoses. Do not alter
   v1/v2 family selection or case identity. New family hash/route, protocol
   binding pinned to new version; old fingerprints pass. Need ensure any
   selected cross-family diagnosis is safely graded as unsupported rather
   than KeyError; v9 and new renal grader use local catalog today. Avoid
   noise on historical or written reports. v10 focused golden fingerprint
   (three seeds, 0/2/6 h, managed captures):
   3187a3cc6e55785fefda7918579bc3ede8db60b4b6c43263ff7fabfda9a3689a.
   V10 focused metadata (ordered investigations, examinations and diagnosis
   labels) SHA-256 f15e69cc55673426994e4a6bcad9cfd7e4dcdd98aff49e6a09d4888813672393.
3. Review clinical projection validation at client bootstrap: shallow
   envelope currently accepts malformed clinical bodies; a safe validator
   should preserve pending mutation recovery if refreshed projection is
   invalid, rather than clear the request prematurely. Keep restore_blocked
   behavior and legacy player intact. Then consider a distinct cardiac
   physiology case family with source-based qualitative mechanisms, only
   modeled investigations, and an independent reviewed ECG/echo scope.

### Playable renal assessment verified (03:41 CET)

The corrected full Chromium clinical workflow passed at 03:41:15 CET,
including renal route, scoped orders, historical chart retrieval wording,
sediment and creatinine, durable renal diagnosis draft and reload, reviewed
submission and feedback reload. Backend native Gate A 338 tests ran (2
optional skips), generated contracts, platform Python 34/JS 58, player
Python 26/JS 42 passed in verifier 010. The only original browser failure
was the real local diagnosis catalog bug; final frontend workspace 73 JS
tests and build passed, then full browser retry passed. All old replay
fingerprints remain exact. The complete renal v10 family and draft
architecture fix can now be checkpointed locally. Next: read-only
longitudinal measurement comparison and historical review provenance.

### Longitudinal comparison candidate (03:43 CET)

Frontend-only: group released numeric observations in the current encounter
by exact analyte and unit, sorted by actual collection time. Reject
invalid, future, ambiguous duplicate results; retain valid zero/negative
values. Plot unconnected current sample points on real source-time axes
only when at least two distinct collection times exist; preserve every
sample and method/evidence identity in a table. Explicit historical
creatinine mapping keeps prior charts separate from the encounter axis
and coalesces repeated retrieval of the same record; no unit conversion or
unobserved values. Reviewed submissions now preserve historical context
and say chart checked rather than acquired, while the payload and binding
stay unchanged. No diagnosis or inferred trajectory is presented.

Red-first tests reproduced missing history module and lost prior-record
review context. Fourteen focused tests passed (including the existing
review regression tests); all 79 workspace JS tests and production
TypeScript/contracts/Vite build passed. Full Chromium clinical workflow
with repeated measured CBC, scatter/table, reload, and historical chart
citation/review is running in .local/overnight-verify-011-browser. Backend
unchanged from renal 010 native pass. Do not commit until browser passes.
Verified branch HEAD 4d88347. Next: expanded versioned mixed practice
including renal and prior-v10 golden contribution; see 03:38 plan.

### Longitudinal comparison verified (03:45 CET)

The full Chromium clinical workflow passed at 03:45:26 CET, including
repeat measured CBC, explicit haemoglobin selection, two current sample
rows and scatter plot, reload with retained comparison, historical
chart citation and correct chart-checked wording in reviewed submission.
Workspace 79 JS tests and production build passed; latest backend native
338 tests (2 optional skips) remain from renal 010, unchanged by this
frontend-only work. No point interpolation, clinical inference, false
normal, or cross-encounter comparison. Next expand mixed-practice/3
without changing the original protocols, and pin the v10 focused written
report fingerprint 1f70068370cd8ff89da9c5b941e3b654eab7a4c0fbd09119ff1adb48a9ccc869.

### Expanded mixed practice candidate (03:48 CET)

Explicit mixed-practice/3 uses a new domain-separated family selection and
distinct case identity, containing all six currently varied case families
(v5-v10). The old mixed-practice/1 and /2 family list, identity, acquisition
behavior and diagnosis catalog are preserved; their golden hashes match.
The new practice catalog includes renal and acid-base labels across all
families, and out-of-family choices produce truthful unsupported feedback,
not a crash. Quantitative renal CBC/chemistry use the existing bounded
fictional-lab-variation/1 protocol only inside the new version, with
authoritative measured body for supports; prior records/sediment and other
unmodeled/qualitative tests remain unchanged. Available tests remain
family-specific, so this is not a blind examination environment.

Four new authority tests pass; 1,200 synthetic case seeds distribute
203 renal, 214 metabolic, 184 acid-base, 203 multisystem, 210 respiratory,
186 anaemia. All six families safely grade cross-family choices. A
synthetic renal case (seed 343) moved ideal creatinine 89.5 to released
90.4, and only the recorded measured marker supported the relevant
finding. 1,440 additional renal quantitative panels (240 profiles x
three times x two panels) checked without exceptions. Seven existing
measurement tests and five prior measured-practice tests passed.
New focused-v10 golden includes its immutable snapshots, managed captures,
written reports and metadata. Expanded v3 snapshot/acquisition golden
for seeds 29,1,5,6,2,0 is
c290accf3e079c6fbdecaf353aad3d31bac14ef4afa5d4a416c0b2c69ab8a8aa.
Player and client explicit route test-first failures then passed; build
passed. Full native/contract/platform/player/workspace and actual
Chromium workflow will run in .local/overnight-verify-012; branch latest
verified HEAD f6127dd until it passes. No real patient or live service used.

Next: robust clinical projection validation before accepting a bootstrap
or discarding pending request journals, then a new cardiopulmonary
physiology case family (separate systolic and filling impairment, volumes,
BNP with overlap, only explicitly modeled observations). Research
leads: [PMID 12124404](https://pubmed.ncbi.nlm.nih.gov/12124404/) prospective
BNP with dyspnea and wall stress; [PMID 12798574](https://pubmed.ncbi.nlm.nih.gov/12798574/)
BNP in reduced and preserved systolic function; [PMID 12612980](https://pubmed.ncbi.nlm.nih.gov/12612980/)
renal function influence, [PMID 16644321](https://pubmed.ncbi.nlm.nih.gov/16644321/)
body-mass influence and [PMID 15940086](https://pubmed.ncbi.nlm.nih.gov/15940086/)
elevated BNP without heart failure. [PMID 20543134](https://pubmed.ncbi.nlm.nih.gov/20543134/)
resting normal markers in some exercise-limited HFpEF; [PMID 29788047](https://pubmed.ncbi.nlm.nih.gov/29788047/)
exercise filling pressure and symptoms; [PMID 31609443](https://pubmed.ncbi.nlm.nih.gov/31609443/)
some but not all HFpEF participants developed lung-water markers with
exercise, and [PMID 37467924](https://pubmed.ncbi.nlm.nih.gov/37467924/)
isolated filling pressure did not consistently explain hypoxemia. No
direct fitting, medication/therapy or diagnosis of actual patients.
If building cardiac model, preserve EDV/ESV/SV/EF/CO arithmetic, distinct
systolic/filling drives that can coexist (not mutually exclusive EF
categories), no forced desaturation or perfect BNP giveaway. Written
echo measurements only unless real case-linked anatomy/sound acquisition
exists; absent modalities remain unavailable.

### Expanded mixed practice verified (03:56 CET)

Verifier 012 completed at 03:56:52 CET. Native Gate A ran 343 tests with
2 optional skips; generated contracts, platform Python 34 / JS 58, player
Python 27 / JS 42, workspace 80 JS tests, production build and actual
Chromium clinical workflow all passed, including expanded launch, released
varied CBC, durable renal diagnosis choice in the union catalog, reviewed
submission and reload. All previous focused and practice fingerprints
remain exact. The new expanded practice is a separately versioned feature,
not a migration. Next: clinical projection guard and durable committed
request reconciliation before further new physiological mechanisms.

### Clinical public projection and request recovery candidate (04:00 CET)

Reproduced two real architectural gaps in test-first client fixtures: a
confirmed action followed by malformed clinical readback returned success
and cleared the operation journal; a confirmed start whose selected
encounter was absent also returned success. The new presentation guard
validates public clinical structure, analyte/body shapes, source/release
times, IDs/evidence links, feedback, historical collection context and
known clinical case identity before accepting the bootstrap. This is a
client/recovery guard, not a replacement for server authority/security
or clinical validation. No diagnosis is inferred by the validator.
Confirmed requests remain pending until a valid matching, sufficiently
recent encounter is read back. Malformed, absent, stale, wrong-receipt-
target and restore-blocked responses preserve the exact request identity;
a later retry is idempotent. Explicit definitive noncommitted missing
encounter and old blocked-navigation behavior are preserved.

26 focused client/projection tests and all 86 workspace JS tests pass;
production build passed. Added standalone npm run test:clinical-projections
(adapt GAME_TEST_PYTHON on the isolated environment) using a Python
synthetic fixture generator and Node validator; 276 real public projections
from 46 disposable encounters across all ten focused versions and all
three practice protocols passed, covering initial, ordered, captured,
released, completed and restored stages. No real patient or live DB data.
Actual Chromium now deliberately intercepts a refreshed bootstrap after a
committed expanded-practice wait, corrupts the clinical evidence body,
requires the retry button to appear, then verifies the retry advances time
only once. Full browser candidate in .local/overnight-verify-013-browser;
latest verified HEAD 15d9042 until it passes. Backend code unchanged from
native 343-test verifier 012. Next: cardiac pump/filling mechanism
foundation, source leads recorded in expanded-practice research.

### Clinical projection and recovery hardening verified (04:06 CET)

First browser fault injection checked the Retry button too early (it is
shown during the sending state), so it failed before proving the corrupted
readback was received. Corrected the test to wait for the actual uncertain
response and use an explicit bootstrap URL match; no production code
change in this retry. Full Chromium passed 04:06:55 CET. The injected
malformed clinical bootstrap after a committed wait kept the pending
journal, displayed the uncertainty, and retry advanced exactly once
from 0 to 5 minutes. All 86 workspace JS tests, production build and 276
actual synthetic public projection checks passed; native 343 tests
(2 skipped) from verifier 012 remain the most recent backend result.
The original main and six dirty source hashes reconfirmed unchanged at
04:00 CET. Next: cardiac systolic versus filling impairment foundation.

### Cardiac physiology foundation verified (04:09 CET)

Added independent fictional systolic-pump and filling-impairment drives.
EDV, ESV, stroke volume, EF and output share algebraic identities; congestion,
filling pressure, BNP, blood pressure and oxygenation are explicitly authored
proxies, not diagnostic criteria or clinical predictions. Research leads are
recorded in the preceding cardiac planning notes. Six focused tests and
12,000 synthetic profiles passed; EF ranges (systolic/filling/both) were
29.031–52.584%, 55–68%, and 29.072–52.624%. BNP overlapped mechanisms;
51/217/1 profiles per 4,000 respectively fell below the illustrative 100
threshold. No actual echo images, catheterization, ECG mechanism or
treatment. Full nonnative Gate A: 349 tests, 26 optional skips, PASS.

### Version-pinned cardiac population verified (04:14 CET)

Three independent fictional contributor patterns (400 cases each), with
separate demographics, symptoms, written imaging clues and BNP variation.
All 1,200 profiles and 30,000 state-time points passed finite/progression
checks. BNP intervals at entry: 97.9–473.1 (systolic), 62.3–373.8 (filling),
93.2–586.3 (both). Crackles 131/148/205; radiographic congestion
103/133/190; orthopnoea reports 151/182/208. No binary observation is a
perfect underlying contributor label. These are authored probabilities,
not measured clinical characteristics. Full nonnative Gate A 352 tests,
26 optional skips, PASS. Next: authority, released written reports and
player UI integration; older game versions remain pinned.

### Playable cardiac assessment v11 verified (04:25 CET)

The independent pump and filling components are available through a new,
replay-stable focused generation route. Only BNP, written echocardiography
measurements and written chest radiograph are offered; unsupported CBC,
chemistry, gas exchange, ECG, real ultrasound and catheterization are
explicitly unavailable. BNP capture is bound to the exact shared patient
snapshot; written echo volumes, stroke volume, EF and output are recomputed
from the same displayed primitives and immutable capture. Preserved EF does
not mean normal filling; BNP alone cannot establish cause. Data binding,
scoped diagnosis labels, concurrent contributors, uncertainty and restore
are tested; no clinical calibration or real imaging claimed.

Four authority-level tests, golden snapshot/report/metadata fingerprints,
replayable player start, workspace tests and full native/browser verifier 014
passed: native Gate A 357 (2 optional skips), Python platform 34, JS contract
58, Python player 28, JS player 42, workspace 87, production build and 294
actual public projections from 49 fictional encounters; Chromium passed
04:25:24 CET, including cardiac generation, timed orders, written echo
values, evidence selection, submission and reload. Older pinned fingerprints
are unchanged. Original main dirty file hashes reconfirmed at 04:18 CET.
Next: one coherent, batched authority read for the growing encounter library;
centralize generation route metadata and payloads; then hepatobiliary family.

### Consistent batched saved-encounter reads verified (04:38 CET)

Before: workspace bootstrap decoded the entire authority state once per
saved encounter and again for the selected encounter, with each read
potentially seeing a different revision. After: one SQLite read snapshot
for catalog and all requested projections; still performs each owner,
continuation, provider and public DTO check. Selected projection is reused.
A concurrent commit interleaved after the first result in a disposable WAL
database cannot change the later batched result. Orphan/forbidden session
index entries are filtered. A reproduced incorrect session-index case ID
could mismatch the authoritative projection; valid projections now supply
the canonical case ID. A changed DB identity across bootstrap fails closed.
Corrupt unowned entries no longer poison unrelated reads; owned corrupt
continuations still explicitly block restoration.

Synthetic 21-encounter/22-target benchmark, five repeats, same exact
public projections: individual 22 state loads, median 359.6ms (331.4–373.5);
batched one state load, median 166.0ms (140.4–177.7), about 54% reduction
in measured authority-read latency. Not a whole-browser benchmark and
not a guarantee at all scales. Every encounter is still validated.

Four focused Gate A and two backend regressions passed, including red tests
for missing batch API, corrupted local index, and malformed unowned state.
Full verifier 015: native 361 tests (2 optional skips), Python platform 34,
JS contract 58, player Python 30 + JS 42, workspace 87, production build,
294 public-projection checks, and Chromium PASS 04:38:08 CET.
Original worktree verified unchanged 04:37 CET. While verification ran,
hepatic and cardiorenal mechanism prototypes were tested separately in
ignored scratch directories; they are not yet integrated or playable.
Next: server-owned stable generation catalog, then promote the verified
hepatobiliary prototype with scoped interview vocabulary and evidence.

### Authority-owned case generation catalog verified (04:49 CET)

The growing case library now uses one immutable server route table for
generation dispatch, stable payload and public label/description. All 12
previous IDs and payloads are pinned, including the original implicit
new-clinical payload and the three separate practice contracts. Workspace
learns the allowed routes from the validated closed manifest; case and
provider/condition start types cannot be mixed. Invalid or duplicate
manifest entries fail closed. An older server without the catalog still
allows existing case/session navigation, not guessed generation routes.
An interrupted generated start retains the original durable request even
if the catalog changes before retry. The legacy player is not given the
new manifest. Browser buttons retain familiar labels and focused versus
mixed-practice grouping, with responsive layout.

Red tests identified ignored manifests, inability to use newly advertised
routes and absent validation; 31 focused client/projection tests green.
Registry payload, immutable catalog and player replay tests pass.
Full verifier 016: native Gate A 363 (2 optional skips), Python platform 34,
JS contract 58, player Python 31 + JS 42, workspace 91, production build,
294 public-projection checks, and Chromium PASS 04:49:02 CET.
New hepatic and cardiorenal and prospective nine-family-practice changes
were separately prototyped/tested in disposable source copies while this
candidate ran. None of those are in the verified branch yet. Next:
promote and verify the actual hepatic foundation/population and game routes.

### Hepatobiliary composition and population foundation verified (04:51 CET)

Promoted tested independent cellular-injury and impaired biliary-excretion
drivers. ALT/AST release and ALP/GGT induction are authored proxies. A
shared clearance/fraction model produces a bilirubin pool; released direct
plus indirect sums exactly to total, and the R ratio is recomputed from
simultaneously displayed ALT and ALP with fixed illustrative ULN 40/120.
There is no inference of viral/drug/stone etiology, anatomical obstruction,
actual imaging, INR or synthetic liver failure. Subjective itch, dark urine,
pale stool and scleral examination have independently varying, imperfect
observations; neither bilirubin nor itch establishes a cause.

Primary qualitative evidence: [DILIN 899-patient cohort](https://pmc.ncbi.nlm.nih.gov/articles/PMC4446235/),
[histological patterns](https://pmc.ncbi.nlm.nih.gov/articles/PMC3946736/),
[ALT elevation in confirmed biliary stones](https://pubmed.ncbi.nlm.nih.gov/31479284/),
[observer variability for scleral icterus](https://pubmed.ncbi.nlm.nih.gov/9271910/),
[cholestatic itch receptor evidence](https://pubmed.ncbi.nlm.nih.gov/31500698/)
and [overlapping bile acids/itch](https://pubmed.ncbi.nlm.nih.gov/7234869/).
These do not fit or validate the authored coefficients and probabilities.

12,000 broad synthetic mechanism draws and 1,200 seeded profiles, 30,000
state-time observations passed bounds/bilirubin conservation. Pinned group
ALT ranges 122–877, 54–342, 190–1286; ALP 64–206, 115–529, 129–661;
total bilirubin 10.5–34.3, 16.1–84.7, 18.8–100.5; R ranges 2.73–26.3,
0.72–4.43, 1.88–15.9 (cellular / excretion / both). Itch reports
74/180/204, visible scleral icterus 67/146/194 among 400/group.
Four mechanism, three population, three pure visible evidence/rubric tests
passed, including tampered R ratio, incorrect bilirubin balance, wrong unit,
high ALT alone not proving cellular contribution, and cited-versus-hidden
truth. Full nonnative Gate A 373, 26 optional skips, PASS. Case is not
yet playable in this checkpoint; the scratch integration and scoped
gateway tests passed and are ready for promotion.

### Playable hepatobiliary assessment v12 and scoped dialogue verified (05:03 CET)

New focused case route exposes timed liver-enzyme and bilirubin-fraction
panels, general/abdominal examination, and targeted subjective symptoms.
Both managed acquisitions bind to the exact shared patient snapshot and
released findings; evidence does not establish a definitive etiology.
Version-specific public topic vocabulary preserves the original exact
legacy list and introduces six hepatobiliary topics only in v12.
Python authority and Node model gateway share a checked static contract;
only question and exact allowed topic list leave the authority for model
classification. Invented, malformed and cross-version topic sets are
rejected, with no private case facts supplied. Local compound interview
and mock classification return separate authored itch, dark urine and
pale stool answers. Unsupported endocrine, synthetic liver function,
other lab and imaging observations are explicitly unavailable.

Native Gate A 377 tests (2 optional skips), Python platform 34, JS contract
58, player Python 32 + JS 43, workspace 91, production build and 312
actual public projections (52 cases), Chromium PASS at 05:02:38 CET.
Additional test-only loopback mock Ollama bridge added after the full
verification: real gateway→Python authority→local mock retrieval of three
hepatic topics passes, and the same output on an older case is rejected
without changing revision. Targeted Node suite 2/2 passed at 05:03:07.
No real model API or personal credentials used, no clinical validation.
New v12 and all older golden snapshot/acquisition/metadata fingerprints
pass. Next: promote cardiorenal cross-system coupling, already tested in
disposable source copy; all live project files remain isolated.

### Coupled cardiorenal assessment v13

The focused route adds a shared cardiac-to-renal causal model. Independent
systolic and filling contributors produce a bounded cardiac state; reduced
forward output and congestion contribute to one renal clearance proxy with
separate susceptibility coefficients. An independent tubular component can
coexist. Renal concentrations accumulate through the previously verified
constant-clearance kinetics; cardiac vitals are not calculated a second
time from the renal state. This is intentionally one-way over a bounded
six-hour interval, not bidirectional clinically calibrated hemodynamics.

The released narrow renal panel includes potassium, total CO2, creatinine and
urea nitrogen; BNP, written echocardiography and radiograph, prior chart
creatinine (possibly absent), and sediment provide distinct observations.
Evidence pathways use only actual released findings. Compatible cardiac and
renal abnormalities do not prove causal direction or tubular injury, and
creatinine alone cannot establish tubular injury. Mild cases may have limited
observable evidence; subtype labels can replace the matching broad cardiac
reference but cannot establish it without relevant cited findings.

Sources for qualitative direction: https://pubmed.ncbi.nlm.nih.gov/19215833/
and https://pubmed.ncbi.nlm.nih.gov/35611889/ (association with venous
congestion and hemodynamic factors); https://pubmed.ncbi.nlm.nih.gov/25386851/
and https://pubmed.ncbi.nlm.nih.gov/39421939/ (renal functional change does
not necessarily establish tubular injury). Not quantitative calibration.

Synthetic sweeps: 12,000 broad draws and 1,200 pinned profiles (30,000
state-time snapshots, six groups). Creatinine ranges for non-tubular groups
60.5–135.7, 60.9–143.9, 67.2–161.4; corresponding tubular groups
89.5–242.8, 73.2–250.6, 89.7–285.4 µmol/L. Written sediment remains
overlapping. Prior snapshots/metadata/written goldens unchanged. Native Gate
A 390 (2 optional skips), Python platform 34, JS contract 58, player Python
33 + JS 43, workspace 91, production build and 330 public projections
from 55 synthetic cases passed. Chromium initially failed on the test-only
ambiguous metadata matcher and overly exact accessible label; corrected
test selectors and full Chromium repeat passed, with actual generation,
lab orders, release, concurrent diagnosis, submission and reload.
No external clinical data or live service touched.

### Comprehensive mixed practice /4

A separate immutable protocol chooses among nine fictional families (v5
through v13) including the cardiac, hepatobiliary and cardiorenal models.
Older /1–3 family selection and case/acquisition identities are unchanged.
The new practice route introduces bounded measurement variation for BNP,
liver enzymes, bilirubin fractions and the scoped renal panel. Calculated
R ratio and indirect bilirubin are recomputed from actual rounded measured
primitives. Written reports and prior-chart values are not noisy copies.
Unrelated choices in the union diagnosis catalog are handled as unsupported
rather than treated as the hidden reference.

Synthetic checks: 1,800 deterministic seeds, per-family counts
181/188/201/201/188/225/184/209/223; 3,144 added measured panels across
three timepoints (1,221 BNP, 669 renal, 627 liver, 627 bilirubin).
Derivations and bounds pass; prior cases' golden acquisition fingerprints
remain identical. Four red/green tests, ten snapshot/metadata regressions
and a real backend generation/start/replay test passed.
Native Gate A 394 (2 optional skips), Python platform 34, JS contract 58,
player Python 34 + JS 43, workspace 91, production build, and 384 actual
public synthetic projections passed. Full Chromium passed including
creation, released varied lab, cross-family selection, submission and
reload. No clinical validation, real patient data, or model API calls.

### Sodium and water balance assessment v14

A focused fictional assessment with independent extrarenal solute-loss and
water-retention contributors. Both influence a shared simplified
exchangeable solute/water ratio; electrolyte values, calculated total and
effective osmolarity, and the separately authored serum osmolality proxy
are kept distinct (mOsm/L versus mOsm/kg). This is not a calibrated
hormonal/renal model, SIADH diagnosis, treatment or dosing guidance.

Two managed panels (serum sodium/osmolality and spot urine sodium/
osmolality), general examination and targeted history expose overlapping
findings. The rubric requires compatible paired serum/urine source times
within 15 minutes; the actual authority regression demonstrates that a
30-minute separation removes paired support without changing reference
accuracy. The four targeted dialogue topics (nausea, headache, confusion,
fluid loss) are scoped to v14 through the shared static vocabulary and
tested via a local mock model bridge; no private truth sent to a model.
No unsupported endocrine tests or other laboratories returned as normal.

Primary qualitative background: https://pubmed.ncbi.nlm.nih.gov/21218377/,
https://pubmed.ncbi.nlm.nih.gov/18477658/,
https://pubmed.ncbi.nlm.nih.gov/16006260/,
https://pubmed.ncbi.nlm.nih.gov/6537784/ and
https://pubmed.ncbi.nlm.nih.gov/31983046/. These do not quantitatively
calibrate the authored proxies or establish clinical thresholds.

12,000 broad synthetic draws; 1,200 pinned profiles and 30,000 state-time
snapshots. Group sodium ranges 125.2–133.2 /123.7–132.0 /118.3–130.5
mmol/L; effective calculated osmolarity 255.9–271.6 /251.8–269.7
/241.4–265.9 mOsm/L; authored serum proxy 257.8–282.9 /252.9–278.6
/246.7–274.5 mOsm/kg. Spot urine sodium and osmolality overlap.
Eleven focused red/green tests, eleven capability/previous fingerprint
tests, actual authority route replay and scope test, four JS gateway
checks passed. Native Gate A 406 (2 optional skips), Python platform 34,
JS contract 58, player Python 35 + JS 44, workspace 91, production build,
402 actual public projections and full Chromium (including generation,
scoped dialogue, labs, reasoning, submission and reload) PASS 05:50:28 CET.
No real patient data, clinical validation, actual treatment, or external
model calls.

### Ten-family measured practice /5

A new opt-in protocol draws among all ten modern authored case families,
including sodium and water balance. Earlier /1–4 selection rules, case
identities and acquisition fingerprints remain replayable unchanged.
Bounded measurement variation now includes water-balance sodium,
potassium, chloride, glucose, creatinine, urea, independent serum
osmolality proxy and spot urine sodium/osmolality. Calculated effective
and total osmolarity use actual rounded measured primitives. Pairing is
based on source time and incompatible or unsupported results are not
treated as normal.

Across 1,800 deterministic seeds, family counts v5–v14:
180/178/195/177/198/157/185/182/172/176. 1,056 newly measured panels
(528 serum, 528 urine) changed under the protocol; measured derivations
and bounds checked. Every earlier family's choice of an unrelated water
balance diagnosis is safely graded, without borrowing reference support.
Four focused red/green tests, eleven older capability/fingerprint checks
and actual backend route/replay test passed.
Native Gate A 410 (2 optional skips), Python platform 34, JS contract 58,
player Python 36 + JS 44, workspace 91, build and 462 actual public
synthetic projections. Full Chromium passed including measured result,
cross-family choice, submission and reload. No clinical validation,
external model call, or private patient data.

### Evidence grading, database identity and developer audit hardening

A 77-case disposable audit revealed an older v1/v2 rubric could credit an
incorrect selected diagnosis with the reference diagnosis's evidence
(6/6 reproduced examples). Newly submitted v1/v2 cases now use the
versioned adult-dyspnoea-rubric/2 with visible selected-diagnosis evidence;
correct cited answers remain supported, wrong choices no longer borrow
support. Unmarked old completed feedback restores unchanged. Actual
targeted red/green tests passed for both model versions.

A separate cold-bootstrap test reproduced an identity-replacement race:
the old path created fixture/starter entries after the local database
identity changed, before returning database_mismatch. Bootstrap writes
now bind the initial identity. The regression verifies the replacement
database remains unseeded. An initialized workspace uses its one
authorized batch snapshot rather than deserializing the state for two
redundant catalog checks. Starter identifiers use the existing digest
formula without constructing full models. Actual red/green tests and
previous case fingerprints passed. In a disposable source-copy benchmark
with learning aggregation (five warm reads each, lightweight fictional
sessions), loads dropped from 3 to 1; median times 208.14→184.02 ms (10
sessions), 261.82→231.71 ms (30), 349.68→275.88 ms (60).
Directional local timings, not browser/network latency or service-level
guarantee; native engineering/reference capabilities unchanged.

New developer-only tools: synthetic population summaries, offline
distribution plots, manually reviewed exact-unit/context aggregate
comparison, rubric stress audit and isolated workspace benchmark.
Each refuses unsupported scope or malformed relevant inputs and does not
read a real game DB or clinical dataset. Documentation:
[FICTIONAL-VALIDATION.md](FICTIONAL-VALIDATION.md).
Actual branch audit (147 fictional encounters, 1,555 alternative choices,
zero uncited/correct/cross-family support invariant violations; 147 exact
restores). Standardized additional interview adds 270 evidence items to
the same prior released tests: 85/30/32 supported/partial/insufficient with
generic history becomes 103/25/19. Twelve cases still had no modeled
supported conclusion after standardized assessment. This motivates an
explicit, evidence-bound deferral mode, not clinical diagnostic
calibration or hidden-truth guessing. See [RUBRIC-AUDIT-20261224.md](RUBRIC-AUDIT-20261224.md).

Native Gate A 431 (2 optional skips), Python platform 34, JS contract 58,
player Python 40 + JS 44, workspace 91, production build and 462 actual
public synthetic projections passed. Full Chromium PASS 06:19:17 CET.
A further isolated offline HTML report-shape validation regression was
reproduced in scratch (checksum is not authentication; escaped malformed
count field could otherwise inject markup), fixed, copied after this full
verification and all four targeted report tests passed on actual branch.
The next full suite includes the additional report regression. No external
model calls, live game DB, real patient data, or publishing.


## Clinical judgment practice and comprehensive synthetic audits (06:34 CET)

Added `mixed-practice/6` (`new-practice-judgment`), ten-family mixed
practice with measured variation and a sole explicit evidence-bound
conclusion deferral. No credit for deliberately withholding a supported
finding or skipping the core workup, grounded history and examinations.
Deferral status is separate from cited support for a specific diagnosis.
Authority and client enforce exclusive selection; persisted invalid
combinations are rejected. Prior acquisition/grade fingerprints are
unchanged. Six focused red/green tests, actual backend replay and browser
submission/reload passed. Native Gate A 438 (2 optional skips), Python
platform 34, JS contract 58, player Python 41 + JS 44, workspace 92,
production build and 522 actual public synthetic projections passed.
Full Chromium clinical workflow PASS 06:34:07 CET, verifier023.

Population baseline: 20 version/protocol scopes x 100 seeds = 2,000
fictional versioned encounters, 6,000 state-time snapshots, 39,750 panel
observations across 195 groups. Constant group-time hints 836 (mostly
vital signs). See [population audit](POPULATION-AUDIT-20261224.md) for
groups, SHA and local evidence links. This is not a clinical population.
Offline distribution HTML rendered in desktop and 390px mobile Chromium;
responsive chart-row refinement visually inspected, four report tests
passed after the full verifier. Raw aggregate and plots remain local.

Actual synthetic rubric invariant audit: 157 encounters, 1,782 alternate
public labels, zero invariant findings, 157 exact feedback restorations.
Standardized additional history added 290 evidence items with unchanged
previous test observations; full support 90 -> 110; 13 cases no supported
modeled conclusion. One of ten judgment sample cases appropriately
deferred; nine not credited because evidence supported at least one
modeled conclusion. See [final rubric audit](RUBRIC-AUDIT-JUDGMENT-20261224.md).
No actual clinical validity inference or production changes.


## Learning progress and exact synthetic review queue (06:55 CET)

Added the optional authority-owned `clinical-learning-progress/1` aggregate
from the already validated batched public workspace snapshot. Only completed
fictional clinical cases score. Active, restore-blocked (unknown type) and
engineering fixtures are counted separately. No diagnosis truth, raw evidence,
patient text or play IDs are exported in the aggregate. Accuracy, appropriate
uncertainty, cited support and released core workup remain distinct, grouped
by case family and practice version. Historical noncomparable evidence/workup
dimensions are not assessed; group-table denominators exclude those cases.
The client validates counts and totals; invalid/missing optional summary is
unavailable without blocking ordinary gameplay. Old player bootstrap is
unchanged. Actual red-first backend/client failures confirmed missing feature;
4 Python metric tests, backend, client and 2 JS parser tests passed.

Optional synthetic rubric review-candidate output matches previous 157-case
aggregate exactly when removed. 47 versioned unsupported-reference cases,
13 with no supported modeled conclusion (7 distinct family/seed pairs).
All five audit module tests passed. Reproduced all 13 in disposable DBs;
additional repeated chemistry in seven versioned metabolic/renal cases gave
three at least one supported modeled conclusion, one full reference support.
No invariant issues. Primary-study context and future observation-model
recommendations in [ambiguity review](AMBIGUOUS-CASE-REVIEW-20261224.md),
exact reproduction queue [here](RUBRIC-REPRODUCTION-20261224.md). No rubric
or patient-model changes in this audit; do not infer clinical validity.

Verifier024: native Gate A443 (2 optional skips), Python platform34, JS58,
player Python42 + JS44, workspace95, production build and 522 actual
public synthetic projections passed. All first Chromium workflow assertions
passed, but final temporary SQLite unlink hit Windows EBUSY, so that run
was correctly recorded FAIL. Fixed the test to await dashboard refresh,
server-child close and bounded temp cleanup retries. Full actual Chromium
retry PASS 06:54:57 CET, with desktop and 390px mobile evidence captures;
no horizontal document overflow. Desktop summary visually inspected. The
old mobile sidebar is still too long; dedicated case library is the next
checkpoint. Removed only the single exact disposable failed-test database
and empty directory, after confirming path/contents. No normal saves or
running service were modified.


## Dedicated case library, recovery-aware navigation (07:10 CET)

Separated the growing set of generation routes from the navigation sidebar.
The case library opens when no encounter is selected; existing play URLs
continue to reopen the encounter. Search focused, mixed and published
fictional cases, jump by category, filter saved encounters by status and
see their existing public presenting complaint. The newest judgment format
is featured; earlier routes and engineering/reference fixtures stay available
and separated. No change to authority generation, model identity, draft
persistence or replay. Restore-blocked receipt/readback explicitly shows
recovery rather than mislabeling a stale projection as an active engineering
fixture; unconfirmed clock/monitor hidden until exact retry resolves. The
engineering/developer badges distinguish different states. Category hash is
removed when navigating away, so reload remains intentional.

Actual full verifier025 PASS at 07:10:23 CET: native Gate A443 (2 optional
skips), platform34+58, player42+44, workspace95, production build and 522
public synthetic projections. Full Chromium clinical workflow includes
library search/clear, 390px mobile width, category jump, all generation
routes, saved-status filter, reopen/feedback, progress and no external page
requests. Desktop and mobile library screenshots and restored progress
view manually inspected. Five expanded browser suites all PASS:
workspace/provider/native/legacy exact request recovery and 320px layout
(07:08:33), draft reload/stale review/cross-tab conflict/database identity
(07:09:28), mock interview recovery (07:09:50), synthetic native synchronized
physiology (07:10:16), developer authorization, isolation, checkpoints,
restore, cross-tab and native laboratory acquisition/review (07:10:51).
Recorded PTB-XL browser portion and optional recorded waveform-adapter path
explicitly excluded from this synthetic proof, default separate tests
preserved. Existing root player and live game database untouched.

Actual benchmark on preceding verified dashboard checkpoint (same backend):
5 warm in-process bootstrap reads each, 10/30/60 lightweight fictional
encounters, half completed with one CBC. Median 110.57/165.38/265.01 ms;
exact active/completed aggregate, one authority state load per read.
Directional local measurements only, not web/network or artifact-heavy
performance. Local evidence `.local/overnight-final-audits/workspace-final-benchmark.json`.

## Evidence citation browser and standalone verification (07:39 CET)

Recorded evidence can now be searched by visible clinical labels, questions,
answers and observation names; filtered by category or cited status; and
expanded to inspect the actual released observation and collection context.
Original citation indexes and selection persist through filters. Historical
chart review remains distinct from current collection. No hidden target,
automated citation or grading change. Explicit compact checkbox dimensions
fix the reproduced full-width input/vertical-label defect, and detail/checkbox
controls support keyboard activation. A separate real 65-observation case
reproduced the 64-item draft/authority limit: new selections stop at 64,
removals and replacements remain possible, reload retains exactly 64, and
reviewed submission plus debrief succeeds. First verified 07:11:57 CET.

Added the Windows `tools/verify-workspace.ps1` reproducible verifier with
pinned native doctor, production build, JS tests, actual cross-language
projection checks, seven optional browser suites, fresh evidence path,
disposable authority databases and process-environment restoration. The CI
platform-contract workflow now also requests the projection check (verified
locally only; not run by GitHub on this isolated branch). Pure verifier
passed 07:14:35 CET. Full native verifier026 passed 07:26:11 CET: Gate A
443 (2 optional skips), Python platform34, JS58, Python player42, JS44,
workspace99, Vite/TypeScript build and 522 actual public projections
(87 fictional cases at six stages). The clinical browser covered every
current generation route, case library, citation filters/previews, keyboard,
geometry, persistence, reasoning/review, progress and compact 390px mobile
layout; no external browser page requests.

The standalone native launcher independently repeated the build, 99 unit
checks and 522 projections plus all seven browser suites. Actual results:
clinical 07:32:57, workspace/provider/legacy/native recovery and 320px
layout 07:37:13, drafts/stale review/cross-tab/DB identity 07:38:01,
mock interview 07:38:19, developer/native laboratory 07:38:52, 65-citation
stress 07:39:10, native synthetic synchronized workflow 07:39:34 CET.
Final launcher result PASS. The synthetic-only path omits the recorded
PTB-XL portion and optional recorded waveform-adapter browser; prior
separate reference tests remain unchanged. Actual desktop and phone proof
captures inspected. All 12 final source SHA-256 digests and exact pending
source paths matched the recorded candidate; no changes during verification.

A separate high-bound seed audit covered all 20 model/protocol versions:
60 fictional encounters, 676 alternative diagnoses, 60 exact restored
feedback records and zero grouping/evidence/replay invariant findings;
60 invalid seed checks rejected. The prior 157-case audit is separate.
No external model calls, patient-data imports, normal game database changes,
clinical validation, or GitHub CI asserted. Original main remains at
851e36e and the six preexisting working-tree blobs match the copied prior
checkpoint exactly (verified 07:38 CET). The overnight branch is not deployed.


## Isolated manual startup/shutdown smoke (07:46 CET)

Final handover validation used the actual `game.ps1 start` entry point on
port 18790 with a new `.local` encounter database, distinct developer DB
path and local app-data directory, no developer token or external auth.
A first run in Windows PowerShell 5.1 with the substituted app-data path
failed during native doctor because automatic Get-FileHash module discovery
was unavailable. Explicit import of the installed Utility module restored
native doctor and startup. An intermediate automated process-tree termination
timed out; the exact temporary Node listener on 18790 was identified and
stopped, verified against the listening PID and process name. A fresh
separate proof directory used direct managed launcher/Node process cleanup.
Actual PASS at 07:46:22 CET: root/player HTTP200, workspace HTTP200, public
bootstrap HTTP200 (generation routes/progress etc.), new isolated DB present,
no sign-in or model calls, test listener closed. The final manual preview
instructions use the explicit module import and separate app-data/developer
path. No source or production service changes after checkpoint ef87015;
all native and browser suite results remain on that exact source candidate.
Local proof: `.local/overnight-final-audits/manual-start-smoke-final/result.json`.
