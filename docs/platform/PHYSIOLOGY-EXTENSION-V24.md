# Whole-body physiology extension v24

## Scope

The v24 fictional adult model adds 13 independently timed mechanisms and 15
new measured quantities across haemostasis, mineral regulation and glucose
homeostasis. Five investigation panels expose the quantities. Fifteen case
patterns include isolated and mixed mechanisms. The existing v19–v23 models
remain available with their pinned graphs and observations.

| Area | Mechanisms | Observable quantities |
| --- | --- | --- |
| Haemostasis | Immune platelet destruction, consumption, impaired vitamin K dependent factors, factor VIII deficiency, fibrin turnover | Platelets, PT, model INR, aPTT, fibrinogen, D-dimer, immature platelet fraction, factors V, VII and VIII |
| Mineral regulation | PTH excess or failure, vitamin D deficit, magnesium depletion, calcium load | Total and estimated ionized calcium, phosphate, magnesium, PTH, 25-hydroxyvitamin D, bone ALP |
| Glucose | Endogenous or exogenous insulin excess, reduced hepatic glucose output | Glucose, insulin, C-peptide, beta-hydroxybutyrate and potassium |

Mechanisms have independent onset ages and bounded exponential response scales.
Existing v23 history is evaluated first and the added effects are composed with
its current state. Downstream observations are recalculated together. The
calcium pressure and PTH rules are a feed-forward approximation, not a
closed-loop endocrine solver. New mechanisms do not retrospectively alter the
older renal, lactate or marrow history integrators.

## Evidence and limits

The following sources informed the choice of relationships and paired
measurements. They do not validate the coefficients, time constants, thresholds
or the generated values.

- [International consensus report on immune thrombocytopenia](https://ashpublications.org/bloodadvances/article/3/22/3780/428877/Updated-international-consensus-report-on-the)
- [Disseminated intravascular coagulation review](https://ashpublications.org/blood/article/139/13/1973/476660/Disseminated-intravascular-coagulation-and-its)
- [KDIGO 2017 CKD-MBD guideline update](https://kdigo.org/wp-content/uploads/2017/02/KDIGO_CKD_MBD_Guideline_r6.pdf)
- [Endocrine Society adult hypoglycaemia guideline](https://academic.oup.com/jcem/article/94/3/709/2596247)

This is an educational simulation. Values are not independently calibrated
clinical predictions or treatment guidance. Real coagulation results vary by
assay and context. Factor patterns and D-dimer are not specific diagnoses.
The insulin model assumes detectable exogenous insulin, which varies by assay.
C-peptide can be affected by renal clearance. The model omits drug screens,
insulin antibodies, dynamic treatment and confirmatory testing. Case labels
represent compatible patterns and do not establish an aetiology.

## Pulse

The optional v24 comparison reuses the pinned native Pulse worker and binds its
checkpoint to the complete case. Strict mode rejects unsupported mechanisms.
Partial mode reports unmapped mechanisms and compares available native signals
at the native source time. It does not simulate the new haemostasis, mineral or
insulin markers in Pulse. Native output never overwrites game truth.

## Verification

Run the Gate A test suite and the workspace tests. The native test is opt-in
with GAME_PULSE_V24_NATIVE=1 and the pinned Pulse installation configured.
The browser check is workspace/verify-extended-physiology.mjs from
experiments/platform-shell-spike with Chrome or Edge and the Python runtime
configured. Tests cover directionality, mixed onset, invalid inputs, units,
ownership, collection-time pairing, case variation, release, restoration,
grading, and strict versus partial Pulse mapping.

Next priorities are independent quantitative calibration, serial endocrine
and coagulation kinetics, assay-specific interpretation, treatment response,
and clinically reviewed uncertainty boundaries.
