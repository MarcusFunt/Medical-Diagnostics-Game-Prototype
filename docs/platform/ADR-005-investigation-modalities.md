# ADR 005 — Incremental investigation capabilities

## Decision

Keep Gate A responsible for orders, acquisition, processing, release, evidence
and recovery. Extend the existing Pulse laboratory adapter with chemistry and
blood gas panels. Register a separate opt-in `investigations-1` configuration
for a synthetic image stack, spirometry, EEG and EMG. The existing player,
native Pulse integration and earlier configurations remain available.

## Laboratory

The `pulse-basic-v1`, `pulse-chemistry-v1` and `pulse-gas-v1` panels read a
verified native Pulse checkpoint. Chemistry converts native mass concentrations
to mmol/L using the specified molar masses. Protein measurements and blood gas
pressures use explicit units. Missing, nonfinite and out-of-range values are
unavailable. Bounds are engineering guards and carry no clinical interpretation.
Samples bind the panel, checkpoint and acquisition to the persisted order.

## Imaging and signals

The image stack is an integer geometric phantom in slice, row, column order.
Its spacing is 2, 1, 1 mm. The volume viewer supports slices, window and level,
zoom and a distance ruler using the declared spacing. Volume bytes and geometry
are bound to the artifact identity and verified on read and recovery.

Spirometry contains exhaled volume in L and flow in L/s, calculated as its
derivative. EEG and EMG are seeded synthetic signals in microvolts with named
channels and fixture event markers. The viewer reads calibrated samples and
shows markers. The spirometry plot pairs the two channels by sample index.
Released artifacts can be opened, cited in submission review and replayed.

## Boundaries

These fixtures demonstrate the engineering pipeline. They provide no clinical
validation, interpretation, real patient data, DICOM import or physiological
respiratory and neurophysiology models. New source data and clinical cases need
separate review. Checksums detect corruption and mismatched metadata and do not
authenticate an adversarial database.

## Verification

The Gate A tests cover deterministic output, artifact validation and corruption,
release, evidence binding and recovery. Shared contract tests cover volume
geometry and signal markers in Python and JavaScript. React tests cover viewing
and submission. Native laboratory tests require the pinned Pulse runtime.

## Verification on Windows, 2026-12-20

- `game.ps1 test` passed, including 120 Gate A tests, the shared contract
  suites and the original player tests. The pinned Pulse and WFDB runtimes
  were available.
- The React build and 47 workspace unit tests passed.
- `npm run test:workspace-browser` passed in fixture-only and native Pulse
  modes. The browser exercised image measurements, signal views, panel release,
  reload, submission evidence and the existing player.
- The tests include checksum corruption, transaction rollback, command replay
  and source-binding failures. They establish engineering behavior only.
