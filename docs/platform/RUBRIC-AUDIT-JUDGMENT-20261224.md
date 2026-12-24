# Actual branch synthetic rubric audit including judgment practice

This is a fictional software/rubric invariant audit, not clinical validation.
Seeded scenarios may be repeated across versions; counts are not independent clinical observations.
Source: `.local/overnight-final-audits/rubric-all-judgment.json`, actual overnight branch including judgment /6.

- 157 fictional encounters, 1782 alternative public diagnosis choices.
- 0 cases with invariant findings. 157 exact feedback restorations.
- Generic history plus all offered exams and tests: 90 supported, 32 partial, 35 insufficient.
- Standardized additional interview adds 290 evidence items, using the same previous test observations: 110 supported, 26 partial, 21 insufficient.
- 13 had no supported modeled conclusion after this standardized assessment. The new judgment practice includes a conservative evidence-bound deferral option.
- Judgment /6: 1 appropriately deferred, 9 not credited, 0 partial among the ten tested family scenarios.

| Requested model/protocol | Fictional cases | Generic supported | Full-history supported | Partial | Insufficient | No supported conclusion |
|---|---:|---:|---:|---:|---:|---:|
| adult-acid-base-v9 | 8 | 8 | 8 | 0 | 0 | 0 |
| adult-acute-v3 | 8 | 8 | 8 | 0 | 0 | 0 |
| adult-cardiac-v11 | 8 | 6 | 6 | 1 | 1 | 1 |
| adult-cardiorenal-v13 | 8 | 3 | 3 | 3 | 2 | 1 |
| adult-dyspnoea-v1 | 8 | 8 | 8 | 0 | 0 | 0 |
| adult-dyspnoea-v2 | 8 | 8 | 8 | 0 | 0 | 0 |
| adult-hepatic-v12 | 8 | 5 | 5 | 1 | 2 | 0 |
| adult-metabolic-v6 | 8 | 4 | 4 | 2 | 2 | 2 |
| adult-multisystem-v7 | 8 | 3 | 6 | 2 | 0 | 0 |
| adult-pathology-v4 | 8 | 3 | 8 | 0 | 0 | 0 |
| adult-pathology-v5 | 8 | 3 | 7 | 1 | 0 | 0 |
| adult-renal-v10 | 8 | 3 | 3 | 2 | 3 | 1 |
| adult-respiratory-v8 | 8 | 3 | 6 | 1 | 1 | 1 |
| adult-water-balance-v14 | 8 | 6 | 6 | 2 | 0 | 0 |
| mixed-practice/1 | 5 | 1 | 1 | 2 | 2 | 2 |
| mixed-practice/2 | 5 | 1 | 1 | 2 | 2 | 2 |
| mixed-practice/3 | 6 | 3 | 3 | 2 | 1 | 1 |
| mixed-practice/4 | 9 | 4 | 6 | 2 | 1 | 0 |
| mixed-practice/5 | 10 | 5 | 6 | 2 | 2 | 1 |
| mixed-practice/6 | 10 | 5 | 7 | 1 | 2 | 1 |

The standardized history is not a claim that every possible question was asked. The exact authored reference accuracy and visible-evidence sufficiency remain separate. A plausible competing diagnosis may have supportive findings without being the hidden reference.
