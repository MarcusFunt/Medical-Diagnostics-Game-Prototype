# Engineering Demonstration — Task 2 Acceptance Record

**Date:** 23 November 2026 (Europe/Copenhagen)  
**Branch / baseline:** `feat/first-playable-vertical-slice-20261122`, based on `43e5770`  
**Status:** UI implementation, automated/API verification, and manual Chrome browser review recorded. Remaining browser gates are actual 200% browser zoom, assistive-technology testing, and failed-request retry recovery. This is an engineering-only Fixture-A review, not clinical validation.

## Changes made

- The selected encounter is represented by `?play=<playthrough-id>`. Starting a play and opening a saved encounter refresh that ID into the URL. Initial load asks the server for that exact ID, and a stale or missing ID clears the selection with an error. With no requested ID, the UI shows no encounter rather than choosing an active session implicitly.
- The player-facing raw debrief JSON is replaced with labeled sections for the submitted diagnosis, frozen clinical time, every authority-provided dimension, evidence, alternatives, uncertainty, interpretation aids, and case-quality review. The renderer iterates the authority-provided map; the current Gate A fixture returns **seven** dimensions: diagnostic accuracy, differential quality, test selection, unnecessary testing, interpretation, explanation, and reasoning.
- Existing waveform labeling and text alternative remain. The display is identified as an artificial software fixture, not an ECG or medical evidence. Its `fixture-mV` scale is not described as calibrated clinical data.
- Added live-status semantics for notices, transcript updates, orders, and debrief, plus a high-contrast visible keyboard-focus outline and responsive debrief rules.
- Fixed an existing projection issue in `backend.py`: sanitization had changed an authority `not_requested` interpretation status to `unavailable`. It now preserves `not_requested` while still replacing the assessment with the safe synthetic-fixture unavailable message and removing explanation text. No authority score calculation or clinical-time behavior was changed.

## Verification

| Check | Result | Evidence |
|---|---|---|
| Requested encounter selects only its exact returned projection | **PASS** | Node unit tests cover an exact saved ID, an unavailable/stale ID while another active session exists, and no implicit selection when no ID is requested. |
| Static server serves the new UI model module | **PASS** | Started a fresh isolated server on `127.0.0.1:8798`; `GET /`, `/ui-model.mjs` returned 200 and the module used JavaScript MIME type. |
| API start then exact-ID bootstrap reload | **PASS** | Isolated server returned a committed Fixture-A play; `GET /api/bootstrap?play=<created-id>` returned the same `projection.target_id`, active status, and elapsed time `0`. |
| Completed-session state, withheld/released results, submission, review, and persisted clinical time | **PASS at backend contract level** | `test_backend.py` full-workflow test verified result withholding/release, committed submission, review persistence after bootstrap reopen, and elapsed time of 9000 ms. This does not establish browser rendering or focus restoration. |
| Readable debrief includes all current dimensions and escapes dynamic values | **PASS at renderer contract level** | Node test verifies seven dimensions, evidence, review form, no raw JSON, and HTML escaping. |
| Backend behavior suite | **PASS** | `python -m unittest discover -s experiments/playable-slice -p test_backend.py -v` — 3 tests passed. |
| Node contract suite | **PASS** | `node --test server.test.mjs` — 10 tests passed. |
| Keyboard encounter path and visible/logical focus | **PASS with one limitation** | Opened the exact saved encounter by keyboard, exercised interview-unavailable handling, ordered investigations, advanced to release, inspected results, entered the fictional diagnosis/reasoning, and submitted with Enter. The review skip was activated semantically after submission, but not by keyboard. Focus order followed the sidebar actions into the encounter; disabled controls were skipped. Focus was visible as a 3px solid `#005fcc` outline. |
| Responsive layout and page overflow | **PASS at tested CSS viewports** | No page-level horizontal overflow or off-viewport content at 1280×720, 1024×768, 640×360, or 512×384. At 640px and 512px, the sidebar stacks above the main encounter. The only measured internal overflow was the intentionally clipped `.sr-only` label. |
| 200% zoom/reflow | **PARTIAL** | Tested 640×360 and 512×384 CSS viewports as half-width reflow equivalents for 1280×720 and 1024×768. The browser capability used viewport overrides, not actual Chrome zoom; this is not a claim of a completed 200% zoom check. |
| Names, headings, and live regions | **PASS by Chrome accessibility-tree inspection** | Headings follow H1 → H2 → nested H3/H4/H5 for the viewer and debrief. The text alternative is named; result inspection buttons and saved-session buttons have distinct names; the encounter debrief is a named region; status and interpretation responses expose status semantics. This was not a screen-reader session. |
| Visible text contrast and target sizes | **PASS for sampled active text and controls** | After adjusting the palette, computed contrast samples were 5.13:1–7.12:1 (the logo mark measured 4.75:1). Interactive Inspect controls are 59×24 CSS px; order/time buttons are at least 35px high. The 24px Inspect height meets WCAG 2.2 AA's minimum target-size threshold. Disabled controls were not included in the contrast sample. |
| Unavailable dialogue, withheld/released results, safe interpretation, and debrief/review recovery | **PASS for exercised browser states** | The patient question field and Ask button were disabled with a visible explanation while Luna was unavailable; result values remained withheld while pending and appeared after release; the interpretation response explicitly said the synthetic fixture has no clinical reference interpretation; submitted debrief rendered all seven dimensions; Skip review produced “Post-case review: skipped.” |
| Failed request and retry | **PENDING** | No browser-level network failure/retry was injected. Backend contracts do not establish visible retry behavior or duplicate-order prevention after a failed request. |

