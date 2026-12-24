# Adult renal assessment v10

This new explicit case family uses the scoped case capability registry.
The volume-related hypoperfusion and tubular injury pathways may occur
independently or together. The underlying model is fictional, bounded and
not a validated model of real AKI, a clinical diagnosis engine, an eGFR
calculator or a treatment model. Existing case versions and both mixed
practice protocols remain pinned.

## Case and observations

The computer tracks effective clearance privately, with one-compartment
creatinine and urea accumulation after a step in modeled renal clearance.
Urine-flow reserve varies independently; the instantaneous flow proxy is
not exposed as a measured timed urine output. The patient may report
reduced urine or difficulty drinking, with overlapping patterns.
Background CBC and chemistry are synthetic, including a bounded
compartmental concentration shift for CBC/albumin/protein. No unmodeled
ABG, ECG, urine chemistry, renal imaging or unrelated test is released.

The learner can obtain a full blood count, chemistry, prior creatinine
chart retrieval and a fictional written sediment report. A historical
result records its age in days, independent of in-encounter retrieval time;
the UI distinguishes chart checked from newly collected. If no prior
result exists, it is explicitly unavailable, with no numerical value.
Granular casts and renal tubular cells overlap between profile labels.
General appearance/vitals and a scoped cardiovascular measurement are
available; unmodeled exams are not offered. Unrelated or unmodeled
patient-history questions yield uncertainty rather than invented histories.

## Evidence and persistence

Grading separates model reference labels, selection/workup and cited
evidence. The renal dysfunction pathway requires visible raised
creatinine or a difference from a valid prior or distinct serial sample.
The thresholds are illustrative markers, not diagnostic staging rules.
Volume-related hypoperfusion support also requires compatible subjective
history and examination; tubular-injury support requires compatible
sediment. A prior value days or months ago does not prove acute timing,
and neither one sediment result nor BUN ratio proves etiology. Incomplete
evidence can support the unspecified renal-dysfunction choice; a guessed
correct label without evidence is not credited as evidence-supported.

CBC/chemistry use the existing snapshot-bound laboratory capture. Written
prior-record and sediment reports have scoped restore checks reconstructing
the exact report, support fields and capture event; they cannot be silently
edited. Previous case snapshots, acquisitions, order labels, timings and
diagnostic catalogs have golden regressions. Source evidence and synthetic
sweeps are documented in OVERNIGHT-DEVELOPMENT.md.

## Verification so far

Six focused authority tests passed (explicit model scope, unavailable
history, private flow, missing prior chart, distinct sample times, invalid
units/duplicates, repeated restore, tampered written record rejection,
correct dual-label and incomplete-evidence grading). The measured and older
case golden regression passes. Player and client red-first route tests
passed after explicitly adding the launch option; production build passed
before final historical table wording polish. Full native/contract/player/
workspace/browser verification is running; do not mark complete yet.

### Renal integration verifier and real browser finding (03:38 CET)

Native 010 passed Gate A 338 tests (2 optional skips), generated contracts,
platform Python 34 / JS 58, player Python 26 / JS 42, production build and
workspace 71 tests. Actual browser reached the new scenario, orders, CBC/
chemistry/sediment/prior-chart retrieval, but failed at Confirm submission:
new renal diagnosis could not be persisted by the browser's hardcoded
draft catalog. This was an actual source bug, not simply a test selector.
Reproduced red in new test. Draft storage now validates bounded identifier
syntax instead of duplicating the authority's diagnosis catalog; actual
review and server submission still require membership in the current
versioned catalog. Malformed, whitespace or oversized IDs are rejected.
Two new focused tests pass, full workspace 73 JS tests and production build
pass on the repaired frontend. Browser test now explicitly verifies the
renal diagnosis survives draft save/reload before confirming.

Browser-only durable rerun is launching in .local/overnight-verify-010-browser-retry.
Do not commit this candidate before it passes. Native/other backend source
unchanged since full native 010 pass; only frontend draft and test changed.
The original main and six dirty source hashes were reverified unchanged
at 03:32 CET. Branch verified HEAD remains 6fa2137 until browser passes.

Follow-on tasks:
1. Add read-only repeat laboratory comparison in workspace: group exact
   analyte+unit from public released evidence, exclude future/invalid/
   duplicate IDs, sort by actual source time, keep prior chart record
   separate and deduplicate re-retrieval. Explicit prior creatinine mapping
   only; no unit conversions. Show table with source/method/evidence IDs
   and unconnected scatter points over current collection-time axis only.
   No inferred trajectory, diagnosis, or missing-as-zero. Scope to current
   encounter. Review submission should also label historical chart checks
   as retrieval, not acquisition. Test grouping/time/method/invalid/same-time
   semantics, then actual Chromium repeated CBC/chemistry display and reload.
2. Consider explicit mixed-practice/3 expanded six-family practice,
   with renal CBC/chemistry variation and union diagnoses. Do not alter
   v1/v2 family selection or case identity. New family hash/route, protocol
   binding pinned to new version; old fingerprints pass. Need ensure any
   selected cross-family diagnosis is safely graded as unsupported rather
   than KeyError; v9 and new renal grader use local catalog today. Avoid
   noise on historical or written reports. v10 focused golden fingerprint
   (three seeds, 0/2/6 h, managed captures):
   3187a3cc6e55785fefda7918579bc3ede8db60b4b6c43263ff7fabfda9a3689a.
   V10 focused metadata (ordered investigations, examinations and diagnosis
   labels) SHA-256 f15e69cc55673426994e4a6bcad9cfd7e4dcdd98aff49e6a09d4888813672393.
3. Review clinical projection validation at client bootstrap: shallow
   envelope currently accepts malformed clinical bodies; a safe validator
   should preserve pending mutation recovery if refreshed projection is
   invalid, rather than clear the request prematurely. Keep restore_blocked
   behavior and legacy player intact. Then consider a distinct cardiac
   physiology case family with source-based qualitative mechanisms, only
   modeled investigations, and an independent reviewed ECG/echo scope.

### Playable renal assessment verified (03:41 CET)

The corrected full Chromium clinical workflow passed at 03:41:15 CET,
including renal route, scoped orders, historical chart retrieval wording,
sediment and creatinine, durable renal diagnosis draft and reload, reviewed
submission and feedback reload. Backend native Gate A 338 tests ran (2
optional skips), generated contracts, platform Python 34/JS 58, player
Python 26/JS 42 passed in verifier 010. The only original browser failure
was the real local diagnosis catalog bug; final frontend workspace 73 JS
tests and build passed, then full browser retry passed. All old replay
fingerprints remain exact. The complete renal v10 family and draft
architecture fix can now be checkpointed locally. Next: read-only
longitudinal measurement comparison and historical review provenance.
