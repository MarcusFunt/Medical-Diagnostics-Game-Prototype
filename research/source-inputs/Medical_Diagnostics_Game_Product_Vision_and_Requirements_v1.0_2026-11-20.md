# Medical Diagnostics Game — Product Vision and Requirements Specification

**Version:** 1.0 — product decisions frozen  
**Date:** 20 November 2026 (Europe/Copenhagen)  
**Authority:** Explicit product decisions recorded in the project conversation on 20 November 2026.  
**Status:** **Approved product direction**, not a claim that implementation or clinical validation has occurred.  
**Supersedes:** Conflicting provisional product assumptions in `research/repository-selection/00-requirements.md`, the product-scope examples in repository-selection plan v2.2, and earlier canonical research descriptions of treatment as part of the target product. The existing source inventories, observations, test evidence, and selection methodology are **not** invalidated by this document.

## 1. Executive product definition

The Medical Diagnostics Game is a **private, noncommercial, diagnosis-only educational simulation**. It creates medically coherent, replayable virtual patients across the broadest *credible and supported* range of diseases, using a hybrid of **authored disease models, validated physiological simulation, medical reference material, clinically relevant evidence assets, and AI-based generation and interaction**.

The player works in a **desktop-first, locally hosted clinical web workspace**. They interview patients and other characters, conduct clinical examinations, order diagnostic investigations, read and interpret the resulting measurements, scans and waveforms, construct a ranked differential diagnosis, submit a leading diagnosis, and receive multidimensional feedback. **There is no navigable 3D game environment.**

AI is a substantial component of the generator and runtime: it helps synthesize patient variations, perform medically bounded extrapolation, present natural dialogue and NPC behavior, and deliver **optional, validated reference interpretations and explanations**. The underlying medical truth, time evolution, case release rules and answer key remain under explicit application authority rather than becoming mutable through unrestricted conversation.

The game can create a fresh patient or open a previously generated one. Once a patient is generated into a playable case, it is **automatically added to the case library**, without waiting for human review or a player rating. After completion the game asks the player for a review. Case reviews and automated validation findings are retained as quality signals, not prepublication approvals.

The initial runtime uses **Sign in with ChatGPT (SIWC)** and an eligible **Plus or Pro ChatGPT plan for authorized AI requests**, with **no conventional separately billed API-key workflow**. The clinical workspace runs locally; AI inference may require an Internet connection and OpenAI endpoints. SIWC compatibility, terms, model support, consent, and usage limits must be verified before depending on this path.

**The game will be used privately for education and will never be sold.** This constrains intended use; it does not mean all third-party code, copyrighted images, research datasets, or model weights are free for unrestricted use.

## 2. Requirement interpretation and change control

- **`CONFIRMED`** means explicitly decided by the user in this project conversation.
- **`DESIGN INVARIANT`** is a technical condition needed to make a confirmed requirement coherent; it is not a newly claimed user decision.
- **`PROPOSED`** is a recommended first-slice threshold or implementation detail; not frozen until approved.
- **`OPEN`** identifies a material matter not yet decided or technically verified.

Change a confirmed requirement only by a new explicit product decision. Keep this version immutable for traceability; publish a new version when changes are approved. Preserve the original v2.2 repository-selection plan and historical evidence separately.

## 3. Scope and non-goals

### 3.1 In scope — confirmed

1. **Diagnosis only:** the central challenge is clinical investigation, differential diagnosis and diagnostic conclusion, not treatment planning, prescribing or patient management.
2. **Dynamic progression:** disease state, symptoms, signs and diagnostic results may evolve over **one authoritative clinical time axis**, even if no treatment exists.
3. **Broad credible coverage:** maximize the number and diversity of *medically supported* disease models, coexisting conditions and investigations; coverage expands modularly rather than through a hard-coded short list.
4. **Hybrid case synthesis:** authored disease models + validated physiology + medical references + appropriate evidence assets + AI-driven patient generation and enrichment.
5. **Multiple diagnoses:** support comorbidities, incidental findings, competing causes, and interactions among diseases. Early simulation may bound the number/complexity of simultaneously modeled conditions.
6. **New and existing cases:** generate a new patient on demand; save the patient so their evidence and medical state can be reproduced; select earlier cases from the case library.
7. **Automatic library entry:** every successfully generated playable patient enters the library automatically. Automated checks may detect and flag errors; player review is **not** required before publication.
8. **Player feedback:** request a case review when an encounter is finished. Store quality flags and comments separately from medical truth.
9. **Natural language and NPCs:** AI handles patient conversation, expression, behavior, interpretation and explanation, plus medically constrained extrapolation.
10. **Meaningful investigation:** allow players to order and inspect a wide range of appropriate tests, imaging, physiological signals and other examinations; minimize routine instrument setup.
11. **Authentic investigation experience:** where an image or waveform is available, the player inspects actual evidence, not merely a textual claim.
12. **Immediate optional expert interpretation:** as soon as an investigation result is available, players can request an AI explanation that delivers its **validated reference interpretation**; do not deliberately introduce interpretive mistakes.
13. **Diagnosis and feedback:** accept a ranked differential, a leading diagnosis and an optional narrative explanation; evaluate distinct dimensions of the reasoning process rather than relying only on one opaque score.
14. **Local-first:** a desktop-first locally run application containing a clinical web interface; no 3D gameplay.
15. **SIWC:** eligible Plus/Pro ChatGPT-plan usage with no conventional API-key billing.
16. **Intended purpose:** private educational use, noncommercial and never sold.

