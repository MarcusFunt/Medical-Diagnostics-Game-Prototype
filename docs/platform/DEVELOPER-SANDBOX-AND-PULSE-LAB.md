# Developer sandbox and Pulse laboratory

The React workspace includes an opt-in developer sandbox for the pinned
constant engineering models. Its state, command receipts and checkpoints live
in a separate SQLite database. It cannot change a player encounter or a native
Pulse state. There is no clinical case editor.

## Local access

Set `GAME_DEVELOPER_TOKEN` to a randomly generated secret of 32 to 256
characters in the process that launches `game.ps1 start`. Developer access is
disabled when the token is absent or too short. For example, generate a
32-byte secret in PowerShell and keep it in the current process only.

~~~powershell
$bytes = New-Object byte[] 32
$rng = [Security.Cryptography.RandomNumberGenerator]::Create()
try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
$env:GAME_DEVELOPER_TOKEN = [BitConverter]::ToString($bytes).Replace('-', '')
~~~

Enter the token in **Developer sandbox** at the local workspace. Clear the
environment variable after stopping the server. Avoid storing the token in
source files, shell history, screenshots or logs. Sessions use an HttpOnly,
SameSite=Strict cookie, expire after 30 minutes and are revoked on sign-out.
The local server checks the request origin and its existing request token for
mutations. The token grants access to the local sandbox and is not a production
identity system. The server listens on loopback over HTTP.

By default the developer database is the player database path followed by
`.developer.sqlite3`. Set `GAME_DEVELOPER_DB_PATH` to use another file.
The backend rejects the player database itself and existing filesystem aliases.
Back up the two databases separately. Developer credentials are never saved in
either database.

## Controls and recovery

Select a registered model configuration, edit only its declared inputs and
units, or advance the clock in bounded increments. Pressure ordering and all
input bounds are enforced on the server. Run sends one explicit one-second
advance at a time while the page is open. Pause stops those requests. Selecting
a configuration resets its model and time.

Create a named checkpoint before an experiment. The comparison view shows saved
and current parameters. Restore verifies the checkpoint and its model identity,
then creates a new revision. A damaged current snapshot can be recovered from a
valid checkpoint. A damaged checkpoint is blocked. Export downloads the public
developer state as JSON.

Commands use a database identity, expected revision and idempotency key.
Conflicting edits refresh the state. If a response is lost, the tab retains the
same command for retry. A changed database blocks retry until the operator
checks the outcome and explicitly discards the saved command. The command log
and checkpoint list remain in the developer database across restarts.

## Pulse measurements

The `pulse-basic-v1` panel is available in **Investigations** when an encounter
has the pinned native Pulse continuation. Ordering schedules collection after
one second, processing after two and release after three. Private samples are
withheld until release. Collection restores an independent native engine from
the authority's checkpoint at collection time and verifies the clock and four existing vital
readings. It does not advance or modify the live engine.

| Output | Native request | Output unit |
|---|---|---|
| Blood pH | `BloodPH` | `1` |
| Hematocrit | `Hematocrit` fraction, multiplied by 100 | `%` |
| Red blood cells | `RedBloodCellCount` | `1/uL` |
| White blood cells | `WhiteBloodCellCount` | `1/uL` |
| Urea nitrogen | `BloodUreaNitrogenConcentration` | `mg/dL` |
| Glucose | `BloodConcentration`, Glucose | `mg/dL` |
| Creatinine | `BloodConcentration`, Creatinine | `mg/dL` |
| Hemoglobin | `BloodConcentration`, Hemoglobin, mg/dL divided by 1000 | `g/dL` |

The adapter requests explicit native count and mass concentration units.
Nonfinite, missing and out-of-guard values remain unavailable. Guards are
engineering bounds. They are not reference intervals or clinical validation.
No inferred electrolyte values, fixed platelets, clinical interpretations or
full native assessment panels are supplied. The pinned runtime and earlier
direct-request evidence are documented in
`research/platform-components/2026-12-16-pulse-capabilities.md`.

Released samples carry source time, revision, engine identity and a checksum.
The authority validates their binding on recovery and includes released panel
checksums in submission evidence. Submission closes pending panels.

## Verification

Run `game.ps1 test` with the pinned Pulse installation for the native tests.
The Python suite also exercises the adapter with a fake runtime without Pulse.
From `experiments/platform-shell-spike`, run `npm test` and `npm run build`.
Run `npm run test:developer-lab-browser` with an installed Chromium browser.
Set `WORKSPACE_TEST_NATIVE=1`, `GAME_PULSE_INSTALL` and `GAME_TEST_PYTHON`
to include the native laboratory workflow.
The tests cover access boundaries, bounded edits, unit conversion, release
timing, restart, duplicate commands, stale revisions, corruption and rollback.
The native tests qualify the specified pinned profile and sampled boundaries
only. They establish no clinical accuracy or general disease support.
