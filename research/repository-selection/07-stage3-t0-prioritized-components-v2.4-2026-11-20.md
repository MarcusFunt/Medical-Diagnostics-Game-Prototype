# Stage 3 T0 — prioritized source-level screenings (v2.4)

**Date:** 20 November 2026 (Europe/Copenhagen)  
**Status:** Source-only T0 completed for six prioritized candidates. No candidate was cloned, installed, built, executed, or benchmarked. No component is selected.  
**Authority:** Frozen [product requirements v1.0](../source-inputs/Medical_Diagnostics_Game_Product_Vision_and_Requirements_v1.0_2026-11-20.md), active [Stage 0](00-requirements.md), frozen [selection process v2.2](../source-inputs/medical_diagnostics_repository_selection_plan_2026-11-20_v2.2.md), and [Stage 2 re-triage v2.3](02-stage2-retriage-v2.3-2026-11-20.md).

## Scope and method

This screen addresses the newly prioritized synthetic-patient, physiology, EHR, and AI-patient roles. “AI-patient components” is interpreted to cover the three named primary-pool candidates: SimuPatient, Virtual Standardized Patient, and PatientsWithPersonality. The checked refs were resolved with read-only `git ls-remote --symref`; pinned GitHub/GitLab trees and selected pinned source, license, README, configuration, and manifest files were read through HTTP. No source tree was cloned or saved into the workspace. No build, dependency install, candidate application, model, case simulation, or runtime test was executed.

The checks cover repository identity and pin, obvious code/case/data rights, package/build entry points, selected external calls and credential configuration, local services/data, role fit, and a later decision-changing seam. This is not a complete dependency SBOM, asset-by-asset rights review, vulnerability audit, or clinical validation. Upstream README statements remain maintainer claims; source inspection does not establish runtime behavior.

## Pin register

