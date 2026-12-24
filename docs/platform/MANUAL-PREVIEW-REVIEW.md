# Manual preview review and remaining release gates

This is a fictional, diagnosis-only learning prototype. Do not use it to assess real patients, select real treatments, or infer clinical competence. Passing software checks does not make the authored physiology, laboratory values or grading clinically valid. The existing player and live installation stay unchanged until a separately approved deployment.

## Before trying the branch

- Select the exact verified overnight commit; do not merge main simply to try the preview.
- Use an isolated checkout and an explicitly new disposable database in a separate directory. Do not point the preview at an existing saved game, credentials or patient records.
- Build the shell from pinned dependencies with the existing Windows launcher and the commands in [the workspace guide](../../experiments/platform-shell-spike/workspace/README.md). Start in fixture-only mode if the native dependency installation is not available. See [the root run instructions](../../README.md).
- Record the commit, browser/version, device/viewport, whether native engineering providers are enabled, and actual test outcome. Record reproducible problem descriptions rather than saving user account data.
- Use only fictional cases. Model-assisted interview is optional; the ordinary deterministic route must work without login or external inference.

## Human walkthrough

| Workflow | Expected behavior | Manual review |
|---|---|---|
| New case and library | The 13-family shared format offers the same initial investigation and exam menu; known-family judgment is labeled separately | Read labels, find a case via filter and change among old/new formats without accidental route changes |
| Patient interview | The question is interpreted without inventing patient answers; family-member and patient observations stay distinct | Try multi-part and ambiguous fictional questions; compare response to authored evidence |
| Examination and investigations | Pending/collected/released states stay distinct; unsupported tests produce no fictitious normal result | Order several tests, cancel one before collection, advance clinical time, inspect repeat reports |
| Reasoning and feedback | Citations bind to released evidence; insufficient evidence may justify deferral in supported formats | Cite and uncite actual evidence, submit a deliberately incomplete fictional workup, then open a fresh case and complete an evidence-based one |
| Recovery and export | Reload/retry preserves exact pending command and refuses a different database; completed-only local exports preserve cutoff and provenance | Simulate connection interruption in a disposable session, reload, resume the matching session, compare completed exports; never blindly resubmit |
| Accessibility | Skip link, visible focus, section focus and 320/390/1280 layout smoke checks are automated | Independently navigate by keyboard, real mobile touch, zoom, high contrast and screen reader; verify logical reading order and accessible names |
| Engineering sandbox | Native Pulse/PME and provider artifacts are explicitly engineering fixtures, isolated from fictional clinical cases | Verify native installation and monitor disposal on actual target computer; do not treat engineering signals as diagnostic accuracy |
| Optional model | Model interprets questions; authority owns fictional patient facts and results | In a separately authorized test, verify a controlled fictional question, retry and model-unavailable response without exposing real user/patient records |

The new keyboard test uses actual Tab for the skip link, programmatic focus plus Enter for other controls and programmatic selectOption for the diagnosis; it is not a complete screen-reader or accessibility certification. Some investigations remain authored written reports, not full images or calibrated waveforms.

## Release decision gates

1. **Software:** exact revision regression checks, build and cross-language public projections must succeed. Retain the real run log including retry-only passes or optional skips. Hosted Linux CI is not equivalent to Windows native/Chromium proof.
2. **Recovery:** use an isolated database and prove real interrupted/restarted sessions on the target device, without silently replaying new commands or overwriting saved work.
3. **Independent usability:** manual target browser/phone tests, screen-reader and touch checks; clarify limitations and available modalities before any public preview.
4. **Scientific and educational:** obtain independent review of authored mechanisms, measurement ranges, trajectories, evidence rubrics and source provenance. Separate clinically reviewed evidence from synthetic engineering fixtures and clearly declare scope. A software invariant audit is not clinical sensitivity, specificity or population validation.
5. **Native and environment:** clean-machine native dependency reconstruction, optional PTB-XL reference/browser segment, and authorized live-model verification are separate outstanding gates where applicable. Keep network exposure and account authorization explicit.
6. **Deployment:** require separate decision and backup/recovery plan before changing the normal running game or main. Do not label the preview clinically validated or production ready.

See the [generated capability matrix](CASE-CAPABILITY-MATRIX.md), [Christmas development log](CHRISTMAS-DEVELOPMENT.md), [performance report](WORKSPACE-PERFORMANCE.md) and [CI notes](OVERNIGHT-CI.md) for reproduction and verified software evidence.

## Targeted blind-learning walkthrough (manual, not yet approved)

Use an independent human reviewer without providing the authored answer or reproduction identity. Open a new disposable fictional seven-family overlap practice encounter. Start with the presented demographics, complaint and observations only; ask one or a few patient questions and request investigations/examinations deliberately. Observe whether each response answers the question actually asked. Include a contact-history question about another person's symptom and a separate self-directed question; the other person's symptoms must not be attributed to the patient. Do not treat unmodeled questions or investigations as negative findings. Ask the reviewer to make a tentative differential, cite released observations and explicitly choose a justified final conclusion or sole deferral. Reveal authored reference and limitations only in the debrief. A reviewer should record what the evidence actually supports independently of the rubric's reference matching.

Repeat with a different authored family using the same initial shared menu. Independently note any clue based only on whether a requested test is supported, separately from actual clinical evidence. The [request availability audit](AVAILABILITY-AUDIT.md) shows that the current simulator's capability scope can still be identified from exhaustive status probing; this is a known limitation, not clinical evidence or a claim that the initial menu itself leaks the diagnosis.

For time interpretation, collect a repeat before six hours and release it after the authored boundary (e.g. collection 5 h 55 min, release 6 h 5 min), then obtain repeats after six and twelve hours. Use the actual collection time to compare samples. The encounter clock continues while the current authored trajectory is held; measured fictional differences after the horizon do not certify new modeled progression. The boundary notice must be distinguishable from the sample-specific notice, and completed review/export must retain exact evidence IDs and times without exposing hidden state. Keep keyboard, mobile, recovery and no-external-request checks separate from the human playtest.
