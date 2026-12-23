# Shared patient model

Implementation follow-up is recorded in [Shared patient and full blood count](../SHARED-PATIENT-CBC.md).

## Stage 1 outcome

This specification defines a shared patient for the local-first medical simulation platform. It is a design baseline for subsequent integration work. The proposed clinical mappings have not been implemented or clinically validated.

The baseline is Git commit `c4b60664517113ad066a70ec84eb241c4cd7533e`. Gate A remains the authority for clinical time, accepted revisions, order lifecycle, release, evidence and persistence. A provider proposes state or observations. Gate A accepts or rejects them.

The shared patient is a logical composition of versioned state owned by selected providers. A native engine may retain an opaque checkpoint. The configuration binds each supported variable to one owner and records any validated dependencies.

The catalog's `inputs` describe proposed relevant dependencies for the bounded example. They are incomplete causal hypotheses and do not define equations, numerical coefficients or executable provider bindings. `candidate_provider` is a research lead and confers no ownership. `null` units indicate qualitative concepts requiring a separately defined value vocabulary.

## Deliverables

1. [Patient state and ownership](01-patient-state.md) defines the model boundaries, state, versions and ownership.
2. [Variable catalog](02-variable-catalog.json) records proposed owners, inputs, current sources and candidate mappings for the bounded adult example.
3. [Disease models and patient knowledge](03-disease-and-knowledge.md) defines progression, interactions, patient reports and AI access.
4. [Investigations, time and evidence](04-investigations-and-time.md) defines acquisition, release, repeat tests and recovery.
5. [Validation and sources](05-validation-and-sources.md) records evidence, limitations and acceptance checks.
6. [Worked example](06-worked-example.md) applies the design to the existing combined case and identifies unresolved mappings.
7. [Proposed contract shapes](07-contract-shapes.md) specifies the boundaries and information required for a versioned implementation.
8. [Design validation](08-design-validation.md) records the reproducible structural checks and remaining evidence gaps.

## Decisions

- Preserve Gate A and the existing v1 contracts. Introduce versioned extensions only for information those contracts cannot express.
- Begin with authored, bounded state for unsupported mechanisms. Consider Pulse for a variable only after the selected configuration and mapping have been verified.
- Represent patient experience and recollection separately from biological state and diagnostic reference labels.
- Produce observations at acquisition time and release them through Gate A. Retain the source state and model versions.
- Record unsupported, unavailable and unknown information explicitly.
- Keep clinical validation and general provider coupling outside this specification's completed scope.

## Scope and status

This packet defines the shared model and its acceptance criteria. The catalog is a design artifact, not a runtime registry. It does not activate Pulse in clinical encounters, implement a disease engine, publish cases or change grading. The existing fictional clinical cases remain unvalidated prototypes.

The next integration stage can use the catalog and worked example to map selected laboratory capabilities. A mapping remains unavailable for clinical play until its required checks pass.
