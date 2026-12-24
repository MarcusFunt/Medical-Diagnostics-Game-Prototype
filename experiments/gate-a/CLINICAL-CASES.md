# Fictional clinical case system

The React workspace starts these cases through the existing Gate A authority.
The case model lives in `clinical_cases.py`. A seed selects a versioned
adult presentation. The original patterns cover respiratory illness and anaemia.
The v3 model also includes volume depletion and hyperglycaemia. The v4 model
adds composable iron deficiency and anaemia of inflammation. See
[pathology composition](../../docs/platform/PATHOLOGY-COMPOSITION.md).
For the earlier models, see
[clinical ECG and urinalysis](../../docs/platform/CLINICAL-ECG-URINALYSIS.md).

| Pattern | Findings generated from the model | Core investigations |
| --- | --- | --- |
| Community-acquired pneumonia | Acute fever, cough, focal chest findings and a focal radiographic opacity | Chest radiograph |
| Iron deficiency anaemia | Gradual fatigue, pallor, low haemoglobin, small red cells and low ferritin | Full blood count and ferritin |
| Both | The corresponding respiratory and haematological findings | All three |

## State and release

- A published case is immutable and carries a model version. A generated case
  is automatically added to the library. Reusing the seed and version recreates
  the same case.
- The model supplies the initial presentation, subjective history, examination
  findings and investigation reports. The small simulated respiratory
  progression is bounded to the first six hours.
- Each order captures a snapshot five minutes after ordering. Release occurs
  after 15 minutes for blood count and ECG, 30 minutes for chest radiograph
  and CRP, or 60 minutes for ferritin. Chemistry releases after 30 minutes and
  arterial blood gas after 15 minutes in v2. V4 iron studies release after
  60 minutes and soluble transferrin receptor after 120 minutes. These are
  illustrative delays.
- The v2 and v3 blood count, chemistry and blood gas panels are derived from the
  shared patient snapshot. See [the panel model](../../docs/platform/CLINICAL-LAB-PANELS.md).
  Earlier cases retain their original panel definitions and saved evidence.
- Gate A records each released report and examination with a timestamp and
  checksum. The player cannot read pending captures or the hidden diagnosis.
- Submission binds the evidence available at the cutoff and closes pending
  orders. SQLite continuation checks protect recovery and command retries.

## Grading

The leading diagnosis and any concurrent diagnosis are compared with the
case's reference diagnoses. The differential is assessed for reference
coverage. Core investigation coverage uses released results. Evidence support
requires the relevant cited findings. Pneumonia requires a focal opacity and
respiratory history or examination findings. Iron deficiency anaemia requires
both low haemoglobin and low ferritin in the v3 rubric. The rubric assesses
support for the diagnoses the player submitted, including concurrent diagnoses.
Incomplete findings can support unspecified anaemia without establishing its
cause. The free-text explanation is retained without automatic clinical assessment.

New v3 submissions record `adult-acute-rubric-v3`. Previously completed
submissions retain their original rubric and remain recoverable. History
questions receive only the modeled facts relevant to the question. Unmodeled
history is reported as uncertain.

## Scope and sources

This is a fictional, bounded teaching model. It has not been clinically
validated. Values, reference intervals, progression and report text are
illustrative. No organism or cause of iron deficiency is inferred. Written
radiograph reports and earlier ECG reports have no image or waveform. The v3
ECG supplies a synthetic waveform. Native Pulse
encounters remain separate until a validated mapping is available.

