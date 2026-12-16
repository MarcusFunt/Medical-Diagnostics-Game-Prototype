# General medical simulation platform: build versus reuse
Research date: 2026-12-16. Decision support for the platform-first roadmap; not authorization to install or fork every candidate. Source-level findings, not new runtime or clinical validation. November repository research remains historical. Current foundation: Gate A, native Pulse, PME, browser UI and SQLite; retain these.

## 1. Decision matrix
Priority A = next platform work; B = specialist expansion after common contracts; C = later research. License identifiers below are repository metadata as checked on December 16 unless otherwise indicated. Verify the exact selected revision, all third-party dependencies and separate asset/data rights before reuse.

| Priority | Component | Candidate | Reuse decision | Code license |
|---|---|---|---|---|
| A | Encounter state, clock, release, save | Existing Gate A | Refactor in place | Existing project |
| A | Systemic physiology | Pulse | Extend existing pinned adapter and preserve repair | Check pinned upstream notices |
| A | Monitor | [PME](https://github.com/samhv-dev/patient-monitor-engine) | Keep manual host-controlled renderer | MIT |
| A | GUI and sandbox | Existing frontend, Open Sim Lab, SimEHR | Custom shell, extract suitable pure components | See below |
| A | Lab calculation | Pulse assessments | Probe native interface first; bridge only if needed | Pulse terms |
| A | Lab display and catalog | SimEHR and FHIR concepts | Own registry and DTOs; reuse presentation | Apache-2.0 for SimEHR code |
| A | Recorded ECG | [WFDB](https://github.com/MIT-LCP/wfdb-python) | Library | MIT |
| A | Synthetic ECG | [12-Lead Generator](https://github.com/arpitre/12-Lead-Generator) | Narrow fork/extraction | MIT |
| A | Imaging viewer | [Cornerstone3D](https://github.com/cornerstonejs/cornerstone3D) | Library | MIT |
| B | Full imaging workstation | [OHIF](https://github.com/OHIF/Viewers) | Configure, avoid fork | MIT |
| B | Cardiac mechanics, echo, ECG | [EchoSim](https://github.com/peterdoubell/Echosim) | Isolated evaluation; candidate fork | MIT |
| B | EEG/EMG viewer | [Epicurrents](https://github.com/epicurrents/) | Embed modules | Apache-2.0 core, EEG, EMG |
| B | EEG/EMG file import | [pyEDFlib](https://github.com/holgern/pyedflib), [MNE](https://github.com/mne-tools/mne-python) | Libraries | BSD-3-Clause |
| B | Signal processing and test signals | [NeuroKit2](https://github.com/neuropsychology/NeuroKit) | Library | MIT |
| B | Respiratory mechanics | [Respiratory Mechanics Lab](https://github.com/beiser-lab/respiratory-mechanics-lab), Open Sim Lab | Compare; rights gate | First candidate unconfirmed |
| B | Synthetic histories | [Synthea](https://github.com/synthetichealth/synthea) | Offline generator/import | Apache-2.0 |
| B | Specialist physiology models | [Physiolibrary](https://github.com/MarekMatejak/Physiolibrary), Physiome repository, [FMPy](https://github.com/CATIA-Systems/FMPy) | Import model-specific adapters | Model-dependent; Physiolibrary BSD-3-Clause; FMPy metadata NOASSERTION |
| C | Alternative whole-body simulator | [BioGears](https://github.com/BioGearsEngine/core) | Comparator, not duplicate primary engine | Apache-2.0 |
| C | Synthetic X-ray | [DeepDRR](https://github.com/arcadelab/DeepDRR) | Offline research | GPL-3.0 |
| C | CT reconstruction | [ASTRA](https://github.com/astra-toolbox/astra-toolbox) | Offline research | GPL-3.0 |
| C | MR sequence simulation | [MRzero-Core](https://github.com/MRsources/MRzero-Core) | Offline research | AGPL-3.0 |
| C | Detailed cardiac electrophysiology | [openCARP](https://opencarp.org/) | Research, not runtime default | Mixed/per-artifact terms |

Build custom: authoritative state, capability negotiation, player-safe projections, investigation scheduling, data/asset provenance and source binding, sandbox, GUI shell and cross-model coupling. A model or viewer must not take over the clinical clock. A plugin that cannot checkpoint must use an explicit deterministic replay/immutable artifact policy or be marked unsupported.

## 2. Concrete first implementation candidates

### Pulse and PME: extend existing integrations
The recovered Pulse source is at reconstructed commit 6ca01a4205f5c74100b313696044640890f68f85, based on 5e29e5b13710a08cec90874be7d36ecb192ebcda. Existing verified binary identity remains unchanged. See tools/pulse/README.md. Public [engine interface](https://pulse.kitware.com/physeng.html), [CDM tables](https://pulse.kitware.com/_c_d_m_tables.html), and [blood chemistry methodology](https://pulse.kitware.com/_blood_chemistry_methodology.html).

Important NEW finding from local pinned source:
- src/cpp/cdm/PhysiologyEngineThunk.cpp dispatches GetPatientAssessment for arterial blood gas, complete blood count, comprehensive metabolic panel and urinalysis.
- src/cpp/engine/common/system/physiology/BloodChemistryModel.cpp implements CalculateComprehensiveMetabolicPanel and CalculateCompleteBloodCount.
- src/cpp/engine/human_adult/whole_body/controller/Controller.cpp implements the assessment interface.
- The current game's PyPulse adapter exposes only four measurements. The current Python binding's assessment accessibility was not established.
- The eHeartRhythm enum in src/schema/pulse/cdm/bind/Physiology.proto has sinus variants, PEA, asystole, coarse/fine VF and pulseless/stable/unstable VT, but not AF. A synthetic AF waveform does not cause corresponding mechanical effects in Pulse.

First probe data-request channels and assessment binding, then supported patient profiles/conditions. Inspect actual calculated fields and limitations; do not assume the names of panels imply full clinical validity. Use acquisition-time snapshots, contextual reference ranges, units, and delayed release. If Python cannot access assessments, evaluate a small C++ bridge or equivalent explicit data requests, preserving existing checkpoint semantics.

Keep PME pin aa79eb072654b4e0db2a38939a933803729e373d. Expand targets only after verifying the corresponding measurements. PME is illustrative monitor rendering, not the diagnostic ECG source. Never allow an independent simulation clock to advance the patient.

### Clinical GUI: mine Open Sim Lab and SimEHR
[Open Sim Lab pinned tree](https://github.com/clay-good/opensimlab/tree/771a8424344379a6699247f270efad3dccff2d0d), MIT. December source tree inspected; current site describes a broad set of interactive scenarios. [Validation report](https://opensimlab.com/validation) distinguishes evidence and teaching constructions. Relevant actual source:
- src/modules/anesthesia/ui/Cockpit.tsx, MonitorRegion.tsx, ActionCockpit.tsx
- src/platform/ui/monitor.tsx, src/routes/SandboxRoute.tsx
- src/modules/anesthesia/sandbox/physiology-sandbox.ts and physiology/respiratory.ts
- src/platform/kernel/compartments.ts (deterministic mammillary PK solver, not a universal biological model)
- src/modules/anesthesia/waveforms/

The sandbox source distinguishes inputs supported by published benchmarks from teaching calibrations. Adopt that distinction. Extract pure functions or presentation elements only with their licenses/notices and tests. Do not copy the entire treatment/scenario engine or replace Gate A. Treatment gameplay remains deferred.

[SimEHR pinned tree](https://github.com/HealthRex/SimEHR/tree/6272542c7c6d8b066e7a6262276a951d1ef60d59), Apache-2.0 code, separate LICENSE-DATA. Candidate source paths:
- components/activities/ResultsReview.tsx, Orders.tsx, Flowsheets.tsx, ChartReview.tsx, PatientSummary.tsx, ClinicalNotes.tsx, CRLabReport.tsx
- lib/resultsTree.ts, lib/projections.ts, lib/types.ts

The inspected ResultsReview component has projection-derived result grouping, trend and detail controls, and reference range logic. It is currently coupled to the SimEHR store. Extract only a small presentation module if disentangling it is cheaper than building our own; do not import its store, diagnoses or case data. A custom clinical shell with incremental React/TypeScript + Vite is a proposal, not a settled requirement. Keep existing API and regression behaviors.

### Laboratory: build registry, not a parallel physiology model
Pulse first, documented case-sourced values and Synthea synthetic longitudinal records second; unsupported tests remain unavailable. [FHIR Observation](https://hl7.org/fhir/R4/observation.html) and DiagnosticReport concepts, LOINC and UCUM mappings provide interchange conventions. Use a smaller internal contract: stable result and panel identifiers, method, specimen, collection/release time, value, units, reference interval with patient context, uncertainty, source and quality. Separate measured and model-truth quantities. No arbitrary random numbers drawn from reference ranges as a general medical model.

Synthea is a longitudinal data generator, not a live physiological simulator. Import selected FHIR/CSV histories offline, preserving synthetic provenance. General pathology-specific labs, assay uncertainty, cultures and microbiology remain gaps. [resusio/simlab](https://github.com/resusio/simlab) is archived and license not established; reference only. Rohy is also reference only pending rights clearance; November review found restrictions.

### ECG: first narrow source fork
[12-Lead Generator pinned tree](https://github.com/arpitre/12-Lead-Generator/tree/0db754d5a30e826d7662d1ba76961e088a315a91), MIT. Source inspection of assets/js/generator.js confirms seeded RNG, vector morphology, beat scheduling, per-lead projection, 500 Hz and 10-second strip defaults.
Extract rhythm.js, morphology.js, leads.js, generator.js; evaluate render.js and calipers.js separately. Replace window.EKG globals with a host-controlled typed interface. Keep catalog.js, explain.js, interpret.js and hidden rhythm labels out of the player bundle. Use developer-only preset selection and a closed player artifact contract.

Use WFDB Python for recorded waveforms and a shared physical-unit array/metadata schema for both recorded and generated signals. [PTB-XL 1.0.3](https://physionet.org/content/ptb-xl/1.0.3/) is a recorded 12-lead source; obey dataset rights, attribution and provenance. Do not present an unrelated trace as a source patient's original ECG. Test sample rate, 12 lead definitions, 25 mm/s and 10 mm/mV display calibration, measurement tools, reproducible seed and annotation isolation. A procedural morphology is not tissue electrophysiology; compare selected patterns to reference recordings before clinical claims.


## 3. Specialist components and data production

### EchoSim: the strongest new specialist-fork candidate
[Exact source tree](https://github.com/peterdoubell/Echosim/tree/e237e101e8940d5b765a8d5eb939de00b274e8c6). MIT. Source inspection found:
- js/cardiac-model.js couples landmark/signed-distance anatomy, valves, bulk-flow field and lumped circulation to the echo renderer and 3D heart.
- js/electrophysiology.js uses a moving vectorcardiogram, inverse Dower lead projections, beat scheduling including AF, morphology modifiers and mechanical timing.
- js/anatomy.js, hemodynamics.js, echo.js, views.js, measure.js, playback-clock.js, scenarios.js.
- docs/VALIDATION.md, docs/VALIDATION_RESULTS.md, BENCHMARKS.md. These are upstream evidence, not independent validation by this project.

Try the whole upstream program in an isolated engineering workspace, then extract a minimal host-controlled model/rendering API. Compare with 12-Lead Generator for waveform breadth, repeatability and coupling effort. If EchoSim performs adequately, use it for echo and compatible electrical/mechanical outputs, not as a second independent systemic circulation. Do not assign both engines ownership of blood pressure, cardiac output or time. Initially use separate engineering fixtures; couple only after measurable agreement and documented state-variable ownership.

Gate: repeatable beat/time basis, signal units, 12-lead identities, B-mode/Doppler measurement behavior, independent benchmark reproduction and explicit restoration/replay semantics. Check all asset rights. Its own internally coupled ECG and echo do not prove coupling to Pulse.

### Neurophysiology
[Epicurrents documentation](https://docs.epicurrents.io/), [core](https://github.com/epicurrents/core), [EEG](https://github.com/epicurrents/eeg-module), [EMG](https://github.com/epicurrents/emg-module). Modular web viewer with montage, signal annotation and study import. Core/EEG/EMG repository metadata reports Apache-2.0. Evaluate embedding its Vue-based viewer in an isolated workspace rather than rewriting the whole game in Vue. pyEDFlib handles EDF/BDF file I/O; MNE supplies scientific signal handling and simulation capabilities; NeuroKit2 supplies processing and useful test signals. None alone generates general diagnosis-consistent EEG or EMG. Use documented recorded fixtures first, then selected validated procedural or mechanistic signals. [CHB-MIT](https://physionet.org/content/chbmit/1.0.0/) is a recorded EEG dataset candidate; check terms and preserve actual population/record context.
Gate: channel labels, montage, microvolt calibration, sample rate, event timing, artifact handling, independent release and patient/record binding.

### Respiratory
[Respiratory Mechanics Lab](https://github.com/beiser-lab/respiratory-mechanics-lab/tree/777aa3ffbbefd6e01caca41ab4010f9a6ad7a16f) has browser pulmonary mechanics teaching tools. Repository metadata describes PFTs as planned; confirm source/demo correspondence and licensing before copying any code. Open Sim Lab's gas-exchange module is a second bounded comparator, not a generic pulmonary-function model. Test available Pulse respiratory measurements first. Establish flow-volume and volume-time artifact schema; derive FEV1/FVC from the same trace; record effort and quality. Separate gas exchange, lung mechanics, ventilatory pattern and the acquisition maneuver rather than fabricating a diagnostic curve from a disease name.

### Radiology
[Cornerstone3D](https://github.com/cornerstonejs/cornerstone3D) is the preferred embedded image/volume/toolkit route. [OHIF documentation](https://docs.ohif.org/) describes a complete workstation using Cornerstone3D. Evaluate configured OHIF as an alternate full workstation if assembling a custom viewer costs more. No need for two viewers in production. A local study service with DICOMweb is possible; [OHIF data sources](https://docs.ohif.org/configuration/datasources/dicom-web/) and Orthanc are useful references. Review Orthanc and plugin licenses. Use pydicom and pixel decoders for offline ingestion. Do not expose the whole archive or hidden annotations to players. A viewer does not generate diagnostic imaging.

Imaging data production is a distinct research pipeline. DeepDRR creates X-ray projections from volumetric inputs; ASTRA provides tomography/reconstruction operators; MRzero simulates MRI acquisition/reconstruction. They require appropriate anatomical inputs and model assumptions, and cannot create arbitrary pathology from nothing. Defer native/GPU/Windows compatibility and license evaluation to isolated tests; copyleft obligations are not automatically avoided by separate processes. Start with phantom fixtures and rights-cleared recorded scans, then investigate procedural anatomy and model-supported pathologies.
Gate: patient/study/series identity, pixel calibration, orientation, window/level, measurements, released-only access, rights and de-identification including burned-in text and private fields. Use independently documented phantom benchmarks for generated images.

### Extension to organ-specific mathematical models
[Physiome Model Repository](https://physiomeproject.org/data-repositories/physiome-model-repository) and [Physiolibrary](https://www.physiolibrary.org/) provide reusable models and physiological modeling components. Evaluate OpenCOR/CellML tools and FMPy (FMI 1/2/3). Runtime compatibility with this project is untested. Start with an independently documented renal, endocrine or respiratory model, not an entire replacement whole-body simulator. Pin equations, parameters, initial conditions, units, source and per-model terms. Check whether each model supports save/restore or deterministic replay and whether its external inputs allow safe host-controlled stepping. FMI is a transport/interoperability standard, not automatic physiological coupling. Vet FMUs as native executable artifacts. openCARP is a much heavier electrophysiology research route; review [its licensing](https://opencarp.org/download/license) before use, as not all artifacts have permissive terms. It is not a general hemodynamic simulator.

### Alternatives not selected
[Vitalis](https://github.com/pafolol/vitalis/tree/fd1c317b3ece47fa308ada147c6eaa7e409016d6) has interesting multi-organ model files, a simulation engine, snapshot support, instructor controls, ECG and diagnostic panels. No clear root license was identified: reference only. BioGears offers a whole-body comparator but replacing an already verified repaired Pulse integration has a high cost. Existing researched full games and EHR systems are useful for interface comparison, not for authority replacement. Learned examination generators such as DiagGym are later research; do not make AI output authoritative clinical truth.

## 4. Implementation packages and acceptance

A. Freeze versioned common interfaces: patient profile, simulation state, observation, artifact, investigation definition, capability manifest, model adapter, provenance, access level and failure status. Define clock, units, variable ownership, checkpoint/replay, seed, data source, acquisition vs release and migration semantics. Keep existing Gate A tests.

B. In parallel, build the clinical shell and developer sandbox using fixed interchangeable data. Establish a component gallery: patient dashboard, interview/exam, order queue, laboratory panels/trends, 12-lead ECG, imaging, respiratory, neurophysiology, reasoning. Pure UI components accept public projections; private sandbox state remains separate. Select React/TypeScript/Vite only after small migration proof, not a full rewrite.

C. Expand Pulse and PME; inspect assessment accessibility before any native code changes. Verify new data requests, supported profiles, artifact hashes, units, model limits and restorable state. Use standalone engineering fixtures. Preserve patched source and tested binary until fresh replacement passes verification.

D. Implement artifact loading, retention, provenance and release. WFDB and synthetic ECG extraction share one waveform format. Add pyEDFlib/Epicurrents and Cornerstone3D. Introduce lab registry and Pulse assessment adapter; support unavailable results. Do not require a clinical case to exercise any workspace.

E. Isolated specialist candidates: EchoSim, respiratory mechanics, one reusable CellML/Modelica model, offline radiology production. Record exact source pin and license, build commands, resource cost, control interface, model support, limitations, independent reference, input/output units, deterministic behavior, failure and restoration policy. Only promote useful components after evidence. Avoid gratuitous long-lived forks.

F. Cross-modality engineering gate: exercise systemic physiology, labs, ECG, respiratory, neurophysiology, imaging independently; test shared fixtures only when output dependencies are compatible. Reject stale or mismatched patient/revision data, time drift, hidden answers, unsupported results and conflicting model owners. Verify saved-state restoration, repeatability, performance, accessible UI and dependency setup on Marcus-Computer. Document unsupported domains rather than invent results.

G. Generalized AI authoring/dialogue and source-backed playable cases come later. AI proposes facts, not authoritative observations. The case registry and validated engines supply actual data. Clinical review precedes educational accuracy claims.

## 5. Evidence and limits
Evidence checked December 16: public docs, GitHub metadata, tree inventories and selected source files at the explicit pins above, and the recovered local Pulse source. All exact pins are study targets, not a claim that the latest revision is safe or optimal. Library versions not yet pinned for installation. No new candidate installation, execution, benchmark, clinical validation or full transitive/asset license audit was undertaken. Prior verification of 104 checks refers to the reconciled baseline, not to this roadmap. This document proposes adoption order; it does not authorize implementation or replace the historical source inputs.
