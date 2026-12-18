# Platform gap closure

## Scope

The feature worktree retains the existing player and isolated platform spike.
These changes close engineering validation and recovery gaps. They do not
connect the new registry to production Gate A dispatch or qualify clinical
content.

## Recovery and monitor synchronization

The PME browser test waits for the committed projection revision and source
time, a ready monitor and the end of the pending action before comparing
ticks. This avoids reading an earlier asynchronous render.

A browser mutation is persisted before sending and retains its command ID,
expected revision and database identity. The backend checks the identity
before dispatch. A lost response can be retried with the same command.
An unreadable request or a different database blocks new actions until the
user explicitly discards the saved request after checking the encounter.
Existing v1 pending envelopes are upgraded in memory without changing the
command identity.

Native Pulse continuation metadata must match its exact supported schema,
engine pin, adapter version, time and revision, and checkpoint digest.
When native state is reopened for advancement, its readings must also match
the stored readings within relative tolerance 1e-8 and absolute tolerance
1e-6. A mismatch blocks advancement and rolls back the transaction.

## Contract and copy checks

Named semantic rules run recursively after structural validation in both
Python and JavaScript. Shared fixtures cover nested state and checkpoint
bindings, duplicate owners and requirements, and duplicate artifact channels.
The host validates provider results against the exact acquisition request,
manifest and investigation. See ADR 001 for identity and descriptor rules.

Offline migration and recovery reject unknown or malformed platform versions
and invalid legacy versions. Failed copies are removed and the source remains
unchanged. An unversioned legacy database is accepted only when its legacy
state has the supported version.

## Reproduction

Run `game.ps1 test -BrowserTests -EvidenceDir <new-directory>` on the verified
Windows dependency installation. The launcher includes the generated-type
check and both platform contract suites. The browser test requires the pinned
Pulse and PME installation. The isolated test database is created in the
evidence directory. The shell spike build and tests remain documented in
`experiments/platform-shell-spike/README.md`.

## Final verification

The full Windows launcher completed with exit code 0 on 16 December 2026.
The successful run is recorded in
`D:\MedicalGame-Platform-Evidence\20261216-gapfix-01\baseline-release.log`.
Its new isolated browser evidence is in `baseline-browser-release` in the
same directory.

| Suite | Passed |
| --- | ---: |
| Gate A and native Pulse Python | 51 |
| Platform contract Python | 16 |
| Platform contract JavaScript | 53 |
| Player Python | 14 |
| Player JavaScript | 22 |
| PME browser | 9 |
| Stage 4 browser | 15 |

The launcher ran 180 checks in total. The separate shell production build,
four model tests and Chrome checks for both shell variants also passed.
The schema and 16 structurally valid fixtures were checked independently
with a Draft 2020-12 validator.

The PME reload test now waits for the artifact command to finish and the
pending request to clear. The first run exposed this race and was superseded
by the successful run above. Expected failed resource requests in the PME
suite come from the missing source-map and deliberate bundle-failure tests.
Neither browser suite reported a content-security-policy violation. The selected encounter sidebar also updates its clock and accessible label after each committed projection.

A database identity is checked again inside the authority's write transaction.
A regression simulates an identity change between the preliminary check and
transaction acquisition. SQLite query handles are explicitly closed on Windows.
The Stage 4 900-second advance took 55.40 seconds end to end over HTTP, including commit. Reopening and rendering took 0.82 seconds. These timings are local observations and are not directly comparable to a native-only benchmark.

No commits or pushes were made.
