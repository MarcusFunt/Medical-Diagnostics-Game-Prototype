# Medical Diagnostics Game Next-Stage Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use `superpowers:executing-plans` or `superpowers:subagent-driven-development` to implement this plan task by task. Checkboxes track the work.

**Goal:** Finish the selected synthetic engineering demonstration on commit `43e5770`, resolve the recorded interaction and product-policy decisions, and prepare one clinically supported case only if its evidence and review gates pass.

**Architecture:** Continue in the existing `feat/first-playable-vertical-slice-20261122` worktree. Keep the browser as a client of the Gate A authority for case truth, clinical time, result release, access, submission, and debrief. Treat the AF case as a draft candidate; do not expose it in the player catalog until its case-specific evidence gate passes.

**Tech Stack:** Existing static HTML/CSS/JavaScript UI, Node 24 local server, Python 3.11 adapter, and Gate A SQLite authority. Do not add runtime dependencies for this plan without a separate decision.

**Spec:** [Approved product vision and requirements](../../../../Medical-Diagnostics-Game-Prototype/research/source-inputs/Medical_Diagnostics_Game_Product_Vision_and_Requirements_v1.0_2026-11-20.md); [prototype map and browser review](../../../../Medical-Diagnostics-Game-Prototype/research/ui-convergence/00-prototype-map-and-browser-review-2026-11-22.md); [UI/UX readiness record](../../../../Medical-Diagnostics-Game-Prototype/experiments/gate-a/player-ui-prototype/STEP4-5-READINESS.md).

## Global Constraints

- Keep this work on `feat/first-playable-vertical-slice-20261122`, based on the clean tracked baseline `43e5770`. The plan file was the only source change while drafting the plan; Task 1 adds its decision register.
- The main checkout at `D:\projects\Medical-Diagnostics-Game-Prototype` contains existing research edits and untracked files. Do not move, overwrite, or clean them as part of this plan.
- The present `Fixture-A`, its scalar values, waveform, labels, and scores are artificial software fixtures. Do not describe them as ECG evidence or as a clinically supported case.
- A single application authority owns truth, clinical time, orders, result release, evidence access, submission, and scoring. UI, model, viewer, and candidate simulator code do not own parallel state.
- Preserve the confirmed diagnosis-only scope, one authoritative clinical clock, optional validated reference interpretation, and SIWC use without conventional API-key billing.
- A curated teaching-case review applies to that case and its claims. It does not create a blanket human prepublication gate for future generated playable cases; the approved product direction requires automatic library entry after the defined playability checks.
- No merge to `main` or final production-architecture claim is approved by this plan.

## Review Focus

- Reloading an active or completed session must restore the requested session and its saved state, never silently select a different encounter.
- The debrief must preserve all authority-provided scoring dimensions without exposing raw JSON as the player experience.
- A validated interpretation may disclose a diagnosis through released evidence; the application must not misrepresent or suppress a valid reference interpretation to preserve a puzzle.
- Patient facts, numeric values, timing, artifact features, differential, and scoring in a clinical case must each have traceable support or be explicitly labeled as an approved synthetic assumption.
- A clinical-looking waveform, calibration grid, repository name, or fluent model explanation does not establish that an artifact is diagnostic evidence.

---

## Starting Point and Milestone Boundaries

The repository review has already mapped both UIs and selected the playable slice as the baseline. The selected worktree is now at `43e5770`, which adds a synthetic display preview and an inactive AF case draft beyond the earlier reviewed `5dac76e` checkpoint. The current preview already demonstrates a synthetic encounter through submission and debrief at the HTTP/backend level. Its known open items are the resume experience, raw JSON debrief, incomplete browser accessibility review, fresh SIWC verification on the current checkpoint, and the lack of a clinically supported artifact.

Keep these outcomes distinct:

