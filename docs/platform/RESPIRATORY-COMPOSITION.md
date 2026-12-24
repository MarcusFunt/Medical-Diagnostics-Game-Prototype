# Respiratory gas-exchange foundation

This is an isolated mechanism module, **not yet a playable case family**.
It does not change any existing case version. It is an engineering teaching
approximation, not a medical model or guide for deciding clinical care.

## Mechanism

`respiratory_pathology.py` combines two normalized component drives
(infectious gas-exchange impairment and obstruction). Independent baseline
airway/ventilatory reserve, mismatch response, respiratory drive, baseline
blood gas and respiratory/heart-rate terms prevent a single severity
number from fixing every observation.

- Shared mismatch index: `1 - (1-.75*infection)*(1-.55*obstruction)`.
  This is not a measured shunt fraction or V/Q ratio. The illustrative
  alveolar-arterial oxygen gradient is baseline gradient plus a bounded
  mismatch response. Both causes can contribute to one oxygenation deficit.
- Effective ventilation ratio relative to baseline:
  `1 + drive_gain*(.35*infection + .25*obstruction) - .22*obstruction^2/reserve`.
  The limitation may offset increasing effort. Rate is a separate proxy;
  respiratory rate is not a direct measurement of alveolar ventilation.
- PaCO2 is baseline PaCO2 divided by that ratio. A simplified room-air
  alveolar gas equation uses fixed inspired fraction 0.21, reference pressure
  760 mmHg, water vapor pressure 47 mmHg, and RQ 0.8. PaO2 is the resulting
  alveolar oxygen minus the A-a gradient. No elevations, oxygen delivery,
  ventilation interventions, diffusion solver or true shunt model.
- Standard Severinghaus oxygen dissociation equation:
  `SaO2[%] = 100*(PO2^3 + 150*PO2)/(PO2^3 + 150*PO2 + 23400)`.
  This is reference-condition blood binding, not a device/perfusion model.
  The approximate SpO2 projection rounds the same saturation, without
  independent measurement noise, pH/temperature shifts or other artifacts.
- A small acute bicarbonate-response proxy (0.1 times the PaCO2 change)
  is illustrative, without renal/time-dependent compensation. Henderson-
  Hasselbalch and total CO2 are calculated from the same rounded PaCO2 and
  bicarbonate for the reported ABG/chemistry values. The rounded report is
  intentionally not an independent chemistry instrument model.
- Heart and respiratory rates are bounded response proxies. Neither is
  currently attached to a real game case.

All coefficients except reference constants/equation are assumptions and
are not fitted to patient data. Generic composition checks bounds, types,
units and ownership, and fails closed on impossible inputs rather than
altering an observation to force a desired diagnosis.

## Synthetic sensitivity checks

12,000 deterministic samples (4,000 per pattern); pathology drives sampled
uniformly from .25–.9 and independent baseline parameters sampled over
their allowed ranges. Reported ranges below are raw, not rounded simulated
reports. These are engineering checks, never measured clinical distributions.

| Pattern | PaO2 mmHg | PaCO2 mmHg | pH | SaO2 % | Rate/min | Gradient mmHg |
|---|---:|---:|---:|---:|---:|---:|
| Infectious impairment | 69.527–99.576 | 26.193–42.535 | 7.350–7.582 | 93.674–97.719 | 16.061–26.691 | 9.154–36.106 |
| Obstruction | 61.115–99.036 | 31.503–50.375 | 7.300–7.514 | 91.029–97.682 | 16.260–27.568 | 7.635–30.216 |
| Combined | 61.777–101.543 | 24.559–47.465 | 7.312–7.602 | 91.283–97.845 | 18.815–33.525 | 11.928–41.160 |

Samples with PaCO2 >45: 0 / 50 / 2. None had PaO2 <60 in this particular
sample. The full corner grid covers more extreme parameter values than this
generation slice. Combined impairment can coexist with higher PaO2 because
increased modeled ventilation shifts alveolar oxygen; combined pathology
does not guarantee the lowest arterial oxygen on every independent profile.
For a playable bounded case, restrict the intended severity range and exclude
extreme or contradictory profiles explicitly; do not claim these frequency
counts as epidemiological evidence. Consider an independently drawn pneumonia
ventilation limitation later if the desired teaching slice requires
hypercapnic pneumonia; the current infection-only proxy intentionally favors
increased ventilation and cannot represent that presentation.

## Evidence

