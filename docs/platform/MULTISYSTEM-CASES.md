# Mixed chronic/acute teaching cases (v7)

## Scope and compatibility

`adult-multisystem-v7` is a new diagnosis-only, fictional case family. It
combines the v5 chronic iron/inflammation mechanism and v6 acute volume/glucose
mechanism without changing the prior six saved-case versions or their rubrics.
Start it using **Generate mixed-system assessment** (`new-multisystem`).
The authority chooses a deterministic seeded profile, not a medical population
sample. No real patient records, live LLM inference or treatment modeling are
involved in this addition.

Six patterns, equally represented by seed remainder, combine iron deficiency,
anaemia of inflammation, or coexistence with a primary fluid-intake deficit
or a non-ketotic hyperglycaemia drive. The latter creates a secondary osmotic
loss but does not automatically add the separate primary deficit diagnosis.
There can therefore be two or three reference diagnoses. The existing
backend already supported up to two concurrent diagnoses; the React draft,
review and submission previously silently represented only one. The new
optional second field survives storage/reload, participates in the revision
bound review, rejects duplicate or unsupported labels, and is omitted from
legacy drafts when unused. The second choice is not allowed without the first.
Existing archived encounters keep their original interpretation.

## Integration, not independent disease switches

- v5's demographic and chronic phenotype provide one age/sex, iron stores,
  inflammation, marrow drive, initial red-cell quantity and cell volume.
  A separately hashed v6 profile is selected to match sex for its baseline
  renal measures. This is a deterministic bounded search, not demographic
  inference. The v6 profile's independent pulse and age are not used in v7.
- The six-hour v6 acute trajectory is retained. The final pulse is the chronic
  compensated pulse plus exactly one acute deficit term; no second baseline
  pulse is added. Blood pressure, glucose, urine and kidney chemistry share
  the acute composition. The ECG provider samples that same state.
- At a fixed chronic RBC amount and MCV, the assumed plasma contraction is
  `p = 0.16 * fluid_deficit`. The blood-concentration factor is
  `1/(Hct0 + (1-Hct0)*(1-p))` and the plasma factor is `1/(1-p)`.
  One concentration projection adjusts RBC count, haemoglobin, white cells,
  platelets, albumin and total protein. Derived Hct/MCH/MCHC use the released
  rounded values. This does not model new red cells.
- In the bounded six-hour interval, a fixed circulating-amount approximation
  also changes ferritin, iron, transferrin, soluble transferrin receptor and
  CRP concentrations. Transferrin saturation is recomputed from the released
  iron and transferrin. Binding changes, protein redistribution, red-cell
  swelling, acute inflammation kinetics, hormone/electrolyte regulation,
  organ pathology and true plasma-volume measurement are not represented.
  In particular, the 0.16 coefficient is a teaching assumption, not a
  dehydration estimator or correction for real results.
- Older v3-derived baseline values for unaffected systems remain simplified.
  Pallor is an illustrative threshold proxy, not a validated physical sign.
  Chronic exertional symptoms remain distinct from the recent thirst and
  volume/glucose symptoms. Patient history varies with the pinned v5 profile;
  unrelated/unknown history stays unknown.

## Clinical grading and uncertainty

The v7 rubric is `adult-multisystem-rubric/1`. Its evidence binding uses
released, cited observations, checked against the exact modeled panel schema,
rather than the hidden pathology labels. It checks CBC, iron studies, ferritin,
CRP, soluble receptor, chemistry, urine and authored symptom/exam findings.
Duplicate, missing, invalid-unit or nonfinite measurements cannot establish
a finding. A supported rubric pathway is **not** a clinically sufficient
diagnosis. The reference/accuracy dimension is separate from cited support
and completed workup.

An important teaching case is near-threshold pre-depletion anaemia: a simulated
plasma-volume shift can mask low measured Hb. The debrief marks justified
uncertainty when the learner cites a valid normal CBC and corroborates the
acute cause without asserting the hidden chronic mechanism. The reference
still identifies that latent chronic mechanism and explicitly says measured
concentration is not production. Similarly, evidence of anaemia without
a supported cause can justify uncertainty. Correct guessing remains distinct
from supported reasoning. The model does not declare a cause of iron deficiency,
inflammation, diabetes type or clinical kidney injury.

