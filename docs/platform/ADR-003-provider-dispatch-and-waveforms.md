# ADR 003 — Provider dispatch and waveform storage

## Decision

Gate A owns the clinical clock, order lifecycle, release and committed revision.
The engineering dispatcher is explicitly injected into `SQLiteAuthority` and
enabled for Fixture-A only. The existing player launcher does not enable it.
A trusted registry pins the profile, provider, investigation and ownership.
The initial provider produces deterministic synthetic signals and scalar
snapshots for engineering tests. Its signals have no diagnostic meaning.

```mermaid
flowchart TD
  A[Gate A command] --> B[Clock and scheduler]
  B --> C[Provider dispatcher]
  C --> D[Validated candidate]
  D --> E[SQLite transaction]
  E --> F[Released projection]
```

The scheduler captures at the configured collection time, validates at the
processing time and releases at the eligible time. Manual release requires an
authority actor. Each acquisition identity includes the encounter, order,
source revision and time, profile, seed, provider and investigation versions.
An investigation with zero delay is processed at the current clock boundary.
An unavailable provider result terminates the order using the investigation's
failure disposition and removes its remaining scheduled events.
The provider supplies candidates and cannot release them. The dispatcher
checks bindings and output ownership before accepting a candidate. The
read-only engineering projection and waveform read API enforce encounter
ownership and release.

## Waveform format and persistence

A waveform is a bounded, frame-major little-endian float32 array with
`shape = [frames, channels]`. Channel order, units, scale and offset are
explicit. Physical values are `raw * scale + offset`. Sampling records the
rate, start and duration. The sample window must end by acquisition time.
The manifest binds the acquisition and revision to the payload length and
SHA-256. Nonfinite samples, inconsistent dimensions, invalid timing and zero
scales are rejected. The public manifest contains only the released display
fields, sampling, length and checksum.

The `waveform_blobs` table stores immutable content-addressed bytes.
Manifest, checkpoint, receipt and blob are committed in the same SQLite
transaction. Reads and releases verify the bytes again. Identical payloads
share a blob; separate acquisitions retain separate identities. Waveform identity
covers immutable manifest fields, including calibration, sampling, provenance
and acquisition binding. Release state is excluded. Recovery verifies the
identity before continuing. No automatic deletion is implemented. A retention
and garbage-collection policy is needed before production use.

Earlier revisions of this experimental PR used a different waveform identity
scheme. Isolated engineering databases created with those revisions require
recreation before using this version. Existing encounters without the
opt-in platform dispatcher are unaffected.

## Recovery

The continuation hash covers platform state and pending events. The checkpoint
descriptor binds the serialized bytes to the provider and version, encounter,
profile and version, seed, revision and clock. Recovery checks the descriptor,
registry identity, payload and persisted order bindings. Missing runtimes or
invalid checkpoints block continuation. Corrupt blobs block reads and release.
SQLite rolls back an interrupted transaction, including any inserted blobs and
command receipt. Repeating an already committed command returns its receipt.
Checksums detect corruption and substitution against the bound metadata.
They do not authenticate a database controlled by an adversary.

The first adapter supports one selected provider per investigation. Future
multi-provider coupling, production migration, retention, authorization outside
the local fixture and a player waveform viewer remain open. No upstream
waveform generator or recorded dataset is imported into the game.
