# Mixed clinical practice with fictional laboratory variation

## Scope

The explicit player route new-practice-measured selects mixed-practice/2.
The family and complete latent model chosen for any seed are exactly those
of mixed-practice/1. It has a distinct case ID and version so saved games
cannot silently change behavior. Both practice versions keep the union
diagnosis catalog and withhold the family until feedback; available tests
still hint at the family. The original new-practice route remains available.

Only supported quantitative managed panels opt in to fictional-lab-variation/1:
CBC, chemistry, ABG, ferritin, iron studies, CRP, soluble transferrin receptor,
BHB and lactate when present in the underlying case. Qualitative urine,
radiograph, ECG and other unmodeled measurements are unchanged. Both ordinary
and varied results retain visible units/illustrative reference intervals.
The new mode is not a clinical or calibrated analyzer simulation.

## Capture and replay

The server selects the protocol from the accepted private case. The snapshot
case version must agree. Each snapshot-bound acquisition stores the new
clinical-lab-acquisition/3 schema, explicit protocol, panel-scoped method,
existing source time/revision and patient/body hashes; public disclosure is
limited to the existing public acquisition fields. The body is reconstructed
on restore using the same snapshot and order identity. Evidence roles and
supports are calculated from the measured report rather than the noiseless
latent model. Unchanged paths retain the previous equality and validation
rules. The immutable capture body and its acquisition are checked on restore;
an invalid protocol or tampered body/supports fail closed.

The adapter uses deterministic, bounded analyte-level encounter/instrument
bias and acquisition-level repeat noise. Bias is shared for the same analyte
across eligible panels; repeat variation is independent across orders/times.
Derived CBC indices, ABG bicarbonate/reference saturation, iron saturation
and chemistry gaps use the actual released primitives. Measured total CO2
and calculated ABG bicarbonate are related but distinct quantities. Bounds
are deliberately authored approximations; see the qualitative evidence and
18,720-panel synthetic sweep in OVERNIGHT-DEVELOPMENT.md. No actual patient
data, analyzer certification, treatment model or clinically validated
probability is claimed.

## Verification so far

Test-first failures: missing new version; client rejected the new start route;
player returned case_not_found. Five focused authority regressions pass
(all five case families, repeated CBC, four acid-base panels, old method
preservation, unchanged urine, restore/tampering, threshold-crossing measured
ferritin evidence/grade); player and client route tests pass; production
TypeScript/contracts/Vite build passes. Full native and actual browser
verification pending; do not mark complete until the isolated verifier passes.

### Measured practice verified (03:15 CET)

The separate mixed-practice/2 route is now playable. It keeps exactly the
same underlying case/profile as mixed-practice/1 for the same seed, but
uses distinct case identity and explicitly pinned fictional-lab-variation/1
capture method for eligible quantitative panels. Acquisition is reconstructed
on restore; captured observations, evidence roles and support binding all
refer to the released measurements. Prior mode, older focused cases, urine
and ECG retain their old contracts. In the synthetic seed 54 regression,
ideal ferritin 29.6 became measured 31.3 in illustrative units; the low
ferritin role disappeared, and the grader did not claim the hidden marker.
Tests also reject corrupted capture body and assessment on restore.

Verifier 009 passed at 03:15:32 CET: native Gate A 315 tests (2 optional
skips), platform Python 34, platform JS 58, player Python 25, player JS 42,
workspace 70, generated contracts, production build and actual Chromium
clinical browser workflow all passed, including measured mode CBC release
and reload. An earlier command used the nonexistent build:workspace script;
the correct npm run build and comprehensive build passed. No clinical
validation or actual patient data. Original main 851e36e and six preexisting
dirty source hashes reconfirmed unchanged at 03:10 CET.

Next: freeze old case capability allowlists and snapshot/acquisition replay
fingerprints so new investigations cannot leak into prior saved cases.
Then add a bounded fictional renal filtration/accumulation mechanism.
