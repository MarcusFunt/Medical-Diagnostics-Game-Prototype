# Engineering slice execution record — 22 November 2026

**Baseline:** 7e0938d on docs/resolve-repository-review-findings, in isolated worktree feat/first-playable-vertical-slice-20261122. Existing research modifications remain in the original worktree.

**Environment:** Marcus_Computer, Windows; Python 3.11.4, Node 24.15.0. No Synthea, Pulse, or other candidate application was executed.

## Verified checks

| Test/check | Observed result |
|---|---|
| Gate A full unittest suite | **39 passed**, 0 failures |
| Playable-slice backend unittest suite | **3 passed**, 0 failures |
| SIWC smoke and server contract Node tests | **7 passed**, 0 failures |
| Local API bootstrap | Fixture-A auto-created in catalog, Luna disconnected |
| Local API new playthrough | committed; session indexed persistently |
| HTTP order T | committed |
| HTTP advance +9 seconds | committed, time 9000 ms, T released after internal authority action |
| HTTP asset T | available, samples [1, 2, 2] |
| Cross-origin POST attempt | blocked |
| Static HTML, JS, CSS GET | all returned HTTP 200 |
| UI browser automation or visual inspection | **Not tested** |
| Live OAuth consent and Luna inference through new app | **Not tested**, requires user action |
| Clinical validity, real ECG, scan/image rights | **Not tested**, not claimed |

Python tests included withholding, release rules, inspectable trace, debrief and immutable submission, review and session persistence, absence of Luna, forged model text, session separation and hidden-key exclusion.

Node tests included PKCE, ID-token signature and claims, Luna model selection, SSE completion, restricted model input, output enforcement and refresh rotation/denial. These are offline unit checks; they do not prove actual live app OAuth.

## Boundaries

- Artificial scalar and three-sample waveform, not medical measurements
- Gate A SQLite authority and deterministic worker remain test doubles
- T result authorized by internal service at 9 seconds, not by browser-controlled privilege
- No live candidate-module integration or qualified clinical validation
- Local-only HTTP server at 127.0.0.1:8787
- No API key and no conventional usage-based API billing

## Still required

1. User-initiated Luna sign-in, allowed history question, adversarial question, consent denial, refresh and reauthentication tests.
2. Browser automation and visual/accessibility review; browser network inspection for accidental hidden-answer disclosure.
3. Architecture route review before adopting this experiment as a production foundation.

## Native Pulse + PME engineering mode (24 November 2026)

Stage 2 is committed at 1a86646065cd31521589cabde7b0dc8f137f51bb. Stage 3 adds the optional local monitor. From this directory on Marcus_Computer:

```powershell
.\run-pulse-demo.ps1
# Optional separate database and port:
.\run-pulse-demo.ps1 -Port 8798 -Database D:\pulse-stage1-20261124\my-demo.sqlite
```

Open http://127.0.0.1:8787 (or your chosen port) on the same computer. The launcher selects the tested isolated Python, repaired Pulse and verified local PME bundle under D:\pulse-stage1-20261124. It does not install dependencies. Plain node server.mjs remains scalar mode unless configured explicitly. New Pulse encounters use the verified StandardMale state; existing encounters retain their original physiology profile.

The clock advances only after committed actions. Four source readings are from Pulse; PME renders a synthetic sinus/respiration illustration, not recorded history, actual Pulse ECG, cuff readings or diagnostic evidence. Unsupported channels are absent. T remains an independent authored fixture.

For current verification see research/ui-convergence/10-gate-a-pulse-stage2-2026-11-24.md and 11-pulse-pme-stage3-2026-11-24.md. Earlier limitations in this document refer to the historical baseline.

```powershell
node --test siwc-smoke.test.mjs server.test.mjs monitor.test.mjs
# First start the launcher on 8798 with a fresh test database.
$env:PME_PACKAGE_JSON='D:\pulse-stage1-20261124\pme-pinned\package.json'
$env:PME_TEST_OUT='D:\pulse-stage1-20261124\pme-browser-test-replay'
New-Item -ItemType Directory -Force $env:PME_TEST_OUT
$env:GAME_TEST_ORIGIN='http://127.0.0.1:8798'
node test-pme-browser.mjs
```

Browser tests use locally installed Chrome and the pinned PME Playwright dependency. They create test sessions; do not point them at an existing encounter database. Bundle and upstream notices remain in the external pinned checkout.

## Stage 4 reliability/accessibility checkpoint (2026-11-24)

This is the earlier reliability run. The foreground Narrator acceptance run and its current verdict are recorded below.

The keyboard-review bug is corrected. Native/backend/Node and Stage 4 browser tests passed, including actual 200% Chrome zoom, lost-response retry, and 320px layout. Actual screen-reader speech/navigation walkthrough is **not yet passed**: portable NVDA initialized on an isolated private desktop but could not obtain foreground focus. The Chrome accessibility tree and live-region tests passed; they are not a replacement for NVDA/Narrator. See research/ui-convergence/12-stage4-reliability-accessibility-2026-11-24.md.

Developer-only inspection from this directory (trusted local terminal, not an HTTP route):
```powershell
& D:\pulse-stage1-20261124\venv-isolated\Scripts\python.exe inspect_pulse.py --db D:\path\to\isolated-demo.sqlite3 --play <saved-encounter-id>
```
Replace both example arguments with the actual database path and encounter ID. Inspector opens SQLite read-only and reports full precision for the four allowed variables, source time, provenance, integrity and status; no snapshot bytes. Keep the output local.