1. **Engineering demonstration:** one synthetic case proves the player workflow and recovery behavior. Fixture-A is sufficient; passing this milestone makes no medical claim.
2. **Clinically supported educational case:** one case has a reviewed evidence packet, a suitable rights-cleared or clinically reviewed artifact, and an evidence-linked interpretation and rubric. This milestone is blocked until the case-specific review passes.
3. **Broader product selection slice:** the product vision proposes two generated variants, one comorbidity variation, two investigation types, reproducibility, changing observations, SIWC dialogue and interpretation, automatic library entry, and unsupported-evidence fallback. This is a separate future gate, not the acceptance definition for the one-case engineering demonstration.

## Roles

- **Product owner:** records product-policy decisions and approves any proposed change to confirmed requirements.
- **Engineer:** implements UI and authority-boundary changes in the selected worktree and records verification results.
- **Clinical reviewer:** a qualified clinician with ECG interpretation experience for the AF candidate; reviews only the specified case, artifact, claims, and limitations.
- **User session owner:** initiates any interactive SIWC consent/login needed to verify live inference. Do not put credentials or token values in the repository or logs.

## Task 1: Record the milestone and policy decisions

**Files:**
- Create: `research/ui-convergence/03-next-stage-decisions-2026-11-23.md` (existing records already use `01` and `02`)
- Reference: `research/ui-convergence/01-first-playable-scope-and-answer-policy-2026-11-22.md`
- Reference: `research/ui-convergence/02-stages-5-7-authority-evidence-case-2026-11-22.md`
- Reference: `research/source-inputs/Medical_Diagnostics_Game_Product_Vision_and_Requirements_v1.0_2026-11-20.md`
- Reference: `experiments/playable-slice/LUNA-LIVE-TEST-2026-11-22.md`

- [x] Record the one-case engineering demonstration as a software workflow milestone using Fixture-A. State explicitly that its artificial waveform is not an ECG and that this milestone does not validate a case or select the production architecture.
- [x] Record the later clinically supported case as a separate milestone with a case-specific evidence/reviewer gate. Keep the AF candidate `draft_not_playable` and `active_in_game: false` until the gate passes.
- [x] Carry forward the Stage 4 answer-disclosure policy for Fixture-A: no diagnosis-bearing interpretation before committed submission, no scored-hint mode, and no score penalty for requesting a safe finding-level explanation. Mark the compatibility of that policy with AI-03 for future clinically supported cases as an open product decision; do not amend the approved product spec here.
- [x] Record the case-specific AF review gate and distinguish it from the confirmed automatic library-entry lifecycle for future generated playable cases.
- [x] Carry forward Gate A's Stage 5 decision as the single near-term authority for this prototype, while marking production architecture selection as open. Include known persistence, recovery, security, and migration limits; do not merge the slice into `main`.
- [x] Mark each item `confirmed`, `proposed`, or `open`; do not convert a proposed scoring or architecture choice into a product requirement without owner approval.

**Acceptance:** the decision record names each owner, outcome, remaining question, and any resulting change-control action. Tasks that depend on a decision do not silently assume it.

## Task 2: Close the selected UI's recorded workflow gaps

**Files:**
- Modify: `experiments/playable-slice/app.js`
- Modify: `experiments/playable-slice/index.html`
- Modify: `experiments/playable-slice/app.css`
- Verify against: `experiments/playable-slice/test_backend.py` and `experiments/playable-slice/server.test.mjs`
- Record: `research/ui-convergence/04-engineering-demo-acceptance-2026-11-23.md` (Stage 4 and Stages 5–7 records already use `01` and `02`)

