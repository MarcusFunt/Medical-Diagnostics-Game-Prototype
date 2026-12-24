# Fictional trajectory and measurement-variation audit

The developer-only audit compares two explicitly timed simulated samples of the *same* authored case. Each released synthetic panel is checked against its exact acquisition digest, case version, snapshot digest, method, collection time, and measurement identity. Numeric measurements are paired by exact panel, method, name and unit. The ideal result is the authored numerical measurement before optional fictional acquisition variation; it is not clinical truth. The observed delta is the difference of the two rendered synthetic values. The difference between these deltas includes acquisition variation and rounding. Missing/non-numeric panels are not zero-filled.

## Reproduction

Run from the root with the usual isolated Python environment:

```powershell
python experiments/gate-a/clinical_trajectory_audit.py --version focused-judgment/thyroid/1 --baseline-ms 21600000 --followup-ms 43200000 --seed-count 100 --output .local/thyroid-trajectory.json
```

Repeated `--version` accepts any exact immutable clinical model or practice version. The default CLI covers the supported focused models; broad developer checks explicitly include `sorted(patient.SUPPORTED_MODELS)` plus `list(clinical.PRACTICE_VERSIONS)`. Output files are created exclusively, with canonical aggregate content checksums. No patient records, clinical reference targets, model fitting, real intervention effects or clinical validation are included.

## Fictional replay evidence (24 December 2026)

Actual isolated replay, all 29 authorized versions and practice protocols, 100 seeds each per interval. Group totals reflect fictional encounter observations, not independent patients.

| Interval | Encounters | Entire authored state unchanged | Paired measurements | Ideal value unchanged | Observed value changed despite unchanged ideal |
|---|---:|---:|---:|---:|---:|
| 0–2 h | 2,900 | 685 | 50,440 | 36,360 | 11,125 |
| 2–6 h | 2,900 | 659 | 50,440 | 34,472 | 10,471 |
| 6–12 h | 2,900 | 2,900 | 50,440 | 50,440 | 16,657 |

Canonical aggregate digests: 0–2 h `1cc4eccdbfb4696641bd9a97238538bab752db8ae7cecc24cf3055a03d18eff4`; 2–6 h `ed7008d59fc62ee25d9ab2aa9a7deb598c04f2570614975c6e1074948fe7d00c`; 6–12 h `e312ab865333863661efdcb04d88e51b0af6871cfb27fe8c3cd37d3bdf7aeca5`.

The current authored models hold their trajectory at six hours. Some state values are already static earlier. Later fictional measurements may still vary under the selected measurement-variation protocol. An isolated observed change is not verified clinical progression. This boundary is explicitly pinned by a cross-version regression; changing it requires revisiting both the audit and player-facing explanation. No simulated trajectory should be interpreted as a forecast of the untreated course of illness. Reference use requires separately reviewed cohort/method/time matching and human scientific review.
