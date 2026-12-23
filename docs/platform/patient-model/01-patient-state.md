# Patient state and ownership

## Boundaries

The model has six related parts. Each is versioned or bound to a versioned definition.

| Part | Contents | Authority |
| --- | --- | --- |
| Patient profile | Stable identifier, baseline demographics and relevant context, initial parameters, provenance | Trusted case definition |
| Disease definition | Conditions, onset, mechanisms, time behavior, interactions and limits | Versioned disease model |
| Physiological state | Quantities and categorical mechanisms at clinical time, including provider checkpoints | Selected owner for each quantity, accepted by Gate A |
| Patient experience and knowledge | Experienced symptoms, remembered history, uncertainty and disclosure | Patient knowledge model, accepted by Gate A |
| Observations and artifacts | Findings actually acquired, their source state, method, units and release status | Investigation or examination provider proposes, Gate A commits |
| Assessment reference | Reference conditions, uncertainty, evidence requirements and accepted alternatives | Versioned assessment definition, private until debrief |

The player projection contains only authorized presentation, released evidence, action availability and encounter status. Private mechanisms, reference diagnoses and pending result payloads remain outside that projection. This is ordinary-play isolation. A local user controlling the machine can inspect local files.

## State and provenance

The encounter binds the patient identifier, profile version, model versions, configuration identifier, seed and provenance. Relevant history and physiological characteristics are explicit when a selected model requires them. Do not infer individual characteristics from a demographic label.

At clinical time `t`, the accepted state consists of the profile, the current state of each selected model, its checkpoint or replay information, and the authority's encounter revision. An owner may calculate a derived quantity from declared inputs. A model may use an analytic trajectory for a bounded scenario or a numerical engine with a checkpoint.

For a time-dependent model, the conceptual relationship is `state(t + dt) = advance(state(t), inputs, dt)`. An observation is calculated from the state at its acquisition time, the selected method and the recorded acquisition inputs. The specification makes no universal claim about the numerical form of either function.

Bind a snapshot to its encounter, time, revision, configuration, model versions and seed. Retain the checkpoint identity and checksum where applicable. A replay model must declare its replay boundary and deterministic inputs. Missing or incompatible continuation data blocks restoration of that model.

## Ownership

For a selected configuration, each semantic state quantity has one owner. Distinguish a quantity from a measurement of that quantity. Two measurement methods can observe the same quantity and retain separate method identities.

The design catalog uses `case-model` as the initial owner of authored state for the bounded adult example. Candidate Pulse ownership is listed separately. It is inactive until a supported initialization and mapping have been verified. A configuration that enables Pulse must remove any competing owner for the same quantity and define the dependent mappings.

The existing `Configuration.owners` and `Registry.compile` check provider output codes and units, reject competing owners and order provider dependencies. They do not prove semantic equivalence, clinical validity or a working dynamic exchange. The clinical case path currently runs separately from the native Pulse path.

For a new mapping, record the source and destination meanings, units, timing, transformation, applicable population, model version, failure behavior and validation evidence. Reject ambiguous mappings. Never equate a generic severity number with a different engine's severity number without a justified mapping.

## Update and interaction rules

1. Gate A selects the next scheduled boundary and advances the accepted models to that boundary using their declared time rules.
2. Each owner proposes its updated state. Gate A verifies identities, time, units and continuation before accepting a new revision.
3. A one-way dependency must identify the exact source snapshot and transformation. The existing registry's dependency ordering is insufficient for time-dependent coupling.
4. Keep feedback within a model that supports it. A feedback loop across models requires a separately specified exchange schedule, stability checks and joint recovery. Leave that configuration unavailable until verified.
5. A disease mechanism may influence several quantities through one owner. Multiple conditions affecting the same quantity require an explicit combination rule. Where no justified rule exists, reject the combination or limit the model's scope.

## Existing contract mapping

| Design concept | Existing contract and remaining gap |
| --- | --- |
| Baseline | `PatientProfile` has demographics, initial parameters, context and capability IDs. It lacks structured conditions and patient knowledge. |
| Runtime | `EncounterState` binds time, revision, seed, configuration and checkpoints. It does not encode every clinical mechanism. |
| Ownership | `Configuration`, `CapabilityManifest` and `Registry.compile` already validate selected output codes and dependencies. Add semantic mapping evidence separately. |
| Observations | `Observation` supports numerical or null values and source metadata. Categorical findings and linked reports need a versioned extension when required. |
| Artifacts | `ArtifactManifest` binds bytes, calibration, acquisition and visibility. Preserve this boundary for signals and images. |
| Provenance | `Provenance` records source kind, model, version, inputs, transformations, rights and validation status. Extend only where the current fields cannot express a required source. |

Keep the current production contracts readable. A proposed extension needs its own version and an explicit compatibility or migration decision. The project-specific canonical encoding in `contracts/platform_v1.py` is the current cross-language hashing convention. Do not substitute ordinary JSON serialization for it.

## Limits

The first design covers diagnosis-only adult encounters and bounded progressions. It introduces no treatment actions, universal disease ontology or autonomous clinical decision system. Any claim about a new specialty or patient population requires its own scope and evidence.
