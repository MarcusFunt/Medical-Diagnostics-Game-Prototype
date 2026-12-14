# Medical Diagnostics Game — Repository-Selection Reassessment and v2.3 Change Proposal

**Date:** 20 November 2026 (Europe/Copenhagen)  
**Status:** **Proposed process addendum and updated prioritization; NOT a new runtime test, candidate adoption or retroactive change to frozen evidence.**  
**Authority for product scope:** `Medical_Diagnostics_Game_Product_Vision_and_Requirements_v1.0_2026-11-20.md` (frozen user decisions).  
**Existing process authority:** `research/source-inputs/medical_diagnostics_repository_selection_plan_2026-11-20_v2.2.md` (frozen source input in Marcus_Computer repository).  
**Historical evidence of record:** Stage 0–2 research documents, Stage 3 T0 source inspection, canonical inventory v1.1, and existing experiment register.  
**Execution:** No third-party candidate was cloned, installed, built, run or adopted in this reassessment. Existing working-tree modifications in the project were not changed.

## 1. Decision summary

**Retain the v2.2 *evaluation method*. Replace the assumptions it was evaluating.** The staged funnel, security/rights/clinical gates, distinction among individual capabilities and complete routes, candidate-independent benchmarks, cost-versus-quality comparisons and minimal-custom control remain sound. But the Stage 0 *comparison target* (scripted fictional case + single 12-lead ECG, optional/no AI and no progression) is not representative of the newly approved product.

The confirmed product is a **diagnosis-only, AI-enhanced automatic patient-generation and medical-evidence platform**. It requires local desktop web UI; automatic publication to an existing-case library; hybrid authored disease/validated physiology/reference/asset generation; constrained AI extrapolation and conversation; time-varying symptoms and measurements; multimorbidity; broad examination and investigation infrastructure; direct viewing of diagnostic artifacts; optional immediate **validated** interpretation; explicit differential and multi-axis grading; SIWC plan-based inference; and no 3D navigable world or V1 treatment.

**New selection principle:** Find the lowest-total-work **portfolio** that can (a) generate many distinct patients safely from reusable models and (b) support a growing investigation/evidence catalog, not merely render one fixed ECG exercise. A single all-in-one repository need not be the winner. No available source has been demonstrated to satisfy the entire combined target.

**Consequence:** Do **not** advance straight to T1/Stage 4 based solely on the three historical T0-eligible candidates. First revise Stage 0 criteria and Stage 2 role coverage, then commission any new T0 checks for newly relevant candidates. Historical T0 remains valid source evidence for its previously recorded scope only.

## 2. Exact v2.2 sections needing revision

