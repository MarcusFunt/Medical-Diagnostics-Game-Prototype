# Next-Stage Decision Register

**Date:** 23 November 2026 (Europe/Copenhagen)  
**Status:** Task 1 decision register; consolidates existing project decisions and identifies remaining owner decisions. It is not a new product specification, clinical approval, production architecture selection, or merge authorization.  
**Baseline:** `feat/first-playable-vertical-slice-20261122` at `43e5770`; earlier stage records were made at `5dac76e`.

## Status terms

- **Confirmed product requirement:** frozen in Product Vision and Requirements v1.0. A change requires a new explicit product decision and version.
- **Adopted for prototype:** applies to the current engineering work only; it does not select the production foundation.
- **Proposed:** a future benchmark or recommendation, not frozen as a requirement.
- **Open:** requires a product-owner or case-specific decision before dependent work proceeds.

## Decision register

| Topic | Status and current outcome | Owner | Remaining question or action | Change control |
|---|---|---|---|---|
| First engineering demonstration | **Adopted for prototype.** Keep the first proof to one learner role and synthetic Fixture-A, with interview, investigations A/T, inspectable T artifact and text equivalent, ranked differential, submission, and debrief. The fixture values, waveform, labels, and rubric are software data, not medical evidence. | Product owner for scope; engineer for acceptance | Finish the selected UI's reload, debrief, browser, and accessibility checks under Task 2 of the next-stage plan. | Passing this milestone does not amend V1 scope, validate a case, or select production architecture. |
| Pre-submission interpretation for Fixture-A | **Adopted for this prototype in the existing Stage 4 record.** Before a committed diagnosis, do not name, rank, endorse, or uniquely reveal the scored target. A safe finding-level explanation may describe released observations, units, visible features, uncertainty, and limitations. Do not use a scored-hint mode; requesting a safe explanation carries no score penalty. After committed submission, the debrief may reveal the answer and rubric. | Product owner for policy; engineer for enforcement | Preserve this policy for Fixture-A. The recorded live test at `d530534` demonstrated a target-bearing answer (`DX-A`); the subsequent Stage 5 change blocks that answer-bearing assessment for the current synthetic fixture. | Any change to the first-slice rule requires an explicit product decision. The existing record is `01-first-playable-scope-and-answer-policy-2026-11-22.md`. |
| Interpretation policy for a clinically supported case | **Open.** Product Vision v1.0 requires an optional, validated reference interpretation after a released result (AI-03) and also says not to reveal the hidden diagnosis before the end of the playthrough (§5.3). The current safe Fixture-A status is not a validated medical interpretation. | Product owner, with qualified clinical reviewer for the case content | Before an interpretation-enabled clinical case is activated, define what the validated result interpretation contains, how it remains consistent with the no-early-answer requirement, and what is scored before versus after a player requests it. If both requirements cannot be met for a proposed case, hold that case and return the conflict to the product owner; do not silently suppress or mislabel a valid interpretation. | Do not amend Product Vision v1.0 by implication. Record any approved change in a new version. |
| Near-term case authority | **Adopted for this prototype.** Gate A's Python `SQLiteAuthority` is the single state owner for playthrough state, clinical time, orders, release, artifact access, diagnosis submission, and debrief. The Node `local_sessions` table maps session IDs to cases; it does not own clinical truth or timing. The `release_due` adapter asks the authority to release results rather than advancing a second clock. | Product owner and engineering | Keep using Gate A for this work. Before production adoption, evaluate persistence and migration, durable-worker and trusted-store recovery, cross-window command handling, local-user security, and operational support. | This is not final architecture approval. Do not merge the slice to `main` on the basis of this prototype decision. The existing record is `02-stages-5-7-authority-evidence-case-2026-11-22.md`. |
| Generated-case library lifecycle | **Confirmed product requirement.** A generated case that meets the product's definition of `playable` enters the case library automatically; end-of-case player feedback is a quality signal, not a prepublication approval. | Product owner for the playability threshold; engineering for automated checks | The broader product plan must define the checks that make a generated case playable and the later `under_review`, `limited_evidence`, or `retired` handling. | Do not turn review of the single AF candidate into a blanket human publication gate for generated cases. |
| AF-ECG candidate | **Draft and blocked for clinical teaching.** `AF-ECG-CANDIDATE-01` remains `draft_not_playable` and `active_in_game: false`. The source dossier supports a general AF/ECG concept, but patient-specific history and values remain proposed, no clinical ECG is attached, the differential/scoring are incomplete, and no qualified ECG reviewer has approved it. | Engineer for packet and provenance; qualified ECG reviewer for case-specific review; product owner for intended use | Complete the claim/evidence matrix, settle artifact rights and format, define differential/scoring and reference interpretation, then obtain scoped review before claiming that this candidate is a clinically supported educational case. | This is a case-specific claim/evidence gate. Keep the AF candidate out of the active player catalog until its stated gate passes. |
| ECG viewer reuse | **Adopted for the software proof.** The existing first-slice choice is a small game-owned SVG viewer fed by the authority's released artifact. The inspected 12-Lead Generator source was not vendored because its bundled UI includes answer and case state. The newer 12-channel preview remains explicitly synthetic and non-diagnostic. | Engineering; clinical reviewer for any future medical artifact | Decide the AF artifact route from rights-cleared clinical evidence, a clinically reviewed synthetic waveform, or a bounded adapter trial that satisfies provenance, calibration, display, and player-boundary requirements. | Do not treat the current display fixture or its grid scale as a clinical artifact. Existing rationale is in Stage 6 of `02-stages-5-7-authority-evidence-case-2026-11-22.md`. |
| Broader product selection slice | **Proposed, not frozen.** Product Vision v1.0 proposes two generated patient variants, one comorbidity variation, two investigation types, repeatability, at least one time-varying observation, eligible SIWC dialogue and interpretation, automatic library entry, and unsupported-evidence fallback. | Product owner | Set explicit playability thresholds and decide when to authorize a separate implementation plan. | Do not use the one-case engineering demo as proof of the broader product capabilities. |

