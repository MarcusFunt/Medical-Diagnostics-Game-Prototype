# Adult simulator calibration and trajectory acceptance

## Result

The new `adult-whole-body-v21` route adds independent onset times for ongoing mechanisms, a bounded renal injury trajectory, and a mixed iron-deficiency, inflammation and chronic kidney impairment case. The existing v19 and v20 case versions remain available with their original calculations. The case library exposes the new route. Existing saved encounters retain their versioned values.

The reference comparisons are exploratory. They identify a useful correction to the ferritin response and a material disagreement with an independent donor cohort. They do not establish clinical validity. The native Pulse acceptance path remains a separate engineering fixture and does not drive the v21 disease state.

## Independent reference data

The source values and reproducible comparisons are in [the calibration JSON](ADULT-CLINICAL-CALIBRATION-2026-12-27.json). The fitting script is `experiments/gate-a/clinical_calibration_v21.py`. Only published aggregate numerical values are used. No identifiable patient records are included.

- Carlsson et al., *Early renal adaptation after living kidney donation assessed by multiparametric MRI*, BMC Nephrology, 2026. [Article](https://pmc.ncbi.nlm.nih.gov/articles/PMC13769189/) · [DOI](https://doi.org/10.1186/s12882-026-05509-5). CC BY 4.0. Thirteen donors, twelve completing follow-up. Tables 1–4 supply baseline and postoperative mean creatinine and measured GFR. The pre-donation indexed GFR is converted using mean body surface area, which is an approximation.
- Kim et al., *Renal Function Recovery in Donors and Recipients after Live Donor Nephrectomy: Hand-Assisted Laparoscopic vs. Open Procedures*, Korean Journal of Urology, 2010. [Article](https://pmc.ncbi.nlm.nih.gov/articles/PMC2858855/) · [DOI](https://doi.org/10.4111/kju.2010.51.4.245). CC BY-NC 3.0. Two donor group means are held out of the fit. Only numerical facts are recorded here. Review the noncommercial terms before redistributing source material.
- Cacoub et al., *Early Haematologic Response to Oral Iron Treatment in Adults With Moderate Iron-Deficiency Anaemia*, Anemia, 2025. [Article](https://pmc.ncbi.nlm.nih.gov/articles/PMC12634183/) · [DOI](https://doi.org/10.1155/anem/8866390). CC BY 4.0. Baseline means from 95 participants are used for the iron comparison. The treatment series is not fitted or simulated.

## Renal reference comparison

The donor comparator in `renal_adaptation_v21.py` combines a fast and a slow approach to a bounded filtration fraction. Creatinine follows a constant-volume mass balance with fixed production and time-varying clearance. The model uses measured GFR as a clearance proxy. It omits tubular creatinine secretion, perioperative fluid changes and individual differences. The comparator describes adaptation after donation and its fitted coefficients are not applied to acute kidney injury in the game.

The baseline mean measured GFR was 91 mL/min/1.73 m² and mean body surface area was 1.86 m². Calculated pre-donation single-kidney GFR was 51 mL/min. The assumed volume is 37.11 L. Postoperative days are represented as 24-hour increments, month 3 as 90 days and month 12 as 365 days. The fit uses six creatinine and two GFR mean values with illustrative residual weights of 10 µmol/L and 5 mL/min. These weights are not measurement errors.

| Time | Observed creatinine, µmol/L | Model, µmol/L |
|---|---:|---:|
| Day 1 | 118 | 119.20 |
| Day 2 | 122 | 118.41 |
| Day 3 | 117 | 117.89 |
| Day 4 | 116 | 117.78 |
| Month 3 | 113 | 115.60 |
| Month 12 | 111 | 110.88 |

At months 3 and 12, observed GFR was 64 and 68 mL/min, compared with 65.18 and 67.95 mL/min. Weighted squared error was approximately 0.306. The fitted final fraction was 0.737, fast share 0.613, fast time constant 9.98 h and slow time constant 12,852 h. The small cohort and correlated aggregate targets leave these parameters weakly identifiable.

The independent Kim cohort had month-three creatinine ratios of 1.395 and 1.372 relative to baseline. The comparator predicts 1.501. This is an overprediction of about 0.106 and 0.129 in ratio units. The holdout is a comparison across group means, with differing populations and methods. It does not validate the fitted model for individual patients.

## Iron reference comparison

The cross-sectional fit assumes healthy haemoglobin 135 g/L and ferritin 75 µg/L, and fits severity, iron absorption reserve and the ferritin store exponent. The fitted exponent of 0.500 was rounded to 0.5 in v21. The result is conditional on the assumed baseline and severity scale. At the fitted severity, the earlier v20 formula reached its 2 µg/L floor, below the observed cohort mean.

| Baseline measure | Observed mean | Model |
|---|---:|---:|
| Haemoglobin, g/L | 91.30 | 93.45 |
| Ferritin, µg/L | 17.85 | 17.83 |
| Serum iron, µmol/L | 5.35 | 5.50 |
| MCV, fL | 70.65 | 70.99 |
| Transferrin saturation, % | 8.17 | 6.09 |

The fitted severity was approximately 0.951 and reserve 0.992. The targets are correlated and the cohort contains heterogeneous cases. Transferrin saturation remains about 2.08 percentage points low. A separate iron cohort and longitudinal treatment response are still needed.

## Mixed histories and renal trajectories

`timed_body_v21.py` evaluates each ongoing mechanism from its own onset. At each onset boundary it updates the shared marrow target and advances red-cell mass and indices. Iron deficiency, inflammation and chronic renal impairment can contribute together. Haemolysis and blood loss have separate terms. The 504-hour marrow constant and other rates are engineering assumptions. Combined targets are held over each onset interval, so this is a bounded approximation of a continuously changing system.

`renal_trajectory_v21.py` separates immediate perfusion and chronic clearance effects from gradually developing tubular impairment. Creatinine is advanced by mass balance using midpoint clearance and the exact constant-clearance solution within each step. The 18-hour injury and 72-hour recovery constants are provisional. A supplied recovery segment can restore perfusion while tubular impairment persists. The case interface currently supports ongoing onsets, while explicit recovery segments are available in the renal trajectory API.

Tests cover staggered onset, order independence, mixed nutritional, inflammatory, blood-loss, cardiac, infectious and renal mechanisms, finite outputs, early injury, recovery and step-size convergence. A gameplay test exercises all six v21 scenario families across seven seeds, including ordering, release, persistence and evidence grading.

## Native Pulse and browser acceptance

The native Pulse test suite and browser workflow use the locally installed Pulse runtime and patient-monitor renderer. The native browser test checks the synthetic synchronized workflow. The whole-body browser test checks the existing case workflow, and `workspace/verify-mixed-histories.mjs` checks the v21 case route, released laboratory panels and reload. The production workspace build passed.

These are separate acceptance boundaries. The native Pulse fixture does not establish that Pulse reproduces the v21 renal or mixed-mechanism trajectories. No clinical reviewer has approved these models. No real patient care use is intended.

Final acceptance on Marcus_Computer ran 715 Gate A tests with two skips, 82 platform tests with one skip, and 163 workspace tests. All completed without failures. The production build and the mixed-history, whole-body and native synthetic browser workflows passed. The calibration JSON check and capability matrix check also passed. The native tests used the isolated Pulse Python environment. The system Python produced a protobuf import error in an initial attempt, so it is unsuitable for reproducing native acceptance without matching dependencies.

## Reproduction

From the repository root, with the appropriate Python and Node environments:

```text
python experiments/gate-a/clinical_calibration_v21.py --check
python -m unittest discover -s experiments/gate-a -p "test_timed_body_v21.py"
python -m unittest discover -s experiments/gate-a -p "test_renal_adaptation_v21.py"
python -m unittest discover -s experiments/gate-a -p "test_whole_body_v21_gameplay.py"
python experiments/gate-a/clinical_capability_matrix.py --check
```

The calibration check requires SciPy. Its numerical tolerance allows small optimizer differences. Use `--write` to regenerate the JSON after reviewing any changed fit. The browser scripts run an isolated temporary database. From `experiments/platform-shell-spike`:

```text
npm run build
node workspace/verify-mixed-histories.mjs
npm run test:whole-body-browser
npm run test:physiology-browser
```

For native acceptance, set `GAME_PULSE_INSTALL`, `GAME_PME_DIR`, `GAME_TEST_PYTHON` and `PYTHON` to the installed runtime paths. Set `PYTHONNOUSERSITE=1` when using the isolated Python. Set `WORKSPACE_TEST_NATIVE=1` and `WORKSPACE_TEST_SYNTHETIC_ONLY=1` for the native physiology browser test. The native Python tests run with `python -m unittest discover -s experiments/gate-a -p "test_pulse*.py"` from the repository root.

## Remaining work

1. Compare serial creatinine and urine output against independent acute kidney injury cohorts, including recovery and changing volume. Donor adaptation cannot validate injury kinetics.
2. Obtain independent longitudinal iron and inflammatory anaemia data, including mixed disease and treatment response. Review the transferrin-saturation discrepancy.
3. Add source-supported time-varying mechanisms and evaluate coexisting disease effects against independent data. The current model does not simulate treatment or resolution of general mechanisms.
4. Define and validate a mapping between native Pulse state and the whole-body disease model before treating them as one physiological simulation.
5. Seek qualified clinical review of assumptions, units, plausible ranges and educational grading before claiming clinical validation.
