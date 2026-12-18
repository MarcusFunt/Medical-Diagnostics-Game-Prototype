# Workspace recovery

The authority stores each committed encounter and its continuation in one SQLite
transaction. Continuation version 2 binds the encounter identity, owner, revision,
lifecycle and every durable encounter field. The checksum detects inconsistent
or accidentally damaged data. It is not a signature and does not authenticate
a database against deliberate modification.

Version 1 saves remain readable when their original checksum, command receipts,
event history, lifecycle and derived debrief agree. A successful subsequent
command writes version 2. Reads and rejected commands leave the save unchanged.
Version 1 did not bind every field, so its original free-text content cannot be
independently verified. Keep a backup of older saves before migration.

A blocked encounter remains unchanged. Preserve the database and restore a known
good backup or investigate the mismatch before continuing. Provider execution
exceptions produce a bound failed result and end the affected order. Malformed
provider responses still fail validation and roll back the command. A failed
clock advance or checkpoint rolls back the transaction and returns
`provider_failed`. An unavailable or invalid restore returns `restore_blocked`.
