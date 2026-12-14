# Pinned native dependencies and source recovery

## Pulse

- Upstream: https://gitlab.kitware.com/physiology/engine.git
- Base: 5e29e5b13710a08cec90874be7d36ecb192ebcda
- Originally tested repaired commit: a1b46e061e400209cc5782068709153c7d487fbf
- Reconstructed commit (2026-12-14): 6ca01a4205f5c74100b313696044640890f68f85

The original worktree Git metadata was lost with its temporary parent
repository. A new standalone checkout was fetched from the exact base and
the original apply-cv-fix.py script was applied. All four modified files
matched the surviving source after normalizing line endings. The reconstructed
commit has a different identity; it is not a substitute for the existing
verified binary pin. A fresh build from the reconstructed source must be
verified, then explicitly adopted with updated artifact hashes and runtime
identity. Do not simply relax the adapter checks.

Reconstruct the source in a fresh directory:

    git init pulse
    cd pulse
    git remote add upstream https://gitlab.kitware.com/physiology/engine.git
    git fetch --depth 1 upstream 5e29e5b13710a08cec90874be7d36ecb192ebcda
    git switch -c repair/cardiovascular-oxygen-state FETCH_HEAD
    python <game-root>/tools/pulse/apply-cv-fix.py .
    git diff --check
    git diff

The script intentionally rejects mismatched upstream source. The upstream
LICENSE and NOTICE remain with the source checkout. The Python requirements
file is the observed historical environment freeze, not a minimal lock or
a guarantee of reproducible installation. The cardiovascular regression
script is preserved as historical engineering evidence and assumes the
original scratch layout; adapt paths in an isolated run before using it.

Verified historical toolchain: native Windows x64, VS2022 C++ toolchain,
CMake 3.31+, Java 17, Python 3.11.4, protobuf 7.35.0. See
../../research/ui-convergence/05-pulse-native-stage1-2026-11-24.md through
08-pulse-cardiovascular-repair-verification-2026-11-24.md for actual evidence.
Build a fresh isolated install, regenerate StandardMale initial state, and
repeat the native checkpoint and crash suites before changing pins.
Legacy pre-repair snapshots cannot be exactly migrated.

## Patient Monitor Engine

- Upstream: https://github.com/samhv-dev/patient-monitor-engine
- Pin: aa79eb072654b4e0db2a38939a933803729e373d
- Browser artifact: packages/renderer/dist/patient-monitor.iife.js

Use the verified installed artifact or build from the pinned source with its
own locked dependencies, retaining upstream license notices. A different
bundle must be independently verified and explicitly adopted.

## Accepted artifacts

SHA-256:
- PyPulse.cp311-win_amd64.pyd: 98d508df18094801477c9cd49bd18cefda2cd791089f62abb4882d6ce92dcc86
- StandardMale@0s.json: 796bf4253381c249ea8d0a1e15f106024a7a321c76495ecbeda0a6b93949ab91
- patient-monitor.iife.js: 4899f6454a770362b3db426ab10cfa73e18f5b03a33b315b864d31429af287f4

These hashes verify specific existing artifacts, not every linked native
library or a fully reproducible clean build. Do not download unknown binaries.
