# T1-SYN-PULSE-TECH-01 — combined technical run

**Date:** 21 November 2026 (Europe/Copenhagen)  
**Status:** Complete for the bounded, software-only probes below. This is not a clinical route comparison, adoption decision, or validation result.  
**Authority:** [Case Authority, Clinical Time and Evidence Contract v2.7](../../.codex-attachments/65ecec5b-1517-453f-8c45-878ba9fdf5b9/7dd88530-43bb-4f5c-97b6-fa3cd80a96de/10-case-authority-time-contract-v2.7-2026-11-20.md) was approved as the candidate-independent Gate A behavior contract. The owner then explicitly authorized cloning, installing, building, and running Synthea and Kitware Pulse together. Gate B clinical-case and qualified-reviewer approvals remain deferred and are required before a clinically grounded route comparison.

## Question and claim

This combined run tests two different roles against Gate A’s boundaries:

- **Synthea:** Can the pinned generator emit a repeatable static history bundle with enough provenance to preserve and reopen it as a historical input, while keeping game-owned clock, current case state, answer key, result lifecycle, disclosure, and grading outside the generated artifact?
- **Kitware Pulse:** Can the pinned engine build, initialize its source-provided patient configuration, advance one bounded second, and emit requested typed values with units?

Synthea and Pulse are not competing implementations of the same role. The run does not compare medical plausibility, accuracy, or treatment response. No synthetic output is a clinical case, and no numeric value is judged against a clinical range.

## Boundaries

- Exact source pins only: Synthea `bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc`; Pulse `5e29e5b13710a08cec90874be7d36ecb192ebcda`.
- One Synthea top-level module, one patient per run, three valid runs, one FHIR R4 patient bundle per run. Normal submodule loading for the selected module is retained.
- One Pulse patient configuration and one one-second scenario, four physiology requests, no external baseline comparison.
- Synthetic fixtures only. No credentials, real-patient data, learner-facing case, or network service.
- Pulse’s optional baseline downloads and MHSRS/Springer datasets remained disabled. The candidate outputs stayed in a disposable local scratch directory and are not redistributed.
- Gate A was used as the behavior boundary. Neither candidate was connected to the Gate A database, process, or runtime. The static wrapper’s false authority flags are descriptive metadata, not an enforced production adapter.

## Environment and commands

### Synthea

Windows, Gradle wrapper 9.2.1, OpenJDK 25.0.3. The isolated clone was clean at the pin. An accidental initial overlap ran two Gradle writers in the same checkout and caused XML result collisions; that attempt was stopped and its output discarded. The serial command `gradlew.bat build check test --no-daemon` exited 0 in 5m29s: 668 tests, 0 failures, 0 errors, 6 skipped. The first Checkstyle pass reported one nonfatal line-length warning; Checkstyle was up to date on the successful rerun. Compilation also emitted nonfatal warnings.

Each valid generation run exited 0 with:

```text
java -jar synthea-with-dependencies.jar \
  -s 41001 -cs 41002 -ps <41003 or 41004> -p 1 \
  -r 20200101 -e 20200101 -m hypertension \
  --exporter.fhir.export=true \
  --exporter.fhir_stu3.export=false \
  --exporter.fhir_dstu2.export=false \
  --exporter.baseDirectory=<separate-output-directory>/
```

The first filename guesses `-m hypertension.json` and `-m *hypertension.json` each exited 0 but loaded zero non-core top-level modules. The pin’s filter matches the extensionless module path: `-m hypertension` loaded exactly one top-level module (`Hypertension Module`). The zero-module probes are excluded from the three valid runs.

### Kitware Pulse

WSL Ubuntu 22.04, GCC 11.4.0, JDK 17.0.21, Python 3.10.12. The first configure using system CMake 3.22.1 failed because the pinned source requires CMake 3.31 or newer. CMake 3.31.10 was installed only in a Pulse-local Python virtual environment, after which configure succeeded. Pulse’s source copy was clean and the build was out-of-source.