### 3.2 Deliberately outside V1 and probably V2

- **Treatment gameplay:** no required administration of drugs, procedures, life support, prescribing decisions, treatment effectiveness, or player-controlled interventions.
- **Navigable 3D hospital/ward:** no first-person movement or 3D game scene. DICOM 3D reconstruction and internal geometry used by an imaging simulation are *not* 3D gameplay and may still be appropriate.
- **Real-patient diagnosis, medical decision support or professional clinical deployment.**

Medication **history** is part of clinical diagnosis. The workspace may have an extensible medication/order schema for future use, but this is not authorization to implement drug administration or treatment simulation in V1.

### 3.3 Open or deferred, not silently assumed

- Target learner level, curriculum, tutorial difficulty and language localization.
- Whether voice conversation is needed, or text chat is sufficient.
- Whether the local case library is shared among local user profiles only, or eventually synchronized between devices/users. **V1 requires local automatic case-library entry; remote synchronization is not a confirmed V1 requirement.**
- Release of source code to others. **Private and noncommercial does not imply open-source distribution.** This matters for SIWC eligibility.
- Whether users can edit/author disease models directly.
- Offline operation during loss of Internet: local data/viewing remains possible by design, but SIWC-dependent generation/dialogue may be unavailable; an offline LLM fallback is not authorized by the confirmed billing choice.
- Specific desktop OS, minimum hardware, clinical reviewer, quality standards, UI accessibility threshold and numeric content targets.

## 4. Functional requirements (frozen or invariant)

