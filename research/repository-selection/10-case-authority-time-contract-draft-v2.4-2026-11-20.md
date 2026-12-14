# Case authority and clinical time contract — proposal v2.4

**Date:** 20 November 2026 (Europe/Copenhagen)  
**Status:** Proposed architecture contract for review; **not yet fixed or clinically reviewed**. No candidate runtime test is authorized by this draft.  
**Authority:** Approved product invariants in [Stage 0](00-requirements.md) and [Product Vision and Requirements v1.0](../source-inputs/Medical_Diagnostics_Game_Product_Vision_and_Requirements_v1.0_2026-11-20.md).

## Decision this proposal addresses

Candidate components must share one canonical patient truth, one clinical clock, and one order/result release boundary. Candidate adapters, dialogue models, chart views, and generated records must not create competing patient states or reveal the hidden answer.

## Proposed contract

### 1. Canonical authority

The game-owned **Case Authority** is the only writer of canonical patient state. It owns:

- an immutable, versioned `CaseVersion`, including diagnoses, condition model versions, initial state, seed, evidence assets, source provenance, and validated references;
- a private case-truth projection that contains the answer key and unreleased results;
- a separate `Playthrough` with its own initial state, event sequence, clock, orders, committed observations, disclosures, and score;
- append-only, validated observations and explicit case-quality limitations.

Successful generated cases enter the local library automatically after required generation and consistency checks. A replay starts a fresh playthrough from the same immutable case version; it does not reuse mutable state or another playthrough's event history.

### 2. One replayable clinical clock

Each playthrough has one monotonic integer `elapsedMinute`, initialized to zero. The game does not use wall-clock time for disease progression or test turnaround. Only the Case Authority advances the clinical clock, from an explicit action duration or a scheduled disease-model step. Durations are data on the applicable action or investigation definition; this proposal does not assign clinical minute values.

Every state transition and observation records its effective clinical time. The authority rejects backward time, invalid cross-playthrough events, and results dated before their collection or release time. Condition models evaluate the same patient's state at the same clock value, so symptoms, physiology, and investigations cannot advance on separate timelines.

### 3. Order and result release

An `InvestigationDefinition` declares supported modality, units/calibration where applicable, collection and processing durations, required model/reference versions, and result form. An order creates a pending order event. A result is eligible for release only when:

1. its order belongs to the active playthrough;
2. its collection and processing conditions are complete at the playthrough's clinical time;
3. its output has passed the applicable model, unit, and case-consistency checks; and
4. the result is committed as an immutable observation with provenance and a validated reference interpretation or an explicit limitation.

Before release, the learner-facing projection returns `pending`. Unsupported, unavailable, low-quality, or unvalidated results remain explicit statuses; they are not replaced with invented values. A separate, rights-cleared compatible study or structured report may be used only when the case's declared evidence policy allows it and the substitution is recorded.

### 4. Dialogue, AI, and generated facts

Patient dialogue and interpretation receive only a permitted-facts projection for that playthrough. The hidden diagnosis, future results, and unrequested canonical facts are excluded from prompts and browser payloads. AI may produce natural-language dialogue, propose bounded case details, or explain a released observation. It cannot directly write canonical state, create an order result, change the clock, or choose what to disclose.

Any objective fact proposed during generation or play follows the same validation path: authorized source/model output → consistency and reference checks → immutable committed fact/observation → policy-controlled release. Rejected proposals stay unsupported. Interpretation receives a released observation ID and its attached validated reference assessment; it may explain that assessment but cannot add new objective findings.

For project inference, the SIWC adapter must request **GPT-6 Luna (`gpt-6-luna`)** only. This model choice does not grant medical authority to model output.

### 5. Candidate adapter boundaries

| Component | Permitted role under this contract | Prohibited authority |
|---|---|---|
| Synthea | Generate seed/versioned initial patient-record input for case construction. | Advance the live clock, release a game investigation, or own hidden game truth. |
| Pulse | Compute candidate physiology outputs for a declared state/time step within an identified validation domain. | Commit outputs directly or claim clinical validity outside that domain. |
| SimEHR | Display the learner-facing projection of one playthrough and its released observations. | Receive the full case answer key, own result timing, or mutate canonical patient state. |
| SimuPatient / other dialogue model | Produce dialogue and bounded proposals from permitted facts using the required SIWC model adapter. | Read unrestricted canonical state or mutate state without Case Authority validation. |
| Virtual Standardized Patient / PatientsWithPersonality | Inform dialogue/disclosure design after separate rights and boundary review. | Supply game truth or unreviewed bundled patient cases. |

All adapters return typed candidate outputs with source/model version, input case/playthrough version, simulation time, units, and provenance. Case Authority decides whether an output is valid, committed, and releasable.

## Minimal interface sketch

These are authority boundaries, not a required language or implementation:

```text
CaseAuthority.createPlayableCase(generationRequest) -> CaseVersionId | qualityFailure
CaseAuthority.startPlaythrough(CaseVersionId) -> PlaythroughId
CaseAuthority.advanceTime(PlaythroughId, durationMinutes, causeEventId) -> elapsedMinute
InvestigationService.order(PlaythroughId, investigationId) -> OrderId
ResultService.getStatus(PlaythroughId, OrderId) -> pending | releasedObservation | explicitFailure
PatientDialogue.respond(PlaythroughId, permittedFacts, playerText, model="gpt-6-luna") -> utterance + optional proposals
CaseAuthority.commitValidatedProposal(PlaythroughId, proposal, validationRecord) -> ObservationId | unsupported
CaseAuthority.getLearnerProjection(PlaythroughId) -> permitted facts + released observations
```

## Gate checks before candidate runtime testing

This contract is ready to be fixed only after the owner and a clinical reviewer settle the remaining benchmark-specific values and review points:

- which authored or validated model owns the first comparison case's disease progression;
- which player actions advance the clock and how per-investigation durations are sourced;
- the reference standards, units, tolerances, and validation procedure for the selected outputs;
- the permitted-fact policy for patient dialogue and case-specific on-demand proposals;
- exactly which result statuses and evidence substitutions are acceptable for the initial slice.

These unresolved values are deliberately not invented here. Once reviewed and fixed, the plan still requires selecting the smallest decision-changing test set and explicit authorization before any candidate is cloned, installed, built, or run. **This proposal itself performs no candidate test.**
