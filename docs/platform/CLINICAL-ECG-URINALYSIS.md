# Clinical ECG and urinalysis

The `adult-acute-v3` model adds bounded cases for volume depletion with renal
hypoperfusion, hyperglycaemia, and their coexistence. The earlier pneumonia
and iron-deficiency patterns remain available. Existing v1 and v2 encounters
retain their original model and evidence.

## ECG

Ordering the 12-lead ECG captures the shared heart rate and sinus rhythm five
simulated minutes later. The pinned 12-Lead Generator produces a ten-second,
500 Hz, twelve-channel signal in millivolts. Rate is held at the collection
snapshot. The waveform is synthetic and its morphology is illustrative. It
does not model ischaemia, electrolyte effects, arrhythmias or individual
anatomy. It is not a recorded patient ECG or a native Pulse signal.

The authority stores the calibrated samples and binds them to the order,
patient snapshot, source revision and checksum. The player can inspect the
waveform after the 15-minute release. Reopening and restoring use the stored
bytes. A missing generator produces an unavailable order without evidence.
Earlier model versions continue to offer a written ECG report only.

## Urinalysis

The urine panel reports specific gravity, pH, glucose, ketones, blood, protein,
leukocyte esterase and nitrite. Glucose is derived from the shared blood
glucose using a fixed illustrative renal threshold and coarse reporting bins.
Specific gravity reflects both the modeled volume state and dissolved
glucose. The other dipstick findings are negative in these bounded cases.
Collection occurs after five minutes and release after 15 minutes.

The model does not simulate urine microscopy, infection, glomerular disease,
variable renal glucose thresholds, medication effects or ketoacidosis.
Urine glucose alone cannot establish diabetes. The rubric requires both
blood glucose and glycosuria for its hyperglycaemia evidence check.
Volume-depletion evidence requires raised creatinine and a supporting history
or examination. The model does not establish a diabetes type or the cause of
renal dysfunction.

## Other modalities

The existing engineering ultrasound is a geometric phantom. It has no
case-linked anatomy or acoustic model. Ultrasound, CT, MRI, EEG and EMG
therefore remain unavailable in clinical cases. The chest radiograph option
continues to provide a written report only. A future modality needs an
explicit underlying state, a calibrated acquisition model, provenance,
release and recovery checks, and evidence tests before it is orderable.

## Sources and verification

The following references describe the clinical tests and their limitations.
They do not validate the simulated values or scoring.

- [NICE acute kidney injury guidance](https://www.nice.org.uk/guidance/ng148/chapter/Recommendations)
- [MedlinePlus urinalysis](https://medlineplus.gov/urinalysis.html)
- [MedlinePlus urine glucose](https://medlineplus.gov/lab-tests/glucose-in-urine-test/)
- [MedlinePlus urine specific gravity](https://www.medlineplus.gov/ency/article/003587.htm)
- [12-Lead Generator](https://github.com/arpitre/12-Lead-Generator)

Run `python -m unittest discover -s experiments/gate-a -p test_clinical_multimodal.py -v`
from the repository root. Run `npm run test:clinical-browser` in
`experiments/platform-shell-spike` for the workspace workflow.
