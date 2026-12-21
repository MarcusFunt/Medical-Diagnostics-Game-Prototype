# Pulse condition investigation validation

Validated on Windows against the pinned native Pulse and patient-monitor builds.

## Results

- The final 15 Pulse investigation tests passed with the native runtime. Each
  of the six fixed conditions produced pressure, tracheal CO₂ and velocity
  estimate traces after 30 seconds. The velocity calculation was checked against
  native left-heart outflow.
- The tests covered release, checksum verification, recovery, partitioned time
  advancement, duplicate commands, corrupted checkpoints, rollback and evidence
  binding.
- The React production build and 51 workspace unit tests passed. The focused
  native browser check passed for all three traces, reload, evidence submission
  and lost-response recovery. The full fixture browser check also passed.
- The full native run passed 138 Gate A tests, 20 platform tests and 58
  contract tests. One player backend test initially ended before receiving a
  result. It passed in isolation and the complete 15-test player backend suite
  passed on rerun. The 29 player JavaScript tests passed separately.

## Reproduction

Configure the pinned Windows dependencies as described in
[the Pulse setup](../../tools/pulse/README.md). From the repository root run

~~~powershell
.\game.ps1 test
$env:GAME_PULSE_INSTALL = 'D:\pulse-stage1-20261124\build-cv-fix\install'
python -m unittest discover -s experiments/gate-a -p test_pulse_investigations.py -v
Set-Location experiments/platform-shell-spike
npm.cmd run build
npm.cmd test
$env:WORKSPACE_TEST_NATIVE = '1'
$env:WORKSPACE_TEST_PULSE_ONLY = '1'
npm.cmd run test:workspace-browser
~~~

Use the verified Python 3.11 environment and set `GAME_PME_DIR` to the pinned
patient-monitor distribution for the native browser test. The browser test also
requires the existing Chromium or Edge installation.

These checks establish engineering behavior for synthetic model states.
The velocity estimate assumes a fixed area and has no ultrasound image or
spectral data. The tests do not establish clinical validity.