- [x] Make encounter selection recoverable from a direct/reloaded encounter URL. Starting a new encounter must preserve its identity in the URL or another explicit resume selector. Reloading an active or completed encounter must reopen that same ID and restore status, clinical time, responses, released results, submission, and review state. Never choose a different active encounter implicitly. (Implementation, exact-ID API reload, and backend persistence are verified; browser rendering is listed in the acceptance record.)
- [x] Replace the player-facing JSON debrief with labeled sections based on the authority's existing debrief fields. Show the submitted diagnosis, every authority-provided dimension (currently seven entries under `debrief.dimensions`), and the case-review prompt/status. Keep the raw object out of the normal player view and do not alter the underlying score.
- [x] Keep the existing waveform text alternative and label the current preview as an artificial software fixture wherever it is shown. Do not imply its display grid makes the data clinically calibrated.
- [ ] Verify a complete keyboard-only path from case selection through interview, order, result, diagnosis, submission, debrief, and review/skip. Confirm logical focus order and visible focus. **Browser review:** keyboarded through diagnosis submission and debrief; focus order and visible outline passed; Skip review was activated with a semantic control, not keyboard.
- [ ] Verify the full player flow at the existing 1280×720 and 1024×768 viewports and at 200% browser zoom. No action, result, or text may be clipped or require horizontal page scrolling to use. Check semantic names/headings with a screen reader if one is available in the review environment. **Browser review:** 1280×720 and 1024×768 passed for overflow; 640×360 and 512×384 were tested as half-width reflow equivalents; actual zoom and screen-reader checks remain open.
- [ ] Walk through reload, unavailable dialogue, a pending/withheld result, failed request/retry, and debrief/review recovery. Confirm that no retry creates a duplicate order or loses the saved clinical state. **Browser review:** reload, unavailable dialogue, withheld/released result, safe interpretation response, submission, debrief, and review skip were observed; failed request/retry is still untested.
- [x] Record each result in `04-engineering-demo-acceptance-2026-11-23.md`, with screenshots or concise reproduction notes for failures. Track any deferred issue with an owner and milestone.

**Execution status (23 November 2026):** manual Chrome review is recorded in `research/ui-convergence/04-engineering-demo-acceptance-2026-11-23.md`, with screenshots under `research/ui-convergence/evidence/`. No page-level horizontal overflow was observed at the four tested CSS viewports. Keyboard focus and the rendered debrief passed the inspected path. Task 2 browser acceptance remains open for keyboard-only review skip, actual 200% zoom, screen-reader announcements, and failed-request retry.

**Acceptance:** no raw JSON is required to understand the debrief; the exact selected encounter survives reload; the complete keyboard path works; the 200% zoom and reflow checks pass or the blocking defects are listed; existing authority scores and clinical-time behavior remain unchanged.

## Task 3: Prepare the AF candidate's evidence packet

**Files:**
- Update: `experiments/playable-slice/case-data/af-ecg-candidate-2026-11-22.json`
- Create: `experiments/playable-slice/case-data/af-ecg-evidence-matrix.md`
- Reference only: `experiments/playable-slice/README.md`

- [ ] Ask the clinical reviewer to confirm that AF is a suitable bounded teaching candidate. If the reviewer recommends another case or the artifact cannot be supported, record the reason and stop AF-specific integration without blocking the synthetic engineering demo.
- [x] Complete a claim/evidence matrix for every proposed symptom, disclosure, measurement, timeline event, waveform feature, differential entry, scoring dimension, and debrief statement. Mark each as source-supported, reviewer-approved synthetic assumption, or unsupported/removed. (No item is marked reviewer-approved; unsourced claims are explicitly blocked.)
- [ ] Decide the ECG evidence route from these bounded options: a rights-cleared clinical ECG compatible with the case; an explicitly synthetic waveform approved for the stated teaching use; or the pinned 12-Lead Generator only if it can provide an appropriate player-only artifact with documented provenance, calibration, limitations, and no uncontrolled answer state.
- [ ] Record artifact provenance and rights for private local use, technical format, lead coverage, units/calibration, known limitations, and the exact clinical claim the artifact supports. The current in-app SVG preview is not an eligible AF case artifact by itself.
- [ ] Complete the case's expected findings, competing diagnoses, scoring rubric, disclosures, acquisition/release timing, and player-safe validated reference interpretation. Separate direct observations from interpretation and uncertainty.
- [x] Preserve draft status and keep the case outside the active catalog while any essential claim, asset, differential, score, or review result is missing.

