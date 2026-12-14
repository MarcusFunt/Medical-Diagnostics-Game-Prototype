# Medical Diagnostics Game

Local, diagnosis-only educational game under development. The current playable
case is an **engineering fixture, not a medical case**. No clinical use, clinical
validation, or treatment functionality is claimed.

## Canonical application

- Player UI, HTTP server and AI bridge: [experiments/playable-slice](experiments/playable-slice/)
- Transactional clinical clock and case authority: [experiments/gate-a](experiments/gate-a/)
- Dependency pins and Pulse repair: [tools/pulse](tools/pulse/)
- Historical selection and experiment records: [research](research/)
- Retired Python UI: [legacy](legacy/README.md)

Gate A alone owns the clinical clock, orders, releases, persisted state and
grading. Pulse is opt-in native engineering physiology; PME is a disposable
synthetic display of four committed numerical targets, not a diagnostic ECG.
The AF candidate remains unpublished. The latest SIWC availability must be
confirmed through account-holder consent; no API-key fallback.

## Run on Windows

From this repository root, using the existing verified Windows installation:

    powershell -NoProfile -File .\game.ps1 doctor
    powershell -NoProfile -File .\game.ps1 start
    powershell -NoProfile -File .\game.ps1 test

Open http://127.0.0.1:8787 on the same computer. Stop the foreground server
with Ctrl+C. The default database is the existing user-local saved game.
Use -Database <path> to deliberately select another database. Tests use
temporary databases and never sign in or modify the normal saved game.

The launcher defaults to the existing D:\pulse-stage1-20261124 installation,
or accepts -DependencyRoot, -PythonPath, -PulseInstall and -PmeDir. Set
-FixtureOnly to run the synthetic non-native fixture with ordinary Python 3.11
and Node 24 (existing native encounters cannot advance in that mode).
Use -BrowserTests with test to include the locally installed Playwright suites.

A clean-machine native rebuild is not yet certified. See
[dependency recovery and build notes](tools/pulse/README.md).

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
