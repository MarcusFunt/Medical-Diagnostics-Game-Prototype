# ADR 001 — Shared contracts and state ownership

## Decision

Use the existing Gate A command, receipt, projection and artifact boundaries
as the authoritative application interface. Gate A owns clinical time,
revision, order transitions, release and committed state. Providers return
candidates. A provider cannot release an observation or write the database.
The existing application continues to use its original contracts.

The initial portable contract is `contracts/platform-v1.schema.json`.
Python and JavaScript validators read that schema and enforce additional
semantic rules for time, identity, status, ownership and bounded data. The
generated TypeScript types and fixture assignments are checked with
`python contracts/generate_types.py --check` and the shell typecheck.
Unknown fields and unsupported versions are rejected. The schema deliberately
uses a small supported JSON Schema subset. Validators fail at startup if
unsupported keywords are introduced.

Values retain their declared units. The unit list contains an explicitly
nonclinical `fixture-unit` for the legacy adapter. No automatic unit
conversion or formal FHIR compliance is claimed. Missing values use a null
value and an explicit status. Reference intervals are optional and contextual.
Source, acquisition and release times have separate fields.

## Ownership and registries

Trusted setup data selects versioned profiles, provider manifests,
investigations and configurations. `contracts/registry.py` rejects duplicate
owners, competing outputs, invalid units or bounds, unknown dependencies,
cycles and stateful providers without a restore path. The capability
inspector returns reasons for unsupported or unavailable investigations.
The two engineering profiles and two investigations in
`fixtures/engineering/platform-v1.json` exercise these paths.

`ConstantFixtureProvider` is a deterministic test double with immutable
candidate state and a bound checkpoint. It does not predict physiology.
Future providers must establish their own stepping, restore or replay,
resource and evidence rules. Selected outputs must have one owner. A
configuration that combines independent models requires explicit directional
coupling evidence before promotion.

`experiments/gate-a/platform_bridge.py` projects released legacy point results
into the new public DTO without advancing the authority. Legacy traces are
rejected until a verified artifact adapter exists. This bridge is exercised
by tests and is not connected to the production request router.

## Canonical encoding

The `platform-canonical/1` encoding tags every JSON value. Numbers use
big-endian IEEE 754 binary64 hexadecimal with negative zero normalized to
zero. Object keys sort by UTF-16 code units. The tagged compact JSON is encoded
as UTF-8 before SHA-256. Nonfinite numbers, unpaired surrogates and numbers
outside the safe range are rejected. Shared vectors cover Python and Node.
The encoding is project-specific and should be versioned before any change.

## Persistence and migration

Keep the current SQLite authority and its legacy JSON state. The offline
`contracts/migration.py` utility opens the source read-only and uses SQLite
backup to a new, exclusively created path. It checks integrity, records the
platform metadata version, preserves the legacy state and rotates the local
database identity. Recovery also creates a fresh copy with a new identity.
Existing destination files and source-equals-destination requests are rejected.
Failure removes only the newly created incomplete copy.

The tests reopen migrated and recovered copies through Gate A and compare
projections. They also verify source bytes remain unchanged and failed
migration leaves no destination. No launcher invokes this utility. Before
production adoption, connect migrations to explicit version negotiation,
backup/restore procedures and browser-session invalidation tests.

## Remaining work

Production commands still use the existing authority and fixtures. General
registry dispatch, full multi-provider atomic execution, content-addressed
artifact publication and a production migration path remain to be integrated
and tested. The present contract tests do not establish clinical validity.

## Acquisition identity and checkpoint binding

Gate A creates an AcquisitionRequest for each selected provider and versioned
investigation. Its ID is `acq-` followed by the SHA-256 of the project canonical
encoding of every request field except the ID itself. The fields bind encounter,
source revision and time, profile and version, seed, provider and version, and
investigation and version. A retry of the same acquisition has the same ID.

A result must match that request and the selected manifest. The host checks
the exact requested output codes and units, rejects duplicate or extra outputs,
and verifies that observations and artifact manifests belong to the acquisition.
Providers cannot release results. Artifact bytes still require independent
length and digest verification before publication.

A checkpoint descriptor names the SHA-256 of its bytes using `cp-<sha256>`.
It binds provider, encounter, profile, seed, source revision and time. A
returned checkpoint belongs to the result revision. A historical checkpoint
may be restored for the same encounter and profile at a later revision and time.
The fixture payload repeats the binding and carries a format version. The
restore path verifies the descriptor, byte digest, payload binding and restored
state before returning a candidate. Hashes provide integrity and identity
checking, and do not authenticate an untrusted provider.

These changes tighten the unreleased engineering v1 schema. Earlier prototype
documents without the new required fields are rejected. No production state
is automatically upgraded by the contract validator. The offline database
copy utility accepts a validated unversioned legacy source or the supported
platform version, and rejects unknown or malformed metadata before rotating
the database identity.