CMake was configured in Release mode with the superbuild, Java/Python APIs, and data generation enabled; `Pulse_DOWNLOAD_BASELINES`, `Pulse_DATASET_MHSRS2025`, and `Pulse_DATASET_SPRINGER2026` were explicitly OFF. The external versions were Abseil 20260526.0, Eigen 5.0.1, protobuf 35.0 / Python protobuf 7.35.0, and pybind11 3.0.4. `cmake --build ... --parallel 4` exited 0 and built `Pulse`, `PulseScenarioDriver`, `PulseTests`, `PulseTestsDriver`, and `PulseData`. Test binaries were built but not executed; no clinical validation suite or baseline comparison was run.

The scenario is a scratch copy of the pinned [`VitalsMonitor.json`](https://gitlab.kitware.com/physiology/engine/-/blob/5e29e5b13710a08cec90874be7d36ecb192ebcda/bin/VitalsMonitor.json), with one `AdvanceTime` of 1 second, `SamplesPerSecond: 1`, an explicit CSV destination, and four requests: HeartRate (`1/min`), SystolicArterialPressure (`mmHg`), DiastolicArterialPressure (`mmHg`), and RespirationRate (`1/min`). Its patient file is the build-generated `StandardMale.json` configuration.

## Results

### Synthea — static historical input

The three valid one-patient runs reported one selected top-level module. Two runs used identical seeds (`-s 41001 -cs 41002 -ps 41003`); the variation run changed only `-ps` to `41004`.

| Run | Patient-bundle bytes | Allowlisted resources | Raw bundle SHA-256 | Canonical bundle SHA-256 | Draft input SHA-256 |
|---|---:|---|---|---|---|
| Repeat 1 | 173,137 | Patient 1, Encounter 6 | `6f6f3a9c5deca7314ca47daa7e2f7bf9db84c2fce986ef8586a61e4f3dabd9c3` | `8531f9ff40351163148d02ba3534bcfa3013aac20c7d4f7c1a672bfbe89c164f` | `23e88d0fa803b2cf7e3dbcd07cbf70b4fd32020018a7cef5886276ae40ada6ba` |
| Repeat 2 | 173,137 | Patient 1, Encounter 6 | `6f6f3a9c5deca7314ca47daa7e2f7bf9db84c2fce986ef8586a61e4f3dabd9c3` | `8531f9ff40351163148d02ba3534bcfa3013aac20c7d4f7c1a672bfbe89c164f` | `23e88d0fa803b2cf7e3dbcd07cbf70b4fd32020018a7cef5886276ae40ada6ba` |
| Person-seed variation | 484,764 | Patient 1, Encounter 17 | `11eb52e7d1853e41d7e561f9d80ece511a596db9e18ce6fb15487b2d9b1e3b29` | `cff2738c668420d91ff80ba6371f767195b6e2f9ef010197246ed8fa85be730e` | `22c42f0bd8422d465f3d44d9700276301cdec6dd5d758ca13ba1e11948da4f69` |

The same-seed patient bundle was byte-identical. Changing only the person seed changed identity-stripped demographic/history content. The allowlist was `Patient`, `Condition`, `Encounter`, `Observation`, `AllergyIntolerance`, and `MedicationRequest`; in these runs, only `Patient` and `Encounter` were present. No Condition, Observation, AllergyIntolerance, or MedicationRequest was generated in this fixture. This is an observation about these three outputs, not a claim about the whole Synthea repository or clinical suitability.

A scratch `draft-historical-record-input-0.1` wrapper retained each allowlisted resource intact, source IDs, coded/time/value fields where present, pin, module, seeds, dates, FHIR version, and bundle/config/module hashes. All three saved wrappers reopened and reserialized byte-identically. A two-item, hand-authored, code-free format control used the same wrapper schema and also reopened byte-identically. Hashes: config `6a19546db2d08af2edba3417706092780f603b2ccb17093902d316bd1a019360`; module `edb365dfae5aecb1d503228b182d5e891b51bc312770db6ce3bcb1bc762533a1`; format control `53f86e58975ed0127b64f29264c4b2c6820604299c57afc857ea8edffebb31c`.

**Result:** The bounded static generation, repeatability, seed-variation, provenance, and serialization checks passed. The tested output did not supply the richer history resource types the draft allowlist could accept, so this fixture alone does not demonstrate a useful hypertension history or a complete authored case.

### Kitware Pulse — bounded runtime seam

The build exited 0. `PulseScenarioDriver` exited 0 on the one-second scenario, logged expected final simulation time `1(s)`, and wrote two samples at 0 and 1 second with the requested units:

| Time (s) | HeartRate (1/min) | SystolicArterialPressure (mmHg) | DiastolicArterialPressure (mmHg) | RespirationRate (1/min) |
|---:|---:|---:|---:|---:|
| 0.00 | 72.05 | 114 | 73.5 | 11.90 |
| 1.00 | 72.05 | 114 | 73.5 | 11.90 |

These are raw, display-rounded outputs from the synthetic configuration, not clinical targets or an accuracy result. The driver logged one nonfatal protobuf JSON warning about an unknown `Name` field before continuing; record this as a compatibility issue to investigate before adapter use. The selected run did not use downloaded validation baselines or compare expected physiological values.

**Result:** The pinned engine’s build, initialization path, one-second internal time advance, and typed output seam were demonstrated. A game-owned clock adapter, pause/resume behavior, candidate-to-Gate-A noninterference, and clinical validity were not tested.

## Gate A relation and decision

The existing [Gate A run record](../../experiments/gate-a/RUN.md) reports PASS on commit `764074a1520973a990539000f17cdb1a0ff8d2d1`: 39 tests, A01–A11 passed. It was not rerun as part of this candidate probe. Because neither candidate was integrated with Gate A, this run does not establish candidate-specific A01/A03/A07/A11 behavior. The scratch wrapper’s authority flags do not replace those tests.

The results narrow technical feasibility by role, not by clinical quality: Synthea can serve as an offline, deterministic historical-resource generator for this exact fixture, with sparse allowlisted output; Pulse can build and return time-stamped, typed values, with a startup parse warning and no clinical comparison. Neither candidate is selected or cleared for reuse.

**Next decision:** If a first-slice route still depends on disease progression or clinically interpreted physiology, prepare the smallest Gate B synthetic case/reference packet and obtain qualified-reviewer approval before any Pulse route comparison. If it does not, keep Pulse deferred and continue only with a candidate-independent/static-history boundary decision. No additional modules, populations, or Pulse baselines were run to rescue this fixture.

## Scratch artifacts

The Windows scratch root is `C:\Users\marcu\AppData\Local\Temp\medical-diagnostics-t1-synthea-pulse-2026-11-21`; Pulse’s copied source, build, install, and venv are under `/tmp/medical-diagnostics-t1-synthea-pulse-2026-11-21` in WSL. The scratch area contains command logs, the three Synthea bundles and wrapped records, the code-free control, the one-second Pulse scenario, and CSV. It is local-only and not committed.

Key Pulse hashes: scratch scenario JSON `b5ecdd04fbfa0e8862fe11635a6b1ffd19c43f2302a15a8baea679141e24c4c9`; CSV `80cb8dde005e55b4652d348bd6e06160f3755eab99f22e62ec0123c2e1390877`.

## Source record

- [Revised selection plan v2.4](09-revised-selection-plan-v2.4-2026-11-20.md) and [prioritized T0 screens v2.4](07-stage3-t0-prioritized-components-v2.4-2026-11-20.md) define the role-specific T1 boundaries and pins.
- [Original Synthea-first proposal](11-t1-route-narrowing-proposal-2026-11-21.md) is superseded only as to the owner-authorized addition of a Pulse technical probe; Gate B remains deferred.
- [Synthea pinned README](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/README.md), [`App.java`](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/src/main/java/App.java), [`Generator.java`](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/src/main/java/org/mitre/synthea/engine/Generator.java), [`Module.java`](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/src/main/java/org/mitre/synthea/engine/Module.java), and [`hypertension.json`](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/src/main/resources/modules/hypertension.json).
- [Pulse pinned README](https://gitlab.kitware.com/physiology/engine/-/blob/5e29e5b13710a08cec90874be7d36ecb192ebcda/ReadMe.md), [`CMakeLists.txt`](https://gitlab.kitware.com/physiology/engine/-/blob/5e29e5b13710a08cec90874be7d36ecb192ebcda/CMakeLists.txt), and [`VitalsMonitor.json`](https://gitlab.kitware.com/physiology/engine/-/blob/5e29e5b13710a08cec90874be7d36ecb192ebcda/bin/VitalsMonitor.json).