| Candidate | Resolved ref and immutable pin | T0 role disposition |
|---|---|---|
| Synthea | `master@bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc` ([commit](https://github.com/synthetichealth/synthea/commit/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc)) | Conditional T1 candidate as a batch-generated source of synthetic longitudinal chart inputs; not a live game clock or test-result authority. |
| Kitware Pulse | `stable@5e29e5b13710a08cec90874be7d36ecb192ebcda` ([commit](https://gitlab.kitware.com/physiology/engine/-/commit/5e29e5b13710a08cec90874be7d36ecb192ebcda)) | Conditional T1 candidate for a native physiology adapter; build and model-validation conditions remain substantial. |
| SimEHR | `main@f6358d8a547620421c291f299cfe5d6d2fb8333b` ([commit](https://github.com/HealthRex/SimEHR/commit/f6358d8a547620421c291f299cfe5d6d2fb8333b)) | UI challenger only; do not use its browser-side case bundle or `window.SimEHR` as hidden game truth. |
| SimuPatient | `main@e2f0312488b50785f5a57ae4489b231f4e69b495` ([commit](https://github.com/Chelsea-19/Simu_Patient/commit/e2f0312488b50785f5a57ae4489b231f4e69b495)) | Conditional dialogue/case-control challenger after dependency and provider-boundary work; management/safety workflow is outside the frozen game scope. |
| Virtual Standardized Patient | `main@b1ed2b9be30d039a4ecf117f230e829bc4fb944e` ([commit](https://github.com/igembitsky/virtual-standardized-patient/commit/b1ed2b9be30d039a4ecf117f230e829bc4fb944e)) | Dialogue reference/challenger only; answer isolation and replacement of local Ollama with the required SIWC boundary are unresolved. |
| PatientsWithPersonality | `main@b24ee15ed38d32cab7c77f613578ed68e58aa527` ([commit](https://github.com/mo374z/PatientsWithPersonality/commit/b24ee15ed38d32cab7c77f613578ed68e58aa527)) | Reference-only research algorithm for controlled disclosure/personality; do not reuse its patient narratives as game cases. |

## Findings

### Synthea — synthetic patient/record authoring

**Inspected:** [README](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/README.md), [LICENSE](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/LICENSE), [`Generator.java`](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/src/main/java/org/mitre/synthea/engine/Generator.java), [`Person.java`](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/src/main/java/org/mitre/synthea/world/agents/Person.java), [`PatientExporter.java`](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/src/main/java/org/mitre/synthea/export/PatientExporter.java), [`build.gradle`](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/build.gradle), and [`gradle-wrapper.properties`](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/gradle/wrapper/gradle-wrapper.properties).

- The root grant is Apache-2.0. The bundled `lib/sbscl` library has its own LGPL-3 license file; that binary and its notices need separate dependency review before reuse. Individual generated module/resource provenance and clinical suitability were not audited.
- `Generator` exposes population and clinician seeds and runs generic disease modules to produce patient histories. The README documents FHIR, CSV and other exports. This is a strong input-generation seam for initial/reusable records, but its batch longitudinal record is not shown as an interactive, minute-scale disease model or authority for on-demand tests.
- The Gradle wrapper points to a remote Gradle distribution; `build.gradle` resolves dependencies from Maven Central and a Sonatype snapshot repository. No hook or download was executed. A later isolated build needs a reviewed dependency/network plan.
- No application credential, privileged service, or real-patient input requirement was identified in the inspected generator paths. The synthetic-data claim is upstream documentation, not a clinical-quality finding.

**T0 outcome:** Conditional T1 candidate for seed-controlled generation and a native→game-case adapter. Keep Pulse or a small custom patient-state core responsible for interactive progression and validated findings unless later evidence supports a different boundary.

### Kitware Pulse — whole-body dynamic physiology

**Inspected:** [README](https://gitlab.kitware.com/physiology/engine/-/blob/5e29e5b13710a08cec90874be7d36ecb192ebcda/ReadMe.md), [LICENSE](https://gitlab.kitware.com/physiology/engine/-/blob/5e29e5b13710a08cec90874be7d36ecb192ebcda/LICENSE), [`CMakeLists.txt`](https://gitlab.kitware.com/physiology/engine/-/blob/5e29e5b13710a08cec90874be7d36ecb192ebcda/CMakeLists.txt), [`cmake/external/CMakeLists.txt`](https://gitlab.kitware.com/physiology/engine/-/blob/5e29e5b13710a08cec90874be7d36ecb192ebcda/cmake/external/CMakeLists.txt), [`PhysiologyEngine.h`](https://gitlab.kitware.com/physiology/engine/-/blob/5e29e5b13710a08cec90874be7d36ecb192ebcda/src/cpp/cdm/PhysiologyEngine.h), [`SEPatientConfiguration.h`](https://gitlab.kitware.com/physiology/engine/-/blob/5e29e5b13710a08cec90874be7d36ecb192ebcda/src/cpp/cdm/engine/SEPatientConfiguration.h), and [`PulseScenario.cpp`](https://gitlab.kitware.com/physiology/engine/-/blob/5e29e5b13710a08cec90874be7d36ecb192ebcda/src/cpp/engine/PulseScenario.cpp).

- Root code declares Apache-2.0. The repository includes model data and validation scenarios; this screen did not clear the provenance or use terms of every data file, baseline, or optional dataset.
- The public API exposes patient/condition initialization, data-request tracking, simulation time and `AdvanceModelTime`. This is the clearest source-level fit for an evolving physiology backend, but no disease, multimorbidity, unit, numerical, or product-specific validation claim was verified here.
- The README describes the `stable` branch as fully validated/tested; treat that as an upstream claim pending an intended-use review. Its CMake superbuild downloads external projects. `Pulse_DOWNLOAD_BASELINES` defaults off, and additional study datasets are controlled by CMake flags. Do not enable those datasets or run the superbuild without a separately reviewed, isolated dependency plan.
- The code is native C++ with generated bindings and a significant build surface. No credentials or web service were found in the selected engine API files; a native binary and game adapter remain custom work.

**T0 outcome:** Conditional T1 candidate, highest priority for the physiology role, subject to CMake dependency screening and a narrow, clinically specified initial-condition/time-step/output contract. Do not treat branch labeling as independent clinical validation.

### SimEHR — browser chart and orders workspace

**Inspected:** [README](https://github.com/HealthRex/SimEHR/blob/f6358d8a547620421c291f299cfe5d6d2fb8333b/README.md), [code LICENSE](https://github.com/HealthRex/SimEHR/blob/f6358d8a547620421c291f299cfe5d6d2fb8333b/LICENSE), [data LICENSE](https://github.com/HealthRex/SimEHR/blob/f6358d8a547620421c291f299cfe5d6d2fb8333b/LICENSE-DATA), [`package.json`](https://github.com/HealthRex/SimEHR/blob/f6358d8a547620421c291f299cfe5d6d2fb8333b/package.json), [`package-lock.json`](https://github.com/HealthRex/SimEHR/blob/f6358d8a547620421c291f299cfe5d6d2fb8333b/package-lock.json), [`lib/agentApi.ts`](https://github.com/HealthRex/SimEHR/blob/f6358d8a547620421c291f299cfe5d6d2fb8333b/lib/agentApi.ts), [`lib/store.ts`](https://github.com/HealthRex/SimEHR/blob/f6358d8a547620421c291f299cfe5d6d2fb8333b/lib/store.ts), [`Orders.tsx`](https://github.com/HealthRex/SimEHR/blob/f6358d8a547620421c291f299cfe5d6d2fb8333b/components/activities/Orders.tsx), and [`public/cases/SCHEMA.md`](https://github.com/HealthRex/SimEHR/blob/f6358d8a547620421c291f299cfe5d6d2fb8333b/public/cases/SCHEMA.md).

- Code is Apache-2.0; the shipped synthetic case, demo task, recorded sessions and project page are CC BY 4.0 under `LICENSE-DATA`. Keep attribution with reused content.
- The upstream UI is a Next.js local development app. It provides `window.SimEHR` methods for loading a case, inspecting state/audit, resetting, and placing/signing orders. Case JSON is in `public/cases` and fetched by the browser. The inspected `getState` snapshot includes `caseData`; case problems/diagnoses and history are therefore present in the browser-side integration surface. This fails the intended hidden-answer boundary if reused as game authority without an adapter that withholds truth.
- The order catalog is a component-local static catalog, while result screens project existing chart observations. No source-level path was found in the inspected files that turns a newly placed order into a clinically grounded, time-released result. It is a UI shell, not the game’s investigation authority or clinical clock.
- The manifest has no application `preinstall`/`install`/`postinstall` script. The lockfile marks optional `fsevents` packages as install-script-bearing; they were not executed. The app advertises local development on port 8766. The static demo data is synthetic per upstream documentation.

**T0 outcome:** UI-only challenger. Deprioritize as a complete EHR/case foundation. A later UI-only check would need a synthetic case, no answer authority in browser payloads, a shared-case adapter, and reviewed package installation.

### SimuPatient — structured AI-patient and case-tool pattern

**Inspected:** [README](https://github.com/Chelsea-19/Simu_Patient/blob/e2f0312488b50785f5a57ae4489b231f4e69b495/README.md), [LICENSE](https://github.com/Chelsea-19/Simu_Patient/blob/e2f0312488b50785f5a57ae4489b231f4e69b495/LICENSE), [`.env.example`](https://github.com/Chelsea-19/Simu_Patient/blob/e2f0312488b50785f5a57ae4489b231f4e69b495/.env.example), [`app/core/config.py`](https://github.com/Chelsea-19/Simu_Patient/blob/e2f0312488b50785f5a57ae4489b231f4e69b495/app/core/config.py), [`app/providers/factory.py`](https://github.com/Chelsea-19/Simu_Patient/blob/e2f0312488b50785f5a57ae4489b231f4e69b495/app/providers/factory.py), [`clinical_skill_router.py`](https://github.com/Chelsea-19/Simu_Patient/blob/e2f0312488b50785f5a57ae4489b231f4e69b495/app/services/clinical_skill_router.py), [`disclosure_service.py`](https://github.com/Chelsea-19/Simu_Patient/blob/e2f0312488b50785f5a57ae4489b231f4e69b495/app/services/disclosure_service.py), [`encounter_state_machine.py`](https://github.com/Chelsea-19/Simu_Patient/blob/e2f0312488b50785f5a57ae4489b231f4e69b495/app/services/encounter_state_machine.py), and [`case_template_file.py`](https://github.com/Chelsea-19/Simu_Patient/blob/e2f0312488b50785f5a57ae4489b231f4e69b495/app/schemas/case_template_file.py).

- Root code declares MIT. The README describes authored synthetic educational cases and says real patient records are not included; individual clinical accuracy remains unverified.
- YAML templates and deterministic tool services separate case facts and investigation findings from free-form model output. The disclosure path combines model state suggestions with a deterministic revealed-item check. This is a useful authority pattern, not proof that all fact exposure paths are secure.
- The app is Streamlit and SQLite-oriented. Its configured providers are mock, Gemini, and Ollama; no SIWC provider or Responses adapter is present. The `.env.example` has blank provider-key placeholders, no default credential. Gemini calls are external and key-based; Ollama defaults to loopback. The mock provider is the default in the source configuration.
- The encounter flow includes a management plan and safety supervision, outside the diagnosis-only target. `requirements.txt` and the README’s app dependency expectations need reconciliation before a future isolated install; no install was attempted.

**T0 outcome:** Conditional dialogue/case-tool challenger, not a ready-made product foundation. Any later check must use fictional cases, avoid management gameplay, reconcile declared dependencies, and replace the provider with the approved SIWC boundary before claims about required AI fit.

### Virtual Standardized Patient — local patient dialogue reference

**Inspected:** [README](https://github.com/igembitsky/virtual-standardized-patient/blob/b1ed2b9be30d039a4ecf117f230e829bc4fb944e/README.md), [code LICENSE](https://github.com/igembitsky/virtual-standardized-patient/blob/b1ed2b9be30d039a4ecf117f230e829bc4fb944e/LICENSE), [case license note](https://github.com/igembitsky/virtual-standardized-patient/blob/b1ed2b9be30d039a4ecf117f230e829bc4fb944e/app/cases/LICENSE.md), [`app/server.ps1`](https://github.com/igembitsky/virtual-standardized-patient/blob/b1ed2b9be30d039a4ecf117f230e829bc4fb944e/app/server.ps1), [`app/server.py`](https://github.com/igembitsky/virtual-standardized-patient/blob/b1ed2b9be30d039a4ecf117f230e829bc4fb944e/app/server.py), and [`app/index.html`](https://github.com/igembitsky/virtual-standardized-patient/blob/b1ed2b9be30d039a4ecf117f230e829bc4fb944e/app/index.html).

- Code is MIT. Case files are separately attributed adaptations of MedEdPORTAL OSCE cases under Creative Commons Attribution; retain each case’s author, license, and change notes if content is reused.
- The offline version uses a local Ollama model. Its PowerShell/Python launchers serve loopback port 8756 and call the local Ollama endpoint at `127.0.0.1:11434`; source says the model must be downloaded separately and that questions remain local in offline mode. The launcher may start an installed Ollama process and its shutdown path unloads only recognized patient models. No hosted API key is present in the inspected local path. Error reporting can create a local report for the user to send; that is not a default inference transmission.
- The app displays the case authors’ answer after scoring, and the complete case files are served within the browser experience. That boundary is not suitable as the hidden-truth authority for this game. The local Ollama provider also does not satisfy the product’s SIWC requirement without a provider rewrite.

**T0 outcome:** Dialogue reference/challenger only. Consider source-level pattern reuse after a truth-filtered case gateway and SIWC provider are designed; no bundled case or model is cleared for game use by this T0.

### PatientsWithPersonality — research disclosure/personality algorithm

**Inspected:** [README](https://github.com/mo374z/PatientsWithPersonality/blob/b24ee15ed38d32cab7c77f613578ed68e58aa527/README.md), [LICENSE](https://github.com/mo374z/PatientsWithPersonality/blob/b24ee15ed38d32cab7c77f613578ed68e58aa527/LICENSE), [`pyproject.toml`](https://github.com/mo374z/PatientsWithPersonality/blob/b24ee15ed38d32cab7c77f613578ed68e58aa527/pyproject.toml), [`pwp.py`](https://github.com/mo374z/PatientsWithPersonality/blob/b24ee15ed38d32cab7c77f613578ed68e58aa527/patient_simulator/patients/pwp.py), [`misc/llm.py`](https://github.com/mo374z/PatientsWithPersonality/blob/b24ee15ed38d32cab7c77f613578ed68e58aa527/patient_simulator/misc/llm.py), and [`patient_comparison_vha.yaml`](https://github.com/mo374z/PatientsWithPersonality/blob/b24ee15ed38d32cab7c77f613578ed68e58aa527/configs/experiment/patient_comparison_vha.yaml).

- Root code declares MIT. The README identifies its VHA source dataset as 405 de-identified primary-care transcripts published on data.va.gov under CC0. The repository includes derived summaries and study material; this T0 does not clear those files as game case content or establish that they fit this game’s privacy/reference needs.
- The principal contribution is a research simulator for personality and selective disclosure over supplied case descriptions, with response caching and a shared evaluation pipeline. It is not a standalone case-authority/EHR application and does not provide an authoritative examination/order/result service.
- Its model matrix includes Google, OpenAI, Vertex/Anthropic, OpenRouter, and local vLLM paths; API credentials and model access are needed for much of the research workflow. It has no SIWC adapter. The manifest requires Python 3.12 and includes a broad evaluation/model stack, including platform-specific vLLM.

**T0 outcome:** Keep as a reference for dialogue algorithm comparison only. Any future adaptation should use fictional, rights-cleared game cases, reimplement the boundary around the product’s own case authority, and avoid the research data and broad evaluation stack.

## Updated T0 disposition and stop

| Role | Source-level result | T1 priority if later authorized |
|---|---|---|
| Initial synthetic patient records | Synthea has a promising seeded, exportable generator seam; not a live findings authority. | High, narrowly scoped to seed repeatability and schema conversion. |
| Dynamic physiology | Pulse has native initial-condition, time-step, condition and output seams; build and validation costs remain. | High, one clinically specified native scenario. |
| EHR workstation | SimEHR offers a broad browser UI but exposes its full case snapshot to browser code and lacks a source-level order→timed-result authority. | Low; only a UI-only experiment after case-data isolation. |
| AI patient | SimuPatient is the strongest structured-authority pattern among the inspected AI candidates; VSP and PWP are dialogue references with provider, truth-boundary, scope, or data limitations. | SimuPatient conditional; do not run until its dependencies and SIWC adapter contract are explicit. |

**No candidate runtime test is authorized or recorded here.** These source screens do not pass installation safety, prove clinical accuracy, establish every resource right, or select a portfolio. Do not start T1 until the SIWC prerequisite record is complete, a single case authority/time contract is frozen, and an isolated candidate test with synthetic fixtures and allowed network endpoints is explicitly selected under the v2.2 gates.
