# ADR 007 · Pulse condition investigations

## Decision

The React workspace can start a bounded engineering encounter from six fixed
Pulse condition states. Gate A owns the continuation, investigation lifecycle,
artifact release and submission evidence. The native Pulse runtime supplies the
measurements. The existing player and independently generated provider fixtures
remain available. There is no case authoring interface.

| Condition | Fixed Pulse configuration |
| --- | --- |
| COPD | Bronchitis and bilateral emphysema, each 0.45 |
| Pneumonia | Bilateral severity 0.45 |
| Acute respiratory distress syndrome | Bilateral severity 0.65 |
| Chronic anemia | Reduction factor 0.25 |
| Chronic ventricular systolic dysfunction | Pulse's default condition |
| Dehydration | Severity 0.15 |

These are simulated StandardMale starting states, generated using the pinned
Windows Pulse build. They are engineering presets. They do not establish clinical
accuracy, differential diagnosis, disease severity calibration or teaching validity.
Some conditions can have identical initial vital signs. Inspect model outputs over
time and validate each intended clinical use independently.
In a pinned-build comparison, pneumonia and ARDS at the same severity of 0.45
produced identical values for the tested hemodynamic and blood-gas fields at
30 seconds. The ARDS preset uses 0.65 to exercise a different model severity.
These measurements alone cannot distinguish the two conditions.

## Available investigations

- Pulse arterial pressure and tracheal CO₂ traces contain four seconds of native
  samples at 50 Hz. The latter is a model tracheal partial-pressure trace, not
  a measurement from a physical capnograph.
- The Pulse Doppler velocity estimate uses native `LeftHeart` `Outflow` in
  mL/s divided by an assumed fixed 3 cm² area. Since 1 mL = 1 cm³, the result
  is a cross-sectional mean velocity estimate in cm/s. It has no beam angle,
  spatial velocity distribution, ultrasound image or spectral information.
- Pulse hemodynamics requests systolic, diastolic and mean arterial pressure,
  cardiac output, ejection fraction and end-tidal CO₂. Missing or out-of-range
  native values are marked unavailable.
- Existing laboratory panels continue to use native checkpoint measurements.
- The earlier ultrasound cine and Doppler fixtures remain independently generated
  engineering examples. Those fixtures are not linked to the selected disease
  state. The separate Pulse velocity estimate is a simplified flow calculation,
  not a simulated ultrasound acquisition.

## Lifecycle and recovery

An order binds the current Pulse checkpoint, model profile and vital values.
After four seconds of clinical time, Gate A restores a separate native engine,
samples the trace and checks its ending vitals against the live continuation.
After another second the trace is released. Only released artifacts can be read
or cited. Payload hashes, calibration, acquisition identity and source revision
are verified on recovery and when evidence is bound to the submission.
Unreleased orders are cancelled at submission. A missing or corrupt checkpoint
blocks continuation. A missing native signal is marked unavailable.

Start the application with the configured `game.ps1 start` launcher, open the
React workspace and choose a **Pulse engineering condition**. In **Investigations**,
order a trace or hemodynamics panel, then advance five seconds. Inspect the released
waveform and select it under **Reasoning** before reviewing the submission.
The condition selector is available only when the pinned native installation
passes verification.

## Pins and generated states

The engine revision, Windows binding hash, synthetic patient hash, profile
configuration and per-state SHA-256 values are recorded in
[`fixtures/pulse`](../../fixtures/pulse/). The serialized states contain model
data and no native executables. They are specific to the pinned build. Native
initialization can take several minutes per condition.

Use the isolated Windows Python and installation described in
[`tools/pulse/README.md`](../../tools/pulse/README.md) to generate into an empty
directory.

```powershell
python tools/pulse/generate-condition-states.py --install D:\pulse-stage1-20261124\build-cv-fix\install --output D:\pulse-condition-states-new
```

Compare generated files with the checked-in lock before changing any pins.
Regeneration can depend on the build and platform. Review new results and run
the native and browser suites before updating the committed states.

## Data sources reviewed

No patient datasets were downloaded or shipped. The following are candidates for
a separately governed data adapter.

| Source | Coverage and constraints |
| --- | --- |
| [VitalDB](https://vitaldb.net/dataset/?query=overview) | 6,388 surgical cases with waveform tracks including capnography and blood pressures. CC BY 4.0 with attribution and no reidentification. Track availability varies. |
| [MIMIC-IV-Echo](https://physionet.org/content/mimic-iv-echo/1.0.1/) | DICOM echo and structured Doppler-derived measurements linked to MIMIC-IV. Credentialing, training and a data use agreement are required. The credentialed license restricts use and sharing. |
| [EchoXFlow](https://huggingface.co/datasets/Ahus-AIM/EchoXFlow) | 666 examinations with B-mode, color, tissue, pulsed-wave and continuous-wave Doppler. CC BY-NC-SA 4.0. Single-center, single-vendor data. |
| [Open-H-RF](https://open-h.github.io/Open-H-RF/) | Raw ultrasound channel data and reconstruction geometry, CC BY 4.0. Individual subsets vary. The [TU/e cardiac subset](https://github.com/open-h/Open-H-RF/tree/main/datasets/tue-cardiac) contains 12 healthy volunteers. |

VitalDB is a candidate for reusable pressure and capnography examples. EchoXFlow
has direct Doppler coverage for noncommercial research, and MIMIC-IV-Echo offers
clinical linkage subject to access restrictions. None of these sources provides
a verified, universally synchronized set of all requested modalities for every
disease. Check the individual record, permissions and provenance before reuse.

Pulse is distributed under Apache 2.0. See
[Pulse documentation](https://pulse.kitware.com/_about_pulse.html) and the
[fixture notice](../../fixtures/pulse/NOTICE.md).