Stage 4 reproduction from the repository root, with the previously verified Pulse and PME installs:
```powershell
$env:GAME_PULSE_INSTALL='D:\pulse-stage1-20261124\build-cv-fix\install'
$env:PYTHONDONTWRITEBYTECODE='1'
$py='D:\pulse-stage1-20261124\venv-isolated\Scripts\python.exe'
& $py -m unittest discover -s experiments/gate-a -v
& $py -m unittest discover -s experiments/playable-slice -p 'test_stage4.py' -v
Remove-Item Env:GAME_PULSE_INSTALL
& $py -m unittest discover -s experiments/playable-slice -p 'test_backend.py' -v
cd experiments/playable-slice
node --test siwc-smoke.test.mjs server.test.mjs monitor.test.mjs ui-model.test.mjs
```
Start a separate launcher instance in another terminal on an unused port (example 8800) with a fresh database. Never use the existing game server/database for QA. Then:
```powershell
$env:PME_PACKAGE_JSON='D:\pulse-stage1-20261124\pme-pinned\package.json'
$env:PLAYWRIGHT_BROWSERS_PATH='D:\pulse-stage1-20261124\stage4\browsers'
$env:PME_TEST_OUT='D:\pulse-stage1-20261124\stage4-replay'
New-Item -ItemType Directory $env:PME_TEST_OUT
$env:GAME_TEST_ORIGIN='http://127.0.0.1:8800'
node test-stage4-browser.mjs
```

## Stage 4 foreground screen-reader acceptance (2026-11-24, historical)

See [13-stage4-foreground-screen-reader-acceptance-2026-11-24.md](../../research/ui-convergence/13-stage4-foreground-screen-reader-acceptance-2026-11-24.md) records the prior run; the 2026-11-25 report below supersedes it. Windows Narrator 10.0.26100.8972 produced actual foreground speech and keyboard focus evidence in Chrome 158.0.8127.37. The run found and fixed a missing skip link and stale form drafts when starting a different play. Follow-up review also led to skip-link history handling and in-progress Start/Advance status updates; these changes still need browser and actual Narrator verification. Gate A, Stage 4 Python, backend Python, and Node regressions passed (49/49, 5/5, 3/3, 19/19).

At that date, Stage 4 remained open. SR-03 (authorized patient information), SR-11/12 (controlled request failure and retry), and SR-19 (renderer failure) were blocked. SR-02/07 (in-progress announcements), SR-05 (spoken waveform limitations), and SR-10 (spoken artifact text alternative) remain incomplete/not-run. Chrome launch with a local DevTools port was rejected twice by automatic process review with “blocked by policy.” The separate Stage 3/4 Playwright suites were not run because they start another browser process; no alternate launch route was used. Evidence, including blocked attempts, is retained in `D:\pulse-stage1-20261124\stage4-foreground-nvda (historical evidence)`.

The new `ui-model.test.mjs` covers encounter-scoped form reset and same-encounter refresh preservation. The Stage 4 browser suite now checks skip-link visibility/focus/history behavior, Start/Advance busy status, and seeded values for all four encounter-scoped drafts. Syntax checks passed; these browser assertions were not executed because of the browser launch block. Actual foreground Narrator red/green evidence for the original skip-link repair is in the acceptance record; history and progress-status updates need fresh foreground verification.
The test uses the pinned PME Playwright dependency and its locally downloaded Chromium 153.0.8010.12. It creates an isolated Chrome profile with a local zoom extension; it does not alter the user's Chrome profile. Use a fresh output directory each time. For a controlled foreground screen-reader check, use a dedicated test session, start NVDA or Narrator, keyboard-navigate new encounter, monitor status and four readings, order/release/inspect T, submit, rate/comment/save and separate skip; verify actual spoken labels, time/status/retry announcements and absence of waveform announcement flood. Record evidence and stop screen reader after testing. Do not declare Stage 4 exit until this is verified.

## Current Stage 4 foreground NVDA acceptance (2026-11-25)

See [13-stage4-foreground-screen-reader-acceptance-2026-11-25.md](../../research/ui-convergence/13-stage4-foreground-screen-reader-acceptance-2026-11-25.md) and the evidence directory D:\pulse-stage1-20261124\stage4-nvda-rerun-20261124-235142.

NVDA 2026.3.1.58288 produced actual foreground speech in Chrome 158.0.8127.37. The run passed 16/20 screen-reader checks, with 4 blocked, 0 failed, and 0 not run. SR-03 remains blocked because no authorized patient history was available in the isolated fixture. SR-11/12 remain blocked for actual-NVDA coverage of post-commit response loss/retry. SR-19 is now fixed and passed real NVDA speech plus the browser regression. SR-20 cleanup is pending a user click on the elevated NVDA Exit dialog; details are in cleanup.txt.

The renderer-failure repair adds a dedicated polite live-status region while preserving committed Pulse values; the Stage 4 browser suite passes 14/14. Stage 3 browser passes 9/9. Gate A, Stage 4 Python, backend Python, and Node suites pass 49/49, 5/5, 3/3, and 19/19. Full suite outputs and expected Stage 3 failure-probe errors are indexed in D:\pulse-stage1-20261124\stage4-nvda-rerun-20261124-235142\regression-summary.json.

Fetched the tracked origin branch before testing: local branch was 12 commits ahead and 0 behind. No newer remote commit was available. The app on port 8787 was restarted with its existing persistent SQLite path and served app.js/monitor.mjs bytes matching this working tree. The QA servers use isolated databases; existing Chrome profiles remain untouched.

The acceptance remains open until SR-03 and the actual NVDA post-commit retry path can be completed and NVDA cleanup is finished. Do not report WCAG conformance or clinical validity.