| v2.2 area | Retain | Required scope correction | Why it matters |
|---|---|---|---|
| §1.1 Product | Investigation → diagnosis → debrief; no actual patient use | Freeze automated patient synthesis, evolving time, multimorbidity, broad results, SIWC/local UI, no treatment/3D | An ECG quiz is no longer the target product |
| §1.2 Clinical truth | Single authority, clinical clock, information boundary, audited events | Distinguish **generation-time AI extrapolation** from runtime authorized expression; add generation-version/provenance, time-dependent observations and validated interpretations | Original no-invention rule must not accidentally forbid the newly approved generator |
| §2 Evaluation units | Repo vs capability vs route, adapters | Add disease-model engine, case generator, reference/validation pipeline, imaging evidence matcher, case catalog, quality feedback and SIWC adapter as explicit roles | These are now first-class selection units |
| §3 Evidence/gates | A–D levels, rights/technical/clinical/privacy dimensions | Add generated-patient consistency, artifact-match fidelity and reference-interpretation validity as independent dimensions | A working UI does not prove clinically coherent generation |
| §4 Stage budgets | Small staged funnel and stopping rules | Reallocate shortlist/test slots by **critical role**; don't force a full game as a contender if it requires retaining 3D or treatment | Avoid false comparison and premature elimination |
| §5 Stage 0 | Candidate-independent quality floor, fictional benchmark | Replace **provisional** ECG-only baseline with frozen product spec; add generation/multimorbidity/time/evidence/SIWC benchmark contracts | Mandatory before a meaningful portfolio decision |
| §6 Inventory | Preserve 112-item provenance and corrections | Retag generation/physiology/AI interpretation/clinical data candidates; retain other candidate IDs | Cheap desk refresh, no destructive inventory rewrite |
| §7 Stage 2 | Per-capability adaptation cost and cheapest falsifier | Reassess conditional statuses; remove 3D as a benefit; measure automated-case reuse and broad modality cost | Older D-grade effort guesses apply only to the obsolete one-ECG slice |
| §8 Stage 3 T0 | Minimum permission/supply-chain/network screen; pinned refs | T0-new candidates need the same process; SIWC auth surface must be independently screened | Prior T0 does not screen newly promoted capabilities |
| §9 Stage 4 | Reproducible isolated checks and negatives | Add dynamic physiology, generation consistency, case-library lifecycle, source-backed interpretation, missing-evidence policy | Candidate behavior has not yet been run |
| §10 Stage 5 | Compare complete routes and custom control | Use a **generator + investigation** vertical slice, with at least two distinct patients and an interacting-condition probe | Tests end-state extensibility instead of a single authored case |
| §11–14 Adoption gates | Rights/security/privacy/clinical/educational/operational checks | Include private/noncommercial use mode, actual model/data rights, local SIWC entitlement and no conventional API billing | Noncommercial status does not establish reuse rights or SIWC admission |
| §15–17 Records and references | ADR, provenance, SBOM, corrections | Add explicit product-spec link, supersession ledger and refreshed role shortlist | Auditable design change with no overwritten history |

**Do not rewrite the byte-for-byte frozen v2.2 source input.** Publish a separate approved v2.3 replacement process document or attach this versioned addendum to the working research directory. Do not erase or relabel old experiment observations.

## 3. Stage 0 — new candidate-independent acceptance target

### 3.1 Frozen requirement gates

A complete candidate *portfolio* (not each standalone module) must eventually be able to:

1. **Generate** a playable patient from authored disease model(s), references, physiology and AI, preserving which fields are grounded versus generated.
2. **Create distinct variations** from the same disease model without copy-pasting an individual manual case.
3. **Include another active condition**, with an explicitly checked impact on at least one finding or on the differential.
4. **Persist, reopen and replay** the same generated clinical truth and evidence mapping; separate case definition from playthrough logs.
5. **Automatically publish** the generated playable case to the local case selector/library and solicit a post-completion player review.
6. **Evolve clinical time** without treatment, including at least one medically constrained change in symptoms or released observation.
7. **Allow natural-language history and NPC dialogue** via the user's authorized SIWC connection without disclosing hidden diagnosis or unreleased results.
8. **Order at least two different diagnostic investigation classes** and inspect an actual clinically meaningful artifact where available. Support later addition of many modalities with bounded adapter effort.
9. **Handle unavailable evidence honestly:** original evidence -> clinically compatible evidence -> structured reference-backed report for imaging, with provenance and no unsupported image synthesis.
10. **Deliver an optional validated reference interpretation** of a released investigation immediately on player request, with correct uncertainty.
11. **Accept ranked differential, leading diagnosis and optional reasoning**, then produce separate process/accuracy/interpretation/efficiency feedback.
12. **Operate as a local desktop web application**, with no 3D game world and no treatment gameplay, using SIWC plan authorization rather than separately billed API credentials.

These requirements describe the **portfolio target**. A desk/research prototype can implement a smaller safe subset if it explicitly labels missing requirements, but selection estimates must include the cost and risk of reaching the target.

### 3.2 Proposed reproducible test cases (not yet qualified clinical cases)

**GEN-A — variant-generation test:** Choose a relatively well understood authored disease model and generate at least two distinct patients using different stable seeds/demographics/severities. Check symptom probabilities, fixed underlying diagnosis, consistent vitals and labs, provenance, and identical reopening. The disease and values must be chosen and medically reviewed before this is a pass/fail clinical acceptance test.

**GEN-B — interacting-condition test:** Generate a patient with a primary disease plus one specified comorbidity; assert that relevant physiology and investigation results reflect both without erasing or inventing observations. Record unsupported combinations as limitations, not false positives.