## Browser evidence and findings

The rendered app was reviewed in Chrome at `http://127.0.0.1:8798/` using a synthetic Fixture-A encounter. The exact saved play ID was restored from `?play=`; refresh preserved its state and clinical time. The initial page and completed debrief were checked in the accessibility tree. The interview was unavailable because no Luna session was connected, and the UI explained why.

| CSS viewport | Document width / height | Layout and overflow |
|---|---:|---|
| 1280×720 | 1265 / 2412 | 280px sidebar plus 985px main; no horizontal overflow or element outside the viewport. |
| 1024×768 | 1009 / 2613 | 280px sidebar plus 729px main; no horizontal overflow or off-viewport element. The two investigation cards remain side by side. |
| 640×360 | 625 / 3752 | Sidebar stacks above the encounter; no horizontal overflow. |
| 512×384 | 497 / 4534 | Sidebar stacks above the encounter; no horizontal overflow. |
| Reset/default | 2560×1305; document width 2545 | No horizontal overflow; viewport override was reset after testing. |

The body/document is narrower than the browser viewport by the vertical scrollbar width at the tested sizes; that is not page overflow. The longer page at narrow widths scrolls vertically as expected. The half-width 640px and 512px checks provide reflow evidence, but actual browser zoom still needs a direct check.

The first browser contrast scan had identified low-contrast muted colors. The UI palette was adjusted; subsequent computed samples were `.muted` 7.12:1 on the dark sidebar, `.eyebrow` 6.07:1, `.time` 5.13:1, and `.testitem small` 5.64:1. These sampled active text values exceed the 4.5:1 WCAG AA threshold for normal text. Disabled controls are visually muted and excluded from that calculation. [WCAG 2.2 contrast guidance](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) also treats inactive interface text as exempt.

The 59×24px Inspect buttons meet the 24×24 CSS pixel minimum target-size dimension; the order/time actions are taller. [WCAG 2.2 target-size guidance](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum) defines that minimum for pointer targets. The visible keyboard focus outline is high contrast and remained visible as focus moved through the sidebar and into the encounter.

Screenshots are saved in `research/ui-convergence/evidence/`: [1280×720](evidence/browser-1280x720.jpg), [1024×768](evidence/browser-1024x768.jpg), [640×360 reflow equivalent](evidence/browser-640x360-200pct-equivalent.jpg), [512×384 reflow equivalent](evidence/browser-512x384-200pct-equivalent.jpg), and [reset desktop view](evidence/browser-final.jpg).

One local synthetic encounter was completed for the browser review using the intentionally meaningless `DX-A` label and a no-clinical-inference note; the case-review prompt was skipped. The test record is saved in the local app store. No real patient or clinical data was entered.

## Remaining acceptance work

**Owner:** Engineer, with the user session owner available for any user-initiated SIWC consent if it becomes relevant.  
**Milestone:** Complete before Task 6 engineering-demonstration exit review.

1. Verify the review/skip step with keyboard only; the current completed encounter's skip action was activated with a semantic browser control after the keyboard submission.
2. Repeat the workflow at actual 200% Chrome zoom. The current checks used half-width CSS viewports as reflow equivalents.
3. Check names, headings, and live announcements with a screen reader; the current review used Chrome's accessibility tree only.
4. Inject a failed request and retry; confirm no duplicate order and no lost saved state.

The engineering demonstration remains labeled **engineering-only** until the remaining browser checks and Task 6 gates pass. Fixture-A is synthetic and does not establish a clinically supported teaching case.

