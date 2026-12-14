# Stage 4 foreground screen-reader acceptance — 2026-11-25

## Verdict

**Stage 4 remains open.** This run used foreground NVDA 2026.3.1.58288 with Chrome 158.0.8127.37 and captured real NVDA Speech Viewer output. The PME renderer failure is now announced and its regression passes. SR-03, the post-commit lost-response portions of SR-11/SR-12, and NVDA exit cleanup in SR-20 remain blocked.

| Foreground acceptance | Count |
|---|---:|
| Pass | 16 |
| Fail | 0 |
| Blocked | 4 |
| Not run | 0 |

The 20 checks are documented in the external evidence root at D:\pulse-stage1-20261124\stage4-nvda-rerun-20261124-235142\acceptance-matrix.md and screen-reader-results.json. The automated suites are separate and do not convert the three blocked screen-reader checks into passes.

## Scope and provenance

- Device: Marcus_Computer, device ID c1120aee-5ce5-467a-b4fb-500c85369f4d; Windows 11 Home 10.0.26200 build 26200.
- Repository: D:\projects\Medical-Diagnostics-Game-Playable-Slice, branch feat/first-playable-vertical-slice-20261122.
- Starting commit: 9a5152e062c994a23102260d4a70c430706f6a1f. I fetched the matching origin branch before testing; origin was 43e5770786513461251daa5b047285be489e22f4, leaving this local branch 12 commits ahead and 0 behind. No update was needed from origin. No reset, push, or main merge was performed.
- The isolated foreground app ran at http://127.0.0.1:8801/ using D:\pulse-stage1-20261124\stage4-nvda-rerun-20261124-235142\test.sqlite3. A second isolated browser-suite server used port 8802 and its own database; both QA servers were stopped after testing. The existing app service at port 8787 was restarted by direct user request with its same persistent database, C:\Users\marcu\AppData\Local\MedicalDiagnosticsGame\playable-slice.sqlite3. It returned HTTP 200, and served app.js and monitor.mjs hashes matched this working tree. Existing Chrome profiles were left open.
- NVDA: 2026.3.1.58288, the current stable release listed by [NV Access](https://www.nvaccess.org/post/nvda-2026-3-1/). Chrome: 158.0.8127.37. Actual speech was read from foreground NVDA Speech Viewer.
- Pulse 4.4.0 source commit a1b46e061e400209cc5782068709153c7d487fbf; binding SHA-256 98d508df18094801477c9cd49bd18cefda2cd791089f62abb4882d6ce92dcc86; initial-state SHA-256 796bf4253381c249ea8d0a1e15f106024a7a321c76495ecbeda0a6b93949ab91.
- PME 1.0.0-rc.5 source commit aa79eb072654b4e0db2a38939a933803729e373d; pinned IIFE SHA-256 4899f6454a770362b3db426ab10cfa73e18f5b03a33b315b864d31429af287f4. Playwright package: 1.63.0.
- The evidence directory name was created on 2026-11-24; execution and screenshot capture continued after midnight on 2026-11-25.

## Foreground walkthrough

NVDA read the engineering-fixture entry, headings, main landmark, starting control, synthetic-data warning, and working skip link. Tab then Enter moved focus to the main landmark. Start spoke “Starting a new play of Fixture-A…” followed by creation and initial clock status; one new play was recorded.

The monitor walkthrough spoke committed Pulse readings of 72.05 beats/min, 114.20 mmHg systolic, 73.51 mmHg diastolic, and 11.90 breaths/min, plus source time and paused status. NVDA distinguished these from PME device-style illustrative HR/RR values and spoke the synthetic, non-diagnostic waveform limitations. The 30.081-second idle interval produced no new speech and no clock advance.

NVDA announced order confirmation and pending A/T states. A remained pending until the fixture's 8-second release; T remained pending until 9 seconds. It exposed the released Inspect controls. The A text alternative announced two fixture-unit values, two exact source samples, and units. The T graphic was named and the fictional sample limitation was spoken. Diagnosis, validation/debrief regions, a saved 4-of-5 case-quality rating, the QA comment, reload persistence, and a separate skipped review were read in the foreground.

At actual 200% Chrome zoom, the review controls remained navigable with visible focus. The Stage 4 browser suite also passed the exact 320 CSS-pixel responsive check. Full expected/observed results, excerpts, screenshot timestamps, and limits for all 20 plan items are in the acceptance matrix and JSON record.

## Failure handling and renderer repair

A controlled DevTools request rule blocked an action before delivery. NVDA announced “Response uncertain. Retry the same request; no new action will be sent.” The same-request retry control was accessible; after one retry, the isolated play advanced from 1.0 to 2.0 seconds at revision 2. The database showed one successful retry commit.

The Stage 4 browser suite separately passed both pre-delivery and lost-response-after-commit retry injections, including duplicate-prevention checks. The post-commit lost-response case was not repeated with actual NVDA speech; therefore SR-11 and SR-12 remain blocked rather than claiming the automated test proves spoken behavior.

The PME renderer failure was first reproduced with visible error text but no NVDA announcement. Root cause was the dynamically updated paragraph lacking live-region semantics. Added a dedicated visually hidden polite status region with atomic announcements. The visible error remains available visually and is aria-hidden during failure to avoid duplicate speech. The next normal render clears the live status and exposes the ordinary measurement text. The test-first browser assertion was red with “PME failure needs a dedicated live status region; 0 !== 1”; after the fix, the Stage 4 suite passed 14/14 and foreground NVDA spoke “PME visualization unavailable. Committed Pulse readings remain valid for this engineering fixture.” Committed readings remained accessible and the failed waveform stayed hidden.

The test harness also had a gated /api/start route race: unroute could happen before route.continue completed. The harness now awaits the gated route callback before removing the route. These changes and why they are scoped are recorded in the evidence defects-and-fixes.md.

## Automated regressions

| Suite | Result |
|---|---:|
| Gate A native/Pulse integration | 49/49 passed |
| Stage 4 Python | 5/5 passed |
| Playable-slice backend Python | 3/3 passed |
| Node SIWC/server/monitor/UI model | 19/19 passed |
| Stage 3 PME browser | 9/9 passed |
| Stage 4 browser | 14/14 passed |
| Total across overlapping suites | 99 passed, 0 failed |

Stage 3 intentionally probed a missing source map and a blocked PME bundle; its browser log therefore contains two expected resource errors. All 9 Stage 3 assertions passed and it reported zero CSP violations. Stage 4 reported zero page errors and zero CSP violations. A pre-fix Stage 4 run is retained: the new renderer status assertion failed and the other 13 checks passed. Full outputs and commands are in the external evidence directory.

## Remaining blockers and scope

- SR-03 is blocked because the isolated session has no Luna authorization, demographics, or patient-generated history. No account was signed in and no hidden answers were accessed.
- SR-11/SR-12 are partial: actual NVDA speech/navigation was checked for failure before delivery and its retry, and automated browser checks cover lost response after commit. Actual NVDA speech for the post-commit loss and recovery remains outstanding.
- The screen-reader results do not assert universal compatibility or WCAG conformance. The fixture is artificial and makes no clinical-validity claim.
- No Pulse algorithms, numerical tolerances, Gate A semantics, disease mappings, treatment behavior, or real-time scheduling were modified.

## Evidence

Evidence root: D:\pulse-stage1-20261124\stage4-nvda-rerun-20261124-235142. It contains environment.json, screen-reader-results.json, screen-reader-speech.log, keyboard-interactions.log, acceptance-matrix.md, defects-and-fixes.md, regression-summary.json, screenshot files, before/after Stage 4 browser JSON, Stage 3 browser JSON, regression logs, and the isolated SQLite database. evidence-manifest.sha256 lists SHA-256 hashes for all 1,017 retained run files as of this cleanup checkpoint.

The cleanup checkpoint records that the QA browser and servers are stopped, while NVDA still has its Exit dialog open. The Computer Use helper reports higher Windows integrity and cannot activate the confirmation; the user was asked to click OK. Temporary configuration restoration is pending the process exit. The two response-loss scenarios are clearly distinguished in the evidence: the actual NVDA run verifies pre-delivery failure/retry; automated browser evidence verifies post-commit response loss and exactly-once retry. The renderer-failure transcript was directly observed in Speech Viewer; unlike the other walkthrough segments, a local screenshot of that exact announcement was not saved.
