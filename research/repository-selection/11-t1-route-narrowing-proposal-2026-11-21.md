# Gate A-informed candidate route and T1 proposal

**Date:** 21 November 2026 (Europe/Copenhagen)  
**Status:** Research proposal, superseded only as to execution scope by owner direction on 21 November 2026. The combined software-only probe is recorded in [T1-SYN-PULSE-TECH-01](12-t1-synthea-pulse-technical-run-2026-11-21.md); no clinically grounded route comparison was performed.  
**Authority:** [Revised selection plan v2.4](09-revised-selection-plan-v2.4-2026-11-20.md), [prioritized T0 screens v2.4](07-stage3-t0-prioritized-components-v2.4-2026-11-20.md), and the owner-approved candidate-independent behavior contract in [Case Authority, Clinical Time and Evidence Contract v2.7](../../.codex-attachments/65ecec5b-1517-453f-8c45-878ba9fdf5b9/7dd88530-43bb-4f5c-97b6-fa3cd80a96de/10-case-authority-time-contract-v2.7-2026-11-20.md). Gate B clinical case and qualified-reviewer approvals remain deferred.

## Recommendation

Narrow the first role-specific T1 to **Synthea as a seeded, batch-generated historical-record input**. Test the route hypothesis:

> A Synthea record can be converted into a versioned, provenance-carrying static input while a game-owned Case Authority retains all current patient truth, encounter time, orders, acquisitions, result validation and release, disclosures, and grading.

Gate A is the behavior contract and control. This does **not** select its SQLite/Python implementation as the production authority, select Synthea for adoption, or compare clinical quality. Include a small hand-authored record in the same input schema as a format/effort control; it is not another repository candidate.

Keep **Kitware Pulse** as the next clinically grounded physiology-role challenger. The owner separately authorized a technical build/runtime probe, recorded in [T1-SYN-PULSE-TECH-01](12-t1-synthea-pulse-technical-run-2026-11-21.md); it did not compare disease outputs or clinical validity. A condition-specific initial state, time advance and typed physiological outputs against an identified reference remain a Gate B comparison. SimuPatient stays conditional on dialogue remaining decision-changing; SimEHR stays UI-only and conditional; no additional foundation, dialogue, EHR or modality candidate changes the result of this bounded record-input test.

## Why this is the smallest useful set

- v2.4 explicitly describes Synthea's minimum role test as fixed seed + one module + output-to-fictional-game-case mapping, with historical input separated from game-owned dynamic state.
- The pinned Synthea README describes synthetic patient records, modular rules and FHIR output. At the reviewed pin, `App.java` accepts population, global, clinician and single-person seeds, a fixed reference date, and a module filter. `Generator.java` documents the filter as a filename-based module selection. The pinned module set includes `hypertension.json`. These seams support a bounded input-adapter test without asking Synthea to be a live encounter authority.
- The existing T0 record classified Synthea as conditional for seeded record generation and explicitly excluded live progression and result-release authority. Gate A now supplies the shared behavior oracle for those boundaries.
- Pulse, SimEHR, SimuPatient and other components add no decision-changing question to this first input-role test. Adding them would turn one role test into an unbounded portfolio comparison.

The T0-reviewed Synthea pin is `master@bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc`. The upstream `master` ref has since moved to `5441eef7de9867babcde1551640b78f3e0119594` (rechecked 21 November 2026; unchanged). Use the already-screened immutable T0 pin for this proposal; using the newer head would require a refreshed source-level T0 screen first.

## Proposed test: T1-SYN-INPUT-01

### Falsifiable claim

At the exact T0 pin, one patient generated with one selected module and frozen configuration can be converted into a versioned, immutable historical-record input with traceable source/module/seed/resource provenance. The adapter preserves the accepted generated output so a saved input can be reopened identically, and it cannot change Gate A's game-owned state, clock, events, orders, results, disclosure permissions, reference key, or learner projection.

The claim fails for this role if the generated snapshot cannot be preserved/reopened, required provenance cannot be retained, the record can only be represented by inventing absent facts, or any candidate-derived value crosses into current game state, the clinical clock, an order/result lifecycle, answer key, or disclosure decision. Separately characterize whether two same-seed runs have identical normalized patient-linked FHIR content and whether changing only the person seed changes a non-identity demographic or history value. These are generator repeatability/diversity observations, not Gate A requirements: v2.7 permits preserving accepted nondeterministic generation outputs and does not promise seed-only historical regeneration.

### Synthetic fixture

Use only an isolated synthetic run of the pinned `hypertension.json` module. This is a technical data-shape fixture, not an approved clinical case; do not score or interpret its medical correctness.

| Input | Frozen value |
|---|---|
| Candidate | Synthea `bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc` |
| Module | `hypertension.json` from that pin; the `-m` filter must resolve to this one filename |
| Population | One patient (`-p 1`, with a fixed single-person seed) |
| Seeds | Run 1 and repeat: `-s 41001 -cs 41002 -ps 41003`; variation run changes only `-ps` to `41004` |
| Calendar | Fixed reference and end date: `-r 20200101 -e 20200101` |
| Export | FHIR R4 only; record the effective config and its hash. The pinned default properties enable FHIR and disable the STU3/DSTU2 exporters. |
| Control | One hand-authored, synthetic `HistoricalRecordInput` in the same target schema; no clinical codes or expected findings required. |

