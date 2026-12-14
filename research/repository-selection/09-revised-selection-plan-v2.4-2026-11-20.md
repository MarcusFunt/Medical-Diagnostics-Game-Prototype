# Revised repository selection plan — v2.4 prerequisite gate

**Date:** 20 November 2026 (Europe/Copenhagen)  
**State:** New source-level T0 screens are complete; SIWC model discovery and inference succeeded with the required `gpt-6-luna` authorization; **candidate runtime testing remains closed** pending review/fixation of the shared case-authority/time contract and a separate bounded test decision. No candidate is selected.

## Authority and evidence

This is a versioned plan update over the frozen [v2.2 selection process](../source-inputs/medical_diagnostics_repository_selection_plan_2026-11-20_v2.2.md), the approved [product requirements v1.0](../source-inputs/Medical_Diagnostics_Game_Product_Vision_and_Requirements_v1.0_2026-11-20.md), and [Stage 2 re-triage v2.3](02-stage2-retriage-v2.3-2026-11-20.md). It preserves the earlier [three-candidate historical T0 record](05-stage3-t0.md) and the prior documented [SIWC eligibility assessment](06-siwc-eligibility-2026-11-20.md).

The new evidence records are [prioritized source-level T0 screens](07-stage3-t0-prioritized-components-v2.4-2026-11-20.md) and the [separate SIWC local OAuth smoke integration](08-siwc-local-oauth-smoke-2026-11-20.md). A source-level `T0 pass` permits only later, bounded consideration; it does not authorize clone, install, build, runtime execution, clinical use, or adoption. A [case-authority/time contract proposal](10-case-authority-time-contract-draft-v2.4-2026-11-20.md) is available for review but is not yet fixed.

## Updated candidate dispositions

| Product role | Candidate | Revised disposition | Reuse boundary / stop condition |
|---|---|---|---|
| Seeded synthetic records | **Synthea** | Keep as a leading generation-input candidate; T0 screened. | Use only as initial synthetic record generation and schema-conversion input. It does not own live disease progression, player-visible findings, or result release. Keep Apache/LGPL notices and selected module-resource provenance separate. |
| Dynamic physiology | **Kitware Pulse** | Keep as the leading physiology candidate; T0 screened conditionally. | Native initial conditions, condition setup, time advancement, and typed outputs are promising. A later test must isolate the build/dependency downloads, use a bounded clinically reviewed scenario, and record units/outputs. Maintainer validation claims are not product-specific validation. |
| EHR/UI | **SimEHR** | Downgrade to UI-only challenger; T0 screened. | Its current browser case bundle and state API contain full chart data, and no dynamic order→released-result authority was found in inspected source. Do not use it to store or adjudicate hidden game truth. |
| Structured AI patient/case controls | **SimuPatient** | Keep as a conditional dialogue/case-tool challenger; T0 screened. | The structured case and deterministic tool path fit the role, but the current management/safety flow is outside scope, declared dependencies need reconciliation, and Gemini/Ollama/mock providers do not satisfy SIWC. |
| Dialogue references | **Virtual Standardized Patient**, **PatientsWithPersonality** | Keep as source references; do not prioritize for a first candidate runtime test. | VSP needs a SIWC adapter and a game-owned truth filter; its cases carry CC BY attribution. PatientsWithPersonality is a research algorithm with external/local model dependencies; do not reuse its patient narratives as game cases. |
| Alternative physiology | **BioGears** | Keep as an unscreened comparator from Stage 2. | No new source screen here; do not claim a fresh T0. It may be compared with Pulse only after a separate T0 for the exact BioGears pin and role. |
| Required control | **Small custom case/generation core** | Retain as a comparator, not a selected architecture. | Must use the same fictional case, clinical reviewer standard, SIWC boundary, investigation catalog, evolving clock, and local case-library scope as repository routes. |

The new T0 evidence does not revise other candidate outcomes from Stage 2 or the historical Stage 3 screen. No measured hours, total-work estimate, or clinical quality score is introduced.

## Prerequisite gate before candidate runtime tests

Keep all candidate runtime tests stopped until both conditions are met:

1. **SIWC is verified with the required model — complete for this authorization.** After two callback timeouts, the third run obtained account-holder consent with `chatgpt.tokens.use.direct` and `resource.invoke`, found `gpt-6-luna` in the account’s listable catalog, completed one streamed Responses request with `response.completed`, and revoked the refresh token. This verifies one current path for this authorization, not general eligibility for other accounts. Do not fall back to another model or API-key billing.
2. **One case-authority/time contract is fixed for the comparison.** The game needs one trusted patient truth owner, one clinical clock, and an explicit order/result release boundary so Synthea, Pulse, SimEHR, and AI-patient dialogue cannot create competing patient states. The draft in [10](10-case-authority-time-contract-draft-v2.4-2026-11-20.md) makes the proposed boundaries reviewable; its benchmark-specific values still need owner and clinical review.

Even after those prerequisites, this update does not start T1. A later decision must choose the smallest role-specific test set and explicitly authorize the isolated candidate test before any candidate is cloned, installed, built, or run. Proposed minimum decision set:

- Synthea: fixed seed + one selected module + output→fictional game-case mapping; establish what is static historical input versus game-owned dynamic state.
- Pulse: one clinically specified condition/initial state, one bounded time advance, and a minimal set of typed outputs/units; compare against an identified reference before interpreting fidelity.
- SimuPatient only if the AI-patient role remains decision-changing: synthetic case; case-authorized history/exam disclosures; SIWC provider contract; no management phase.
- SimEHR only if a chart UI remains decision-changing after the browser truth leak is addressed; keep the EHR view non-authoritative and bind it to the same game-owned case and clock.

Do not include Virtual Standardized Patient or PatientsWithPersonality in the first runnable comparison unless their source-level boundary or licensing issue becomes a decision-changing uncertainty. Do not run BioGears until its exact pin and source-level T0 have been screened.

## Current stage boundary

- Stage 0 product scope and Stage 2 prioritization remain active.
- New source-level T0 is complete for the six exact pins recorded in [07](07-stage3-t0-prioritized-components-v2.4-2026-11-20.md).
- The local SIWC client is pinned to `gpt-6-luna`; model discovery, one streamed inference request, and refresh-token revocation succeeded for this authorization as recorded in [08](08-siwc-local-oauth-smoke-2026-11-20.md).
- A proposed case-authority/time boundary is recorded in [10](10-case-authority-time-contract-draft-v2.4-2026-11-20.md); it is not fixed, and its clinical values remain open.
- Candidate T1/T2, medical-case simulations, clinical accuracy claims, and portfolio selection have not started.

