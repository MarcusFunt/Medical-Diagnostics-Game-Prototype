# Pulse adoption and Stage 2 decision gate — 2026-11-24

## Recorded owner decision

The project owner explicitly directed: "Adopt the repaired Pulse engine as the game's physiology backend. proceed with the Gate A adapter next, followed by Patient Monitor Engine integration."

Adopt the tested repaired native Pulse 4.4.0 commit a1b46e061e400209cc5782068709153c7d487fbf, derived from upstream 5e29e5b13710a08cec90874be7d36ecb192ebcda. Evidence: 08-pulse-cardiovascular-repair-verification-2026-11-24.md. Runtime at D:\pulse-stage1-20261124\build-cv-fix\install; isolated Python 3.11.4 with protobuf 7.35.0; generated states must contain both oxygen-history fields. Never attach an old unpatched state to an active encounter by reinitializing it. No upstream submission or production/clinical validity claim.

The owner authorizes the sequence Gate A adapter, then PME. This does not by itself settle the four distinct policy choices expressly required at the Stage 1 exit of Medical_Diagnostics_Game_Pulse_PME_Integration_Plan_v1.1_2026-11-23.md. The plan says not to infer those decisions. The following are proposals, not approved decisions.

## Proposed bounded Stage 2 decision set

1. Use existing implemented Gate A behavior at cf91caab7b1e369b7398706eecde5a33e0183404 for the engineering fixture, not blanket approval of draft v2.7. Preserve scheduler order disease_transition, action_effect, acquisition, processing, release, closeout with time/phase/ordinal ordering. Gate A owns clock, receipts, orders, release, submission and scoring.
2. Event-driven clinical time for the first integration: always-visible monitor; frozen clinical time when idle. Explicit authorized committed time-advancing commands drive Pulse. PME manual/paused; illustrative trace must be labeled. A trusted real-time scheduler can be a separately approved follow-up.
3. Exact integer millisecond Gate A clock; use measured 20 ms Pulse integer ticks, persist remainder and normalize origin. For ordinary time advance, Pulse is at the last completed tick, not rounded forward. For any event requiring exact Pulse observation/effect off grid, reject atomically with explicit unsupported status. No case-level quantization exceptions until explicitly mapped and approved. Preserve source and encounter times; 19+1 ms advances precisely one tick.
4. First engineering fixture only: learner monitor allowlist HeartRate (beats/min), SystolicArterialPressure and DiastolicArterialPressure (mmHg), RespirationRate (breaths/min), with revision, source timestamp, status and synthetic/unvalidated label. All other Pulse channels unavailable, not invented. Luna retains existing authorized facts only; no Pulse measurements in Luna until separately authorized. No raw checkpoint or hidden answers in browser/model.

## Next implementation once decisions are confirmed

At the current code baseline, SQLiteAuthority.execute begins BEGIN IMMEDIATE and validates authorization/idempotency; _advance traverses scheduled boundaries but lacks physiology stepping. backend.py release_due currently runs separately after wait and on bootstrap. Stage 2 must bind a binary Pulse checkpoint BLOB, typed observations, and due release to the same canonical transaction and verify rollback, duplicate/stale command, concurrent wait, restart, corrupt snapshot, off-grid boundaries, and read-only projections with real native Pulse. Do not rely on bootstrap repair. Existing non-Pulse fixtures retain behavior; new engineering profile opt-in. After Stage 2 passes, use pinned PME aa79eb072654b4e0db2a38939a933803729e373d as disposable presentation, not a clinical authority or source of diagnostic ECG.

## Scope and state

Stage 1 native persistence evidence passed; Stage 2 application changes not started pending explicit policy confirmation. The synthetic Fixture-A/T artifact is unchanged, AF candidate remains inactive, no treatment UI, no live-time scheduler, no push or merge to main. Separate research checkout untouched. Worktree inspected clean before this record.