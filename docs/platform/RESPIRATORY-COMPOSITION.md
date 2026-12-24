# Respiratory gas-exchange foundation

This is an isolated mechanism module, **not yet a playable case family**.
It does not change any existing case version. It is an engineering teaching
approximation, not a medical model or guide for deciding clinical care.

## Mechanism

`respiratory_pathology.py` combines two normalized component drives
(infectious gas-exchange impairment and obstruction). Independent baseline
airway/ventilatory reserve, mismatch response, respiratory drive, baseline
blood gas and respiratory/heart-rate terms prevent a single severity
number from fixing every observation.

- Shared mismatch index: `1 - (1-.75*infection)*(1-.55*obstruction)`.
  This is not a measured shunt fraction or V/Q ratio. The illustrative
  alveolar-arterial oxygen gradient is baseline gradient plus a bounded
  mismatch response. Both causes can contribute to one oxygenation deficit.
- Effective ventilation ratio relative to baseline:
  `1 + drive_gain*(.35*infection + .25*obstruction) - .22*obstruction^2/reserve`.
  The limitation may offset increasing effort. Rate is a separate proxy;
  respiratory rate is not a direct measurement of alveolar ventilation.
- PaCO2 is baseline PaCO2 divided by that ratio. A simplified room-air
  alveolar gas equation uses fixed inspired fraction 0.21, reference pressure
  760 mmHg, water vapor pressure 47 mmHg, and RQ 0.8. PaO2 is the resulting
  alveolar oxygen minus the A-a gradient. No elevations, oxygen delivery,
  ventilation interventions, diffusion solver or true shunt model.
- Standard Severinghaus oxygen dissociation equation:
  `SaO2[%] = 100*(PO2^3 + 150*PO2)/(PO2^3 + 150*PO2 + 23400)`.
  This is reference-condition blood binding, not a device/perfusion model.
  The approximate SpO2 projection rounds the same saturation, without
  independent measurement noise, pH/temperature shifts or other artifacts.
- A small acute bicarbonate-response proxy (0.1 times the PaCO2 change)
  is illustrative, without renal/time-dependent compensation. Henderson-
  Hasselbalch and total CO2 are calculated from the same rounded PaCO2 and
  bicarbonate for the reported ABG/chemistry values. The rounded report is
  intentionally not an independent chemistry instrument model.
- Heart and respiratory rates are bounded response proxies. Neither is
  currently attached to a real game case.

All coefficients except reference constants/equation are assumptions and
are not fitted to patient data. Generic composition checks bounds, types,
units and ownership, and fails closed on impossible inputs rather than
altering an observation to force a desired diagnosis.

## Synthetic sensitivity checks

12,000 deterministic samples (4,000 per pattern); pathology drives sampled
uniformly from .25–.9 and independent baseline parameters sampled over
their allowed ranges. Reported ranges below are raw, not rounded simulated
reports. These are engineering checks, never measured clinical distributions.

| Pattern | PaO2 mmHg | PaCO2 mmHg | pH | SaO2 % | Rate/min | Gradient mmHg |
|---|---:|---:|---:|---:|---:|---:|
| Infectious impairment | 69.527–99.576 | 26.193–42.535 | 7.350–7.582 | 93.674–97.719 | 16.061–26.691 | 9.154–36.106 |
| Obstruction | 61.115–99.036 | 31.503–50.375 | 7.300–7.514 | 91.029–97.682 | 16.260–27.568 | 7.635–30.216 |
| Combined | 61.777–101.543 | 24.559–47.465 | 7.312–7.602 | 91.283–97.845 | 18.815–33.525 | 11.928–41.160 |

Samples with PaCO2 >45: 0 / 50 / 2. None had PaO2 <60 in this particular
sample. The full corner grid covers more extreme parameter values than this
generation slice. Combined impairment can coexist with higher PaO2 because
increased modeled ventilation shifts alveolar oxygen; combined pathology
does not guarantee the lowest arterial oxygen on every independent profile.
For a playable bounded case, restrict the intended severity range and exclude
extreme or contradictory profiles explicitly; do not claim these frequency
counts as epidemiological evidence. Consider an independently drawn pneumonia
ventilation limitation later if the desired teaching slice requires
hypercapnic pneumonia; the current infection-only proxy intentionally favors
increased ventilation and cannot represent that presentation.

## Evidence

- [Severinghaus, J Appl Physiol 1979, PMID 35496](https://pubmed.ncbi.nlm.nih.gov/35496/)
  gives the reference dissociation expression.
- [PMID 1952203](https://pubmed.ncbi.nlm.nih.gov/1952203/) measured V/Q and
  shunt in 23 pneumonia inpatients; spontaneous and ventilated groups
  differed. The model's mismatch proxy is not a fit to these data.
- [PMID 9523367](https://pubmed.ncbi.nlm.nih.gov/9523367/) compared measured
  ventilation and gas exchange in mild asthma and healthy subjects; gas
  exchange does not map simply to spirometry.
- [PMID 8442590](https://pubmed.ncbi.nlm.nih.gov/8442590/) followed obstruction
  and V/Q characteristics in acute severe asthma. Its treated population is
  not this fictional non-ventilated case slice.
- [PMID 8129218](https://pubmed.ncbi.nlm.nih.gov/8129218/) prospective acute
  asthma episodes: dyspnoea alone did not identify specific abnormalities.
- [PMID 22677348](https://pubmed.ncbi.nlm.nih.gov/22677348/) reported both
  low and high PaCO2 in hospitalized pneumonia, which is an important
  limitation of the current narrowed infectious proxy.

For the public MIMIC-IV Demo 2.2 coverage audit, see
[OVERNIGHT-DEVELOPMENT.md](OVERNIGHT-DEVELOPMENT.md). Its small coded cohorts
and missing oxygen-support context cannot be used to fit this room-air model.

## Next integration

Keep all v1-v7 replay and grading intact. Add a new pinned respiratory
profile with independent demographics, disease severity and reserve;
derive exam, symptom history, ABG, SpO2 and ECG from a common state and
separate knowledge. Chest radiograph is a fictional written report, and
any asthma distinction must depend on actual observations (not a label
or gas value alone). Consider a prior documented variable-airflow history,
not a forced respiratory test or clinical treatment. Establish a separate
rubric and generation action, full recovery and negative-evidence tests.
