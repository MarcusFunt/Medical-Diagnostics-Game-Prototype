# Pulse read-only capability report

## Scope and identity

The probe ran each requested signal in a separate process, restoring the pinned
StandardMale state. It sampled at 0 s and after 50 fixed steps of 20 ms. The
processes used temporary log and checkpoint files. No native source, installed
binary, live database or saved game was modified.

The runtime reported `a1b46e0`, corresponding to the tested identity
`a1b46e061e400209cc5782068709153c7d487fbf`. The binding SHA-256 is
`98d508df18094801477c9cd49bd18cefda2cd791089f62abb4882d6ce92dcc86`.
The StandardMale state SHA-256 is
`796bf4253381c249ea8d0a1e15f106024a7a321c76495ecbeda0a6b93949ab91`.
The inspected reconstructed source is commit
`6ca01a4205f5c74100b313696044640890f68f85`. It differs from the binary
identity. Source inspection is evidence about that source and does not prove
that the binary implements identical assessment logic.

The full machine-readable output, including exact values and profile hashes,
is [available here](2026-12-16-pulse-capabilities-v1.json). Values below are
rounded for display. A finite value is a candidate for mapping and has no
clinical validation from this probe.

## Direct requests

32 of 33 requests produced finite values at both sampled times. The final
request was an intentionally unknown name. Its nonfinite result was
preserved as missing.

| Request | Python unit argument | 0 s | 1 s | Result |
|---|---|---:|---:|---|
| `HeartRate` | `FrequencyUnit.Per_min` | 72.045458 | 72.045533 | Finite candidate |
| `SystolicArterialPressure` | `PressureUnit.mmHg` | 114.19551 | 114.19436 | Finite candidate |
| `DiastolicArterialPressure` | `PressureUnit.mmHg` | 73.507029 | 73.506648 | Finite candidate |
| `RespirationRate` | `FrequencyUnit.Per_min` | 11.904762 | 11.904762 | Finite candidate |
| `MeanArterialPressure` | `PressureUnit.mmHg` | 95.254169 | 95.253274 | Finite candidate |
| `OxygenSaturation` | No unit argument | 0.97550251 | 0.97546707 | Finite candidate |
| `PulseOximetry` | No unit argument | 0.97578325 | 0.97577955 | Finite candidate |
| `SkinTemperature` | `TemperatureUnit.C` | 32.355296 | 32.352656 | Finite candidate |
| `EndTidalCarbonDioxidePressure` | `PressureUnit.mmHg` | 36.37284 | 36.37284 | Finite candidate |
| `CardiacOutput` | `VolumePerTimeUnit.L_Per_min` | 5.7790183 | 5.7789298 | Finite candidate |
| `BloodVolume` | `VolumeUnit.mL` | 5487.2874 | 5487.3265 | Finite candidate |
| `BloodPH` | No unit argument | 7.4080763 | 7.4077135 | Finite candidate |
| `ArterialOxygenPressure` | `PressureUnit.mmHg` | 91.355294 | 91.337257 | Finite candidate |
| `ArterialCarbonDioxidePressure` | `PressureUnit.mmHg` | 37.802945 | 37.837651 | Finite candidate |
| `Hematocrit` | No unit argument | 0.4644807 | 0.46447739 | Finite candidate |
| `HemoglobinContent` | `MassUnit.g` | 821.26037 | 821.26037 | Finite candidate |
| `RedBloodCellCount` | `AmountPerVolumeUnit.ct_Per_uL` | 5160896.6 | 5160859.8 | Finite candidate |
| `WhiteBloodCellCount` | `AmountPerVolumeUnit.ct_Per_uL` | 7000 | 7000 | Finite candidate |
| `BloodUreaNitrogenConcentration` | `MassPerVolumeUnit.mg_Per_dL` | 13.677229 | 13.677866 | Finite candidate |
| `TotalProteinConcentration` | `MassPerVolumeUnit.g_Per_dL` | 5.9060748 | 5.9060293 | Finite candidate |
| `UrineSpecificGravity` | No unit argument | 1.0580177 | 1.0577128 | Finite candidate |
| `UrineOsmolality` | `OsmolalityUnit.mOsm_Per_kg` | 1005.2402 | 999.50456 | Finite candidate |
| `UrineProductionRate` | `VolumePerTimeUnit.mL_Per_min` | 0.92865301 | 0.92854754 | Finite candidate |
| `BloodConcentration / Albumin` | `MassPerVolumeUnit.mg_Per_dL` | 3691.2967 | 3691.2683 | Finite candidate |
| `BloodConcentration / Calcium` | `MassPerVolumeUnit.mg_Per_dL` | 4.8178123 | 4.817961 | Finite candidate |
| `BloodConcentration / Creatinine` | `MassPerVolumeUnit.mg_Per_dL` | 1.5799111 | 1.5799137 | Finite candidate |
| `BloodConcentration / Glucose` | `MassPerVolumeUnit.mg_Per_dL` | 94.414513 | 94.561373 | Finite candidate |
| `BloodConcentration / Sodium` | `MassPerVolumeUnit.mg_Per_dL` | 329.69203 | 329.70236 | Finite candidate |
| `BloodConcentration / Potassium` | `MassPerVolumeUnit.mg_Per_dL` | 15.639682 | 15.639563 | Finite candidate |
| `BloodConcentration / Chloride` | `MassPerVolumeUnit.mg_Per_dL` | 362.68531 | 362.68148 | Finite candidate |
| `BloodConcentration / Bicarbonate` | `MassPerVolumeUnit.mg_Per_dL` | 159.74662 | 159.73266 | Finite candidate |
| `BloodConcentration / Hemoglobin` | `MassPerVolumeUnit.mg_Per_dL` | 14966.6 | 14966.494 | Finite candidate |
| `NoSuchEngineeringSignal` | No unit argument | — | — | Missing |