## Synthetic population sweep

2,400 profiles (400 per pattern; all 39 ages in each group), at 5-minute
capture and final six-hour time. Hb in g/L. The values are generated model
checks, not patient data or population frequencies.

| Chronic + acute | Pre-shift Hb | Captured Hb | 6 h Hb | Normal Hb at capture / 6 h | HR at capture / 6 h (1/min) | Creatinine at capture (umol/L) | Glucose (mmol/L) |
|---|---:|---:|---:|---:|---:|---:|---:|
| Iron + intake deficit | 86–129 | 93–138 | 94–140 | 98 / 125 | 87–119 / 91–123 | 78.8–128.4 | 4.50–6.19 |
| Inflammation + intake deficit | 91–129 | 97–138 | 99–140 | 130 / 159 | 89–123 / 92–127 | 78.5–128.4 | 4.51–6.20 |
| Both + intake deficit | 74–122 | 80–128 | 81–130 | 1 / 2 | 94–125 / 98–129 | 78.2–128.8 | 4.51–6.20 |
| Iron + hyperglycaemia | 87–129 | 88–131 | 89–132 | 14 / 24 | 73–101 / 74–105 | 59.1–102.6 | 12.28–20.49 |
| Inflammation + hyperglycaemia | 88–129 | 89–131 | 90–133 | 16 / 31 | 73–104 / 74–108 | 58.7–102.4 | 12.18–20.52 |
| Both + hyperglycaemia | 76–122 | 77–124 | 77–125 | 0 / 0 | 79–107 / 79–110 | 57.7–104.0 | 12.05–20.57 |

"Normal" uses the project's illustrative sex-specific Hb lower boundary.
The observed frequency of masking is an artefact of the selected near-threshold
profiles and concentration coefficient, **not an incidence estimate**.
The sweep tests for overlaps and identities, not diagnostic accuracy;
very low example transferrin saturation and high-end heart rates are
bounded illustrative outputs, not data-derived distributions. The model
does not generally support inference outside these six combinations.

## Qualitative evidence and scope

- Jimenez et al. (1999), [PMID 10367716](https://pubmed.ncbi.nlm.nih.gov/10367716/):
  controlled hydration variation in eight trained men; measured plasma
  volume and blood concentrations. Different exposures led to different
  plasma-volume responses. This supports separating concentration and quantity,
  not transferring a fitted effect to fictional patients.
- [PMID 38786740](https://pubmed.ncbi.nlm.nih.gov/38786740/) (2024), randomized
  crossover pilot in healthy volunteers: hydration-dependent Hb/Hct dilution
  with certain fluid conditions; not a universal dehydration response.
- [PMID 39420215](https://pubmed.ncbi.nlm.nih.gov/39420215/) (2024), mild
  fasting-related hydration changes did not significantly alter Hb/Hct in that
  experiment; an important limit on interpreting the fixed contraction proxy.
- Skikne et al. (2011), [PMID 21812017](https://pubmed.ncbi.nlm.nih.gov/21812017/):
  prospective comparison of soluble transferrin receptor and iron markers
  for iron deficiency/inflammatory anaemia; supports the diagnostic ambiguity,
  not exact threshold validation for this simulation.
- [PMID 32386325](https://pubmed.ncbi.nlm.nih.gov/32386325/), exploratory
  glucose-associated diuresis experiment; supports the direction of the
  interaction, not the numerical v6 model.
- See [VARIED-ANAEMIA.md](VARIED-ANAEMIA.md) and
  [METABOLIC-CASES.md](METABOLIC-CASES.md) for prior evidence and limits.

## Verification

Eight focused Gate A tests passed, including profile identity/limit checks,
CBC and iron identities, grouped age variation, no hidden label as evidence,
strict panel validation, compound history, timed laboratory and ECG capture,
masked-Hb uncertainty, three-cause submission and durable recovery.
Red-first tests identified the missing model and second concurrent UI field.
After changes, focused workspace (19 tests), player backend (6 tests), and
production build passed. Full regression and actual browser checks are
recorded in [OVERNIGHT-DEVELOPMENT.md](OVERNIGHT-DEVELOPMENT.md).