**Execution status (23 November 2026):** the evidence packet and AI desk review are recorded in the matrix and candidate JSON. The desk review finds AF reasonable as a bounded ECG-pattern-recognition direction, but it approves no candidate-specific claim or artifact and does not replace clinician sign-off. Task 3 remains open because no qualified reviewer was identified or contacted, no AF artifact or rights record exists, and the case-specific interpretation, differential, and scoring rubric are not authored. The candidate remains inactive.

**Acceptance:** a reviewer can trace every player-facing clinical assertion to its source or approved synthetic assumption; artifact rights/provenance and limitations are explicit; the draft does not become playable merely because the JSON is complete.

## Task 4: Run and record the case-specific clinical review

**Inputs:** the evidence packet from Task 3, selected artifact, intended learner level if known, and proposed interpretation/scoring policy from Task 1.

**File:**
- Update: `experiments/playable-slice/case-data/af-ecg-evidence-matrix.md`

- [ ] Have a qualified clinician with ECG interpretation experience review the exact patient facts, timing, artifact, reference interpretation, differential, scoring, disclosures, and debrief—not just the general diagnosis concept.
- [ ] Record reviewer role/qualification, review date, review scope, artifact/source versions, limitations, requested changes, and outcome in the evidence matrix.
- [ ] Resolve each requested change in the case packet and obtain a recorded disposition from the reviewer for any changed clinical claim or artifact.
- [ ] Set the candidate to an approved-for-this-demonstration status only when all essential claims and the artifact have a documented disposition. Do not claim broad clinical validation or suitability for clinical decisions.

**Review boundary:** the AI desk review recorded in `af-ecg-evidence-matrix.md` is advisory source-based review only. It does not satisfy these qualified-clinician review requirements and must not change the candidate's blocked/inactive state.

**Acceptance gate:** `PASS` means the case and artifact support the stated educational claims within recorded limitations. `BLOCKED` means the case remains inactive and the engineering demonstration may continue on Fixture-A. A reviewer approval is not a general approval of future generated cases.

## Task 5: Integrate the reviewed case through the existing authority boundary

**Dependency:** Task 1's authority decision and Task 4 `PASS`.

**Files:**
- Modify only the case-authority integration points identified in the Task 1 decision record.
- Modify: `experiments/playable-slice/case-data/af-ecg-candidate-2026-11-22.json`
- Modify UI files from Task 2 only if the approved case needs new evidence presentation.

- [ ] Add the reviewed case as an immutable version with source, asset, model/version, timing, interpretation, and scoring provenance.
- [ ] Route order, acquisition, release, access, submission, and debrief through the selected authority. The browser, Luna, and viewer must not set hidden truth, clock values, release status, or scores.
- [ ] Ensure the learner projection contains only permitted disclosures and released artifacts. Keep the reference answer in the trusted case record; make a validated interpretation available only under the approved Task 1 policy.
- [ ] Preserve a text equivalent and provenance for the artifact. Return an explicit unavailable/unsupported result if the artifact or validated interpretation is missing; never substitute a fabricated normal result.
- [ ] Keep the case inactive if any required claim, artifact, or authority check fails.

**Acceptance:** the reviewed case can be played, reloaded, and debriefed through the same state authority; withheld evidence stays withheld; released evidence matches the reviewed packet; no clinical claim is generated from the artificial Fixture-A waveform.

## Task 6: Close the engineering demonstration and case gates

**Files:**
- Update: `experiments/playable-slice/RUN.md`
- Update: `experiments/playable-slice/README.md`
- Update: `research/ui-convergence/04-engineering-demo-acceptance-2026-11-23.md`
- Update: `experiments/playable-slice/case-data/af-ecg-evidence-matrix.md` if Task 4 proceeds

- [ ] Run the existing Gate A, backend, and Node contract suites after implementation changes:

