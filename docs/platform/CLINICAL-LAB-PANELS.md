# Clinical laboratory panels

The `adult-dyspnoea-v2` clinical model supplies three orderable panels in
the React clinical workspace. They share the patient snapshot used by the
interview, examination and existing investigations. These are fictional
teaching measurements and have no clinical validation. They do not use the
separate native Pulse engineering encounters.

| Panel | Measurements | Release after ordering |
| --- | --- | --- |
| Full blood count | Haemoglobin, MCV, white cells, red cells, haematocrit, MCH, MCHC and platelets | 15 min |
| Chemistry panel | Sodium, potassium, chloride, serum total CO₂, albumin, total protein, glucose, creatinine and blood urea nitrogen | 30 min |
| Arterial blood gas | Arterial pH, PaCO₂, PaO₂, calculated bicarbonate and arterial oxygen saturation | 15 min |

Collection occurs five simulated minutes after ordering. The authority binds
each sample to the order, case and model version, source time and revision,
patient snapshot hash and result hash. The result remains private until release.
Reopening or restoring an encounter preserves the captured result. A new
order has a separate acquisition identity. The current model has no random
laboratory measurement noise.

## Model scope

The existing cases cover pneumonia, iron deficiency anaemia and their
coexistence. The new variables use bounded, authored values for those patterns.
They do not model independent renal, liver or electrolyte disorders. The
chemistry panel is not a comprehensive metabolic panel and the blood count
does not include a differential.

Red-cell indices are derived from the same haemoglobin, red-cell count and
mean cell volume. The blood gas uses a simplified acute respiratory pattern.
pH is calculated from bicarbonate and PaCO₂ with the Henderson–Hasselbalch
relationship. Serum total CO₂ includes an approximation for dissolved CO₂.
Arterial saturation is approximated from the shared pulse-oximetry display
with a fixed offset, and PaO₂ uses a simplified Hill curve. These assumptions
omit device error, changes in oxygen affinity and detailed acid-base
compensation. Reference intervals and delays are illustrative.

The older `adult-dyspnoea-v1` cases remain readable and retain their original
three-field blood count and acquisition format. New starter cases and newly
generated cases initially used v2. New cases use v3. Earlier saved encounters
are not silently migrated. See [clinical ECG and urinalysis](CLINICAL-ECG-URINALYSIS.md).

## References

The following sources describe measurements and physiology. They do not
validate the model, its reference intervals or its scoring.

- [MedlinePlus complete blood count](https://www.medlineplus.gov/lab-tests/complete-blood-count-cbc/)
- [MedlinePlus arterial blood gas](https://medlineplus.gov/lab-tests/arterial-blood-gas-abg-test/)
- [MedlinePlus comprehensive metabolic panel](https://medlineplus.gov/lab-tests/comprehensive-metabolic-panel-cmp/)
- [Severinghaus, human blood oxygen dissociation computations](https://pubmed.ncbi.nlm.nih.gov/35496/)

## Verification

Run `python -m unittest discover -s experiments/gate-a -p test_clinical_lab_panels.py -v`
from the repository root. The clinical browser workflow is covered by
`npm run test:clinical-browser` in `experiments/platform-shell-spike`.
