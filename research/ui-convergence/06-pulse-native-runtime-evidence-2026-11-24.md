# Pulse native Stage 1 runtime evidence — 2026-11-24

Status: native build PASS; runtime operation PASS; deterministic checkpoint continuation FAIL; Stage 1 remains open. Supersedes the configure blocker status in 05-pulse-native-stage1-2026-11-24.md without replacing its historical evidence. Engineering fixture only, not clinical validation.

## Build and isolation

- Host Marcus_Computer, native Windows x64; MSVC 19.41.34120 / VS 2022, SDK 10.0.19041.0, CMake 3.31.4, Temurin JDK 17.0.21.1+2, Python 3.11.4.
- Source clean at full pin 5e29e5b13710a08cec90874be7d36ecb192ebcda. Runtime version 4.4.0 reports abbreviated hash 5e29e5b; git resolves this uniquely to the full pin.
- Scratch D:\pulse-stage1-20261124. JNI fixed using local JDK. VS2019 failed Abseil minimum compiler requirement. VS2022 first build compiled dependencies but failed MSBuild at pip dependency conflict due to inherited TensorFlow/ESPHome. Isolated venv-isolated (include-system-site-packages=false), pip check passed, protobuf 7.35.0, TensorFlow and ESPHome absent. requirements-isolated-lock.txt records versions.
- Existing build-vs2022 reused, protoc 35.0 hash unchanged (2514B4ADA85E9EB9FD61AB045633A1B4300D4ED67969885A6F9C9A1862AD5846). All dependencies, Pulse, Python/JNI bindings, CLI and data generation completed. Exit 0 at 10:54:51 local. Data generation enabled; baseline downloads and optional datasets disabled. No source patch, downgrade or WSL substitution.

## Runtime verification

- Node-spawned native Python import PASS; PyPulse.cp311-win_amd64.pyd SHA256 a4e53430b574e397ba4aa9b0d70e7efcb32bec57f1c52bb7f36179c3717589a4. Original core probe stopped on incorrect expectation of full hash; preserved output. Corrected harness validates the short hash after independent full pin verification, same numerical tolerances.
- Native CLI one-second StandardMale scenario, both unwrapped and wrapped JSON: exit 0, samples at 0 and 1 s. Unwrapped gives protobuf no such field Name warning in pulse.engine.bind.ScenarioData; wrapped form using Scenario removes that specific warning and yields identical CSV. Engine schema wraps cdm ScenarioData. Source VitalsMonitor fixture uses unwrapped format; no upstream file altered.
- Initial values: HR 72.0454577124082 1/min; SBP 114.19550699504595 mmHg; DBP 73.50702929101185 mmHg; RR 11.904761904761866 1/min. 20 ms engine timestep.
- Three corrected one-second continuation trials PASS, 50 samples each, exact equality at restore and through 2 s. Initialization 17.46–17.97 s, save 37–57 ms, restore 65–78 ms, snapshot 2634554–2634557 bytes, import 0.648 s, process peak working set 97697792 bytes. Snapshot hashes differ between runs despite equal observations; no byte-identity claim.
- Expanded suite 6/7 PASS: initialize/save, independent initialization exact observed equality, 60 s partition (same step sequence, 3000 steps, exact final observed equality), off-grid characterization, 900 s run (45000 steps, 50.636829 s wall, 17.7736x real time), malformed snapshot rejection. Five-checkpoint chain FAIL at second restore, t=4.04 s: absolute deltas HR 3.397654664977665, SBP 0.6470997333143345, DBP 0.533041207746038, RR/time zero.
- Off-grid wrapper: 19 ms does not advance, +1 ms advances 20 ms; cumulative 80 ms request yielded 60 ms engine time and remainder 0.019999999999999997 s. Floating-point accumulation matters; no clock policy inferred.
- Diagnostic sweep: ten independent checkpoints, two-second continuation, each compares every 20 ms. Immediate restore observations equal in all ten; only 0.02 and 2.02 s checkpoints pass unchanged tolerance (math.isclose rel=1e-8, abs=1e-6 for values, time abs=1e-8 s, rel=0). Eight fail. At 2 s checkpoint, first failure at 2.86 s, HR 72.04577455968236 uninterrupted versus 75.5849967924732 restored (delta 3.5392222327908485); max SBP 0.6481247275427933, DBP 0.5339013517110516. Other failed checkpoints have HR deviations in ~2.2–5.3e-6 range. The earlier one-second tests stop just before the divergence at 2.02 s. No tolerance relaxation, root cause not yet proven.
- Existing game suites on 7ff89b873ce1789f7c3b4583edd9be1daf3d64a9: Gate A 39/39, backend 3/3, Node 14/14. Worktree clean before/after; no game code change. Separate research checkout untouched.

## Evidence locations (relative to scratch)

- build-vs2022.log SHA256 DA9A08BC2298AE00BA944E07F5CE5A450796B82370400424DF84AFDB1A788707; build-vs2022.exit.txt = 0. Previous failed logs .pre-isolation retained.
- verification-vs2022/summary.json SHA256 AAE86B584999C33018AACE2E76B786384ED83545CAD47CFB148DEADD85D76844 (original core harness failure retained).
- probe-vs2022-hashfix/probe.json SHA256 EE3CFC033A07E93B71A0885AB779716C2DD045283EF80AF1BA69BF5158679998; trajectories and state hashes alongside.
- probe-vs2022-expanded/expanded.json SHA256 F28D0737C59EEC9D4F8F5EBFBEB705784EC524E62FB4F0CDC515344DC185FED7.
- restore-diagnostic/results.json SHA256 FE88CA47DD4C4B9FAC0507C762AEE635CE86AA98A65B634300B6218186D7E3BC.
- scenario-vs2022/{wrapped,unwrapped}.{json,csv,log,exit.txt}; regression-pre-pulse logs; verification-vs2022 logs.
- Scripts stage1_probe_vs2022_hashfix.py, stage1_expanded_vs2022.py, diagnose-restore.py, verify-vs2022-isolated.ps1.

## Exit disposition

Stage 1 is not accepted for arbitrary deterministic persistence. Investigate engine serialization of transient cardiovascular state, compare supported binary/JSON formats and process restart, test around cardiac cycle boundaries and time remainder. Identify source-level root cause before deciding repair or explicit architecture policy. Do not simply widen numerical tolerance to absorb multi-bpm differences. No PME or live-monitor integration, no Gate A clock/adapter changes, no push or main merge. No clinical claims.
