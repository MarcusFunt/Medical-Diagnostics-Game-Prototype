# General medical simulation platform — current development overview

Updated 2026-12-16. User direction: build the reusable environment and the data production machinery first; do not make a single clinical case the next milestone. This supersedes earlier first-medical-case-first sequencing, not the historical research records or the established transaction invariants.

## Goal and boundaries

Build a local-first medical simulation development platform for multiple specialties. A diagnostic game is one application of the platform. Eventually support source-backed fictionalized/de-identified cases, natural-language interviewing, examination, monitoring, laboratory results, ECG, pulmonary function, imaging, ultrasound, neurophysiology and evidence-based diagnosis/debrief. Case creation is later work.

Use documented evidence where suitable and explicitly bounded computational models or procedural signals where appropriate. Never treat a realistic rendering or fluent AI answer as proof of biological validity.

Keep diagnosis-only gameplay, local deployment and ordinary-player answer isolation unless the user changes those constraints. No clinical decision support, real patient care, clinical certification, treatment gameplay, public case-sharing or 3D hospital is added by this roadmap. A developer sandbox may vary supported model parameters without introducing treatment as a player feature.

## Baseline and authority

The reconciled main at 45b852013d24e6637306d88e5c71f848d192d2fd (tag v0.1.0-reconciled) has a working browser/Node/Python/SQLite fixture, Gate A, native Pulse checkpoints, PME display and 104 passing local regression checks at reconciliation. This is historical evidence, not a new verification. Keep Fixture-A as a regression fixture; do not revive the legacy Python player server.

Gate A owns the clinical clock, command ordering, revisions, accepted patient state, investigation acquisition/release, disclosures, persistence and scoring. A model calculates candidate outputs; the authority commits or rejects them. A renderer owns viewport/playback only. No plugin independently advances clinical time, changes a measurement, exposes unreleased evidence or decides the answer.

## Workspaces

| Workspace | First engineering behavior |
|---|---|
| Patient overview | Demographics, committed vital signs, bedside monitor, history/trend and clinical timeline |
| Interview/examination | Dialogue, exam request interface and fact ledger; deterministic test double until general AI is ready |
| Investigation worklist | Searchable catalog, orders, collection timestamps, processing, pending/failed/unavailable/released states |
| Laboratory | Panels, units, specimen/method, contextual reference intervals, longitudinal trends, result details |
| ECG | Calibrated 12-lead and rhythm-strip viewer; recorded and procedural input, calipers, zoom, accessible alternative |
| Respiratory | Flow-volume and volume-time traces, spirometry measurements with quality flags |
| Imaging | Released study/series, slice stack, window/level, zoom and measurements |
| Echocardiography | Selected views, cine, Doppler, measurements; supported synthetic or recorded inputs |
| Neurophysiology | EEG/EMG traces, channel labels, montage, time scale, event markers and recording quality |
| Reasoning | Notes, differential and evidence links; diagnosis submission/debrief retained as fixture behavior |
| Developer sandbox | Explicit model/profile selection, parameter schema, pause/advance, compare snapshots, export, logs and capability inspector |

Build a coherent shell, shared navigation/design tokens, accessible keyboard and responsive layout. Prototype layouts with interchangeable fixtures, not a single cardiology case. Use a developer-only route and database/session boundary for private model state. Do not send hidden labels, source annotations, unsupported values or privileged controls to the ordinary player.

UI framework choice is a proposal: incremental React/TypeScript + Vite migration of the existing frontend behind the current API, preserving test behavior. Keep Node/Python/SQLite initially. Avoid a full rewrite or duplicating the authority.

## Shared contracts to implement

These are proposed interfaces, not existing code or approved medical schemas.

- PatientProfile: demographics, baseline parameters, context, stable ID, provenance.
- SimulationState: patient ID, revision, clinical time, model versions, owned variables, parameter dependencies, checkpoints and deterministic seed.
- CapabilityManifest: engine/version, supported input and output definitions, domains, required units, ranges, stepping, checkpoint support, resource needs and validation scope.
- Observation: stable ID, patient ID, revision, observed/acquired time, released time, code (local or LOINC where mapped), unit (UCUM where mapped), value and quality, source, uncertainty, limitations and evidence reference. Distinguish model truth from measured observation. Reference intervals are contextual; missing is not zero.
- Artifact: modality, format, media/array metadata, sample rate/time base, channels, calibration, checksum, asset source/rights, acquisition time and release permissions.
- InvestigationDefinition: identifier, required inputs, collection/processing schedule, output schema, producer capability and failure policy.
- Engine adapter: initialize, propose advance, read supported signals, propose acquisition, checkpoint/restore when supported, report diagnostics.
- Provenance: simulated, procedural, recorded, authored or AI-assisted; exact version, inputs/seed, source citation, transformations, data license, validation status.
- Player projection and separate developer projection: closed allowlists, no accidental answer disclosure. Preserve Gate A idempotency, revision checks and replay semantics.

