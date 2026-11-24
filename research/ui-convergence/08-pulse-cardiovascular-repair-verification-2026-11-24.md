# Pulse cardiovascular repair verification — 2026-11-24

Status: native repair verified for the tested persistence scope. Engineering evidence only; no clinical validation, game integration, or unrestricted determinism claim. This supersedes the persistence blocker recorded in 06 and 07.

## Provenance and build

- Original Pulse pin 5e29e5b13710a08cec90874be7d36ecb192ebcda preserved. Separate worktree D:\pulse-stage1-20261124\pulse-cv-fix on fix/cardiovascular-oxygen-state-20261124, clean at a1b46e061e400209cc5782068709153c7d487fbf.
- Four-file patch adds presence-aware previous arterial O2 mean (field 55), arterial O2 running average (field 56), both load/unload paths, explicit initialization, and rejection of states missing required oxygen history with actual failure propagation.
- Native VS2022 x64 isolated Python 3.11.4 and protobuf 7.35.0. Existing C++ dependencies reused, separate build-cv-fix and install prefix. Configure/build both exit 0; install, genData, genStates and Node-spawned import all exit 0. Runtime 4.4.0 short hash a1b46e0 matches full commit. Binding SHA256 98d508df18094801477c9cd49bd18cefda2cd791089f62abb4882d6ce92dcc86.
- Regenerated StandardMale@0s.json SHA256 796bf4253381c249ea8d0a1e15f106024a7a321c76495ecbeda0a6b93949ab91; both fields present, previous mean 91.3283524158312 mmHg, running sum 2375.057532416959 with 26 samples. Legacy snapshots cannot be exact-migrated.

## Results (checked 11:49 local)

- Primary 3/3 PASS, exact observed equality through 50 continuation steps after each 1-second checkpoint. Initial four outputs unchanged from original native initialization. 20 ms timestep. Import 0.697 s, fresh initialization 15.58–15.62 s, JSON save 36.6–37.4 ms, restore 62.8–75.2 ms, JSON size 2634741–2634745 bytes, peak working set 98217984 bytes.
- Expanded 7/7 PASS, including previously failing five-checkpoint chain, 60 s partition (exact endpoint equality), independent initialization, malformed snapshot rejection and 900 s stability (45000 steps, 51.7643 s, 17.3865x real time). Off-grid characterization still shows cumulative 80 ms request may advance only 60 ms; wrapper floating-point remainder issue is not fixed by this patch.
- Cardiovascular regression 8/8 PASS, including separate-process binary restore and ten repeated binary checkpoints (exact equality in all nine outputs and time), active exercise and asthma JSON restoration (exact equality for each 300-step continuation), legacy file/string rejection and individual missing field rejection.
- Sweep 350/350 PASS, 175 checkpoint times (each tick 1–170, plus 200,201,202,250,500), both JSON and binary, 150 continuation steps each = 52500 post-restore steps. All comparisons use unchanged abs 1e-6 / rel 1e-8 for outputs and time abs 1e-8 s / rel 0. Maximum absolute deviations: time 0; HR 1.4210854715202004e-14 bpm; SBP/DBP/RR 0; mean arterial O2 2.0605739337042905e-11 mmHg; O2 delta 2.0548895918182097e-11 mmHg; chemoreceptor HR scale 3.6715075424353927e-13; baroreceptor HR scale 0; arterial CO2 5.400124791776761e-13 mmHg. Compare original targeted four-checkpoint maximum HR 3.5392 bpm and O2 91.2976 mmHg; tested defect resolved.
- Game regression Gate A 39/39, backend 3/3, Node 14/14. No game code changed. No claim of full disease/intervention or clinical validation.

## Evidence (relative to D:\pulse-stage1-20261124)

- build-cv-fix.log SHA256 6800E07E15A917366E3CB1667979E112288263C3CD1CAFE3BACEA105118BF57F
- cv-fix-verification/summary.json SHA256 986C1BF87B1DDD6593DE4F0A556BBED858A5D95F00ED29B7F4FAC360E62F8D13
- probe-cv-fix/probe.json SHA256 E262CFE1DF70FC9182EF327D615F5D3DA1B3FAE47C9875991D63A8E301067613
- probe-cv-fix-expanded/expanded.json SHA256 23BF8B708B3EEAA08F4100003CE16C421D8C2FED786B10E5AED54C30CF126C7B
- cv-fix-regression/report.json SHA256 434EFEDC298CC6BE691E15F4020A883E1AFD950DC9F27EAC8E9FDDEACA005D75
- cv-fix-regression/sweep.json SHA256 51B9907713664EF20BBD2EDFAF613C4C3A883F2BF4BCBF9416B534BA9E29DBC4
- cv-fix-regression.py SHA256 45EA5F7A9C43F87BFE50EFD25A6948F27E62B4B79C5B8E3836D6903A51608216
- Scripts verify-cv-fix.ps1, stage1_probe_cv_fix.py, stage1_expanded_cv_fix.py; per-test logs and retained snapshots alongside. Original evidence retained.

## Disposition

The specific native Stage 1 persistence blocker is resolved in the tested scope. Before Stage 2, formally select the patched runtime/pin, decide legacy-state rejection and artifact provenance, approve Gate A clock/event semantics and integer tick quantization, observation allowlists and scheduler policy. Test adapter commit/restart/idempotency boundaries separately. Upstream submission not yet performed. No PME, live monitor, Gate A/Pulse integration, main merge or push.