| ID | Level | Requirement and observable behavior |
|---|---|---|
| PGEN-01 | CONFIRMED | From the case selector, the player can choose **Generate new patient** or browse/load previously generated playable patients. |
| PGEN-02 | CONFIRMED | Generator combines randomized disease parameters, physiology simulation, medical reference information, evidence assets, and AI. A generated patient is not merely a random symptom list or an unrestricted chatbot prompt. |
| PGEN-03 | CONFIRMED | The patient has a preserved medical state and reproducible clinical findings across saved/reopened encounters. |
| PGEN-04 | CONFIRMED | A generated playable case is **immediately registered in the case library**, with no prepublication player review. |
| PGEN-05 | CONFIRMED | At case end, the game prompts for a player review; review participation may be optional, but the prompt must appear. |
| PGEN-06 | DESIGN INVARIANT | Record case ID, immutable version, random seed(s), disease-model versions, simulator versions, AI/model and reference identifiers, evidence mapping, and generation/verification status. |
| PGEN-07 | DESIGN INVARIANT | Each playthrough has its own event log and diagnosis result, separate from the reusable patient definition. Player actions must not silently mutate the stored baseline patient for future players. |
| DIS-01 | CONFIRMED | Allow multiple concurrent diagnoses, including relevant comorbidities, incidental findings and interacting conditions. |
| DIS-02 | CONFIRMED | Disease catalog and supported investigations are extensible toward the broadest credible coverage; do not define success as a permanently fixed tiny list. |
| DIS-03 | CONFIRMED | Author disease models are central input to generation; AI can extrapolate symptoms, histories and additional medical details within grounded constraints. |
| DIS-04 | DESIGN INVARIANT | An AI-proposed *objective* finding, whether generated before play or on demand, becomes patient truth only after schema checks, source/evidence mapping, physiological compatibility, time consistency and appropriate validation. If unsupported, keep it out of authoritative observations. Persist accepted on-demand findings for consistent repeated requests and replay. |
| TIME-01 | CONFIRMED | Patients naturally progress over simulated clinical time without player treatment. Symptoms, measurements and investigations can vary with observation/acquisition time. |
| TIME-02 | DESIGN INVARIANT | A single clinical clock governs disease evolution, test order/acquisition/release and repeated observations; pausing an ECG or scan viewer must not alter clinical time. |
| AI-01 | CONFIRMED | AI supplies natural conversations, patient/NPC behavior, interpretation, explanation and constrained extrapolation. |
| AI-02 | DESIGN INVARIANT | Keep patient-facing dialogue within the patient's accessible facts and behavior model. It may be imprecise as human *recollection* but must not change canonical medical truth. |
| AI-03 | CONFIRMED | On user request, AI gives the validated reference interpretation and explanation for a released test result, immediately after that result is available. No deliberate report-reading mistakes. |
| AI-04 | DESIGN INVARIANT | AI-assisted interpretation is a visible, logged aid and cannot secretly rewrite underlying evidence. Explanations distinguish direct observations, interpretation, and uncertainty. |
| INV-01 | CONFIRMED | The goal is a broad, open-ended catalog of meaningful clinical investigations, including uncommon tests when supportable. |
| INV-02 | CONFIRMED | Players directly inspect available ECGs, waveforms, imaging studies and other diagnostic artifacts; report-only mode is a fallback, not the default substitute for available evidence. |
| INV-03 | CONFIRMED | When a suitable image is needed, choose in order: (1) an original image/study for the generated case, (2) a medically compatible rights-cleared clinical study, (3) a structured radiology report. Generative imagery must have verifiable relevant findings before use as diagnostic evidence. |
| INV-04 | CONFIRMED | Minimize instrument configuration; concentrate effort on order selection, relevant examination, measurement and interpretation rather than detailed machine controls. |
| INV-05 | DESIGN INVARIANT | Every investigation has a canonical status (ordered, acquired, processing, released, viewed or an explicit unavailable/error result) with correct timing, units and provenance. |
| INV-06 | DESIGN INVARIANT | Unsupported tests must not trigger invented normal results. Return a medically honest unsupported/unavailable pathway or a validated alternate form of evidence, and do not secretly make a guess authoritative. |
| UX-01 | CONFIRMED | Desktop-first locally hosted clinical web UI: patient encounter, examination, clinical records, orders, result viewers, differential and debrief. |
| UX-02 | CONFIRMED | No navigable 3D game environment. |
| DX-01 | CONFIRMED | Submit a ranked differential, leading diagnosis and optionally written clinical reasoning. |
| DX-02 | CONFIRMED | Assess diagnostic accuracy, differential quality, test selection, interpretation, unnecessary testing and explanation separately. |
| SEC-01 | DESIGN INVARIANT | Keep hidden ground truth, diagnosis and future/unreleased results out of ordinary player screens, browser payloads and low-trust dialogue contexts. Local-user filesystem inspection is not a guaranteed secrecy boundary. |
| SEC-02 | DESIGN INVARIANT | Patient-generation and adjudication roles can access privileged reference truth as necessary, but player-facing NPC and investigation presentation must use restricted projections. |
| AIINF-01 | CONFIRMED | SIWC with a user's authorized eligible ChatGPT Plus/Pro plan; never silently fall back to conventional API-key billing. |
| AIINF-02 | DESIGN INVARIANT | The local trusted process stores credentials securely and performs authenticated inference; do not expose tokens to browser JavaScript, logs or shared cases. |
| DEP-01 | CONFIRMED | First version runs locally and serves an embedded clinical web UI. |
| USE-01 | CONFIRMED | Intended purpose is private, noncommercial education; game will not be sold. |

## 5. Case-generation and evidence contract

### 5.1 Generation flow (required outcome, proposed internal separation)