## UI baseline and open acceptance work

The selected GUI baseline remains the playable-slice worktree. Its Stage 3 review was recorded at `5dac76e`; the selected branch now contains the `43e5770` synthetic display preview and AF draft. The recorded UI gaps still to close are:

- Reload returns to the saved-encounter list and requires an extra Open action; confirm and implement a reliable same-session resume behavior.
- The debrief exposes raw rubric JSON; present the existing authority fields in a readable, labeled view without changing scoring.
- A full keyboard-only path and 200% browser-zoom pass have not been completed. Record the results of those checks and any screen-reader findings.
- Prior review was bounded and synthetic. It is not a clinical, production-security, or full accessibility acceptance.

The Gate A UI remains a source of interaction patterns, not the selected shell. Preserve the existing main-checkout research changes while working only in the playable-slice worktree.

## Execution ruling

The next-stage plan's initial suggested default to expose a full diagnosis-bearing reference assessment before submission is not applied to Fixture-A. The existing Stage 4 decision already sets a no-answer-reveal policy for this first proof, and Product Vision v1.0 also protects the hidden diagnosis until the end of a playthrough. The same product vision requires an optional validated interpretation, so compatibility for a future clinically supported case remains explicitly open rather than being decided in this record. **Cost if this ruling is wrong:** the project may delay or narrow the future interpretation feature until the product owner resolves how to satisfy both requirements.

The new register uses the `03-` prefix because this worktree already has Stage 4 and Stages 5–7 records numbered `01-` and `02-`. This preserves their chronology and avoids an ambiguous second `01` record.

## Source records

- `01-first-playable-scope-and-answer-policy-2026-11-22.md`
- `02-stages-5-7-authority-evidence-case-2026-11-22.md`
- Product Vision and Requirements v1.0, especially AI-03, PGEN-04/PGEN-05, §§5.2–5.3, §6, and §7, in the separate main research checkout: `D:\projects\Medical-Diagnostics-Game-Prototype\research\source-inputs\Medical_Diagnostics_Game_Product_Vision_and_Requirements_v1.0_2026-11-20.md`
- `../../experiments/playable-slice/LUNA-LIVE-TEST-2026-11-22.md`
- `../../docs/superpowers/plans/2026-11-23-medical-diagnostics-next-stage.md`, Task 1

No application code or tests were changed or run for this decision register.