**EVOLVE-C — clinical-time test:** At two simulated time points without treatment, repeat one examination or measurement that should change; check consistency with model expectations and case log ordering.

**DIAG-D — multimodal diagnostic loop:** Interview NPC, perform exam, request lab and 12-lead ECG (or another independently justified modality), directly inspect released evidence, request AI reference interpretation, submit ranked differential/leading diagnosis, and receive multidimensional feedback. A second probe must test a radiology asset match or structured-report fallback.

**LIB-E — preservation/feedback test:** Confirm each generated playable case automatically appears in the local selector, can be reopened into new independent playthroughs, preserves its evidence and diagnostic key, and asks for a post-case review; show feedback/quality status without contaminating clinical truth.

**SIWC-F — authorization test:** Verify eligibility for the *actual private locally hosted app*, per-user consent, secure token storage, approved model access, plan-limited streaming inference and loss-of-permission behavior without any conventional API-key fallback. Test a user cancellation or inability to authorize.

**LEGACY-ECG-01:** Retain the existing `BENCH-ECG-SKELETON-01` as a focused calibrated ECG/viewer/answer-isolation fixture. It is **not** sufficient as sole architecture benchmark. No benchmark is clinically validated merely by being listed here.

### 3.3 Proposed staged delivery order (not additional product limits)

1. Prove patient-generation data contract and evidence reproducibility in a local experiment.
2. Prove one time-dependent clinical mechanism and compatible laboratory observation.
3. Prove player interaction, instrument/order UI, SIWC reference interpretation and grading.
4. Prove second modality and one interacting disease; measure marginal addition cost.
5. Broaden disease/investigation catalog systematically with quality/provenance gates.

## 4. Stage 1/2: candidates to reconsider by capability

This table is a **research-priority hypothesis**, not a new scored shortlist, eligibility decision or claim that these repositories actually work together. Candidate identities/roles are inherited from canonical v1.1 and current local selection cards. Where rights are unknown, source reuse is not authorized.