- [Severinghaus, J Appl Physiol 1979, PMID 35496](https://pubmed.ncbi.nlm.nih.gov/35496/)
  gives the reference dissociation expression.
- [PMID 1952203](https://pubmed.ncbi.nlm.nih.gov/1952203/) measured V/Q and
  shunt in 23 pneumonia inpatients; spontaneous and ventilated groups
  differed. The model's mismatch proxy is not a fit to these data.
- [PMID 9523367](https://pubmed.ncbi.nlm.nih.gov/9523367/) compared measured
  ventilation and gas exchange in mild asthma and healthy subjects; gas
  exchange does not map simply to spirometry.
- [PMID 8442590](https://pubmed.ncbi.nlm.nih.gov/8442590/) followed obstruction
  and V/Q characteristics in acute severe asthma. Its treated population is
  not this fictional non-ventilated case slice.
- [PMID 8129218](https://pubmed.ncbi.nlm.nih.gov/8129218/) prospective acute
  asthma episodes: dyspnoea alone did not identify specific abnormalities.
- [PMID 22677348](https://pubmed.ncbi.nlm.nih.gov/22677348/) reported both
  low and high PaCO2 in hospitalized pneumonia, which is an important
  limitation of the current narrowed infectious proxy.

For the public MIMIC-IV Demo 2.2 coverage audit, see
[OVERNIGHT-DEVELOPMENT.md](OVERNIGHT-DEVELOPMENT.md). Its small coded cohorts
and missing oxygen-support context cannot be used to fit this room-air model.

## Next integration

Keep all v1-v7 replay and grading intact. Add a new pinned respiratory
profile with independent demographics, disease severity and reserve;
derive exam, symptom history, ABG, SpO2 and ECG from a common state and
separate knowledge. Chest radiograph is a fictional written report, and
any asthma distinction must depend on actual observations (not a label
or gas value alone). Consider a prior documented variable-airflow history,
not a forced respiratory test or clinical treatment. Establish a separate
rubric and generation action, full recovery and negative-evidence tests.


## Varied respiratory profile generator (separate checkpoint)

`respiratory_population.py` pins a seeded fictional demographic, independent
severity, ventilatory reserve, mismatch, response and history profile in three
patterns: infectious impairment, obstruction, and coexistence. It uses the
mechanism above over six illustrative hours. The exact profile is intended
to be checked against the seed by the future authority adapter. It is not
yet a playable version. Age/sex draws don't encode the pattern. Bounded
rejection selects profiles with PaO2 >=64, pH 7.32–7.53 and PaCO2 <=49 at
start, midpoint and end. The rejection margin is for a chosen non-extreme
teaching slice, not a medical triage criterion. No concentration value is
clamped to obtain it. The course then clips at six hours; small independent
obstruction changes (including slight improvement without intervention)
are artificial variation, not a clinical natural-history model.

The symptom/exam/radiograph flags are independent draws conditional on the
latent pattern and severity. Neither prior nor present wheezing is a perfect
indicator of obstruction, infection-only can show wheezing, and some
infection cases have no focal examination or radiographic opacity. The
asthma-only slice has no modeled focal radiographic opacity. Subjective fever,
phlegm and pleuritic symptoms are imperfect. CRP and white cells are
independent baseline/response projections with overlap. No image, spirometry,
bronchodilator response, bacterial cause, chronic asthma confirmation or
actual patient trajectory has been generated. The report text describes
symptoms rather than disclosing the reference diagnosis.

1,200 profiles, 400/pattern, 25 time samples each (30,000 evaluations), all
39 ages in each pattern, no violation of the broad gas envelope PaO2 >=60,
pH 7.30–7.55, PaCO2 <=50. These are engineering checks, not observed patients.

| Pattern | Initial PaO2 | Initial PaCO2 | Initial CRP | WBC | Temp (C) | Present wheeze | Prior wheeze | Focal exam | Opacity | PaO2 change (6h) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Infectious | 74.6–96.6 | 28.9–39.4 | 3.2–80.4 | 5.1–13.3 | 36.8–38.3 | 107 | 64 | 285 | 353 | -2.0 to +0.2 |
| Obstructive | 71.7–96.0 | 33.4–44.3 | 0.4–8.0 | 4.9–10.5 | 36.5–37.1 | 319 | 291 | 0 | 0 | -3.0 to +1.1 |
| Both | 64.3–96.3 | 27.9–40.1 | 3.1–77.3 | 5.6–14.5 | 36.7–38.4 | 294 | 304 | 303 | 339 | -2.1 to +0.6 |

Unit: pressure mmHg, CRP mg/L, WBC 10^9/L. Counts are out of 400. These
frequencies are deliberately chosen model stimuli, not a clinical incidence
estimate. Narrow case acceptance limits CO2 retention in the sampled slice;
hypercapnic pneumonia and severe asthma are not modeled by the playable plan.

### Integration acceptance for next iteration

1. New `adult-respiratory-v8` constant in SIGNAL_MODELS, new explicit
   generation route, case ID and label. Preserve v1–v7 and historical
   rubric versions. Snapshot includes pinned asthma flag and independent
   `state.airway_wheeze` / `state.radiographic_opacity` categorical records;
   retain focal exam separately, baseline other systems from normal v3.
2. New shared-patient value projection uses the same captured blood gas,
   CBC, chemistry, vitals, ECG and inflammatory state; make CRP a managed
   lab for the new version. Release at existing capture/release boundaries.
   Chest radiograph is a written report based on its own state, not the
   auscultation flag. Respiratory exam uses both focal and diffuse findings.
3. Patient history returns actual authored reports. Keep unrelated past
   disease/family history unknown. Version-scope recognition of explicit
   wheezing or chest tightness to the existing breath/history topics; do not
   change historic topic IDs, previous replay or the model gateway allowlist.
4. New visible-evidence rubric: focal opacity plus compatible respiratory
   history supports pneumonia; prior episodic wheeze plus current diffuse
   wheezing supports the obstructive asthma pattern. Both are model-specific
   suggestive paths, not clinical diagnostic criteria. ABG/SpO2 are severity
   evidence, not proof of cause. No disease-specific support from hidden truth.
   Report ambiguity if discordant or incomplete findings; no forced
   spirometry or medical advice. Wrong diagnosis must not borrow correct
   disease's support. Distinguish correct guess, workup, cited support and
   uncertainty independently. Explicitly acknowledge no definitive asthma
   confirmation or organism evidence in this narrowed teaching slice.
5. Test generation, pinned nested types, old replay, separate exam/x-ray
   flags, history, ABG algebra/ECG capture time, feedback, wrong diagnoses,
   timed repeat capture and reload. Add explicit backend/browser generation
   path and full native/contract/player/browser verifier. No live model or
   clinical validation claim.


## Playable v8 candidate (verification pending)

The new explicit **Generate respiratory assessment** action is now wired to
`adult-respiratory-v8` and `adult-respiratory-rubric/1`. Old generation
routes and model IDs are unchanged. Shared values project the same gas
mechanism into ABG, total CO2, SpO2, pulse/ECG, temperature and inflammatory
observations. The radiograph and auscultation are independently sourced
observations; CRP is a managed capture with the existing acquisition binding.
Ferritin is not offered in this narrow model because iron physiology is not
modeled here. Other unrelated v3 baseline systems remain simplified. No
clinical assessment of these fictional parameter ranges is implied.

Version-scoped deterministic classification recognizes current wheeze vs
prior episodic symptoms using the existing breath/history topics. Unrelated
past conditions stay unknown, and the external model-gateway vocabulary
has not changed. The new rubric separates accuracy, workup and cited evidence.
For this teaching slice, focal opacity with compatible history or focal
crackles is a suggestive pneumonia pathway; reported prior episodic wheeze
and current diffuse expiratory wheeze are a suggestive obstruction pathway.
Neither is a clinically validated diagnostic rule. Gas changes quantify
modeled respiratory disturbance rather than establishing cause. Discordant
findings can make a correct guess unsupported; the debrief discloses that
no definitive asthma confirmation, organism identification or treatment
is modeled. All clinical data remains fictional.

Seven focused Gate A case tests passed: pinned profile, separate exam/x-ray
flags, scoped history, timed ABG/chemistry/CRP and ECG, two-cause submission,
wrong or gas-only evidence, repeated capture and discordant wheeze
feedback, reload. Focused workspace client (15 tests), player backend
(7 tests) and build passed. Full durable verifier 006 is RUNNING; no final
approval or commit until the full suite and browser are confirmed.

Verification completed: native Gate A 281 (2 skips), platform Python 26/JS
58, player Python 22/JS 42, workspace 66 and build passed; real browser
passed after correcting test-only Unicode CO2 selectors. See overnight log.
