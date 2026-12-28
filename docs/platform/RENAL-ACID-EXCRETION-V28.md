# Renal acid excretion in v28

The optional `adult-whole-body-v28` model adds three bounded mechanisms to the
v27 shared patient state. It preserves older model versions and their results.
The case library includes gastrointestinal alkali loss, impaired distal
acidification, proximal bicarbonate wasting, collecting-duct aldosterone
resistance, mixed distal and gastrointestinal loss, and resistance with
chronic nephropathy. A second gastrointestinal case represents early onset.

## Observations

The renal acid excretion panel reports estimated urine volume, ammonium,
titratable acid, bicarbonate and net acid excretion. The urine acid and
electrolyte panel reports pH, sodium, potassium, chloride, ammonium and the
calculated urine anion gap. Chemistry remains the source of serum total CO2,
potassium and the serum anion gap. These are projections of the same patient
state. Results are acquired and released through the existing investigation
workflow and remain bound to their collection time.

Net acid excretion equals ammonium plus titratable acid minus bicarbonate.
The urine anion gap equals sodium plus potassium minus chloride. Daily
quantities are instantaneous rates expressed as daily equivalents. They are
not measurements from a completed 24-hour collection. The model uses an
aggregate unmeasured-anion term to close its simplified urinary charge
balance. It does not explicitly solve phosphate, sulfate or tubular transport.

## Timing and limitations

Each new mechanism has its own exponential onset. Acid stimuli also have a
separate adaptation time. Nephron loss reduces estimated ammonium reserve.
The serum bicarbonate and compensatory ventilation adjustments are bounded
engineering approximations. The model is feed-forward and does not integrate
whole-body acid stores, fluid balance or treatment effects. Urine pH is a
phenomenological estimate, not a hydrogen-ion transport calculation. The
proximal spill estimate depends on a simplified bicarbonate threshold.
A low serum total CO2 alone does not establish metabolic acidosis.

The case rubric awards evidence for observable patterns and allows uncertainty.
Urine pH and the urine anion gap cannot independently establish a tubular
diagnosis. The Pulse adapter rejects unsupported mechanisms in strict mode
and explicitly reports omissions in partial mode. Native Pulse output is
comparison data and never overwrites the game state.

## Reference checks

Batlle et al., *New England Journal of Medicine*, 1988, reported urinary
anion gaps of approximately -20 mmol/L in eight patients with diarrhea,
23 mmol/L in eleven with classic renal tubular acidosis and 30 mmol/L in
twelve with hyperkalemic distal renal tubular acidosis.
https://doi.org/10.1056/NEJM198803103181002

The test suite checks representative model outputs against those group means
with a deliberately broad 12 mmol/L engineering tolerance. The model cases
are not matched to those cohorts. This is a limited plausibility check and
does not establish patient-level calibration or diagnostic accuracy.

The AASK analysis found the standard urine anion gap a poor surrogate for
urine ammonium in chronic kidney disease. This motivated exposing direct
model estimates of ammonium and retaining uncertainty about the cause.
https://pmc.ncbi.nlm.nih.gov/articles/PMC5967420/
