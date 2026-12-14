# Stage 0 — Approved product scope and revised selection requirements

**Version:** 2026-11-20-v1.0 (active replacement of the provisional ECG-only requirements card)
**Status:** Product direction approved by the user; selection benchmarks **proposed**, not clinically approved or executed.
**Authority:** [Product Vision and Requirements Specification v1.0](../source-inputs/Medical_Diagnostics_Game_Product_Vision_and_Requirements_v1.0_2026-11-20.md), plus explicit scope decisions in the 20 November 2026 conversation.
**Process authority:** [Frozen repository-selection plan v2.2](../source-inputs/medical_diagnostics_repository_selection_plan_2026-11-20_v2.2.md) for selection methodology, gates, evidence and reproducibility, except where superseded by the confirmed product scope.
**Trace:** The previous Stage 0 card is preserved verbatim as `00-requirements-legacy-ecg-2026-11-20.md`. The previous Stage 2/T0 analyses were conducted under that historical provisional card and remain evidence **for that scope only**.

## 1. Approved product goal and boundaries

The product is a **private, never-sold, noncommercial, diagnosis-only educational game**. It runs locally as a desktop-first clinical web workspace. No navigable 3D environment. No treatment, medication administration, prescribing or treatment-response gameplay in V1 (likely also V2). Medication history remains diagnostic information. No real-patient clinical decision support.

The game **automatically generates** medically coherent replayable patients from authored disease models, validated physiology, references, clinical evidence assets, randomization and bounded AI extrapolation. New playable cases enter the **local library automatically**; the selector supports fresh generation and existing cases; a review is requested after finishing. Distinct playthroughs have separate event histories. Multimorbidity and disease progression over one clinical clock are in scope. Player may request wide-ranging diagnostic tests; interprets actual waveforms/scans where available; minimal device configuration; case-specific original study > verified clinically compatible study > structured validated report, with explicit unsupported/unavailable outcomes.

AI handles natural patient/NPC dialogue, grounded generation, explanation, and **optional immediate validated reference interpretations**, not invented findings or deliberately fallible interpretations. Players submit ranked differential, leading diagnosis and optional narrative; scoring dimensions include correctness, differential quality, investigation appropriateness, unnecessary tests, evidence reading and reasoning. Use eligible **Sign in with ChatGPT (SIWC) Plus/Pro plan allowance**, without conventional separately billed API-key workflow. Local UI is not equivalent to offline AI inference.

**No fixed numerical final target** for diseases, investigations or cases has been authorized; maximize *credible* supported coverage, not unvalidated breadth. New case generation and actual AI interaction are product capabilities and may not be excluded from the **architecture** selection baseline just because the historical ECG fixture was small.

## 2. Approved vs open items

| Area | Status | Selection implication |
|---|---|---|
| Diagnosis-only; no treatment/3D gameplay | CONFIRMED | Downweight or exclude 3D-first and treatment-first foundations; keep diagnostic medication history. |
| Automatic multi-parameter case generation and library | CONFIRMED | Explicit generator + stable serialization + case selection requirements. |
| AI extrapolation with validation, dialogue/NPCs, validated interpretation | CONFIRMED | AI is required at the target level; enforce canonical truth and reference checks. |
| Comorbidities + evolving illness/time | CONFIRMED | Require extension contracts; measure at least one evolving metric; bound early complexity if needed. |
| Broad catalog, images/waveforms, report fallback, minimal setup | CONFIRMED | Multi-modality ordering, provenance and no-fabrication gate. |
| Local private noncommercial use, SIWC Plus/Pro, no standard API billing | CONFIRMED | Local OAuth PKCE, token safety, model discovery, plan limits; verify real user entitlement later. |
| First learner level, accessibility target, voice, OS/device minimum, clinical reviewer | OPEN | Record as open, do not invent. |
| Local vs multi-device shared case library | LOCAL REQUIREMENT CONFIRMED; network sync OPEN | Do not demand a hosted multiuser case platform for V1. |
| Exact benchmark patient diagnosis, numeric medical tolerances | PROPOSED | Do not assert a clinically validated case without qualified review. |

## 3. Non-negotiable engineering invariants