1. **Select disease configuration:** one or more authored disease mechanisms, patient background, demographic parameters, initial presentation and compatible comorbidities.
2. **Instantiate physiology:** use validated simulation modules within their documented domains and parameter ranges. Where no credible simulator exists, use bounded authored/reference constraints rather than pretending there is a physiological mechanism.
3. **Generate patient presentation:** AI proposes coherent history, phenotype, NPC behavior/disclosure and variation from the model; reference retrieval supplies grounding.
4. **Resolve consistency:** check causal relationships, symptoms, time course, labs/vitals, coexisting illness interactions and known contraindications; reject or repair incompatible proposed facts before case publication.
5. **Attach diagnostic evidence:** original patient-specific diagnostic assets where supported, otherwise matched licensed evidence, otherwise an appropriate structured report; track what was selected and the limits of match quality.
6. **Create immutable case version:** save truth, permitted disclosures, expected tests, observation functions, release rules, model and evidence provenance, and reference interpretations. Register the playable case automatically in the library.
7. **Run separate playthroughs:** create a fresh session/clock/action history for each player. A repeatable seed and fixed asset mappings enable replay of the same clinical presentation; stochastic NPC language need not be text-identical.
8. **Solicit review:** at completion, request a player rating/feedback, keep feedback separate from patient truth and raise investigation flags for contradictions.

**Key distinction:** AI may propose new candidate details both **during initial generation and on demand during play** where the disease model lacks a requested detail. Either way, an objective result or clinical fact must pass the same reference/physiology/case-consistency checks **before** being committed to authoritative patient state and revealed. Accepted on-demand details are materialized as immutable, versioned events/observations so repeated requests and replay are consistent; proposals that fail validation remain unsupported. Trusted validated models may compute time-dependent results at the relevant time. A free-form dialogue response must never bypass this pipeline or fabricate an objective finding merely to satisfy a player request.

### 5.2 Supported result forms

A test result can be: calibrated numerical observation with unit and ranges; time series/waveform; DICOM/other diagnostic image; cine/echo study; structured validated report; documented unavailable/unsupported/insufficient-quality response. Different modalities need different reference standards.

**Interpretation requirement:** the interpretation service receives a released evidence ID and retrieves the attached validated reference assessment. Its free-form response explains those findings without new objective claims. If a reference interpretation is not available/validated, the service must not present an unverified interpretation as validated; the case-quality record must expose the gap.

### 5.3 Case lifecycle and quality

- `generated` -> consistency/evidence checks -> `playable` -> **automatic library entry** -> `played` -> `review_requested` -> `review_recorded` or `skipped`.
- A later quality flag may mark the case `under_review`, `limited_evidence`, or `retired`; this is a repair/safety mechanism, not a blanket requirement for human approval before entry.
- Store provenance/limitations visibly to the system, without revealing the hidden diagnosis before the end of the playthrough.
- Cases with failed essential coherence checks should not masquerade as successfully generated playable cases; automatic publishing begins once the generator outputs a playable case.

## 6. Product end-state versus release slices

### End-state aspiration — CONFIRMED DIRECTION

A scalable, growing library of medically coherent patients with wide diagnostic and disease coverage; robust dynamic, multi-condition patient state; open-ended inquiry and investigation; inspectable clinical evidence; optional accurate AI explanations; replayable case/score history; continuous improvement via generated-case feedback. **No fixed number of diseases or tests has been approved.** Coverage is bounded by medical evidence, licensing, available simulators and resources.

### V1 scope — CONFIRMED BOUNDARIES

Private local deployment, desktop-first clinical web UI, diagnosis-focused investigation, SIWC-based eligible AI requests, no conventional API-key billing, no navigable 3D world, no treatment gameplay, generation and reuse of playable patients, clinical progression, AI interaction/interpretation and case-library feedback as target capabilities. A reduced initial set of supported diseases and test modalities is acceptable as a phased realization of a broad final catalog, provided the architecture is genuinely extensible.

### Proposed candidate-independent *selection* vertical slice — PROPOSED, NOT FROZEN

Use at least **two distinct generated patients** (different parameterizations of a shared disease model), plus one **comorbidity variation**, across **two investigation types** (e.g. labs and 12-lead ECG). Each can be reopened identically; clinical time changes at least one observation; one investigation contains inspectable evidence; AI conversation and a request for validated interpretation function via an eligible SIWC session; rank differential, finalize diagnosis, debrief and request case review; new cases appear in local catalog automatically. Verify unsupported/missing-image fallback explicitly. These are **test exemplars**, not permanent limits on disease or modality coverage.

Keep the old single-ECG skeleton as a bounded ECG/answer-isolation **component fixture**, not the sole architectural adoption test.

## 7. Quality, safety, licensing and reliability

