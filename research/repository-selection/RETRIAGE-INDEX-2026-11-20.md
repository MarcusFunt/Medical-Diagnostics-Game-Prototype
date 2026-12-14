# 20 November 2026 scope freeze and Stage 2 re-triage — index

**State:** Product decisions frozen; Stage 2 desk re-triage completed; **new source-level T0 screens completed for six prioritized candidates**; SIWC model discovery and inference succeeded with required `gpt-6-luna`; candidate T1/T2 not started; no foundation/module selected.

## Effective authority order

1. [Product Vision and Requirements v1.0](../source-inputs/Medical_Diagnostics_Game_Product_Vision_and_Requirements_v1.0_2026-11-20.md) — *frozen approved product decisions*. This supersedes conflicting treatment, 3D, scripted-ECG-only, AI-optional, hosted/public/commercial assumptions in historical research.
2. [Current Stage 0](00-requirements.md) — *active scope card and selection requirements*; archived previous card in `00-requirements-legacy-ecg-2026-11-20.md`.
3. [Original repository-selection plan v2.2](../source-inputs/medical_diagnostics_repository_selection_plan_2026-11-20_v2.2.md) — *frozen process/gates/method*, not current final product definition.
4. [Repository selection reassessment v2.3](../source-inputs/Medical_Diagnostics_Game_Repository_Selection_Reassessment_v2.3_2026-11-20.md) — scoped *change proposal and suggested benchmark*, not evidence of tests.
5. [Stage 2 re-triage](02-stage2-retriage-v2.3-2026-11-20.md) — current *candidate priority and gaps*; original [Stage 2](02-stage2-triage.md) remains historical under provisional ECG scope.
6. [SIWC eligibility assessment](06-siwc-eligibility-2026-11-20.md) — documented *personal local project* category fit, **not live authorization**.
7. [Canonical 112-entry inventory](../source-inputs/medical_diagnostics_game_canonical_repositories_and_research_2026-11-19_v1.1.md) — repository inventory and prior source evidence, **not product authority**.
8. [Prioritized source-level T0 screens](07-stage3-t0-prioritized-components-v2.4-2026-11-20.md) — new pinned source findings for Synthea, Pulse, SimEHR, SimuPatient, Virtual Standardized Patient, and PatientsWithPersonality.
9. [SIWC local OAuth smoke record](08-siwc-local-oauth-smoke-2026-11-20.md) — verifier implementation and current consent/inference status.
10. [Revised selection plan v2.4](09-revised-selection-plan-v2.4-2026-11-20.md) — current T1 prerequisite gate and updated dispositions.
11. [Case-authority/time contract proposal](10-case-authority-time-contract-draft-v2.4-2026-11-20.md) — reviewable architecture boundary; proposed, not fixed or clinically reviewed.

## Evidence preservation and operational boundary

- [Historical T0 inspection](05-stage3-t0.md) remains valid **for the precise inspected pinned source paths**. It only screened GH-45, GH-54, GH-04 under the old benchmark and makes no claims about new runtime behavior or current product fit.
- [New T0 screens](07-stage3-t0-prioritized-components-v2.4-2026-11-20.md) cover six newly prioritized pins under the revised scope. They are separate, source-only records; they do not update the earlier candidates’ historical T0 outcomes.
- The existing `02-stage2-triage.md`, `03-evidence-and-reproducibility.md`, `04-experiment-register.md`, `README.md`, and `05-stage3-t0.md` were **not overwritten by this update**, because they contain ongoing user work and a historical checkpoint. Read this index before using their earlier status labels.
- The v2.2 plan, canonical inventory, and historical source-input manifest are **not modified**. The two new versioned documents and their SHA-256 hashes are tracked in [product-input manifest](../source-inputs/MANIFEST-2026-11-20-product-scope.md).
- The earlier desk re-triage did not clone, install, build, run, or simulate a case. The later local SIWC smoke client is recorded separately in [08](08-siwc-local-oauth-smoke-2026-11-20.md); an initial Sol request succeeded, and a later user-approved Luna request completed after two callback timeouts. Neither was a candidate runtime test.

## Status summary

| Area | Current status |
|---|---|
| Product vision | **Frozen v1.0**, subject to future explicitly approved revisions |
| Stage 0 current scope | **Updated and active**, proposed test thresholds need clinical specification |
| Stage 1 canonical inventory | Historical desk inventory retained, not a new 112-entry audit |
| Stage 2 | **Re-triage desk pass complete** for revised target; no adoption evidence |
| Stage 3 T0 | Historical 3 inspections preserved; **six new source-level screenings complete** |
| Stage 4+ T1/T2/portfolios | **Not started; candidate runtime tests remain gated** by review and fixation of the proposed case-authority/time contract and a separate bounded test decision |
| SIWC | Personal-local category is documented; model pin and unit checks pass; **GPT-6 Luna model discovery, inference, and refresh-token revocation succeeded for this authorization** |
