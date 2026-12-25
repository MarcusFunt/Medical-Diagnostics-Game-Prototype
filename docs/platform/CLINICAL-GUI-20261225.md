# Clinical game interface consolidation (2026-12-25)

## Which interface to use
The playable clinical game is the React/TypeScript workspace at `/workspace/`. It uses the same server and Gate A authority as the existing engineering player. Open it for fictional diagnostic practice.

| Interface | Role | Decision |
|---|---|---|
| `/workspace/` | Current clinical game, case library, interview, examination, investigations, reasoning, progress and optional developer sandbox | Preferred game interface; improve in place |
| `/` | Original JavaScript engineering player with fixture workflow and native monitor | Preserve for compatibility and regression |
| `/models/` | Model connection / configuration lab | Keep separate from diagnosis |
| `experiments/platform-shell-spike` standalone preview | Historical JavaScript/React comparison with engineering fixtures | Design reference, not a second game |
| Retired Python HTTP harness (legacy README) | Authority engineering experiment | Do not revive |
| Old `Diagnostic game/main.py` on Marcus Computer | Independent command-line prototype issuing unconstrained LLM prompts | Do not integrate into the evidence-bound game |

This is a user-interface update, not a change to the authoritative simulation, available case families, generated evidence, provider contracts, grading, or persistence. Existing routes and saved version identities remain intact. No new clinical validation is implied.

## Design choices

- Group navigation into practice, patient chart and workbench; keep all pages accessible by keyboard.
- A patient summary on active clinical workflow pages uses only the committed, player-safe presentation and observations; hide it when recovery is blocked or the client is not ready.
- Clinical overview displays direct, unit-bearing values without adding medical interpretations. The current encounter can be resumed from the library.
- Highlight the broad thirteen-family practice and targeted seven-family overlap practice; older formats remain available and separately labeled.
- Investigation clock controls sit above the menu rather than below dozens of tests. Keep the existing order/release/cancellation semantics and offer direct navigation to orders and reports. The desktop catalogue is two columns, mobile one.
- Distinguish interview questions from patient responses without interpreting or modifying either. On desktop keep the question composer and transcript side by side; on smaller screens offer a direct jump to the latest response. Do not require model login for the existing local clinical interview.
- Put the evidence browser and diagnosis form alongside one another at desktop widths. Keep evidence first in document order and preserve the revision-bound review workflow. A direct jump to the diagnostic fields is available on small screens.
- The Windows launcher reports the clinical and original player URLs separately if the React build exists.
- A single-tab deferral submission exposed a false draft conflict in the real browser: optional concurrent diagnosis fields were stored as empty strings locally but omitted in the committed payload. The seal comparison now treats only those empty optional representations as equivalent, preserving different diagnoses, reasoning and citations. The regression asserts the submitted draft status and checks the real feedback transition.
- Maintain the original comparison and historical modes. No new dependencies, no new network calls and no changes to the runtime authority.

## Verification
Build from the workspace package and use the pinned verification launcher. The new `test:gui-presentation-browser` script starts a local server with a disposable fictional database and tests the actual production React build at 1440, 390 and 320 px. Set `GUI_SCREENSHOTS` to an empty local output folder to retain screenshots. The platform-contracts CI workflow also runs this browser test on its hosted Linux runner. Keep screenshots and local test databases out of commits. The legacy and model lab routes remain available at their existing addresses.

This is educational software, not a validated clinical simulator or an assessment of clinical competence.

## Illustrated visual pass
The training ward uses locally rendered, fixed 2D background artwork (plus an inline vector fallback) and original navigation icons. The overview's four assessment stations navigate the existing workflow; they do not enforce an order or suggest a diagnosis. The bedside strip displays committed numeric observations and the dispatch board counts actual pending orders, released reports and other outcomes. Neither creates additional clinical evidence. The asset is 31 kB WebP; the Blender source and reproduction notes are in workspace/artwork. The production gateway serves only the named, hashed ward WebP asset in addition to its existing asset allowlist, without relaxing CSP or enabling external requests. The browser test verifies the local image MIME type, arbitrary WebP rejection and the order board's zero/pending/released transitions.

