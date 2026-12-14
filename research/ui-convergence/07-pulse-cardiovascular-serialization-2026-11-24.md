# Cardiovascular serialization investigation — 2026-11-24

Status: source omission confirmed and causal trajectory reproduced; patch not applied or tested. Stage 1 remains open.

Native Pulse 4.4.0, full source pin 5e29e5b13710a08cec90874be7d36ecb192ebcda, original source clean. Uses existing native VS2022 build and isolated Python 3.11 environment. No WSL or clinical validation.

## Source findings

- src/cpp/engine/common/system/physiology/CardiovascularModel.h:150,163 declares previous cardiac-cycle mean arterial O2 and arterial O2 running-average state within serializable variables.
- src/schema/pulse/engine/bind/Physiology.proto CardiovascularData fields 1–54 include CO2 counterparts but omit both O2 variables. src/cpp/engine/io/protobuf/PBPhysiology.cpp:47–191 omits them in both directions; Load calls Clear then SetUp then Serialize. CardiovascularModel.cpp:210 invalidates the O2 average, so lost sum/count cannot be recovered on load.
- SERunningAverage.cpp:20–44 resets sum/count to zero and returns zero for zero sum. PBProperties.cpp:1895–1917 correctly serializes sum/count when actually invoked.
- CardiovascularModel.cpp:1340 samples arterial O2; 1589–1593 computes mean, delta and resets average. Previous O2 mean is read before assignment, and git grep finds no initialization/restore assignment other than line 1592. The constructor calls Clear; initialization invokes RecordAndResetCardiacCycle at 304 before sampling O2 at 309. This is an additional uninitialized-state defect; differing restored O2 delta is consistent with it.
- NervousModel.cpp:498–524 computes chemoreceptor HR modification from arterial O2/CO2; CardiovascularModel.cpp:2611–2691 applies it and dampens HR updates at cycle start (2 per second, dt 0.02 s).

## Native diagnostic

Four checkpoint times 1, 2, 2.02, 4 s; same initial snapshot and baseline, both JSON and binary file APIs, 150 steps (3 s) per branch. Both formats reproduce identical HR/pressure/O2 maximum deviations at each checkpoint. At 2 s:
- t=2.02 s mean arterial O2 baseline 91.29762439665521 mmHg, restored zero. Chemoreceptor HR modifier baseline 0.058064915033774846 versus restored 88.53862073480494.
- t=2.86 s HR baseline 72.04577455968236 versus restored 75.5849967924732 bpm, delta 3.5392222327908485 bpm.
- Over 3 s continuation maximum SBP/DBP deltas 1.344964236627348 / 1.9845978759593095 mmHg.
- O2 delta varied between JSON/binary runs and across save points, including a subnormal value, consistent with an uninitialized previous mean. No assertion about exact memory content.
- Even the 2.02 s checkpoint previously passing the four-output tolerance has a mean O2 difference of 0.0004256556399582223 mmHg and an O2 delta discrepancy of 91.29719874101525 mmHg. Do not accept four-output equivalence alone.
- JSON 2.63 MB, binary 0.436 MB; binary is smaller but does not solve omissions. No tolerance changes. The observed temporal order and feedback source strongly support the missing O2 average as the cause of the major HR discrepancy; patch-and-retest still needed to establish sufficiency.

Evidence D:\pulse-stage1-20261124\cv-serialization-investigation\results.json SHA256 9D5340B2F2A6EA3CE8E9901224C89D98679ACFADA762CF7E73DCB8C2BCA77FFC; per-step trace CSVs and state files alongside. Script cv-serialization-investigation.py SHA256 963B5E93970A7F77CD5FC157AB2E4C8F0DD0D3BD40AFE2012BBC4137D7E36556. Original evidence from 06 preserved.

## Recommended next step

Separate Pulse patch branch/worktree: append new protobuf fields with unused tags (55,56), presence-aware previous-mean field and running average message; save/load both; explicitly initialize previous O2 mean before any read. Audit Clear/Initialize order and legacy snapshot behavior. Regenerate baseline states from patched engine; legacy states cannot exactly recover lost sample history, so reject them for deterministic continuation rather than silently claim migration. Rebuild and rerun full native suite, all checkpoint phases and fresh-process restart, including O2 and feedback observables, then test longer and intervention cases. No game integration until accepted. No Pulse source or game implementation changes made.