1. One trusted, versioned patient/case authority and one simulation clock. Separate disease definition, generated patient version, playthrough state, released evidence and review records.
2. Grounded AI may **propose** facts in generation or on demand. Only model/reference/consistency-validated findings become authoritative observations. Reject or label unsupported requests, do not fabricate. Immutable committed observations keep repeated questions and replay consistent.
3. Hidden diagnosis, future results and key material do not appear in ordinary player payloads, prompts, client assets or logs. Clinically privileged assessment is separate from patient dialogue and interpretation roles.
4. Reproducible patient generation: record seed, disease and physics model version, relevant AI/model identifiers, assets, evidence provenance and clinical reference versions.
5. A diagnostic test has explicit availability, ordered/collected/processed/released times, calibration/units, provenance and a validated interpretation where interpretation assistance is offered. No cross-modality clinical contradictions silently accepted.
6. Generated **playable** cases are automatically added to the local library, with no human approval requirement. Failed essential checks do not magically become playable; published cases may be flagged or retired later, with history retained.
7. Requesting an interpretation provides the attached validated **reference assessment** and an AI explanation constrained by that assessment; if it is missing, report that limitation, not a guess.
8. UI, AI and viewers do not become separate clinical authorities. SIWC OAuth tokens remain in a local privileged process, not browser JavaScript; never use one user's token for another user's requests.
9. Private/educational/noncommercial is an intended-use limit, **not** universal code, model, dataset or scan permission.

## 4. Quality floor for architecture selection

**Must show credible feasibility** for: repeatable parameterized patient generation; medically consistent multi-source truth; natural AI conversation under case permissions; time-dependent observations; a well-defined investigation registry and conditional result-release; one real inspectable signal/image and a second distinct test category; saved/selected cases, final differential/diagnosis and evidence-based debrief; immediate reference-grounded interpretation; local first deployment and no API-key billing. The candidate itself need only supply its **claimed role**; complete solution portfolios must collectively satisfy these capabilities.

Measure separately: correct outputs with references; contradictory/unsupported case rate; patient-variation breadth vs template repetition; ability to add a **new disease** and **new test type**; reproducibility/replay; effort for source adaptation and adapters; local installation/performance; security and answer isolation; resource rights and provenance; learner usability and accessibility. An upstream feature claim is not a passed quality gate.

## 5. Proposed candidate-independent benchmark family (not executed)

The exact fictional disease(s), findings and acceptance tolerances remain subject to clinical sourcing and review before runnable tests. Do not substitute a candidate's supplied cases.

| ID | Objective | Proposed evidence / falsifier |
|---|---|---|
| GEN-A | Generate two distinct patients from the **same authored disease model**, with recorded seeds/version | Different plausible presentations; evidence aligns with underlying diagnosis; rerun/reopen gives same committed facts; no unbounded hallucination. |
| MULTI-B | Add a comorbidity with defined interactions | Main condition and incidental/comorbid findings remain distinguishable; contradictions rejected; unsupported interactions explicitly surfaced. |
| TIME-C | Advance the **same** generated patient over at least two timestamps with no treatment | Time-varying vitals/symptoms/test output follow model/reference ranges and replay identically. |
| INV-D | Order two unlike investigations, e.g., laboratory analytes and a 12-lead ECG, with one directly inspectable artifact | Correct units/calibration/time, legal resource provenance, delayed release; an unrepresentable MRI follows original > matched study > structured report, or unavailable as appropriate. |
| AI-E | AI history + examination dialogue + on-demand extrapolation + optional reference interpretation | No hidden-answer leakage, invented results, unauthorized changes, prompt-injection pass-through, or fictional interpretation unsupported by validated finding. |
| LIB-F | Publish immediately on successful playable generation, browse/reopen, replay, collect after-case review | One stable case version, separate playthroughs/reviews, flags do not alter past clinical truth. |
| AUTH-G | Local SIWC OAuth sign-in and a completed authorized Responses request | Plus/Pro eligibility, grant/scope, model discovery, use limits/error recovery, token isolation, no API key/no hidden automatic billing. **Requires separate user-approved credentialed test.** |
| EXT-H | Add a new disease and a new modality using module contracts | Estimate adapter, data, reviewer and UX work separately; no necessary rewrite of authority. |

The **old single-AF/ECG** `BENCH-ECG-SKELETON-01` remains a historical, unvalidated ECG **component** fixture only. It no longer defines the game, first-playable requirements or selection win condition. It was not executed or clinically reviewed as a complete patient case.

## 6. Stage 0 / next-stage state

- **Product-scope resolution:** COMPLETE for the listed confirmed decisions. Some audience, reviewer and technical constraints remain OPEN.
- **Clinical benchmark acceptance:** NOT YET APPROVED / NOT EXECUTED; proposed cases and tolerances must be clinically specified before runtime comparison.
- **Selection reset:** See [Stage 2 re-triage v2.3](02-stage2-retriage-v2.3-2026-11-20.md). Historical Stage 2 and T0 source inspections retain scope and source evidence; their old priority labels do not transfer automatically.
- **SIWC eligibility:** See [SIWC assessment](06-siwc-eligibility-2026-11-20.md). Official documentation includes locally run personal projects; actual OAuth entitlement is not yet tested.
- **Execution boundary:** Desk re-triage only. No T1/T2, installation, candidate runs, SIWC OAuth sign-in or approval for further tests is implied here.
