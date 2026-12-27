# Medical Diagnostics Game

Local-first general-purpose medical simulation platform, with an educational
diagnostic game to be built on top of it. The user-directed priority is reusable
clinical workspaces, simulation engines, diagnostic data generators, artifact
viewers and a developer sandbox **before** publication of real medical cases.

The default root player remains an **engineering fixture, not a medical case**.
The opt-in clinical workspace also offers bounded, versioned fictional
diagnostic practice. It is not a validated clinical simulator.
No clinical use, clinical validation, or treatment functionality is claimed.
Diagnosis-only remains the gameplay scope unless explicitly revised.

## Repository orientation

Start with the [reconciled development baseline](docs/platform/RECONCILED-BASELINE-2026-12-27.md) for branch preservation, verification and the current worktree.

`main` is the integration branch. Start with the application and authority below.
For the whole-body case routes and compatibility, see
[Whole-body Gate A integration](docs/platform/WHOLE-BODY-GATE-A-2026-12-26.md)
and [Whole-body case family](docs/platform/WHOLE-BODY-CASE-FAMILY.md).
The [case capability matrix](docs/platform/CASE-CAPABILITY-MATRIX.md) lists
the supported investigations and evidence for each version.

## Canonical application

- Player UI, HTTP server and AI bridge: [experiments/playable-slice](experiments/playable-slice/)
- Transactional clinical clock and case authority: [experiments/gate-a](experiments/gate-a/)
- Dependency pins and Pulse repair: [tools/pulse](tools/pulse/)
- Public MIMIC-IV demo importer: [tools/mimic_iv](tools/mimic_iv/README.md)
- eICU and VitalDB observation imports: [tools/clinical_observations](tools/clinical_observations/README.md)
- [Clinical literature library](docs/CLINICAL-LITERATURE-LIBRARY.md) and [whole-body validation](docs/WHOLE-BODY-CROSS-SYSTEM-VALIDATION.md)
- Europe PMC literature evidence collection: [tools/europe_pmc_evidence](tools/europe_pmc_evidence/README.md)
- Historical selection and experiment records: [research](research/)
- Retired Python UI: [legacy](legacy/README.md)

Gate A alone owns the clinical clock, orders, releases, persisted state and
grading. Pulse is opt-in native engineering physiology; PME is a disposable
synthetic display of four committed numerical targets, not a diagnostic ECG.
The AF candidate remains unpublished. The latest SIWC availability must be
confirmed through account-holder consent; no API-key fallback.

## Current roadmap (2026-12-16)

1. Preserve the reconciled engineering baseline.
2. Build the general clinical GUI and developer simulation editor.
3. Generalize the patient-state, observation, artifact, engine and investigation contracts.
4. Integrate and verify physiological, electrical, laboratory, respiratory,
   neurological and imaging capabilities using independent engineering fixtures.
5. Establish medical evidence, provenance, asset storage and model capability
   registries; validate consistency and saved-state recovery.
6. Extend bounded AI interaction and case preparation against these contracts.
7. Only then author, validate and publish source-backed diagnostic cases.

GUI and engine integration proceed in parallel against shared interfaces. This
supersedes first-case-first sequencing, not the existing authority invariants.
The existing fixture remains a regression test, not a target clinical case.

- [Platform vision and roadmap](docs/GENERAL-MEDICAL-SIMULATION-PLATFORM.md)
- [Build versus reuse research](research/platform-components/2026-12-16-build-vs-reuse.md)

## Run on Windows

From this repository root, using the existing verified Windows installation:

    powershell -NoProfile -File .\game.ps1 doctor
    powershell -NoProfile -File .\game.ps1 start
    powershell -NoProfile -File .\game.ps1 test

For clinical practice, build the React workspace as shown below, then open
http://127.0.0.1:8787/workspace/ on the same computer. The original engineering
player remains at http://127.0.0.1:8787/. Stop the foreground server
with Ctrl+C. The default database is the existing user-local saved game.
Use -Database <path> to deliberately select another database. Tests use
temporary databases and never sign in or modify the normal saved game.

The launcher defaults to the existing D:\pulse-stage1-20261124 installation,
or accepts -DependencyRoot, -PythonPath, -PulseInstall and -PmeDir. Set
-FixtureOnly to run the synthetic non-native fixture with ordinary Python 3.11
and Node 24 (existing native encounters cannot advance in that mode).
Use -BrowserTests with game.ps1 test for the original native player browser
suites. For the React workspace, run the separate verification launcher
from the repository root (dependencies must already be installed):

    powershell -NoProfile -File .\tools\verify-workspace.ps1
    powershell -NoProfile -File .\tools\verify-workspace.ps1 -Native -BrowserTests

The workspace launcher builds, runs JS tests and actual synthetic Python-to-JS
projection checks, with optional browser suites on disposable databases.
Native mode verifies the pinned installation; the browser command uses
synthetic engineering/reference fixtures and excludes the optional recorded
PTB-XL browser segment. No normal saved game is touched by these tests.

A clean-machine native rebuild is not yet certified. See
[dependency recovery and build notes](tools/pulse/README.md).

## Clinical workspace preview

The preferred clinical game interface is the React workspace, which connects to the existing local player API at
[http://127.0.0.1:8787/workspace/](http://127.0.0.1:8787/workspace/).
The configured native Pulse installation also enables six fixed engineering
conditions, pressure and CO₂ traces, and a hemodynamics panel. See the
[Pulse investigation decision and data-source review](docs/platform/ADR-007-pulse-condition-investigations.md).
Build and test it using the [workspace guide](experiments/platform-shell-spike/workspace/README.md).
The original engineering player remains at the root URL for compatibility.
See [interface consolidation](docs/platform/CLINICAL-GUI-20261225.md).
The clinical workspace has a
separate searchable case library, shared-menu thirteen-family and targeted seven-family overlap practice,
known-family judgment practice, direct released-evidence citations, explicit
collection/release history, serial measurement comparison, learning progress
and completed-encounter study downloads. See the [generated fictional
capability matrix](docs/platform/CASE-CAPABILITY-MATRIX.md), the [Christmas
development log](docs/platform/CHRISTMAS-DEVELOPMENT.md) and the [historical
overnight handover](docs/platform/OVERNIGHT-SUMMARY-20261224.md).

These are fictional educational workflows; the branch is not a clinically
validated product or a released replacement for the existing player.

## Development baseline

The reconciliation branch preserves the full former local application history,
the original research, and the recovered dependency patch. Do not commit
OAuth credentials, account registration state, patient databases, raw clinical
data, native install binaries or private attachment directories.
The ordinary player authority uses player_safe=True. The raw historical
Gate A contract remains for engineering regression tests only.

GitHub CI checks the non-native contract and Node suites; native Windows
and PME browser verification are separate local gates. See
[reconciliation record](docs/RECONCILIATION-2026-12-14.md).


## Platform engineering packet

The initial contracts, shell comparison and read-only Pulse findings are recorded
in the [platform engineering records](docs/platform/README.md).
The [validation report](docs/platform/VALIDATION-2026-12-16.md) lists the
checks and remaining integration work.
