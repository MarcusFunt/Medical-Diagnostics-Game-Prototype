# Whole-body quantities and Pulse mapping, v22

## Scope

The v22 case route adds calculated outputs to the frozen v21 physiology and
pathology graph. Existing v19–v21 cases retain their original state and panel
contracts. The new quantities are derived from the same observation-time
state, and do not feed back into the physiology. The four new panels are
fictional teaching calculations. Some require model-only inputs and would not
be independently available as routine clinical tests.

## Quantities

| Quantity | Calculation and assumptions |
|---|---|
| Body surface area | Mosteller, sqrt(height cm × weight kg / 3600), m² |
| Arterial oxygen content | 1.34 × Hb g/dL × SaO₂ fraction + 0.003 × PaO₂ mmHg, mL/dL |
| Oxygen delivery | Cardiac output L/min × 10 × arterial oxygen content, mL/min |
| Oxygen delivery index | Oxygen delivery divided by body surface area, mL/min/m² |
| Cardiac index | Cardiac output divided by body surface area, L/min/m² |
| Stroke volume | 1000 × cardiac output / heart rate, mL |
| Adjusted anion gap | Gap + 0.25 × (40 − albumin g/L), mmol/L, without potassium |
| Clearance proxy | Effective model clearance L/h × 1000 / 60, mL/min |
| Creatinine change | Current minus baseline creatinine, µmol/L |
| Net creatinine accumulation | Model production minus effective clearance × current concentration, µmol/h |
| BUN/creatinine ratio | BUN mg/dL divided by creatinine µmol/L / 88.4 |
| Absolute reticulocytes | Red cell count in 10¹²/L × reticulocytes percent × 10, in 10⁹/L |
| Corrected reticulocytes | Reticulocytes percent × haematocrit / 45% |
| Reticulocyte production index | Corrected reticulocytes divided by an assumed maturation factor |

The maturation factor is a bounded teaching approximation of 1 at
haematocrit 45% and 2.5 at 15%. The clearance proxy is not measured GFR or a
validated eGFR. The net accumulation value is an internal mass-balance rate,
not a standard laboratory assay. The corrected gap assumes an albumin
reference of 40 g/L. The model's source values and units govern all formulas.

## Native Pulse bridge

The bridge maps v22 constitution and selected mechanisms to a separately
initialized, pinned Pulse engine. It maps aggregate anaemia to chronic anaemia
and pneumonic consolidation to bilateral pneumonia. It records source case
identity, observation time, mapping inputs, baseline adjustments, engine pin
and a plan checksum. Ten native values are returned with units and differences
from the game model. Native missing or out-of-range values are marked unavailable.

Pulse requires a healthy systolic baseline no greater than 120 mmHg in the
tested build. The bridge records any adjustment from the game baseline.
The native anaemia factor represents an aggregate effect, not an iron or
inflammation diagnosis. Pneumonia severity is a provisional direct mapping.
Unsupported mechanisms fail closed unless partial mapping is explicitly
requested. Systolic dysfunction can be mapped to Pulse's binary chronic
ventricular systolic dysfunction condition only with explicit partial
acceptance. Its severity is not represented. Partial results list both omitted
and partially mapped mechanisms.

Of generated seeds 0–5 checked, the mixed iron/inflammation
pattern mapped without omissions. Renal, filling and acid–base mechanisms
remain unmapped. The cardiac pattern can map its systolic component only
partially, and the iron/B12 patterns with kidney impairment can map their
anaemia effect while omitting kidney impairment. Seeds 1 and 3 have no
mapped conditions, so their partial snapshots are effectively healthy Pulse
comparisons and should be interpreted accordingly.

The native cardiac probe for seed 2 returned cardiac output 4.391 L/min
and heart rate 71.86/min. It omitted impaired filling and used the binary
chronic systolic condition. These values are not a calibrated prediction of
the game case's cardiac severity or duration.

Set `GAME_PULSE_V22_NATIVE=1` and `GAME_PULSE_INSTALL` to run
`python -B -m unittest -v test_pulse_v22_native` in the pinned environment.

This is an isolated stabilized comparison. It does not replace the game
patient state, provide continuous native co-simulation, or establish that
Pulse follows the same disease history. The existing native Pulse fixture
and its checkpoint behavior remain unchanged. The native engine's snapshot
is at its own stabilization time, even when the game observation is later.

Run a comparison from `experiments/gate-a` using the pinned Python environment
and `python -B pulse_v22_bridge.py --install <pulse-install> --case-seed 0`.
Use `--time-ms` for a later game observation and `--allow-partial` only when
the omitted mechanisms are acceptable for the comparison.

For generated seed 0 at time zero, the game estimates arterial oxygen content
at 13.41 mL/dL and oxygen delivery at 814.34 mL/min. The native stabilized
snapshot produced haemoglobin 101.84 g/L versus the game value 102.08 g/L,
heart rate 72.09 versus 84.10 per minute, and creatinine 144.08 versus 78.00
µmol/L. These differences are observations from this pinned build and mapping.
They do not establish clinical calibration.

The opt-in native acceptance also produced a healthy comparison with
haemoglobin 139.66 g/L, PaO₂ 92.35 mmHg and creatinine 143.08 µmol/L.
The mixed pneumonia and iron-deficiency probe produced 127.71 g/L,
52.07 mmHg and 144.53 µmol/L respectively. These probes are not matched
clinical reference cases. The elevated native creatinine relative to the
game baseline occurs even in the healthy probe and needs investigation before
using native renal values as game truth.
Pulse's own blood-chemistry methodology reports a healthy resting creatinine
mean of 16.4 mg/L against a cited 5–15 mg/L range. This is consistent in
magnitude with the observed native value. It does not validate the mapping.

## References and limits

- Mosteller, simplified body surface area, https://pubmed.ncbi.nlm.nih.gov/3657876/
- Oxygen content and delivery equations, https://www.ncbi.nlm.nih.gov/books/NBK482316/
- Figge and colleagues, albumin correction, https://pubmed.ncbi.nlm.nih.gov/9824071/
- Reticulocyte interpretation and production index, https://www.merckmanuals.com/professional/hematology/approach-to-the-patient-with-anemia/evaluation-of-anemia
- Creatinine unit conversion examples, https://www.medlineplus.gov/ency/article/003462.htm
- Pulse methodology, https://pulse.kitware.com/_system_methodology.html
- Pulse blood-chemistry results, https://pulse.kitware.com/_blood_chemistry_methodology.html

These are educational calculations and engineering mappings. They have not
been clinically validated. The existing v21 trajectory assumptions and
limitations still apply. The model-only values should be interpreted as
simulation estimates.