The case design draws on [NICE NG250](https://www.nice.org.uk/guidance/NG250/chapter/recommendations)
and the [British Society of Gastroenterology guideline](https://gut.bmj.com/content/70/11/2030).
These references do not validate the simulated values or grading rubric.

## Verification

Run the Gate A tests from the repository root with

~~~powershell
python -m unittest discover -s experiments/gate-a -p test_clinical_cases.py -v
Set-Location .\experiments\platform-shell-spike
npm test
npm run build
npm run test:clinical-browser
~~~

The browser test uses an isolated database and an installed Chromium browser.
Set `CHROME_PATH` and `GAME_TEST_PYTHON` if needed. The test exercises a
combined case through interview, examination, timed reports, evidence
selection, submission, reload and generation.

## Extended fictional assessment families

The overnight development branch retains earlier case versions and their
immutable acquisition methods. New routes are opt-in:

| Model | Focus | Main represented observations |
| --- | --- | --- |
| adult-pathology-v5 | Varied iron deficiency / inflammatory anaemia | CBC, iron studies, inflammatory markers, overlapping histories |
| adult-metabolic-v6 | Volume depletion / hyperglycaemia | Shared circulation, chemistry, CBC and modeled urine glucose |
| adult-multisystem-v7 | Chronic anaemia plus acute metabolic changes | Combined blood concentration, circulation and chemistry |
| adult-respiratory-v8 | Pneumonia / asthma contributors | Shared vitals, gas exchange, ABG, written radiograph and examination |
| adult-acid-base-v9 | Ketotic / lactate-associated acidosis | Blood gas, chemistry, anion gap, BHB and lactate |
| adult-renal-v10 | Hypoperfusion / tubular injury | Serial creatinine, chemistry, optional prior creatinine, written sediment |
| adult-cardiac-v11 | Systolic pump / filling impairment | BNP, written echo measurements, written chest radiograph |

Each family has explicit investigation and examination capabilities;
unmodeled tests are not silently returned as normal. Model parameters,
observations, delays, and grading evidence pathways are authored rather
than clinically validated. The learner can cite released findings,
distinguish concurrent contributors, and receive feedback that separates
reference correctness from evidence sufficiency and workup coverage.

Mixed practice versions /1 and /2 select among five case families; /3
adds renal assessment. /2 and /3 include bounded fictional measurement
variation with preserved acquisition provenance; the case family is not
announced by name until feedback. A new protocol version is required to
add more families without reinterpreting earlier saved encounters.
See [overnight verification log](../../docs/platform/OVERNIGHT-DEVELOPMENT.md).

### Hepatobiliary assessment

The focused v12 route includes a managed liver-enzyme panel and
bilirubin-fraction panel, a general examination and abdominal
examination. The authored cellular-injury and impaired-excretion
components can coexist. Enzyme patterns overlap; the calculated ALT/ALP
R ratio describes compatible biochemical patterns, not a diagnosis of a
particular cause. A separately versioned public interview vocabulary
supports nausea, itching, dark urine, pale stool, jaundice and abdominal
discomfort without exposing latent truth to the model. Unmodeled
diagnostic workup and synthetic liver-function testing remain unavailable.

### Coupled cardiorenal assessment

Focused v13 combines systolic and/or filling impairment with a renal
clearance proxy and optional additional tubular impairment. Order BNP,
written echocardiography/radiograph, a narrow renal function panel, prior
creatinine and sediment. The broad heart-failure-like pattern, cardiac-
associated renal impairment and optional tubular component are separate
reference findings. The fictional evidence rubric does not treat concurrent
abnormalities as proof of clinically measured causal direction; actual
renal hemodynamics, eGFR, treatment response and other modalities are not
represented.

Mixed practice /4 adds cardiac, hepatobiliary and coupled cardiorenal
families, nine in total. The new measurement protocol preserves the
existing bounded variation and extends it to BNP, liver enzymes, bilirubin
fractions and the narrow renal panel. Derived results follow the rounded
observed primitives. Earlier practice formats remain replayable.

### Sodium/water balance assessment

Focused v14 models extrarenal solute loss, water retention or their
coexistence. Timed serum and spot urine panels provide overlapping
findings. Calculated osmolarity is distinguished from the authored measured
serum-osmolality proxy. Evidence pairing uses the actual collection time;
the fictional rubric requires a near-contemporaneous pair. A limited
version-scoped interview includes nausea, headache, confusion and fluid
loss. No clinical SIADH diagnosis, endocrine testing, dosing or treatment
simulation is implied.

Mixed practice /5 adds the sodium/water-balance family (ten modern
families in total) with bounded measured serum/urine variability. The
calculated osmolarities are recomputed from the observed rounded
primitives; observed pairing and provenance remain explicit. Previous
formats are still available and their saved acquisitions are immutable.

Historical v1/v2 dyspnoea cases now use a corrected selected-evidence
rubric for new submissions. Previously completed, unmarked legacy
feedback retains its original rubric and exact replay; do not compare
non-equivalent historical evidence scores as if they were revised scores.


### Clinical judgment practice

Mixed practice /6 uses the same ten latent family-selection domain as /5,
with a separate case identity and capture version. It adds a sole explicit
`unresolved_assessment` conclusion. Deferral is rewarded only when the
cited core tests, offered examinations and at least two grounded history
topics are complete and **no supported modeled diagnosis exists in all
released evidence**, including findings the learner chose not to cite.
It cannot coexist with an alternative or concurrent diagnosis. The feedback
reports appropriate uncertainty separately from evidence that supports a
specific diagnosis. Earlier cases and their grades remain unchanged.
This is a fictional rubric, not a clinical triage or diagnostic rule.
