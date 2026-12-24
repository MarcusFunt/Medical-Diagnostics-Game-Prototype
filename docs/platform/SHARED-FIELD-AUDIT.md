# Shared fictional laboratory field coverage and next mechanism priorities

The developer-only inventory examines existing managed-panel specification variants in each shared practice. It checks whether the basic state representation for each required numeric or categorical field is available in all sampled snapshots of other authored families: exact owner, known status, canonical state unit, and a valid finite value or allowed category. It never outputs measurement values or changes which panels are managed. Different managed specification variants and existing non-managed report types remain separate. Presence of a valid field is not evidence that its modeled physiology is scientifically correct or that an assay should be exposed. A field can be inherited or held by a simplified authored mechanism.

## Actual fictional audit (24 December 2026)

Twenty synthetic case seeds per focused family at 0, 2 and 6 hours; aggregate across the shared-practice family sets. Family samples recur across protocols; these are not independent patients. Every existing managed specification's required fields passed the basic representation check in the selected snapshots.

| Shared practice | Family scope | Fictional snapshots | Managed panel IDs | Exact specification variants |
|---|---:|---:|---:|---:|
| /7 | 10 | 600 | 16 | 17 |
| /8 | 11 | 660 | 17 | 18 |
| /9 | 13 | 780 | 20 | 21 |
| /10 | 7 | 420 | 16 | 17 |

Across the broad /9 scope, the existing scoped renal-function panel has six currently unmodeled families possessing all required field representations, while another six lack one or more. Ferritin has two such unmodeled families with all basic fields present. The targeted /10 scope has one such ferritin opportunity. These are engineering review leads, not automatic enablement or validated numerical comparability. For the existing CBC or chemistry specification variants, no currently unmodeled family had all required state fields across the sampled snapshots. Merely switching capability flags would therefore not supply the missing mechanisms. Variant-level counts can overlap; do not sum them as unique patients or families. The aggregate inventory deliberately retains no actual values or individual case IDs.

## Recommended implementation order

1. Review the existing scoped renal-function projection and ferritin definitions for applicability outside their current families. Verify the actual state pathway is meaningful, the unit/method and specimen/time semantics agree, and a new version cannot create unsupported evidence or break earlier saved cases. If these conditions are not met, keep the request unmodeled.
2. Define genuinely shared typed physiological inputs for the high-utility CBC and chemistry panels. This requires explicit authored mechanisms, a reviewed reference dataset mapping, measurement identity and missingness behavior, and independently reviewed fictional ranges rather than zero-fill or normal-result defaults. Retain the distinct pre-variation and measured acquisition layers.
3. Evaluate the shared mechanism coverage and remaining availability clues with the actual status-only audit, while independently testing evidence sufficiency, both plausible alternative diagnoses and valid uncertainty/deferral. Do not equate any real-source cohort or hospital trajectory with the untreated fictional simulation.
4. Extend model capabilities using a new immutable version, not a retroactive change to saved case truth. Re-run prior fingerprints, full native/workspace/browser verification, and an independent human playtest before a release decision.

Reproduce the local aggregate inventory from the repository root:

```powershell
python experiments/gate-a/clinical_shared_field_audit.py --replicates 20 --output .local/shared-field-audit.json
```

This is architecture research only: no additional clinical model, data calibration, medical recommendations or release approval.
