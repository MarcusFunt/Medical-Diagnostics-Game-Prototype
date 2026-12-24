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
