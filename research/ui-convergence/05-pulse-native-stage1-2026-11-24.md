# Pulse Stage 0–1 native Windows evidence — 2026-11-24

Status: Stage 0 PASS; Stage 1 BLOCKED at native configure. No clinical or application integration claim.

Authority: Medical_Diagnostics_Game_Pulse_PME_Integration_Plan_v1.1_2026-11-23.md, sections 7.1, 11, 12 and 14. Stop on native failure; do not automatically substitute WSL, stub or change clock semantics.

## Baseline
- Worktree: D:\projects\Medical-Diagnostics-Game-Playable-Slice
- Branch: feat/first-playable-vertical-slice-20261122
- Previous HEAD: 43e5770786513461251daa5b047285be489e22f4
- Checkpoint: d1c301fa09ba096efabea6b95d4517ca4e78778a
- Seven modified files plus ten untracked files committed; 17 files, 818 insertions, 26 deletions. Includes UI model/recovery changes, AF candidate and evidence matrix, plan and browser evidence. Index was empty before staging; source diff whitespace check passed. Full diff check reports preexisting Markdown hard breaks/trailing blank lines; preserved rather than normalized. Working tree clean after checkpoint. No push or merge.
- Separate research checkout D:\projects\Medical-Diagnostics-Game-Prototype remains dirty at 7957a1e11e86445ee0b5f8713da49b931fcb1df3; no changes made there.
- Tests as found in 04-engineering-demo-acceptance-2026-11-23.md: backend 3 passed; Node server contract 10 passed; browser acceptance partial. Not rerun in this probe.

## Native environment
- Pulse source: C:\Users\marcu\AppData\Local\Temp\medical-diagnostics-t1-synthea-pulse-2026-11-21\Pulse
- Clean source at 5e29e5b13710a08cec90874be7d36ecb192ebcda. Source CMake specifies C++20 and CMake >=3.31.
- Native Windows x64, Python 3.11.4 AMD64 (MSC v.1934), win-amd64, executable C:\Users\marcu\AppData\Local\Programs\Python\Python311\python.exe. server.mjs uses process.env.PYTHON or python; no override present in inspected remote shell. Node v24.15.0.
- CMake 3.31.4; Visual Studio 2019 Build Tools MSVC 19.29.30154.0 (x64); Windows SDK 10.0.19041.0. C and C++ compiler detection succeeded. Visual Studio 2022 Enterprise present but no x64 C++ workload detected.
- JAVA_HOME=D:\Android\Studio\jbr; Java 25.0.3, but include\jni.h and include\win32\jni_md.h absent; lib\jawt.lib present.
- Isolated scratch D:\pulse-stage1-20261124; Python venv created with --system-site-packages, PIP_REQUIRE_VIRTUALENV=true and PIP_NO_INPUT=1 for the configure process. No global Python package install. No dependency builds/downloads reached. Optional baselines and both named datasets OFF.
- Source dependency scripts inspected: Abseil 20260526.0, Eigen 5.0.1, protobuf 35.0 (Python 7.35.0), pybind11 3.0.4. These are source selections, not installed/verified build dependencies.

## Reproduction
PowerShell, existing scratch/venv:
    $p = Join-Path $env:TEMP 'medical-diagnostics-t1-synthea-pulse-2026-11-21\Pulse'
    $s = 'D:\pulse-stage1-20261124'
    $env:VIRTUAL_ENV = "$s\venv"
    $env:PATH = "$s\venv\Scripts;$env:PATH"
    $env:PIP_REQUIRE_VIRTUALENV = 'true'
    $env:PIP_NO_INPUT = '1'
    cmake -S $p -B "$s\build" -G 'Visual Studio 16 2019' -A x64 "-DPulse_PYTHON_HOME_DIR=$s/venv" -DPulse_PYTHON_API=ON -DPulse_JAVA_API=ON -DPulse_GEN_DATA=ON -DPulse_DOWNLOAD_BASELINES=OFF -DPulse_DATASET_MHSRS2025=OFF -DPulse_DATASET_SPRINGER2026=OFF -DPulse_NUM_BUILD_PROCESSES=4

CMake exit 1:
    Could NOT find JNI (missing: JAVA_INCLUDE_PATH JAVA_INCLUDE_PATH2 AWT)
    CMakeLists.txt:190 (find_package)
    -- Configuring incomplete, errors occurred!

Raw configure.log is retained at D:\pulse-stage1-20261124\configure.log. SHA256: 27B848448DCB7547CE3C027000988A1E23299B74D304830B81805624BB0DD017. No build was started.

## Stage 1 disposition
- P-01 BLOCKED: no native Python binding built or imported. Native interpreter verified but spawned Pulse import/initialize/advance untested.
- P-02 NOT TESTED: StandardMale, HeartRate (1/min), SystolicArterialPressure (mmHg), DiastolicArterialPressure (mmHg), RespirationRate (1/min), final time and prior T1 Name warning not verified natively.
- P-03 NOT TESTED: state save/restore and uninterrupted comparison not run; no tolerance or equivalence claim.
- Runtime timestep, off-grid behavior, import/init/restore/step/serialize costs, memory, snapshot size and repeated performance not measured.
- Earlier WSL T1 evidence does not satisfy this gate.

## Decision
Recommend repairing the native build with a complete x64 JDK containing JNI headers, using a scratch-scoped JAVA_HOME/Pulse_JAVA_HOME_DIR. Reconfigure cleanly; verify the intended Python executable selected by CMake before building. A later compiler incompatibility is possible but not demonstrated; investigate only if encountered. Do not start Stage 2, PME, live monitoring or alter Gate A. Other permitted choices only after owner decision: WSL-native backend design or explicitly non-Pulse engineering stub. Stage 1 exit product/contract decisions remain open.
