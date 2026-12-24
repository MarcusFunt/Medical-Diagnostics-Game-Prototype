# Shared-menu request availability and blind assessment limits

The developer-only fictional audit tests a remaining gameplay clue: opening menus can be identical even though the underlying simulator only provides a subset of requested investigations/examinations. This is a scope limitation, not information from clinical findings. No symptom text, laboratory value, reference diagnosis, patient record or individual case identifier is saved. The audit evaluates only request status (`committed` or `not_modeled`) in disposable fictional authority databases and checks that unsupported requests do not mutate the projection. It uses two representative encounters for training and two distinct encounters for held-out verification per authored family. Initial public menu signatures are also checked.

## Replay results (24 December 2026)

| Shared practice | Families | Initial menu signatures | Requests / encounter | Distinct training status vectors | Held-out matches with exactly one family | Held-out multi-family | Unsupported requests mutating state |
|---|---:|---:|---:|---:|---:|---:|---:|
| /7 | 10 | 1 | 26 | 9 | 16 / 20 | 4 | 0 / 656 |
| /8 | 11 | 1 | 27 | 10 | 18 / 22 | 4 | 0 / 784 |
| /9 | 13 | 1 | 31 | 12 | 22 / 26 | 4 | 0 / 1,172 |
| /10 | 7 | 1 | 31 | 7 | 14 / 14 | 0 | 0 / 636 |

Across 164 fictional encounters, 4,708 full-menu requests (1,460 supported; 3,248 unsupported) were exercised. All unsupported requests preserved state. No held-out status vector had a unique wrong-family match or was unseen. Exhaustively probing every request can therefore identify much of the underlying authored *family scope*, even without reading the observations. These deliberately balanced synthetic repetitions are not independent patients, a clinical classification estimate, or an instruction to play this way. The report intentionally omits per-request fingerprints and exact individual case details. The current versioned family-level modeling limit must be disclosed: an unavailable test is not a negative result.

## Recommended next architecture

Do not disguise unmodeled requests with normal or fabricated values. Keep absence transparent and outside evidence grading. Prioritize a small set of genuinely shared measured mechanisms across the overlapping authored cases, with independent review of any clinical assumptions, before claiming the practice is blind to model coverage. Preserve prior immutable cases and add new versioned protocols when capabilities change. Continue player-facing testing where information is disclosed after deliberate interview/exam/order actions and conclusions are evidence-bound; manual blind playtesting remains a separate acceptance gate. Expanded coverage does not substitute for clinical validation.

Reproduce using the existing isolated Python environment:

```powershell
python experiments/gate-a/clinical_availability_audit.py --replicates 2 --output .local/availability-audit.json
```

The tool creates only a new output file and disposable local fictional fixtures, never the normal service database.
