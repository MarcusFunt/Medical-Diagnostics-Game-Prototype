# ADR 008 · Simulated reference data and measurement tools

## Scope

The React workspace offers two additional native Pulse presets for pulmonary
fibrosis and chronic renal artery stenosis. Both use fixed severity 0.4,
with bilateral severity for the renal condition. Their pinned states are
generated using the existing Windows Pulse build. They are engineering presets,
not validated clinical cases. The native model may produce overlapping
measurements across conditions.

A separate reference dataset encounter exposes two bounded public simulated
derivatives through Gate A. FECGSYNDB supplies two dimensionless fetal ECG
projections. The simulated CIRS RF source supplies a reconstructed, single-slice
ultrasound image with a 0.5 mm pixel spacing. These independent references do
not represent the selected Pulse patient or a clinical case.

## Workspace

Open **Data sources** to view source links, attribution, rights and availability.
Choose **New reference dataset encounter**, order either investigation, advance
time and inspect the released result. The ordinary evidence selection and
revision-bound submission review apply. The image viewer initializes its
window from the actual pixel range. The waveform viewer adds two sample-snapped
cursors, signed time and value differences, window statistics and a command to
place the second cursor at the maximum. These measurements are local display
tools and do not alter the evidence.

The remaining catalog entries are research references. Their records are not
downloaded, imported or exposed as patient data. In particular, credentialed
and noncommercial sources require a separate access and rights review.

## Integrity and recovery

The provider verifies the checked-in bytes, declares the source-specific
calibration and pins the same checksum in its recovery validation. Gate A owns
collection, release, storage, replay and submission evidence. Corrupt bytes or
substituted calibration cannot be cited. The previous provider configurations
and their registry identities remain unchanged.

Build instructions and source hashes are in
[tools/reference](../../tools/reference/README.md). See
[attribution](../../fixtures/reference/NOTICE.md) for licenses and transforms.
No clinical case authoring or real patient records are included.