Run the identical Synthea configuration twice into separate disposable output directories, then run the one-seed variation once. Canonicalize JSON object keys and FHIR bundle entry order before comparing; do not remove clinical fields, resource IDs, codes, values, units or source dates to manufacture a repeatability pass. Predeclare any excluded exporter-envelope metadata before the run. Store the exact accepted source bundle and its hash with the draft so saved history is stable even if a fresh same-seed run differs.

Map only present, allowlisted historical FHIR resources into a draft `HistoricalRecordInput`: `Patient`, `Condition`, `Encounter`, `Observation`, `AllergyIntolerance`, and `MedicationRequest`. Each mapped item retains its resource type/ID, source coding, original calendar time, value/units where present, Synthea pin, module, seed set, reference date, FHIR version and source-bundle hash. A missing resource type is represented as absent; the adapter must not invent a substitute value. Keep the artifact private and non-playable pending the applicable case-validation and publication checks.

Keep v2.7 `Fixture-A` separate from the Synthea module output. Its synthetic state remains `x=1` at `t=0`, `x=2` at `5,000 ms`, and `x=3` at `11,000 ms`; its fictional `DX-A`/`DX-B`, answer key, and A/T/C result fixtures are not mapped to hypertension. Exercise the adapter as a proposed static input boundary against the Gate A authority checks for creation/publication eligibility (A01), clock/state progression (A03), role disclosure (A07), and submission cutoff (A11). The control outcomes must remain those in the approved v2.7 contract. Do not claim the Synthea data form a coherent or playable case.

### Boundaries and stops

**Inside scope for the proposed Synthea probe:** one immutable pin; one top-level module; one patient per generation run; three runs total; one FHIR export format; a scratch static wrapper; a same-schema hand-authored control; and source/config/output hashes. The owner-authorized Pulse build/runtime probe was separate and is recorded in [12](12-t1-synthea-pulse-technical-run-2026-11-21.md). No Gate A candidate integration probes or candidate code delta were completed.

**Outside scope:** a Pulse disease-progression or clinical-output comparison; clinical validity, plausibility or accuracy; diagnosis scoring; multimorbidity; test performance or reference interpretation; AI/SIWC; a learner-facing case; case publication; UI/EHR; production storage/deployment; full portfolio or final repository selection. The owner-authorized Pulse software-only probe is recorded in 12 and does not change this boundary.

The T0 record notes the Synthea root Apache-2.0 grant, a separately licensed LGPL-3 `lib/sbscl` component, and that individual generated module/resource provenance was not cleared. Keep the generated output local to the disposable experiment; do not redistribute it or use it as game content. Record license notices and the exact dependencies used.

Stop and record a route mismatch if the adapter needs to let Synthea advance the game clock, change current state, schedule live progression, create orders or results, set the reference key, authorize disclosures, or bypass Gate A validation. Also stop if the candidate requests unreviewed network access, credentials, an external service, or a broader module/population than frozen above. Do not expand the sample or add modules to rescue a failed result within this test.

Before any future execution, create a disposable, credential-free environment; complete the pin-specific dependency/install review; keep outbound traffic blocked except for exact, separately reviewed Gradle/Maven sources if those downloads are necessary and explicitly permitted. Capture exact commands, toolchain, allowed endpoints, exit codes, hashes, failures and effort. Do not clone, install, build or run Synthea under this proposal alone: v2.4 and v2.7 require a separate bounded T1 authorization.

### Decision from T1

- **Role-boundary pass:** retain Synthea only as a candidate for initial historical-record generation and mapping if the snapshot/provenance and Gate A non-interference checks pass. Record repeatability and seed-variation outcomes separately; a same-seed mismatch means accepted outputs must be frozen, while no non-identity variation means fresh-case diversity was not demonstrated.
- **Role-boundary fail:** prefer the same-schema custom record path for the tested role and revisit another generation candidate through read-only research; do not promote Pulse or any unrelated repository by default.
- **After either result:** if route comparison still depends on disease progression or clinical output fidelity, prepare the smallest Gate B case/reference/reviewer packet before a Pulse comparison. If that role can remain custom or deferred, Gate B need not block unrelated software-only evaluation.

## Source record

- [Synthea README at the T0 pin](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/README.md) — synthetic records, modular rule system, FHIR formats and generation options.
- [Synthea `App.java` at the T0 pin](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/src/main/java/App.java) — `-s`, `-cs`, `-ps`, `-r`, `-e`, `-p` and `-m` options.
- [Synthea `Generator.java` at the T0 pin](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/src/main/java/org/mitre/synthea/engine/Generator.java) — module filename filter and seeded population/person generation.
- [Pinned `hypertension.json` module](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/src/main/resources/modules/hypertension.json) and [pinned exporter defaults](https://github.com/synthetichealth/synthea/blob/bd8a52ba0a54ad8c6a1004b74787a14d8c25dbcc/src/main/resources/synthea.properties).
- Local scope and T0 evidence: [v2.4 revised plan](09-revised-selection-plan-v2.4-2026-11-20.md), [v2.4 prioritized T0 screens](07-stage3-t0-prioritized-components-v2.4-2026-11-20.md), and [Gate A run record](../../experiments/gate-a/RUN.md).


