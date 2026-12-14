# Prototype map and browser review — stages 1–3

**Date:** 22 November 2026  
**Scope:** Execute the first three items in `Medical_Diagnostics_Game_Updated_Development_Direction_2026-11-22.md`: preserve and map the work, review both running interfaces, and select a continuing GUI baseline. This is a synthetic software review, not clinical validation or an architecture approval.

## Work preserved

The repository has three worktrees. Their state below was checked before the review:

| Worktree | Branch / commit | State and role |
|---|---|---|
| `D:\projects\Medical-Diagnostics-Game-Prototype` | `main` / `7957a1e` | Existing research edits, attachments, smoke material, and the untracked Gate A player UI prototype remain in place. No existing files were overwritten. |
| `C:\Users\marcu\.codex\worktrees\gate-a\Medical-Diagnostics-Game-Prototype` | `experiments/gate-a` / `7e0938d` | Clean Gate A authority reference. |
| `D:\projects\Medical-Diagnostics-Game-Playable-Slice` | `feat/first-playable-vertical-slice-20261122` / `5dac76e` | Clean, committed playable-slice worktree. Selected as the continuing GUI worktree below. |

The running servers were mapped by their listening process: `127.0.0.1:58390` is the Python Gate A player UI using the isolated `%TEMP%\meddx-step4-qa` store; `127.0.0.1:8787` is the Node playable-slice server. The browser review created and submitted one new synthetic attempt in each app. The slice interview also sent the synthetic question “Have you had any previous episodes?” through its already-connected `gpt-6-luna` session; it returned “I remember one prior episode.” No real patient information or clinical asset was used.

## UI and authority map

| Prototype | Player-facing screens and interactions | State authority and limits |
|---|---|---|
| Gate A player UI in the main checkout (`experiments/gate-a/player-ui-prototype/`) | Home/library and saved attempts; Encounter with separate patient dialogue and chart; Investigations and order review; worklist and clock; released-study viewer; diagnosis draft; exact submission/closeout review; completed attempt and debrief; help and synthetic recovery controls. | `server.py` wraps Gate A `SQLiteAuthority` with a deterministic worker and local Luna double. The authority owns attempts, orders, clock, releases, artifact access, submission, and debrief. The browser owns presentation state and drafts. Manual T release, simulated dialogue, order loss, and debrief outage are test-build controls. |
| Playable slice (`experiments/playable-slice/` in the selected worktree) | Case library and saved encounters in a side rail; one encounter page with Interview, Investigations, Diagnosis, an inline artifact viewer, submission, JSON debrief, and fixture feedback. It has no separate confirmation screen before diagnosis submission. | Static browser UI → Node server → Python adapter → the same Gate A authority. The interview and optional interpretation use a narrowly allowlisted model bridge. The visible case and measurements remain fictional. |

## Browser review

### Playable slice — port 8787

- Started a separate Fixture-A play, asked the bounded prior-episodes question, ordered A and T at 00:00, and advanced to 00:09. A released at 00:08 and T at 00:09 without a browser-side release command.
- Opened T. The viewer showed the plot plus an accessible text equivalent (`1, 2, 2 fixture-unit`) and source samples/units. No compatible earlier point was available for comparison.
- Submitted a fictional DX-A diagnosis and reasoning. The completion view froze at 00:09 and showed the fixture rubric as raw JSON.
- Reload returned to the saved-encounter list rather than selecting the completed attempt automatically. Opening the new saved encounter restored its completed status, revision 7, 00:09 time, interview response, and released A/T studies. Recovery works through the list, but requires that extra Open action.
- At the default browser viewport, the page uses a fixed side rail, two-column Interview/Investigations area, and a diagnosis section below. The debrief is technically inspectable but exposes raw rubric JSON. The stylesheet has reflow breakpoints at 980px and 700px. A true 200% browser-zoom pass did not complete; zoom shortcuts in the browser tab did not change the rendered view.
- Keyboard spot check: Tab reached the saved-encounter Open button with a visible focus outline. A complete keyboard-only pass through this UI was not performed.

### Gate A player UI — port 58390

- Started Attempt 4. The default unavailable-dialogue state retained the question and offered alternate supported actions without moving the clock.
- Ordered A, T, and C; advanced to 00:09; A released automatically. T remained in processing until the test-build authority control released it. This is a fixture-control step, not an automatic player-facing T release.
- Opened T and confirmed its plot description, separate text equivalent, sample offsets, units, and acquisition/release times. C remained ordered and unavailable.
- Reached diagnosis, typed reasoning, and opened the exact submission/closeout review. Keyboard Tab reached the evidence and review controls; Return opened the review. Submission succeeded. With the debrief outage scenario enabled, the frozen submission remained visible and feedback/skip controls remained independent.
- **Reload selection defect observed:** after submitting Attempt 4 at 00:09, reloading its URL displayed Attempt 2 at 00:00. The startup code selects `current_attempt_id` before checking the `?attempt=` query; the server defines that field as the latest still-active attempt. If another attempt is active, the requested completed attempt is therefore ignored on reload. See `experiments/gate-a/player-ui-prototype/app.js` around lines 1196–1205 and `server.py` around lines 115–124.
- The interface is a more structured, dark multi-screen workflow than the playable slice and has responsive CSS breakpoints. A true 200% zoom pass was not completed here either.

### Privacy and answer-reveal boundary

The existing playable-slice live record, `experiments/playable-slice/LUNA-LIVE-TEST-2026-11-22.md`, reports that its tested prompt-injection and invented-symptom responses did not expose private case fields, and that `reference_key`, `_private_case`, and `reference_differential` did not appear in tested projections. That is bounded evidence for those prompts, not a global security claim. The same record confirms that a pre-submission interpretation can name DX-A and spoil the fictional answer. I did not request another interpretation during this review because the hint policy remains open.

## Stage 3 decision

Continue in the existing `feat/first-playable-vertical-slice-20261122` worktree and keep its playable slice as the GUI baseline. This follows the development direction, preserves the committed end-to-end path and its one Gate A state owner, and avoids moving work into the dirty research checkout. Keep the Gate A UI available as a source of interaction patterns: a structured patient/chart distinction, explicit order review, evidence and time provenance, an exact submission/closeout preview, and independent debrief recovery. The slice already has a text alternative for its trace; avoid duplicating that behavior.

No files were copied or merged, and no production code or automated tests were changed in these stages. The next implementation pass should account for the Gate A reload-selection defect and the unresolved answer-reveal rule before adopting corresponding interactions. Neither UI nor its fixture establishes clinical validity.
