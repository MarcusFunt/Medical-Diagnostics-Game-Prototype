# Pulse physiological consistency comparison

This is an engineering comparison of the eight pinned condition states and the StandardMale baseline.
It does not establish clinical accuracy or diagnostic separability.

## Method

All states were advanced on the same 20 ms native step grid. Measurements were sampled at 0 s, 5 s, 15 s, 30 s, 60 s.
A pair separates for a measurement if any matching time exceeds the greater of its absolute tolerance and 0.0001 times the larger magnitude. These are engineering tolerances.
Missing values are reported separately and may coexist with a separation or overlap on other times.
The full values, units, thresholds and first separating times are in [the machine-readable report](2026-12-21-pulse-consistency-v1.json).

## Measurement coverage

| Measurement | Unit | Separating pairs | Overlapping pairs | Pairs with missing data |
|---|---|---:|---:|---:|
| albumin | g/dL | 15 | 13 | 0 |
| arterial-carbon-dioxide-pressure | mmHg | 28 | 0 | 0 |
| arterial-oxygen-pressure | mmHg | 28 | 0 | 0 |
| bicarbonate | mmol/L | 24 | 4 | 0 |
| blood-ph | 1 | 28 | 0 | 0 |
| cardiac-output | L/min | 28 | 0 | 0 |
| chloride | mmol/L | 28 | 0 | 0 |
| creatinine | mg/dL | 23 | 5 | 0 |
| dbp | mmHg | 28 | 0 | 0 |
| diastolic-pressure | mmHg | 28 | 0 | 0 |
| ejection-fraction | % | 28 | 0 | 0 |
| end-tidal-co2 | mmHg | 28 | 0 | 0 |
| glucose | mg/dL | 28 | 0 | 0 |
| hematocrit | % | 13 | 15 | 0 |
| hemoglobin | g/dL | 26 | 2 | 0 |
| hr | beats/min | 28 | 0 | 0 |
| mean-arterial-pressure | mmHg | 28 | 0 | 0 |
| oxygen-saturation | % | 27 | 1 | 0 |
| potassium | mmol/L | 0 | 28 | 0 |
| red-blood-cells | 1/uL | 26 | 2 | 0 |
| rr | breaths/min | 28 | 0 | 0 |
| sbp | mmHg | 28 | 0 | 0 |
| sodium | mmol/L | 26 | 2 | 0 |
| systolic-pressure | mmHg | 28 | 0 | 0 |
| total-protein | g/dL | 19 | 9 | 0 |
| urea-nitrogen | mg/dL | 28 | 0 | 0 |
| white-blood-cells | 1/uL | 0 | 28 | 0 |

## Condition pairs

Each row lists measurements that separated at one or more sampled times. Remaining measured values overlap within tolerance, subject to the missing-data counts above.