- **Clinical credibility is per claimed output:** model source, validation context, assumptions, supported parameter ranges, known limitations and evidence precision matter more than visual realism.
- **Clinical reference validation:** a qualified reviewer and test references are still needed; reference retrieval and LLM fluency do not equal clinical sign-off.
- **Rights by resource:** keep separate manifests for source code, assets, images, recordings, case text, research datasets, model weights and generated derivatives. Noncommercial use may make certain licenses compatible, but **no-license** and restrictive terms still bind; local private use and redistribution are different rights questions.
- **Privacy:** prioritize fictional/synthetic patients. Rights-cleared, suitably de-identified clinical evidence requires legitimate source access and documented privacy/data-use scope. Do not pull in credentialed medical records simply because the game is private.
- **Evaluation integrity:** deterministic/grader-backed correctness checks with uncertainty and clinical synonyms; never treat a fluently written LLM grade as independent proof.
- **Infrastructure:** local UI and data are separate from network-accessible SIWC model inference. Sign-in failure, usage exhaustion and temporary loss of access must fail transparently, not make unauthorized calls or invent medical results.
- **Accessibility:** keyboard and units/labels/contrast in waveform and image viewers; numeric/text alternatives where needed; exact target (e.g., WCAG 2.2 AA) remains an engineering decision.

## 8. SIWC constraint and preimplementation blocker

**Confirmed:** The product must use SIWC and eligible Plus/Pro plan usage; conventional API-key billing is excluded.

**Verified public documentation (20 November 2026):** OpenAI distinguishes identity-only sign-in from authorized ChatGPT-plan inference. The documented open-source/local flow uses OAuth credentials for eligible **Responses API** calls, does **not** require a separately billed API key, and is governed by model/feature restrictions, consent and plan usage limits. A local interface is **not an offline inference engine**. The official quickstart states availability for open-source partners and selected private clients. Because the game is private and noncommercial, **it is not yet confirmed whether the particular planned application qualifies without publication of its source or separate private-client access**. This must be verified; do not label SIWC integration as implemented or guaranteed. If unsupported, escalate as a product blocker rather than substituting conventional API-key charges without approval.

Verification checklist: access eligibility; local OAuth callback and PKCE; consent and account/workspace binding; secure local token storage/renewal/revocation; exactly which chat/model capabilities are available; Responses transport limitations; authenticated-account isolation; usage exhaustion behavior; privacy implications of sending fictional cases/reference excerpts; prompt-injection and case-truth authority; compatibility with requested auto-generation workload.

Official sources:
- https://developers.openai.com/siwc/quickstart
- https://developers.openai.com/siwc/token-sharing-open-source
- https://developers.openai.com/siwc/token-sharing-open-source/preview-limitations
- https://developers.openai.com/siwc/token-sharing-open-source/profiles-and-sessions
- https://openai.com/policies/sign-in-with-chatgpt-terms/

## 9. Product decisions frozen vs. matters still open

**Frozen:** diagnosis-only; hybrid disease/physiology/reference/evidence generation; AI-grounded extrapolation/dialogue/NPCs/validated interpretation; multiple conditions; evolving time; broad catalog; actual scan/waveform inspection; minimal instrument configuration; original-study > compatible-study > report imaging fallback; local desktop clinical web interface and no 3D game; new and old cases; automatic case-library entry; end-of-case feedback; ranked differential and independent score dimensions; no V1 treatment; SIWC Plus/Pro instead of standard API billing; private noncommercial never-sold purpose.

**Open engineering decisions:** exact first-playable acceptance case and quality thresholds; stage gates for accepting a generated case as playable; disease ontology and probabilistic coupling method; clinical evaluation/reference standards; supporting modality order; scaling and search of local library; source-release status vis-à-vis SIWC access; OS and packaging; offline behavior; user roles; case-sync architecture; voice, localization and accessibility; benchmarked hardware/performance; long-term maintenance and reviewer capacity.

**No repository is selected or clinically validated by this document.**

## 10. Traceability back to research

Historical inputs inspected (not silently rewritten):
- `research/source-inputs/medical_diagnostics_repository_selection_plan_2026-11-20_v2.2.md` — frozen selection *process*, from which clinical-truth, rights, security and staged-evaluation principles remain useful.
- `research/source-inputs/medical_diagnostics_game_canonical_repositories_and_research_2026-11-19_v1.1.md` — canonical research *inventory*, with historical treatment/3D suggestions now superseded as product scope where conflicting.
- `research/repository-selection/00-requirements.md` — original provisional single-ECG and scripted-dialogue Stage 0 baseline, now superseded for product selection.

All product decisions above derive from explicit conversation; test thresholds and internal decomposition marked `PROPOSED` or `DESIGN INVARIANT` are author recommendations.