No conversion was applied to the table. The substance results are mass
concentrations in mg/dL. A sodium, potassium, chloride or bicarbonate result
requires a verified molar-mass and, where applicable, valence conversion before
it can represent a panel value in mmol/L or mEq/L. HemoglobinContent is total
mass in grams and is distinct from the hemoglobin concentration request.
The skin temperature request represents skin temperature, not core temperature.
Do not infer an untested clinical interpretation from a finite value.

## Profile and restore checks

| Profile | Initial SHA-256 | One-second partition and restore |
|---|---|---|
| StandardMale | `796bf4253381c249ea8d0a1e15f106024a7a321c76495ecbeda0a6b93949ab91` | Matched |
| StandardFemale | `b68fc43b59faaeb7656ac9d2b33dd7562ec31b4381e1c46b4c103d26d5b6fb13` | Matched |
| Bradycardic | `10de68bf8bb27af84338aa8655769787f68aa384e6387a5530e8ca91c35c29f1` | Matched |

Each comparison used the existing four-channel adapter. A 50-step trajectory
was compared with 10 steps, serialization, restoration and 40 steps. Time,
heart rate, systolic pressure, diastolic pressure and respiration rate matched
within relative tolerance 1e-8 and absolute tolerance 1e-6. These checks cover
only the listed profiles and one-second trajectories. No condition constructor
was applied. The available constructor names are recorded in the JSON.

## Assessment access and source review

Inspection of the installed `PyPulse.Engine` and Python `PulseEngine` exposed
no method containing `assessment`. No ABG, CBC, CMP or urinalysis assessment
was called through the installed Python interface. The direct requests above
were executed, and the following assessment details came from source review.

| Family | Reconstructed C++ source | Integration implications |
|---|---|---|
| ABG | pH, arterial oxygen and carbon dioxide pressures, oxygen saturation and bicarbonate. Bicarbonate uses molar mass and valence. | Several direct requests are available. Verify conversion and saturation semantics before mapping. |
| CBC | Hematocrit, hemoglobin concentration, RBC and WBC counts, MCH, MCHC and MCV. Platelets are set to a hardcoded 325,000 per µL. MCH and MCV use configuration. | Direct candidates cover a subset. Platelets and configured indices require explicit provenance and must not be presented as dynamically modeled. |
| CMP | Albumin, BUN, calcium, chloride, bicarbonate in the CO2 slot, creatinine, glucose, potassium, sodium and total protein. ALP, ALT, AST and bilirubin are commented out. | Direct candidates cover some inputs. The CO2 proxy and calcium semantics need qualification. Keep unimplemented fields unavailable. |
| Urinalysis | Color, glucose, ketone, specific gravity, blood and protein are assigned. pH, bilirubin, nitrite, leukocyte esterase and microscopy are not implemented. | Specific gravity was directly sampled. The source calculates the ketone indicator from bladder glucose, which requires investigation. Other fields need a qualified access path. |

The dispatch is in `src/cpp/cdm/PhysiologyEngineThunk.cpp`. The blood panel
implementations are in `src/cpp/engine/common/system/physiology/BloodChemistryModel.cpp`
and urinalysis is in `src/cpp/engine/common/system/physiology/RenalModel.cpp`.
The source includes a console print in the ABG calculation. Source-level
availability does not establish a callable assessment in the installed
binding or clinical correctness.

## Decision and next work

Retain the verified runtime. A narrow, explicitly mapped direct-request
adapter could support a partial panel if unit conversions, source-time binding
and field meanings are verified. It cannot provide all assessment fields.
If a full native assessment is required, design a minimal binding for
`GetPatientAssessment` in a separate build, preserve the current installation
and compare output, identity, checkpoints and crash behavior before adoption.
Do not promote a field solely because a request returned a number.

The probe did not validate clinical accuracy, general disease support, full
assessment panels or long-run stability. The pinned rhythm enumeration has no
atrial-fibrillation option. A waveform alone would not demonstrate coupled
mechanical atrial fibrillation.

## Reproduction

Run on a machine with the existing verified Windows Pulse installation.
Choose a new output file. The script refuses to overwrite an existing report.

```powershell
$python = 'D:\pulse-stage1-20261124\venv-isolated\Scripts\python.exe'
& $python -B tools/pulse/probe_capabilities.py `
  --install 'D:\pulse-stage1-20261124\build-cv-fix\install' `
  --output 'D:\MedicalGame-Platform-Evidence\pulse-rerun.json'
```

The parent process applies a 40-second timeout per child. A failed or timed-out
probe is retained as a status in the report. The output path must be new.
