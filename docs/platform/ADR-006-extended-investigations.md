# ADR 006 — Extended investigation fixtures

## Decision

Add an opt-in `investigations-2` configuration alongside the existing
configurations. It retains the image stack, spirometry, EEG and EMG fixtures and
adds ultrasound cine, Doppler velocity, capnography and an event-locked evoked
potential trace. Gate A owns ordering, acquisition, processing, release and
submission evidence. Existing checkpoints retain their original registry identity.

## Artifact formats

The cine is a moving geometric phantom stored as frame-major little-endian
unsigned 16-bit samples. Its manifest records pixel spacing, the first frame's
source time and the frame interval. The last frame coincides with acquisition.
The viewer verifies the checksum and supports playback, frame selection,
window and level, zoom and calibrated in-plane distances. Playback changes only
the viewport and never advances the encounter clock.

Doppler velocity uses cm/s, capnography uses mm[Hg], and evoked potentials use
uV. The generic waveform viewer displays the sample clock, channel units and
fixture event markers. Each investigation has its own acquisition and release.

## Boundaries

All new outputs are procedural engineering fixtures. The cine contains no
anatomical images. The Doppler trace is independent of the cine and carries no
angle correction. Capnography and evoked potentials are generated signals and
do not represent validated physiological models. No clinical interpretation,
real patient data, DICOM import or clinical case authoring is included.
The original player, native Pulse monitor and laboratory adapter remain available.

## Verification

The shared Python and JavaScript contract vector checks cine identity and timing.
Gate A tests cover release, replay, recovery, corruption, rollback and evidence
binding. Viewer tests cover frame order, geometry, checksum and calibration.
The browser suite exercises playback without clock advancement and submits
the released artifacts.