| Role | Candidate / ID | New priority | Reassessment and cheapest falsifying question |
|---|---|---|---|
| Authoritative encounter foundation | **Open Sim Lab (GH-45)** | **Keep, reassess** | Can its scenario/state engine be adapted to automatically generated cases and diagnosis-only play without inheriting treatment-centric assumptions or copying 256 hand-authored scenarios? Does it expose a realistically reusable seam? Historical T0 source screen remains valid. |
| Large encounter foundation | **GTAgentClinic (GH-54)** | **Downgrade as full-game foundation** | Its 3D ED is explicitly out of scope. Is the order/EHR/case runtime cleanly separable from the 3D shell at lower total effort than SimEHR + a small core? Treat as conditional **non-3D subsystem** study rather than adopting the whole game by default. Historical T0 valid; no need to rerun before desk rejection. |
| Patient/state core | **Small custom core** | **Elevate as route comparator** | What is the smallest reliable case/model/provenance/event schema needed to glue independently selected generators and viewers? Must measure total lifetime maintenance and clinical validation, not only first coding effort. |
| Dynamic physiology | **Kitware Pulse (GL-01)** | **Promote for source screen** | Even without treatment, can it reliably model untreated time progression and the relevant clinical observables? Pin, review domains/units/validation and bridge cost; do not presume universal disease coverage. Previous “only if treatment” condition is superseded. |
| Dynamic physiology alternative | **BioGears (GH-56)** | **Consider as alternative** | Same disease/time slice, comparable output fidelity and effort against Pulse; inspect maintenance, licensing and API constraints. No new T0 passed. |
| Browser vitals/signal runtime | **Patient Monitor Engine (GH-01)** | **Promote** | Can it render synchronized signals from an externally authoritative patient clock and accept changing state from a disease model, without creating competing clinical truth? |
| Automatic synthetic chart generation | **Synthea (supplemental S1)** | **Promote as generator/data component** | Does it supply credible demographic/history/comorbidity/chart templates that can be converted into the game without being mistaken for interactive disease physiology? Recheck relevant code, output and license separately. |
| AI case blueprint | **AetioMed (GH-62)** | **Promote as reference; hold code for license** | Is structured outline-first generation medically consistent and reproducible? Current canonical reports no confirmed root reuse grant. Do not import code until rights verified; independent design ideas may inform tests. |
| LLM-generated dynamic tool results | **DiagGym (GH-60)** | **Research-only / rights check** | Can its result-generation methods provide bounded proposals and evaluation metrics without giving an LLM autonomous authority over objective findings? Canonical notes atypical CC BY-SA-style grant; avoid premature adoption. |
| Case/reference corpora | **MedCaseReasoning, clinical reference and artifact datasets** | **Research/provenance support** | Can individual texts/images be used for private education and stored case assets under source-specific agreements? Distinguish source-grounding from reusable case/code permission. |
| Patient AI/dialogue | **Virtual Standardized Patient (GH-44)** | **Promote** | Can the case be fed externally with role-limited facts, selective disclosure, and SIWC rather than hardwiring Ollama/OpenAI-key assumptions? Check case-material licenses separately. |
| Patient dialogue and behavior | **PatientsWithPersonality (GH-58)** | **Promote for behavioral layer study** | Can a query-conditioned disclosure/persona system be adapted so patient uncertainty is realistic but objective truth is stable? This candidate was not part of the original Stage 2 active 11; it merits desk triage. |
| Bounded case-state tools | **SimuPatient (GH-66)** | **Promote for code-pattern/adapter review** | Can its tool authorization and case knowledge controls generalize to arbitrary auto-generated cases and time-varying findings without shipping an entire Streamlit app? |
| EHR/orders/results | **SimEHR (GH-61)** | **Promote** | Can `loadCase`/actions/audit accept a dynamically generated patient, evolving result timeline, varied test catalog and local web embedding without exposing hidden answers? |
| ECG artifact | **12-Lead Generator (GH-04)** | **Keep as module; reduce platform importance** | Test calibrated rendering against a game-controlled trace; pinned static app includes answer/explanation material client-side, so direct blind UI reuse is **not** a trusted answer boundary. The historical T0 warning remains. |
| Scientific signal preparation | **NeuroKit (GH-73), WFDB Python (GH-74)** | **Promote conditionally** | Need repeatable waveform generation / cleared recording import at scale. Do not confuse signal synthesis or parsing with clinically validated disease-specific morphology. |
| Radiology viewer | **OHIF (GH-26) / Cornerstone3D** | **Promote** | Can generated case IDs release an authorized DICOM study with no answer leakage, using locally available rights-cleared imagery and little reimplementation? Compare full OHIF vs lean Cornerstone viewer. |
| Echo evidence/workstation | **EchoSim (GH-55)** | **Promote for modality evaluation** | Does a non-game 3D heart renderer produce medically credible, externally controllable study content from case conditions? Simulated anatomy/rendering is not navigable 3D gameplay, but requires validation. |
| Case/image provenance | **Synthea, permitted ECG/EEG/image sources and converters** | **Broaden carefully** | Are clinically matched assets available under usable rights, and can provenance and study-matching constraints be automated? |
| Restricted broad reference | **Rohy Simulator (GH-53)** | **Reference/rights hold** | Attractive scope, but the canonical record warns current source restrictions and mixed historical rights. Noncommercial purpose alone does not authorize integration; seek explicit grant or isolate proved older first-party MIT files. |

**No new empirical ranking.** Priority is a reason to review, not a pass. Existing pins and dates must be refreshed before new source screening. Re-prioritization does not change Stage 2 evidence grade or the completed T0 status of the three checked candidates.

## 5. Revised portfolio hypotheses

Compare **complete routes to the same revised selection slice**:

### Route A — Small authoritative generation/case core + high-value modules

Custom clinical case schema, model registry, consistent time/evidence orchestration, local case library and security boundary; reused physiology engines where credible, AI dialogue conventions, EHR/workstation modules, imaging viewer, signal components, and SIWC adapter. **Possible best-fit hypothesis**, because no game-specific 3D environment and no treatment subsystem are needed. High validation/integration work remains; do not call it selected.

