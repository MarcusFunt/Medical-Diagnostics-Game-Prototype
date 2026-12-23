# Investigations, time and evidence

## Lifecycle

Gate A records the order, schedules collection or acquisition, validates the candidate result, and releases it according to the investigation definition. A result becomes visible only after release. The provider cannot release a result or mutate the accepted patient.

Keep order time, relevant observation time or interval, acquisition time, processing time and release time distinct. Define the meaning of each timestamp for each modality. A specimen's collection time is the relevant time for a typical blood result. An ECG or imaging study may cover an acquisition interval.

The current clinical path captures at five minutes after ordering and releases CBC and ECG at 15 minutes, chest radiograph and CRP at 30 minutes, and ferritin at 60 minutes. These are illustrative game delays. The platform provider path also has an explicit processing phase.

## Binding

An acquisition binds the encounter, order, investigation version, provider version, profile and configuration versions, seed, source time and source revision. Bind the relevant checkpoint or snapshot identity and provenance. Use the existing acquisition identity and canonical encoding where applicable. The source revision is the one at capture and may differ from the current revision when the result is released.

The provider-backed path already has acquisition bindings. The separate clinical prototype uses order and evidence IDs and needs the fuller binding before migration to this design.

Store the captured result or a reproducible immutable reference. For an artifact, bind the bytes and interpretation metadata, including modality, channels, calibration and sampling or spatial geometry. A result's provenance and its evidence roles must remain verifiable during recovery. The current clinical evidence checksum excludes `supports` and `roles`, so the future extension must explicitly protect or recompute those private fields.

## Time rules

- Gate A owns clinical time. A viewer's playback does not advance it.
- A sample describes the state at collection. Later progression cannot alter that stored sample.
- Repeat opening returns the same result. A new collection has its own identity and may differ under the declared measurement model.
- Separate patient variation, progression and measurement variation. Use independent deterministic random streams keyed to stable identities and model versions. Unrelated questions must not change a result.
- For a timed recording, retain the source interval, sample rate and calibration. The Pulse adapter advances on a 20 ms grid and records the remainder relative to Gate A time. Do not label an older native sample as if it were calculated at an unaligned time.
- At equal timestamps, preserve the scheduler's defined phase and ordinal ordering. The generic disease-transition scheduler uses phase 1. Clinical capture uses phase 3 and release uses phase 5. User actions are recorded at phase 6. Verify boundary behavior before adding new event types.

## Status and failure

Represent a negative finding, unknown information, an unperformed test, a pending order, a failed acquisition and an unavailable capability separately. Missing data must never be converted to zero or a normal result.

Use the existing provider result statuses where they fit. Any new status requires versioned semantics and a player projection policy. Preserve failure details privately and display a useful, nonrevealing reason. A missing required mapping should be visible before a player relies on it.

## Recovery and submission

Persist accepted state, pending orders, captured results, release state and the versioned bindings needed to verify them. On recovery, verify identities, checksums and model compatibility before continuing. Reject corrupt or incompatible state without silently substituting another provider.

Submission freezes the evidence available at its cutoff. Pending clinical orders close at submission under the current policy. Preserve the cutoff and event ordering when multiple events share a timestamp. Later activity cannot change the submitted evidence or grade.

## Player and developer views

The player receives released observations and artifacts through an allowlist. It must not receive hidden diagnoses, future samples, private provenance that reveals an answer or developer controls. The developer view can inspect authorized model state in its separate boundary. Check artifact metadata and filenames for accidental disclosure.