| Pair | Distinguishing measurements | Overlap count | Missing count |
|---|---|---:|---:|
| copd / pneumonia | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, urea-nitrogen | 5 | 0 |
| copd / ards | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, urea-nitrogen | 5 | 0 |
| copd / anemia | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, urea-nitrogen | 5 | 0 |
| copd / systolic-dysfunction | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 3 | 0 |
| copd / dehydration | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 2 | 0 |
| copd / fibrosis | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hr, mean-arterial-pressure, oxygen-saturation, rr, sbp, systolic-pressure, urea-nitrogen | 9 | 0 |
| copd / renal-stenosis | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 4 | 0 |
| pneumonia / ards | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, blood-ph, cardiac-output, chloride, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hr, mean-arterial-pressure, oxygen-saturation, rr, sbp, sodium, systolic-pressure, urea-nitrogen | 9 | 0 |
| pneumonia / anemia | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, urea-nitrogen | 4 | 0 |
| pneumonia / systolic-dysfunction | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, systolic-pressure, total-protein, urea-nitrogen | 4 | 0 |
| pneumonia / dehydration | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 2 | 0 |
| pneumonia / fibrosis | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 4 | 0 |
| pneumonia / renal-stenosis | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 3 | 0 |
| ards / anemia | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, urea-nitrogen | 4 | 0 |
| ards / systolic-dysfunction | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 3 | 0 |
| ards / dehydration | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 2 | 0 |
| ards / fibrosis | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, urea-nitrogen | 5 | 0 |
| ards / renal-stenosis | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 4 | 0 |
| anemia / systolic-dysfunction | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 2 | 0 |
| anemia / dehydration | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 4 | 0 |
| anemia / fibrosis | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 4 | 0 |
| anemia / renal-stenosis | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 3 | 0 |
| systolic-dysfunction / dehydration | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 3 | 0 |
| systolic-dysfunction / fibrosis | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 3 | 0 |
| systolic-dysfunction / renal-stenosis | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 3 | 0 |
| dehydration / fibrosis | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 2 | 0 |
| dehydration / renal-stenosis | albumin, arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hematocrit, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, total-protein, urea-nitrogen | 3 | 0 |
| fibrosis / renal-stenosis | arterial-carbon-dioxide-pressure, arterial-oxygen-pressure, bicarbonate, blood-ph, cardiac-output, chloride, creatinine, dbp, diastolic-pressure, ejection-fraction, end-tidal-co2, glucose, hemoglobin, hr, mean-arterial-pressure, oxygen-saturation, red-blood-cells, rr, sbp, sodium, systolic-pressure, urea-nitrogen | 5 | 0 |

## Synchronized timing checks

The table summarizes peaks from the 30–34 s native recording. Peak detection uses 55% of each signal range and a 200 ms minimum separation. Timing has 20 ms resolution.
The counts and delays describe model output and have no clinical validation.

| State | Native rate per min | Estimated ECG rate per min | ECG peaks | Pressure peaks | Matched delays (ms) |
|---|---:|---:|---:|---:|---|
| baseline | 72.035 | 71.43 | 4 | 5 | 60, 60, 60, 60 |
| copd | 100.344 | 100.0 | 6 | 6 | 80, 80, 80, 80, 80, 80 |
| pneumonia | 139.273 | 136.36 | 9 | 9 | 60, 60, 60, 60, 60, 60, 60, 60, 60 |
| ards | 171.239 | 166.67 | 11 | 11 | 40, 40, 40, 40, 40, 40, 40, 40, 40, 40, 40 |
| anemia | 72.068 | 71.43 | 5 | 5 | 60, 60, 60, 60, 60 |
| systolic-dysfunction | 72.259 | 71.43 | 5 | 5 | 120, 120, 120, 120, 120 |
| dehydration | 74.025 | 73.17 | 4 | 5 | 60, 60, 60, 60 |
| fibrosis | 133.085 | 130.43 | 9 | 9 | 60, 60, 60, 60, 60, 60, 60, 60, 60 |
| renal-stenosis | 76.183 | 76.92 | 5 | 5 | 60, 60, 60, 60, 60 |

## Signal limits

The synchronized 30–34 s summaries record native arterial pressure, model-generated lead III, heart rate and the discrete Pulse rhythm code. The native sample interval is 20 ms. No other ECG leads are inferred from this signal.
The pinned Pulse ECG model starts its waveform from the cardiovascular cycle event and uses the native heart rate. The PME monitor illustration remains synthetic and uses independent sinus timing. The PTB-XL recordings are independent references with no validated simulated-patient mapping.

- Atrial fibrillation and other rhythms absent from the pinned Pulse rhythm enumeration
- Diagnostic 12-lead ECG, electrode placement and clinical ECG interpretation
- Ultrasound images and Doppler spectra from the native physiology model
- Unrequested laboratory measurements, disease combinations and clinical validation

## Reproduction

```powershell
& 'D:\pulse-stage1-20261124\venv-isolated\Scripts\python.exe' -B tools/pulse/compare-physiology.py `
  --install 'D:\pulse-stage1-20261124\build-cv-fix\install' --output 'pulse-consistency-rerun.json'
```

Use a new output path. Engine pin and condition-lock hashes are recorded in the JSON report.