The encounter overview now pairs the patient chart with an interactive 2D room. Four clearly labeled, keyboard-operable hotspots are placed over the decorative art on sufficiently wide layouts; on narrow layouts the same buttons form a touch-friendly grid beneath the room, with a direct jump link. The existing navigation and clinical commands are unchanged. The production browser check exercises all four stations, verifies nonoverlapping hotspots at desktop width, and checks the mobile fallback at 320 px.

Lab and documentation-desk views use two additional original Blender-rendered settings (about 58 kB combined WebP). The named asset allowlist admits only room, lab and desk WebP build names; no arbitrary image path or CSP change. Browser checks confirm both station images decode at their original 1200 x 720 dimensions and are not exposed as clinical evidence. Render source and checksums are retained alongside the art.

Released clinical laboratory reports offer an optional visual reference-interval panel. Each track represents only the exact numeric value and an unambiguous two-sided interval already supplied with that measurement, scaled independently. Contextual, one-sided, nonfinite, historical, unitless-without-an-explicit-unit and malformed inputs are excluded; the exact text table stays available. Every point uses the same marker and band colours regardless of location. The plot is descriptive and never classifies clinical normality, changes evidence, or advises diagnosis. Unit and browser tests cover interval boundaries, extreme values and a 320 px viewport.

The encounter activity feed uses a visual event rail and event-type icons, while retaining actual timestamps and public evidence gating; ties do not imply a finer event sequence. The reasoning notebook shows recorded and cited counts per evidence category, not an assessment of diagnostic adequacy. Browser regressions exercise real interview, order, collection and release events, citation toggles, cancellation, persistence and the 64-citation limit. GitHub's Linux browser identified a narrow-view overflow when the visual reference panel was open despite local Windows passing. Clinical report tables now have a bounded, keyboard-focusable scrolling region, fixed narrow-screen columns and safe text wrapping; the mobile assertion reports offending element geometry rather than hiding overflow. Linux verification is required before claiming that cross-platform fix complete.

Phone navigation now uses two compact rows with original icons and short labels, retaining the complete accessible names and existing navigation semantics. Every destination is still independently keyboard- and touch-operable. The latest response and diagnosis-field jump links sit near their page headings so a long encounter does not require scrolling just to find them. Both Windows Chrome and the installed Linux Chrome passed the 320/390 px game workflow, including the open reference plots; tests assert nine labelled destinations, two-row height and minimum 44 px touch dimensions. Hosted CI at 88cd4f6 also confirmed the preceding narrow-table correction.

Reference-interval tracks now keep the provided lower and upper bounds at stable positions (30 and 70 in a 100-unit SVG) for repeated measurements with the same interval. The fixed symmetric margins distinguish small versus larger excursions; values beyond the display scale use an explicit outward arrow with the exact value and units still present. No new clinical classification is implied. Boundary, negative and extreme-value tests plus the actual Windows/Linux 320 px browser workflow passed.

The reasoning desk now includes a pinned-evidence tray derived only from the existing draft citation IDs and current released observations, in selection order. Each card includes a labeled exact text excerpt or the first two recorded readings (never ranked by diagnostic importance), a source button opening the full exact observation read-only, and an unpin action using the existing citation update. Unavailable or duplicate source IDs do not create cards. The modal is keyboard-dismissible, restores focus, and preserves the 64-citation limit with a bounded six-card initial view. Real game tests pin a patient reply and a released report, reopen both after reload, compare the exact measurement from the card to the source, unpin one and submit the remaining ID; the citation-limit test expands all 64 unique cards. Browser selectors explicitly distinguish the accessible Reasoning navigation button from the Reasoning textbox.

The practice library now puts a direct start control for the existing recommended fictional practice in the illustrated hero, visible without scrolling at desktop and 320/390 px phone widths. It uses the same existing route handler and respects the search filter and active/resumable encounter boundary; the original practice cards and saved-case workflow remain available. Production build and 160 frontend tests passed. The real GUI flow passed on Windows and WSL Linux, and the Linux library-scale and keyboard suites passed (23 saved encounters, 32 published cases, 66 responsive/keyboard checks).
