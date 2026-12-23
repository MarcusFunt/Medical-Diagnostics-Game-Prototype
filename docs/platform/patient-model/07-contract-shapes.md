# Proposed contract shapes

These are design shapes for a future versioned extension. They are not existing v1 types or an instruction to replace Gate A. Field names describe the information required. The implementation must choose a wire schema and cross-language canonicalization and compatibility tests before accepting these records.

## Accepted patient

| Record | Required information | Visibility |
| --- | --- | --- |
| Profile | Profile ID and version, demographics used by the model, relevant context, initial parameters, provenance ID | Trusted authority. Publish only approved presentation fields. |
| Model binding | Model ID and version, configuration ID, owned variable IDs, input bindings and transformation versions, supported domain, checkpoint or replay policy | Authority and developer view |
| State snapshot | Encounter ID, clinical time in milliseconds, revision, seed, profile and configuration versions, model bindings, owned values, model continuation references | Authority and bound providers as needed |
| Continuation | Model ID and version, checkpoint or replay identity, checksum where applicable, time and revision binding | Authority and that model |
| Disease instance | Condition ID and definition version, instance ID, onset interval, activity status, model-specific parameters and uncertainty, mechanism references | Private model state |
| Patient fact | Fact ID, topic, relevant time or interval, experience or recollection, source, confidence or uncertainty, disclosure policy, supporting fact references | Private knowledge store. Only authorized answers are projected. |
| Assessment reference | Reference version, candidate conditions, uncertainty, evidence requirements, acceptable alternatives, scoring rules and cutoff policy | Private until authorized debrief |

Store a model's opaque continuation separately from the semantic values it exports. Each exported value identifies its variable, value status, unit or vocabulary, owner and source snapshot. A value with status unknown or unsupported has no numerical substitute. The domain definition specifies admissible values, units and any conversions. The design catalog supplies initial identifiers and proposed ownership for the bounded example.

The catalog defines the meaning and representation of each entry. Numeric entries use explicit units. Categorical entries use the listed vocabulary for this example. Their cutoffs and interpretation still need validation before use in a clinical mapping. Unknown is a value status and remains distinct from an explicitly absent finding. Do not equate arterial oxygen saturation with a pulse oximeter display without a measurement mapping.

The authority accepts a new snapshot only after all required model proposals have compatible times, revisions, identities and continuations. A failed proposal leaves the previously accepted snapshot intact. A multi-model update must commit or recover as one revision. A model cannot directly publish a player result.

## Knowledge and dialogue

| Field | Meaning |
| --- | --- |
| fact ID and topic | Stable references for asking about one fact or several topics |
| kind | Experienced symptom, recalled history, communicated information or belief |
| value and polarity | What the patient can say, including a supported denial |
| relevant interval | When the event occurred, with approximate bounds when exact recall is unavailable |
| certainty | Explicitly known, approximate, uncertain or unknown |
| source and disclosure | How the patient learned it and which topics or conditions permit disclosure |
| state references | Optional private links to relevant experience or communicated observations |

An answer records the question identity, authorized fact IDs, response, clinical time, revision and dialogue provider or fallback version. A question may yield multiple authorized facts. Reject assertions without supporting facts. A denial and lack of knowledge are separate outcomes. Revalidate the revision and disclosure rules after inference completes.

## Acquisition and evidence

| Record | Required information |
| --- | --- |
| Order | Encounter and order IDs, definition and version, ordering time and revision, status, scheduled boundaries |
| Acquisition | Acquisition and order IDs, source snapshot and revision, collection time or interval, provider and configuration versions, seed and method inputs |
| Result | Acquisition ID, observation code or finding vocabulary, value and unit when applicable, method, status, quality, provenance, uncertainty and applicable reference interval |
| Artifact | Result binding, artifact identity and checksum, media type, calibration and channel or spatial metadata, access policy |
| Evidence | Released result or artifact identity, source revision, release time, evidence role and protected assessment binding |

Use the existing v1 structures when they express the required information. A categorical finding needs an explicit vocabulary and versioned representation. A numerical v1 Observation cannot carry a written radiology report as a number. The v1 unit list also needs a compatibility decision for `ug/L`.

The capture record remains immutable after collection. A later interpretation or corrected result needs a separate identity and a link to the original. Gate A determines release and submission eligibility. Protect private evidence-role and assessment data with the authority's versioned integrity convention.

## Invariants

- One active owner per semantic quantity and one accepted revision per atomic transition.
- Every derived value identifies the exact input snapshots and transformation version.
- Every released result refers to a valid acquisition and a supported method.
- Every patient answer references authorized knowledge at the accepted revision.
- The player receives only an allowlisted projection. Private condition labels, future results and provider controls remain outside it.
- The assessment uses the submitted evidence cutoff and separately records uncertainty and acceptable alternatives.

## Proposed information types

These TypeScript shapes make the design boundaries concrete. They are illustrative types for a future schema. They have not been added to the v1 runtime contracts. IDs and versions must be validated against their pinned definitions.

```typescript
type Pin = { id: string; version: string };
type ClinicalInterval = { startMs: number; endMs: number | null };
type Value =
  | { status: "known"; type: "number"; value: number; unit: string }
  | { status: "known"; type: "category"; value: string; vocabulary: Pin }
  | { status: "unknown" | "unsupported" };

type OwnedValue = {
  variableId: string;
  owner: Pin;
  value: Value;
  method: Pin;
  inputSnapshotIds: string[];
};

type Continuation =
  | { kind: "checkpoint"; model: Pin; checkpointId: string; sha256: string }
  | { kind: "replay"; model: Pin; initialStateId: string; inputLogId: string; sha256: string };

type DiseaseInstance = {
  instanceId: string;
  definition: Pin;
  onset: ClinicalInterval | null;
  activity: "active" | "resolved" | "uncertain";
  parameters: { id: string; value: Value }[];
};

type PatientSnapshot = {
  designVersion: "1";
  snapshotId: string;
  encounterId: string;
  revision: number;
  clinicalTimeMs: number;
  seed: number;
  profile: Pin;
  configuration: Pin;
  diseases: DiseaseInstance[];
  values: OwnedValue[];
  continuations: Continuation[];
  knowledge: Pin;
  assessmentReference: Pin;
};

type PatientFact = {
  factId: string;
  topics: string[];
  kind: "experience" | "recollection" | "communicated" | "belief";
  relevantInterval: ClinicalInterval | null;
  value: Value;
  polarity: "affirmed" | "denied" | "unknown";
  certainty: "known" | "approximate" | "uncertain" | "unknown";
  sourceId: string;
  disclosurePolicy: Pin;
  privateStateRefs: string[];
};
```

The encounter clock uses nonnegative integer milliseconds. Historical intervals use signed millisecond offsets from encounter start, so an onset can precede the encounter. Intervals use an inclusive start and an exclusive end. A null end denotes an ongoing interval or an unknown upper bound. A null onset or relevant interval denotes an unknown interval. An onset interval bounds the possible start time.

Each active owner supplies at most one value for its variable in a snapshot. Numeric values must be finite and use the declared unit. Category values must belong to the pinned vocabulary. A denied fact is a supported patient report of absence. Unknown facts cannot be interpreted as denials. Disclosure policies control which facts can be supplied for a question.

The future wire schema must specify canonical serialization, hash coverage, bounds and compatibility rules. Checkpoints and replay inputs remain private to their bound owner. The authority must validate their encounter, configuration, time and revision bindings before accepting the snapshot.
