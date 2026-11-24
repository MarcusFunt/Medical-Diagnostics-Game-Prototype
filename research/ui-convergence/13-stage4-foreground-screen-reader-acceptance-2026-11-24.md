# Stage 4 foreground screen-reader acceptance — 2026-11-24

## Verdict

**Stage 4 remains open.** The run captured actual Windows Narrator speech and keyboard focus in the foreground, repaired observed accessibility/state defects, and passed the requested native, Python, and Node regressions. The acceptance plan requires every mandatory test to pass. SR-03, SR-11, SR-12, and SR-19 were blocked; SR-02, SR-05, SR-07, and SR-10 remain not-run/incomplete because required speech evidence is absent or incomplete. The result is not a Stage 4 acceptance or a WCAG conformance claim.

| Result | Count |
|---|---:|
| Pass | 12 |
| Fail | 0 |
| Blocked | 4 |
| Not run | 4 |

The full per-test expected/observed behavior, actual speech, timestamps, screenshots, and limitations are retained in `D:\pulse-stage1-20261124\stage4-foreground-nvda\screen-reader-results.json` and `acceptance-matrix.md`.

## Scope and provenance

- Device: Marcus_Computer (`c1120aee-5ce5-467a-b4fb-500c85369f4d`), Windows foreground desktop.
- Repository/worktree: `D:\projects\Medical-Diagnostics-Game-Playable-Slice`, branch `feat/first-playable-vertical-slice-20261122`.
- Baseline commit: `79ead5e7bba5346753fe2210c8a54f83d56f2594`. This document accompanies a local-only evidence checkpoint; no push or main merge was performed.
- Application: `experiments/playable-slice`, local origin `http://127.0.0.1:8801/`, isolated database `D:\pulse-stage1-20261124\stage4-foreground-nvda\test.sqlite`.
- Pulse pin `a1b46e061e400209cc5782068709153c7d487fbf`; binding SHA-256 `98d508df18094801477c9cd49bd18cefda2cd791089f62abb4882d6ce92dcc86`; initial-state SHA-256 `796bf4253381c249ea8d0a1e15f106024a7a321c76495ecbeda0a6b93949ab91`.
- PME pin `aa79eb072654b4e0db2a38939a933803729e373d`, version `1.0.0-rc.5`, bundle SHA-256 `4899f6454a770362b3db426ab10cfa73e18f5b03a33b315b864d31429af287f4`.
- Browser: Chrome `158.0.8127.37`, one Incognito window created in the existing Chrome process. Narrator Speech Recap, not an accessibility-tree snapshot, captured the speech. Narrator version `10.0.26100.8972`.
- NVDA `2025.3.3` portable was hash-verified, but its first-run Usage Data Collection privacy prompt was left unanswered. NVDA was exited and Narrator was used as the plan permits.

## Foreground walkthrough

Narrator read the entry title/headings, fictional-case notice, start controls, monitor values and units, clinical/source time, order/release states, diagnosis controls, debrief, review controls, skip-review state, and reload confirmation. The exact representative excerpts are in `screen-reader-speech.log`; interaction timestamps and keystrokes are in `keyboard-interactions.log`.

Representative actual announcements:

- “Start a new play of Fixture-A, button.”
- “Heart rate 72.05 beats/min”; “Systolic pressure 114.20 mmHg”; “Diastolic pressure 73.51 mmHg”; “Respiratory rate 11.90 breaths/min.”
- “Clinical time 9.000 s; Pulse sample 9.000 s; remainder 0 ms. Paused between committed actions.”
- “Inspect released result for investigation A, button.”
- “Encounter debrief, region landmark.”
- “Case quality rating, 5 — Very clear”; “Comment, edit”; “Save review, button.”
- After the skip-link repair: “link, Skip to main content”; activation moved focus to the main landmark.

The foreground capture did not include an in-progress announcement for Start or Advance, both required by the plan. Those checks are recorded as not-run despite the successful completion/persistence observations. After the walkthrough, the code was updated to announce “Starting a new play of Fixture-A…” and “Advancing time by …” through the polite status region and expose `aria-busy` on the monitor. The updated behavior still needs actual Narrator verification; no new foreground speech is claimed.

The 30.081-second idle observation showed no new Speech Recap output and a frozen clock. Chrome was visually inspected at 200%, 250%, 300%, and 400%. Narrator/keyboard focus was checked at 200% and 400%; at 400% the content reflowed to one column at approximately 319 CSS pixels with visible focus and no horizontal overflow. Zoom was restored to 100%. This narrow-layout check is approximate; the separate Playwright exact-320 viewport was not run.

## Defects repaired

