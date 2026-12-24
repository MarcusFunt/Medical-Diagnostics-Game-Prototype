# Acid-base composition foundation

Mechanism-only module `acid_base_pathology.py`, not yet a playable case
family. It does not change older non-ketotic v3/v6/v7 or respiratory models.
All case-state outputs are fictional teaching approximations, not clinical
guidance, diagnostic rules, outcome prediction or treatment models.

## Why this extension

The game needs coherent blood gas and chemistry evidence across overlapping
causes, while avoiding a unique diagnostic marker per condition. In actual
observations, blood beta-hydroxybutyrate is not a unique predictor of pH or
bicarbonate, lactate may be elevated in ketoacidosis without proving an
independent hypoperfusion cause, and a measured anion gap depends on
albumin and other ions. This makes the problem suitable for a richer
diagnostic game.

## Model

- Independently selected normalized ketotic-hyperglycaemic and lactate
  drives feed one acid-base state. Beta-hydroxybutyrate = baseline + 5.5 times
  ketotic drive. Lactate = baseline + 4.5 times independent lactate drive
  + an independently varied ketotic-associated contribution. Glucose
  changes through both pathways but only the ketotic slice is intended to
  be overtly hyperglycaemic. The lactate drive represents an additional
  modeled acid contribution, not a diagnosis of shock or a proven cause.
- Excess beta-hydroxybutyrate and lactate are converted to illustrative
  equivalent acid burdens using independently varied scales; a third
  bounded unmeasured-acid proxy is also included. Bicarbonate is baseline
  minus the combined equivalent burden. This is intentionally a simplified
  algebraic buffer proxy, **not** a chemical species/ion transport solver.
  Beta-hydroxybutyrate is not exactly total ketoacid; lactate alone does not
  explain the full measured anion gap.
- The empirical metabolic-acidosis compensation relationship
  `target PaCO2 = 1.5 * HCO3 + 8 + offset` is blended in as the modeled
  burden increases, with a bounded independently chosen offset and a cap at
  the pre-disorder baseline PaCO2. This is a pedagogical compensation proxy,
  not a clinical management target. Neither actual ventilation, renal
  compensation nor coexisting respiratory disease is modeled here.
- Arterial pH and serum total CO2 are derived from the same bicarbonate and
  PaCO2 via Henderson-Hasselbalch and dissolved CO2. Reference room-air
  arterial oxygen is derived through the same reference assumptions and
  standard saturation expression as the respiratory foundation; there is
  no pH-dependent binding correction, hypoxia inferred from lactate, or
  independent pulse-ox instrument model.
- The background anion gap varies with albumin and an independent initial
  gap. A variable retained-acid contribution is added. Chloride is the
  balancing observation so the gap matches `Na - Cl - serum total CO2`.
  An additional illustrative albumin-adjusted gap uses
  `AG + 0.25 * (40 - albumin[g/L])` (Figge et al.). Changing albumin can
  therefore change the observed gap without changing the model's pH. This
  is algebraic consistency, not a complete electroneutrality/strong-ion or
  free-water model. Albumin itself can affect real acid-base balance beyond
  the simplified gap correction; that mechanism is omitted.
- Sodium and potassium vary within independent bounded baselines, with no
  simulated redistribution, total-body depletion, osmotic correction or
  treatment. No BUN/creatinine or fluid-loss model is attached to this
  mechanism yet. Albumin plus globulin gives total protein; the game must
  not combine this with an independent contradictory protein state.
- PaCO2, PaO2, bicarbonate, pH, total CO2, Na, Cl, albumin and both gap values
  are re-derived consistently at the rounded report boundary. Respiratory
  rate and pulse are simplified response terms; no depth waveform or actual
  clinical device noise is represented.

All numerical severity/response scales are invented teaching stimuli,
not clinical coefficients. Do not equate any test result with unique etiology.

## 12,000 synthetic mechanism sensitivity profiles

4,000 per pattern. Ketotic drives uniform .58–.95, independent lactate
drives .65–.95; each baseline parameter drawn independently over registered
bounds. Observed ranges are raw model values, not clinical data.

