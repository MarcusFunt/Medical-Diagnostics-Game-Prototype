# Adult metabolic assessment (adult-metabolic-v6)

The new **Generate metabolic assessment** action opens isolated, fictional
cases of a primary fluid deficit, non-ketotic hyperglycaemia, or both. It
registers a new model and new start route; the prior v1-v5 models, their
starter cases, and replay keys are unchanged. The earlier mechanism-only
acute_pathology.py now supplies the shared composition for this adapter.

## Model and boundaries

A seeded SHA-256 profile supplies independent age, sex, underlying baseline
and individual severity. The hidden pathology drives are pinned to this
profile and checked during reconstruction. The public player projection
contains only normal clinical presentation, current observations and released
investigations, never the phenotype or component selections.

The additive primary deficit and glucose drive feed shared derived state
through the dependency-ordered composition engine. A glucose excess above
an illustrative renal threshold causes a bounded secondary loss proxy. The
combined deficit acts on normalized perfusion, pulse, pressure, creatinine,
urea nitrogen, and urine specific gravity. Urea has an independent bounded
response coefficient because it is not itself a definitive volume marker.
Urine glucose derives from the same glucose state. This is a deliberately
non-ketotic model, not clinical advice or a model of diabetes type,
ketoacidosis, renal injury diagnosis, treatment or actual renal perfusion.

The model has a deliberately bounded six-hour teaching trajectory. Primary
deficit severity increases slightly, and secondary osmotic exposure rises
from 0.6 to 1.0; glucose drive remains fixed. After six hours the state is
held. The time dynamics and coefficients are illustrative, not estimates of
the rate of deterioration in a real patient.

A fluid-deficit proxy changes an assumed plasma fraction, at fixed red cell
amount and MCV. The blood-volume fraction is Hct0+(1-Hct0)*(1-p), the
plasma fraction is 1-p, and p=0.16*deficit (arbitrary teaching coefficient).
Hb, RBC, Hct, MCH, MCHC and blood-cell concentrations are derived together;
albumin and total protein use the separate plasma denominator. Other
physiology reuses the bounded v3 normal baseline. This is not a physiological
volume simulation, and no coefficient is fit from the studies below.

The original exposure/default urea coefficients of acute_pathology remain
available for engineering fixture tests. No native Pulse clinical mapping or
real patient data is introduced.

## Synthetic coverage sweep

1,200 deterministic fictional profiles, 400 per group (seed 0-1199),
initial measurements unless indicated. Group membership is deliberately
balanced for testing, not prevalence.

| Measurement | Primary volume deficit | Hyperglycaemia | Both |
|---|---:|---:|---:|
| Glucose mmol/L | 4.50-6.20 | 12.33-20.55 | 12.22-20.33 |
| Creatinine umol/L | 78.1-127.3 | 58.3-102.6 | 82.1-130.3 |
| Urea nitrogen mg/dL | 16.4-40.7 | 11.1-21.8 | 16.9-41.3 |
| Pulse /min | 81-108 | 67-91 | 83-109 |
| Systolic mmHg | 89-122 | 105-133 | 88-120 |
| Hb g/L | 145-157 | 140-149 | 146-157 |
| Hct % | 40.5-46.3 | 38.9-44.0 | 40.6-46.4 |
| Urine SG | 1.013-1.024 | 1.010-1.021 | 1.015-1.028 |
| Six-hour pulse change /min | +3 to +4 | +1 to +5 | +4 to +5 |
| Six-hour creatinine change umol/L | +5.6 | +1.3 to +6.2 | +5.7 to +7.1 |
| Distinct ages | 39 | 39 | 39 |
| Above modeled creatinine threshold | 255 | 0 | 306 |
| Above modeled urea threshold | 372 | 6 | 379 |

The initial urea coefficient made urea ranges perfectly disjoint; red-first
regression uncovered the issue, so individual response variation was added.
Glucose remains distinct because the candidate conditions explicitly concern
a modeled excess glucose drive, not diagnosis of a particular diabetes
etiology. Creatinine and urea remain correlated with deficit in this
simplification; no observed sensitivity or specificity is asserted.

## Evidence and timeline

The new adult-metabolic-rubric/1 assesses only cited observations. Incorrect
diagnoses cannot borrow support for the hidden reference case. The feedback
lists which modeled findings were cited and which required observations remain
missing. A correct answer with chemistry but no urine evidence can remain
unsupported by this rubric. The debrief does not diagnose actual kidney injury
or assign diabetes type. Separate workup completeness is maintained.

Gate A owns clinical time and captures, so chemistry and ECG released later
retain their collection-time values even after clinical state advances. Repeat
sampling gets a distinct acquisition ID and may produce different results.
The ECG remains an illustrative sinus signal at the captured heart rate.

## Qualitative source evidence

- [PMID 32386325](https://pubmed.ncbi.nlm.nih.gov/32386325/), exploratory
  study of hyperglycaemia and fluid kinetics; glucose-associated increased
  diuresis supports the qualitative coupling in a restricted context.
- [PMID 10367716](https://pubmed.ncbi.nlm.nih.gov/10367716/), measured changes
  in plasma volume, haemoglobin, haematocrit and protein during controlled
  hydration conditions in trained men. It motivates separate plasma and blood
  concentration denominators but does not estimate this fictional trajectory.
- [PMID 22370687](https://pubmed.ncbi.nlm.nih.gov/22370687/), analysis of
  different hemoconcentration/hemodilution factors for plasma components and
  whole blood during dialysis. Different compartments need different factors.
- [PMID 39267587](https://pubmed.ncbi.nlm.nih.gov/39267587/), study of effects
  of exercise-associated dehydration on central pressure in healthy adults.

These are qualitative references from abstracts, not calibration data.
The current thresholds, response ranges and closed-loop assumptions are
deliberately pedagogical.
