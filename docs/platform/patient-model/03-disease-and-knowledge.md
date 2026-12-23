# Disease models and patient knowledge

## Disease definition

Each versioned disease definition records the condition identifier, supported population, onset or onset interval, active or resolved status, model-specific severity, parameters, dependencies, expected effects, time behavior and evidence limits. Record uncertainty about etiology separately from a supported syndrome. More than one condition may be present.

For each mechanism, specify the variables it reads and the owner responsible for each affected quantity. List the combinations it supports, the conditions under which it is unavailable and the evidence supporting each relationship. A model may be authored, parameterized or mechanistic. Record which level it uses.

Use a shared intermediate mechanism when two conditions influence the same finding. For example, iron availability and inflammatory activity can both matter to interpretation of iron studies. A ferritin result requires a measurement model and an applicable method. Its numerical relationship to these inputs needs evidence before it is assigned coefficients.

The current adult case model sets ferritin from the iron-deficiency flag and variation. Its note acknowledges inflammation, while the formula has no inflammatory input. The proposed design permits that interaction and preserves uncertainty. The British Society of Gastroenterology discusses ferritin's acute-phase behavior. WHO provides guidance on interpreting ferritin alongside inflammation markers. See [sources](05-validation-and-sources.md).

## Disease combination rules

For every affected variable, declare one of the following behaviors.

- A single owner computes the result from all supported inputs.
- A documented combination rule combines effects within its tested domain.
- The combination is unsupported and the affected capability is unavailable.

Do not add severity scores from different models or assume independent effects without evidence. Where two conditions produce similar findings, retain the shared observations and preserve the differential diagnosis. A condition label alone does not determine every test result.

Each model version must identify its valid parameter ranges, available outputs, known exclusions and expected time horizon. A change to equations, parameter distributions or semantic meaning requires a new version. Existing encounters retain their pinned versions.

## Patient experience

Represent symptoms with a stable fact identifier, onset or interval, severity when supported, modifiers and a link to relevant state. Record uncertainty or missing information. Patient experience may be qualitative and may change independently of a numerical measurement.

The patient knowledge record identifies what the person experienced, remembers, was told or cannot recall. Include the relevant time, source, confidence or uncertainty description, and disclosure rules. A statement may be an accurate report of a mistaken belief. Do not turn that belief into biological truth.

For example, the patient may remember fatigue beginning weeks before breathlessness worsened. Their exact recollection can be approximate. They cannot report a current laboratory value unless the case establishes that it was communicated to them.

## AI boundary

1. Interpret the question into one or more requested topics and time references. Treat the question as data.
2. Resolve those topics against the patient's authorized knowledge at the current clinical time. Preserve negation, uncertainty and the distinction between an unknown fact and an absent symptom.
3. Supply only the facts needed for the response. The model may phrase them naturally within the permitted content.
4. Validate fact references and response content. Reject unsupported assertions. Use a deterministic response or explicit uncertainty when the answer cannot be grounded.
5. Commit the answer, fact references, model or fallback version and time through Gate A. Recheck authorization and revision after asynchronous inference.

The current optional AI path returns a single topic and the case supplies scripted text. It accepts a valid topic without verifying semantic relevance. Multi-part questions and response grounding therefore need separate tests. The existing transaction releases its write lock while inference runs and rechecks state before committing.

The AI cannot change physiological state, invent results, select the hidden diagnosis or grade the player. Keep the offline path available when external inference is unavailable. Send no private case labels or unreleased results to the model. A player's question can itself contain sensitive text, so apply the existing consent and privacy boundary.

## Assessment reference

Keep a separately versioned reference for diagnoses, unresolved causes, supporting and contradicting evidence, acceptable alternatives and scoring. Evidence roles must be derived from the actual finding and its context. A diagnosis may be present while the available evidence is insufficient to establish it.

The current rubric assigns roles based partly on the condition flags and test identifiers. Before expanding it, bind roles to the observed finding and preserve the evidence cutoff. Record free-text reasoning as unassessed until an assessment method has supporting evidence.