| Pattern | BHB mmol/L | Lactate mmol/L | Glucose mmol/L | HCO3 mmol/L | PaCO2 mmHg | pH | AG mmol/L | Adjusted AG |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Ketotic | 3.309–5.976 | .623–4.257 | 11.556–17.832 | 12.638–23.103 | 25.719–41.947 | 7.277–7.396 | 7.610–22.700 | 10.128–22.518 |
| Independent lactate | .100–.800 | 3.578–5.770 | 6.460–9.317 | 16.854–23.359 | 32.465–41.980 | 7.311–7.402 | 6.202–18.817 | 9.587–17.957 |
| Both | 3.330–6.001 | 3.678–8.245 | 13.633–20.333 | 9.278–20.009 | 21.640–38.502 | 7.221–7.358 | 8.905–26.202 | 11.675–25.398 |

An illustrative future case-selection envelope (HCO3 11–20, pH >=7.20 and
<7.35, PaCO2 >=18) accepted 2,963 / 1,126 / 3,903 samples respectively.
Lactate >=3 was present in 669 ketotic-only mechanism draws as well as all
independent-lactate and combined draws; observed AG <=12 in 827 / 1,811 / 141.
These engineering counts demonstrate designed ambiguity, not observed
prevalence, clinical criteria or disease severity. Do not incorrectly teach that
elevated lactate implies a separate cause beyond ketoacidosis.

## Primary research and limits

- [PMID 21955959](https://pubmed.ncbi.nlm.nih.gov/21955959/): 54 prospectively
  assessed DKA patients; BHB had weak correlations with pH, bicarbonate and
  anion gap. Supports independent response variability rather than using a
  ketone concentration as a deterministic severity score.
- [PMID 18184896](https://pubmed.ncbi.nlm.nih.gov/18184896/): observed weak
  glucose/ketone relationships and variable ketone/bicarbonate relationship
  in DKA records, including other acid-base processes. No thresholds or
  patient-specific predictions are being validated here.
- [PMID 22033060](https://pubmed.ncbi.nlm.nih.gov/22033060/): 68 DKA episodes
  with frequent lactate elevation; discusses altered metabolism in addition
  to hypoperfusion. No outcome predictions or prevalence figures were
  transferred into the fictional draw model.
- [PMID 9142581](https://pubmed.ncbi.nlm.nih.gov/9142581/): prospective
  critical-care sample showed broad association and limited sensitivity of
  AG for lactate elevation. Supports separate laboratory observations.
- [PMID 9824071](https://pubmed.ncbi.nlm.nih.gov/9824071/) and
  [PMID 16310513](https://pubmed.ncbi.nlm.nih.gov/16310513/): observed
  albumin's effect on the measured gap. Reference correction is an
  approximation, not an individualized strong-ion calculation.
- [PMID 6016545](https://pubmed.ncbi.nlm.nih.gov/6016545/): original
  Albert/Dell/Winters acid-base relationship. Empirical compensation is
  used as a teaching reference only; not a ventilation or treatment target.
- [PMID 27331169](https://pubmed.ncbi.nlm.nih.gov/27331169/): prospective
  comparison of blood BHB and urine dipstick ketone detection; these are
  different analytes. A future case should offer blood BHB rather than
  presenting a fixed false-negative or derived urine ketone result.

## Next case design

Build a new explicit v9 family with independent seeded profiles satisfying
a bounded teaching envelope throughout the selected time course. Do not
change v3/v6/v7 non-ketotic urine behavior or v8 respiratory case replay.
Use a case-version-scoped catalog for new diagnostic concepts rather than
changing old diagnosis lists. Distinguish ketotic hyperglycaemic metabolic
acidosis from a lactate-associated **contribution**, and do not require a
learner to infer an independent cause when the available observations cannot
distinguish it from secondary lactate in ketoacidosis. Include a defensible
uncertainty state when both contributors are observed. Offer managed blood
BHB and lactate with units and capture/release provenance and a model-specific
chemistry gap projection; no false normal urine ketone or unsupported
etiologic test. Keep actual treatment, diabetes type and serious cause
identification outside this simulation. Use only deterministic synthetic
fixtures and source-backed qualitative mechanism descriptions.
