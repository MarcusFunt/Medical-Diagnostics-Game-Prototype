# Authored population audit: complete 20-version baseline

Fictional generated profiles and aggregate observations only. This is not a clinical population, prevalence estimate, model calibration or diagnostic validation.
Audit SHA-256: `868175ed1a3fa788fc786c719eb90d8af6db18ff1fc9ee9737586efe27ab42da`. 100 deterministic seeds per model/protocol, selected collection times 0, 2 and 6 h.
Total: 2,000 fictional encounters; 6,000 state-time snapshots; 39,750 panel observations; 195 version/reference groups.

| Requested model/protocol | Fictional cases | Groups | Snapshots | Panel observations | Constant group-time reviews |
|---|---:|---:|---:|---:|---:|
| adult-dyspnoea-v1 | 100 | 3 | 300 | 1500 | 21 |
| adult-dyspnoea-v2 | 100 | 3 | 300 | 2100 | 27 |
| adult-acute-v3 | 100 | 6 | 300 | 2400 | 60 |
| adult-pathology-v4 | 100 | 3 | 300 | 3000 | 51 |
| adult-pathology-v5 | 100 | 3 | 300 | 3000 | 45 |
| adult-metabolic-v6 | 100 | 3 | 300 | 2400 | 27 |
| adult-multisystem-v7 | 100 | 6 | 300 | 3000 | 54 |
| adult-respiratory-v8 | 100 | 3 | 300 | 2100 | 18 |
| adult-acid-base-v9 | 100 | 3 | 300 | 2400 | 18 |
| adult-renal-v10 | 100 | 3 | 300 | 1200 | 0 |
| adult-cardiac-v11 | 100 | 3 | 300 | 900 | 0 |
| adult-hepatic-v12 | 100 | 3 | 300 | 600 | 0 |
| adult-cardiorenal-v13 | 100 | 2 | 300 | 1800 | 0 |
| adult-water-balance-v14 | 100 | 3 | 300 | 600 | 0 |
| mixed-practice/1 | 100 | 18 | 300 | 2538 | 147 |
| mixed-practice/2 | 100 | 18 | 300 | 2538 | 90 |
| mixed-practice/3 | 100 | 21 | 300 | 2190 | 72 |
| mixed-practice/4 | 100 | 29 | 300 | 1854 | 68 |
| mixed-practice/5 | 100 | 31 | 300 | 1815 | 69 |
| mixed-practice/6 | 100 | 31 | 300 | 1815 | 69 |

## Review priorities
The audit has 836 constant group/time measurement hints, including 645 authored vital-sign groups and 191 managed measurements. A constant is not automatically a defect: many measurements are intentionally held fixed when unrelated to the modeled mechanism. However, the concentration in oxygenation and blood pressure makes background vital variation and gas-exchange calibration useful future review targets.
The most common managed constant hints are arterial oxygen saturation (89) and PaO₂ (87). For vitals: SpO₂ (225), systolic and diastolic pressure (201 each). These are counts of group-time contexts, not patients or independent measurement errors.
Compare distributions with reviewed source aggregates using exact measurement method, context, time and unit. Do not tune a model merely to increase noise or separate diagnoses.

## Evidence files
- [Interactive offline distribution report, 0 h](../../.local/overnight-final-audits/population-0h-mobile-refined.html)
- [Interactive offline distribution report, 6 h](../../.local/overnight-final-audits/population-6h-mobile-refined.html)
- [Selected six-panel authored range plot](../../.local/overnight-final-audits/population-selected-panels.png)
- Raw aggregate: `.local/overnight-final-audits/population-100-all.json`. These large local evidence artifacts are deliberately excluded from Git. The HTML has no external scripts or servers.