### Route B — Adapt Open Sim Lab's scenario engine and attach generation and investigation modules

Use its dynamic scenario/debrief structures only if external auto-generated disease cases, controlled physiology, independent SIWC and broad orders can be integrated without invasive rewrites. Estimate effort to remove/unbundle treatment assumptions, link external evidence and satisfy original-source licenses.

### Route C — Adapt independently embeddable non-3D functions from another foundation

For example, extract EHR and event subsystems from GTAgentClinic if a source-level seam exists and doing so beats SimEHR + custom core. The full 3D game is not a product route. If extraction has no credible seam, downgrade to reference-only without requiring expensive runtime experiments.

### Control D — Small purpose-built minimal slice

A minimal implementation without an adopted foundation, *still reusing suitable clinical viewers/physics assets*, to measure whether foundation adoption truly saves work. Do not game the baseline by excluding reference-provenance, SIWC authorization, medical validation, dynamic generation or operational costs.

**Comparison axes:** initial integration, incremental disease and investigation addition, fidelity validation burden, rate of inconsistent patients, authority/security boundaries, local performance, SIWC dependence, source and asset rights, maintainability, player value, case review/reproducibility, and uncertainty. Effort figures remain hypotheses until measured; compare ranges, not invented hours.

## 6. Revised T0/T1/T2 gates

### T0 before execution — retain v2.2 process

For newly promoted candidates, inspect pinned upstream identity, exact rights/asset conditions, package installation hooks and scripts, outbound endpoints, permissions, secrets/default credentials, local data writing and role-specific interfaces. Record what source was inspected and what remains unknown. **Do not clone, install or run a candidate merely because it is now high-priority.**

### T1 isolated capability checks — additional requirements

- **Generator:** multiple stable seeds, model-conditioned variability, medically grounded on-demand extrapolation through the same validation gate, clinical contradiction tests, repeat-request stability, replay and version/provenance.
- **Physiology:** disease domain, numerical time step, drift, stability, causality, output units, multimorbidity and references (without therapies).
- **AI/LLM:** role-limited input, prompt-injection resistance, no answer leakage, hallucinated findings rejected; compare dialog realism separately from clinical truth.
- **Investigation system:** broad order registry; timed results; credible output or explicit unavailable; asset matching quality; artifact provenance.
- **Viewers:** correct calibration/units, rendering, study controls, local embedding, no future findings/answer leak, accessibility.
- **SIWC:** actual Plus/Pro authorization, response model support, secure token management, per-user plan usage, cancellation and exhaustion without fallback API billing.
- **Library/feedback:** auto-registration, reopen, versioning, separate playthroughs, review request and flagging.

### T2 before adoption — keep existing gates, extend documentation

Resource-by-resource code/assets/weights/data clearance for private educational use, ability to modify/embed where needed, reproducible builds/security, approved model inputs, documented clinical reviewer and limits, provenance of generated derivative assets, supported release mode, ongoing maintenance and SIWC terms compliance.

Clinical appearance, model complexity, user ratings and paper claims must not be substituted for demonstrated clinical-output validity.

## 7. Important blockers and unresolved decisions

| ID | Status | Needed to proceed responsibly |
|---|---|---|
| AUTH-01 | **Open / high-impact** | Verify the actual private local application is eligible for SIWC plan usage. Current public docs explicitly support open-source partners and selected private clients. **Private, free and never sold** does not itself prove eligibility. If necessary, resolve source-release approach or private access approval; never switch to conventional API billing without user authorization. |
| MED-01 | **Open / high-impact** | Define qualified review and acceptance standards for authored diseases, interactions, time-evolving physiology and generated reference interpretations. |
| TEST-01 | **Open** | Approve revised, clinically sourced and runnable GEN-A/B, EVOLVE-C, DIAG-D, LIB-E, SIWC-F benchmark contracts and permitted environments. |
| GEN-01 | **Open** | Define how unsupported disease/test combinations are represented, and minimum checks to qualify a generated case as `playable` before automatic library entry. No manual approval gate required by product. |
| LIC-01 | **Open** | Review actual terms for selected code, weights and evidence assets, including locally stored clinical studies; not-for-sale does not waive copyrights and data agreements. |
| UX-01 | **Open** | Choose target learner knowledge, input modes (text/voice), accessibility floor and whether the case library will ever synchronize beyond a local install. |

