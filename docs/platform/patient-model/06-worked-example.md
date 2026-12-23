# Worked example

## Current behavior

The existing `clinical_cases.py` generator with seed `14` produces the combined fictional pneumonia and iron deficiency anaemia pattern. The source formulas yield the following illustrative values at time zero.

| Quantity | Current generated value |
| --- | --- |
| Age and sex | 45 years, female |
| Temperature | 38.4 °C |
| Respiratory rate | 25/min |
| Oxygen saturation display | 94% |
| Heart rate | 105/min |
| Blood pressure | 118/72 mmHg |
| Haemoglobin | 95 g/L |
| MCV | 74 fL |
| Ferritin | 9 µg/L |
| CRP | 94 mg/L |
| White cell count | 13.3 × 10⁹/L |

These are calculations from the current source, not patient data or clinically validated values. The code selects a fixed written radiograph finding and a written ECG report. It has no matching image or diagnostic ECG waveform in the clinical path.

At two hours the current stepped progression changes selected vital signs. The haemoglobin and ferritin formulas remain unchanged. The model does not represent the effect of inflammation on ferritin.

## Proposed mapping

The case model would retain separate iron availability, iron stores and inflammatory activity. Their relationships to haemoglobin and ferritin would require supported definitions and evidence. The laboratory model would acquire a sample from the accepted state and return a versioned observation.

The respiratory finding would have its own source and limitations. A written finding, a curated image and a generated image are distinct artifacts or reports. Each must be linked to the case and checked for compatibility before use.

The patient knowledge record would describe fatigue beginning before the acute respiratory symptoms. The patient may give an approximate onset. The current case does not establish that the patient knows the current haemoglobin value.

Pulse remains a candidate for selected quantities. The existing fixed Pulse anaemia state does not establish iron deficiency. Enabling a native configuration requires a compatible baseline, explicit ownership and verification of the outputs used by the case.

## Acquisition example

Suppose CBC and ferritin are ordered at clinical time zero. In the current clinical path, both capture at five minutes. CBC releases at 15 minutes and ferritin at 60 minutes. At 20 minutes only the CBC is available. The ferritin result remains private until release.

Advancing the patient after collection cannot change either captured specimen. Opening CBC again returns the stored result. In the proposed extension, a new collection receives a new acquisition identity. The current clinical path uses order and evidence IDs. If the encounter is submitted at 20 minutes, the pending ferritin order closes under the current policy and is excluded from the submitted evidence.

## Unresolved checks

- Define and validate a numerical relationship between iron stores, inflammation and the selected ferritin method.
- Establish whether a selected Pulse state can represent this patient's baseline and compatible time course.
- Verify a compatible ECG or image source before exposing it as clinical evidence.
- Review alternative evidence paths and uncertain causes in the assessment definition.