```powershell
python -m unittest discover -s experiments/gate-a -v
python -m unittest discover -s experiments/playable-slice -p test_backend.py -v
Push-Location experiments/playable-slice
node --test siwc-smoke.test.mjs server.test.mjs
Pop-Location
```

- [ ] Perform one browser end-to-end walk on the current checkpoint: create a play, interview, order, advance to release, inspect the artifact and text equivalent, submit, view the debrief, review or skip, reload, and reopen the same encounter.
- [ ] Verify the live SIWC path on the current checkpoint using user-initiated consent. Confirm the required model, one supported patient question, one unsupported/adversarial question, and a released-result interpretation if the selected case has an approved interpretation. Never record credentials or token values.
- [ ] Distinguish the reused-session live inference recorded at `d530534` from fresh OAuth callback and token-renewal verification. Mark the latter incomplete unless it is exercised on the current code with user-initiated consent.
- [ ] Record exact commands, commit, environment, pass/fail results, and known limitations. Existing test results from earlier commits do not count as verification of changes made by this plan.
- [ ] Keep the release label honest: `engineering-only` for Fixture-A; `case-reviewed educational demonstration` only for the case and artifact that passed Task 4.

**Engineering-demonstration exit criteria:** selected session recovery, readable debrief, browser keyboard/zoom/reflow checks, existing automated suites passing, and a reproducible full workflow. Clinical validation is not part of this exit gate.

**Clinically supported case exit criteria:** Task 4 `PASS`, rights/provenance recorded, and Task 5 acceptance. This gate is independent of the engineering-demonstration gate.

## Task 7: Charter the broader product selection slice separately

**Dependency:** Task 6 engineering-demonstration exit criteria. This task produces a new plan; it does not silently expand this implementation.

- [ ] Use the approved product requirements' proposed selection slice as the starting benchmark: two distinct generated patients, one comorbidity variation, two investigation types, reopen/replay consistency, at least one time-varying observation, eligible SIWC dialogue and validated interpretation, automatic library entry, ranked differential/debrief/review, and unsupported-evidence fallback.
- [ ] Identify which capabilities the current authority and case format already demonstrate and which need a separate technical or clinical evaluation.
- [ ] Write explicit playability thresholds and automated checks for the generation-to-library lifecycle. Preserve automatic entry for cases that meet those criteria; handle later quality flags as review/repair/retirement states.
- [ ] Create a separate implementation plan for those requirements before adding a general physiology engine, broad disease catalog, or new repository foundation.

**Acceptance:** the next plan is traceable to the approved product requirements and defines its own evidence, reviewer, and architecture gates. Passing the one-case engineering demonstration alone does not satisfy this task.

## Stop Conditions

- If the UI changes expose a wrong encounter, lose state, or change authority-owned time/results, stop the engineering-demo acceptance and resolve that defect first.
- If the interpretation/scoring policy is unresolved, keep the clinically supported case gate blocked. Do not rewrite, suppress, or mislabel a validated reference interpretation; continue independent synthetic UI work.
- If the AF artifact, rights, source mapping, or clinical review is blocked, keep AF inactive and continue only with clearly labeled synthetic engineering fixtures.
- If production authority adoption is unresolved, do not merge the slice into `main` or describe the SQLite/Python implementation as the final architecture.

## Execution Notes

- The branch's tracked source baseline is `43e5770`; the plan and Task 1 decision register are untracked until the project owner chooses to commit them. Preserve all preexisting branch and main-checkout state before implementation.
- The main research checkout is intentionally dirty and separate. Do not use it as the implementation worktree.
- Tasks 2 and 3 may proceed in parallel after Task 1's policy decisions that affect their scope. Task 4 records its outcome in the evidence matrix. Task 5 requires a passing case review and authority decision. Task 6 closes the engineering demonstration independently and the case gate only if Task 5 passes. Task 7 follows the engineering-demo exit gate.
- No tests were run while writing this plan.