These are engineering/feasibility gaps, **not permission to reverse any frozen product decision**.

## 8. Concrete next actions and acceptance for the revised selection process

1. **Publish/freeze Product Vision and Requirements v1.0** as a new immutable product-input document. Explicitly mark old Stage 0 assumptions superseded, but leave historical files intact.
2. **Create an approved Stage 0 replacement** that links each quality criterion to the requirement IDs and contains clinically sourced, candidate-independent generation/time/investigation benchmarks. Preserve ECG skeleton as module fixture.
3. **Update the normalized inventory's role labels additively** for generators, physiology, patient dialogue, EHR, SIWC and evidence assets. Do not re-audit 112 repositories wholesale.
4. **Re-run Stage 2 desk triage from the new scope**, including the conditional candidates above. Record retained, promoted, downgraded, rights-held and reference-only candidates with reasons; do not treat desk ratings as tests.
5. **Conduct T0 only for newly relevant candidates chosen after re-triage.** Reuse existing three T0 source records, refresh pins if the eventual test target differs, and add explicit role-specific T1 contracts.
6. **Validate SIWC feasibility early** with a tiny local app/spike (after authorization); it is a hard product dependency. Do not assume normal API-key billing as fallback.
7. **Run isolated T1 checks** only after a separately approved execution scope and safety environment. Keep exact repo pins, commands, screenshots/traces, failure types, clinical references and limits.
8. **Compare portfolio routes** using common auto-generated patient and multidiagnostic vertical slice; measure not only first-case work but marginal effort for the next disease and next modality.
9. **Document a single ADR** selecting a portfolio only if it meets the credible quality floor, rights, security, local SIWC and maintenance constraints. Hold otherwise.

### What is expressly NOT approved by this reassessment

- No adoption of Open Sim Lab, Pulse, BioGears, SIWC SDK, SimEHR, OHIF or any other codebase.
- No claims that a physiology engine supports all diseases, that an AI can clinically validate itself, or that image generators can produce faithful personalized MRIs.
- No running third-party candidate code or medical-case validation experiments.
- No rewriting frozen v2.2 or the canonical inventory source snapshots, and no deleting/uncommitted-change cleanup.
- No reclassification of historical T0 source evidence as newly measured runtime evidence.

## 9. Read-only source audit and provenance

Actual repo reviewed on **Marcus_Computer**: `D:\projects\Medical-Diagnostics-Game-Prototype`, branch `docs/resolve-repository-review-findings`, latest observed commit `764074a1520973a990539000f17cdb1a0ff8d2d1`. The pre-existing working tree includes modifications to Stage 2 triage, evidence/reproducibility, experiment register, README, plus an untracked T0 record. **Those modifications were preserved; no repository files were changed as part of creating this exported reassessment.**

- Frozen process: `research/source-inputs/medical_diagnostics_repository_selection_plan_2026-11-20_v2.2.md`.
- Frozen inventory: `research/source-inputs/medical_diagnostics_game_canonical_repositories_and_research_2026-11-19_v1.1.md`.
- Stage 0 provisional assumptions: `research/repository-selection/00-requirements.md`.
- Existing Stage 2 candidate cards: `research/repository-selection/02-stage2-triage.md`.
- Source T0 results: `research/repository-selection/05-stage3-t0.md`.
- Stage/experiment record: `research/repository-selection/README.md`, `04-experiment-register.md`.
- No `AGENTS.md` was found at the repository root in the reviewed listing/read attempt; the T0 report likewise records none in the repository.

**SIWC official primary sources checked 20 November 2026:**
- https://developers.openai.com/siwc/quickstart
- https://developers.openai.com/siwc/token-sharing-open-source
- https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations
- https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions
- https://openai.com/policies/sign-in-with-chatgpt-terms/

The source-backed status above refers to the original selection research and official documentation. Repository priority changes and test prescriptions are *new analytical recommendations*, not independently measured engineering results.