1. **Session-scoped form draft leakage.** After starting a new play, old diagnosis and reasoning values remained in the browser form even though the backend had no submission for that play. `ui-model.mjs` now resets interview/diagnosis forms when the selected play ID changes and preserves drafts on same-play refresh. `ui-model.test.mjs` covers both behaviors; its tests and the full Node suite passed. The browser suite also checks all draft fields after a new play, but that launch-based suite was not run. Before/after foreground evidence is in `screenshots/SR-16-second-play-prefill-visible.jpg` and `screenshots/SR-16-second-play-form-reset-after-fix.jpg`.
2. **Missing entry skip link.** Before repair, foreground keyboard navigation reached “Sign in with ChatGPT” before any skip link. Added “Skip to main content,” a focusable `main-content` target, and focus-visible styling. The browser suite now asserts Tab/Enter behavior. Actual foreground Narrator verification passed: it spoke the link name, and Enter moved focus to the main landmark. See `screenshots/SR-01-red-narrator.jpg`, `screenshots/SR-01-green-narrator-final.jpg`, and `screenshots/SR-01-green-main-landmark-final.jpg`.
3. **Skip-link fragment history.** Fresh review found that default anchor activation could add a `#main-content` history entry, then encounter selection could replace it with a different play URL and let Back expose a stale selection URL. The link still has a native `href` fallback; its JavaScript activation now prevents the fragment entry and focuses the main landmark. A browser regression checks focus visibility, focus target, URL, and history length. It has not run because the browser process launch was blocked.
4. **Missing Start/Advance progress status.** The foreground transcript contained only the control and completion messages for SR-02/SR-07. Start and Advance now announce in-progress status through the existing polite status region and toggle `aria-busy` on the monitor. The browser regression checks the busy state during delayed requests. Actual Narrator confirmation and the browser suite remain outstanding, so SR-02 and SR-07 stay not-run.

The change details, evidence, and environment blockers are in `D:\pulse-stage1-20261124\stage4-foreground-nvda\defects-and-fixes.md`.

## Regression results

| Suite | Result |
|---|---:|
| Gate A native/Pulse integration | 49/49 passed |
| Stage 4 Python | 5/5 passed |
| Playable-slice backend Python | 3/3 passed |
| Node SIWC/server/monitor/UI-model | 19/19 passed |
| Syntax: `app.js`, `ui-model.mjs`, `test-stage4-browser.mjs` | all passed |
| Stage 3 PME Playwright browser suite | blocked/not run |
| Stage 4 Playwright browser suite | blocked/not run |

All 76 executed regression tests passed. Full commands and captured outputs are indexed in `D:\pulse-stage1-20261124\stage4-foreground-nvda\regression-summary.json` and `logs\`.

Two attempts to launch Chrome with a local DevTools remote-debugging port were rejected by automatic process review with the reason **“blocked by policy.”** No DevTools port was enabled and no alternative launch or headless route was attempted. The Stage 3/4 Playwright suites start a new browser process, so they were not run. This left controlled before-send failure, lost-response retry, and PME renderer-failure injection unverified.

## Blocked and not-run items

- **SR-02/SR-07:** the new in-progress announcements and monitor busy state have not been confirmed with Narrator after the code repair. Captured completion announcements and persisted state do not prove this subrequirement.
- **SR-03:** the unsigned synthetic fixture does not provide demographics or authorized patient history; no Luna authorization was granted.
- **SR-05:** the waveform disclaimer was visible, but Narrator’s full spoken rendering was not confirmed. A Caps+Down browse attempt drifted to Narrator Home; the failure is retained.
- **SR-10:** Narrator announced the synthetic signal region and open-artifact notice; the visible text alternative was inspected, but its actual contents were not captured as speech.
- **SR-11/SR-12:** controlled before-delivery and lost-response retry injection blocked with the separate-browser process path.
- **SR-19:** PME renderer-failure injection blocked with the same process restriction.

These checks remain required before closing Stage 4. No hidden answers or private desktop content were accessed. The app remains an engineering fixture; these results make no clinical-validity claim.

## Evidence and cleanup

Evidence root: `D:\pulse-stage1-20261124\stage4-foreground-nvda`. It contains `environment.json`, `screen-reader-results.json`, `screen-reader-speech.log`, `keyboard-interactions.log`, `acceptance-matrix.md`, `defects-and-fixes.md`, `regression-summary.json`, screenshots, logs, and the isolated SQLite database. `evidence-manifest.sha256` records hashes for the retained evidence files.

Only the task Incognito window was closed. Narrator and the dedicated server were stopped; port 8801 had no remaining listener. Three other Chrome windows were left untouched. The isolated database and all test/failure evidence were retained. Cleanup checks are in `logs\cleanup.txt`.

## Reproduction

Use the run commands in `experiments/playable-slice/RUN.md`. To repeat the foreground part, start the local launcher with a fresh database on an unused local port, use a dedicated Incognito window, start Narrator Speech Recap, and run the tests in `acceptance-matrix.md`. The current automated suite command includes `ui-model.test.mjs`; the Stage 3/4 Playwright suites remain separate. Do not treat an accessibility tree or synthetic TTS as a substitute for actual speech.