Use one owner for each state variable in an accepted configuration. For example, Pulse may own systemic hemodynamics while a separate electrical engine owns a beat schedule. Do not run two full-body circulations as independent authoritative producers of the same blood pressure. Where a coupling has not been validated, keep outputs disconnected, label them as independent engineering outputs or mark unavailable. A generated ECG, echo and monitor should share a compatible rhythm/time basis before a clinical claim. Use explicit mapping and rate conversion; do not require a fixed step for every engine. Advanced coupling is a separate engineering problem, not an automatic benefit of FMI.

## Development packages and gates

**P0 — preserve baseline and design contracts.** Keep test suites, database backups and source pins; document authoritative variable ownership, units, capability negotiation, unsupported outputs, role separation and migration rules. Agree on a small versioned API; start with existing Gate A behavior rather than replacing it.

**P1 — GUI shell and sandbox, parallel with P0/P2.** Establish navigation and workspaces, fixture data adapters, testable state controls, session save/reopen, error/empty/pending states, screen-reader/keyboard support and a component gallery. No clinical case required.

**P2 — systematic simulation adapter.** Generalize Pulse beyond the four current monitor signals: inspect supported data requests, conditions and assessments in the pinned source; test restorable profiles, explicit actions, measurements and failure states. Extend PME manual mapping only for verified outputs. Add capability probes and native build reproducibility. Begin independent laboratory assessment tests here.

**P3 — investigation and data adapters.** Implement a shared waveform artifact and viewer contract, then WFDB, the narrow 12-Lead Generator extraction and EEG/EMG readers. Develop lab catalog and panels; test respiratory model; evaluate EchoSim in an isolated sandbox; integrate imaging via Cornerstone3D or configured OHIF. Every producer can run without a playable case and every viewer can consume fixed fixtures without a live engine.

**P4 — specialist engines and evidence library.** Evaluate reusable Modelica/CellML models, FMI and specialist cardio/respiratory/neuro/organ models, starting with independently documented benchmarks. Build asset import, license/provenance checks, local storage and a capability matrix. Imaging synthesis is offline research, not a GUI requirement. No need to solve every disease or develop a complete digital twin before the platform is useful.

**P5 — cross-modality engineering acceptance.** At least one successful independent fixture for systemic physiology, labs, ECG, respiratory, neurophysiology and imaging; one shared fixture may exercise multiple compatible outputs without being a playable clinical case. Verify order/release and clocks, source timestamps, units, bounds, reproducibility, checkpoint restoration or explicit unavailability, mismatched patient/revision rejection, unsupported capabilities, access isolation and no hidden answer disclosure. Record performance, footprint and reproducibility on Windows. A failed physics/clinical comparison blocks that capability, not unrelated development.

**P6 — generalized AI and case authoring only after the platform interfaces work.** Case-authoring AI may prepare candidates from appropriate sources, but the authority validates and publishes them. Runtime dialogue receives only authorized facts. No AI fabrication of unsupported investigations or arbitrary changes to physiological state.

**P7 — source-backed playable cases and clinical review.** Select documented cases that fit verified capabilities. Attach rights-cleared evidence, distinguish original observations from derived simulation/extrapolation, perform consistency checks and review before claiming educational medical accuracy. The existing AF draft remains unpublished.

## Reuse policy

Use a normal upstream dependency if its public API is adequate. Maintain a small adapter and exact pins. Fork or extract only when a necessary host-controlled boundary, bug repair or missing feature cannot be achieved through public APIs. Keep patch series and license notices, test against upstream and avoid copying whole game frameworks or EHR systems wholesale. Do not copy source lacking clear rights; code, data, annotations, weights and artwork licenses are separate.

See [component reuse research](../research/platform-components/2026-12-16-build-vs-reuse.md) for priorities and feasibility gates. Existing November research remains historical. This update authorizes documentation and research, not installation or implementation of new candidates.
