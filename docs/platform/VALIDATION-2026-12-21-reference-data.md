# Reference data and measurements validation

The Windows Pulse build and React workspace were checked on 2026-12-21.

- Gate A native suite passed 144 tests. It included all eight fixed condition
  states, native blood-gas and waveform replay, and existing recovery tests.
- Platform Python contracts passed 20 tests. Generated types, Node contracts,
  legacy Python and legacy Node tests also passed.
- React production build and 54 workspace unit tests passed.
- The full fixture browser workflow passed, including source browsing, ordering
  both reference derivatives, waveform measurement, image inspection, reload,
  submission evidence and legacy-player retry.
- The native browser workflow passed for the new fibrosis and renal-stenosis
  presets and the existing COPD trace workflow.
- Five focused reference tests passed, including checksums, calibration
  substitution, corrupt stored evidence and known simulated ultrasound scatterer
  positions.

The references are simulated derivatives and the Pulse presets are fixed
engineering states. These checks do not establish clinical validity or a
physiological link between an external reference and a Pulse encounter.
