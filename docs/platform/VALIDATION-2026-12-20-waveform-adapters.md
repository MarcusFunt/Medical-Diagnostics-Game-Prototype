# Waveform adapter validation

Validated on Windows on 2026-12-20 against baseline
`3d0f1baee2488713e32c88d2e0ebc3c1fbd1b6f9`.

## Results

- The seven `test_waveform_adapters.py` tests passed with the reviewed WFDB
  checkout installed in an isolated Python environment. They cover deterministic
  generation, physical decoding and calibration, source rejection, release,
  submission evidence, recovery, missing runtime, interrupted writes, stale
  revisions and corrupt artifacts.
- `game.ps1 test -BrowserTests` passed with the configured native Pulse and
  PME runtimes. This includes the existing Gate A, platform and player suites.
- The React production build and unit tests passed.
- The workspace browser suite passed both without native Pulse and with native
  Pulse and the pinned WFDB runtime enabled. It exercised both adapter results,
  channel selection, submission evidence, reload, lost start responses and the
  original player.

## Reproduction

Configure the reviewed WFDB runtime as described in
[ADR 004](ADR-004-waveform-adapters.md). Configure the native Pulse and PME
runtimes using the existing `game.ps1` setup. From the repository root run

~~~powershell
python -m unittest discover -s experiments/gate-a -p test_waveform_adapters.py -v
.\game.ps1 test -BrowserTests
Set-Location experiments/platform-shell-spike
npm.cmd run build
npm.cmd test
$env:WORKSPACE_TEST_NATIVE = "1"
npm.cmd run test:workspace-browser
~~~

`GAME_WFDB_PYTHON` must point to the reviewed interpreter to exercise WFDB
in the tests. The browser test requires the existing Playwright setup.

These results establish engineering behavior with fictional fixtures. They do
not establish clinical validity or connect generated signals to native Pulse.