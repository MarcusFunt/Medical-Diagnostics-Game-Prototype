# Medical Diagnostics Game — overnight handover

**24 December 2026, Copenhagen time.** Local development on Marcus-Computer only.

- Branch: `pip/overnight-20261224`
- Worktree: `D:\projects\Medical-Diagnostics-Game-Overnight-20261224`
- Final verified code checkpoint: `ef870153ecb1a1fc2ad38e1eac739c8f21814992`.
- 39 local code/checkpoint commits from the baseline (including the first checkpoint of six preexisting working-tree changes), followed by two documentation-only handover checkpoints.
- Original main is still `851e36e32ea9921993736f6bea23d9dc0e363250`; six preexisting uncommitted file contents verified unchanged. No merge, push or deployment.
This is a fictional educational software prototype, not a medical device,
clinical decision tool or validated substitute for medical training.

## What changed

- Reusable, independently varying clinical mechanisms: anaemia, acute volume/glucose, combined chronic anaemia and acute metabolic physiology, respiratory gas exchange, metabolic acid-base, renal clearance, cardiac pump/filling, hepatobiliary injury/excretion, coupled cardiorenal and sodium/water balance. Several mechanisms coexist rather than every case being a fixed list of values.
- Ten modern case families (v5–v14) now participate in mixed practice. Four earlier focused contracts and older practice formats remain available. Measurements have deterministic bounded acquisition variation where supported, derived values are recomputed from rounded released primitives, and historical chart observations remain separate.
- Evidence grading now reasons about the actual selected diagnosis and cited released observations. Reference correctness, evidence sufficiency and investigation completion are distinct. A new judgment-practice format allows justified deferral, rather than forcing a learner to guess a hidden reference when no modeled pathway is supported.
- Timed results, examination and grounded history are connected to the same fictional state within each family's capability boundary. Unsupported investigations return unavailable rather than an invented normal. Written reports are not represented as real diagnostic images.
- Internal reliability: strict public projection checks; retained exact request on ambiguous committed readback; preserved authority ownership and state/catalog boundaries; native engineering providers and historical replay preserved. Workspace bootstrap now reads a batched, authorized snapshot and avoids redundant full state loads.
- Usability: dedicated searchable case library, status filters and existing public presenting complaints; learning progress counts only validated completed fictional cases; serial measurement comparison; searchable evidence citation browser with actual released values, collection context, keyboard access, compact phone navigation, and a visible 64-citation limit. An actual 65-observation stress case selected 64, disabled the next, allowed replacement, retained all 64 across reload and submitted through the normal authority.
- Developer tools: reproducible population distributions, rubric invariant checks, strict aggregate reference comparison and synthetic workspace benchmark. No new patient data imported, normal saves accessed, credentials used, external model API calls made, or changes applied to the running game. Existing packaged engineering/reference regressions remain separate from authored clinical case truth.

## Why it matters

The game is much closer to the user-led diagnostic workflow: ask questions, examine, order tests, wait for their collection and release, compare serial values, select and defend a conclusion, or acknowledge uncertainty. The system retains a separate developer physiology path rather than confusing native Pulse engineering conditions with authored case truth.

## Quantitative audit

The complete synthetic population baseline covers 20 distinct model/protocol versions, 100 seeds each, 2,000 fictional versioned encounters, 6,000 state-time snapshots and 39,750 panel observations, across 195 version/reference groups. Some seeds are deliberately reused across versions; these are not independent patients or prevalence estimates. 836 constant group/time hints are queued for developer review, especially blood pressure and oxygenation; intentional state restrictions are not necessarily defects.

The fictional rubric stress audit evaluates 157 encounters and 1,782 alternative public labels. No uncited binding, incorrect alternative-correct grading, or cross-family support invariants were violated, and all 157 stored reference feedback records were restored exactly. A standardized additional interview increased fully supported reference selections from 90 to 110 while the released test values were held fixed. Thirteen encounters still had no modeled supported conclusion. Of ten judgment-practice family examples, one appropriately deferred and nine were not credited because modeled support was already available. These are engineering findings, not clinical sensitivity, specificity or educational effectiveness estimates.

The optional reproduction queue repeats the aggregate exactly, identifies 47 unsupported-reference versioned cases, and maps the 13 fully inconclusive cases to seven distinct family/seed pairs. Repeating timed chemistry in seven versioned metabolic/renal cases provided at least one supported conclusion in three, and full reference support in one. The [targeted review](AMBIGUOUS-CASE-REVIEW-20261224.md) distinguishes deliberate overlap from missing observation capabilities and proposes next research.

A separate high-bound seed stress pass covered all 20 model/protocol versions at three unusual large seeds: 60 additional fictional cases, 676 alternative label checks and 60 exact restorations, zero invariant findings. Sixty invalid-seed values were rejected. Three cases had no supported modeled conclusion; this is not a clinical defect count. See [high-bound review](EXTREME-SEED-REVIEW.md).

## Verified engineering checks

The full native verifier026 passed on the final code candidate at 07:26:11
CET, using pinned Python 3.11 x64, Node 24.15 and the already installed
native components. The same browser workflow visually checks the new case
library, filters, compact phone layout, evidence previews and persistence,
judgment practice, learning progress, and no external page requests.

| Suite | Tests run | Outcome |
| --- | ---: | --- |
| Native Gate A | 443 | Pass; 2 optional waveform adapter skips |
| Platform Python contract | 34 | Pass |
| JavaScript platform contract | 58 | Pass |
| Player Python | 42 | Pass |
| Player JavaScript | 44 | Pass |
| React workspace unit/model | 99 | Pass |
| Actual cross-language public projections | 522 | Pass, 87 generated cases at six stages |
| Vite/TypeScript build and full Chromium clinical workflow | — | Pass |
| Actual 65-observation citation stress | — | Pass |
| New standalone verification launcher, pure mode | — | Pass |

These suite counts are not added as a number of unique tests because suites
may overlap. The initial local Gate A baseline had 233 tests (2 optional
skips), now 443, i.e. 210 additional tests in that suite. On the preceding
case-library checkpoint, all five expanded browser suites also passed,
including exact lost-response recovery, stale review checks, cross-tab draft
conflict/database identity, mock interview availability, synthetic native
synchronized physiology, developer authorization and native laboratory
release. The final candidate was independently rechecked with the new standalone native browser launcher. **All seven browser suites passed**, after pinned-native doctor, production build, 99 workspace unit/model checks and 522 actual projections. Pass times (CET): clinical 07:32:57; workspace/provider/native/legacy 07:37:13; drafts 07:38:01; mock interview 07:38:19; developer/native lab 07:38:52; 65-citation stress 07:39:10; synthetic synchronized physiology 07:39:34. The optional recorded PTB-XL portion and recorded waveform-adapter browser path were deliberately excluded; earlier packaged reference regression tests were preserved. All 12 final source hashes matched the candidate recorded during this check.

A previous dashboard browser workflow passed all assertions but failed a
Windows temporary SQLite cleanup, detected and corrected by waiting for the
actual refresh and own server exit; complete retry passed. Failed attempts
are retained in the verification ledger rather than counted as passes.

The heuristic scan of changed/added source paths did not find common token,
private-key patterns or suspect database/credential filenames. This is not
a comprehensive security audit. No normal database or running service was
modified. Remote GitHub CI has not run on this private branch.

## Local reliability and performance

Actual post-dashboard benchmark: five warm, in-process reads at each of
10, 30 and 60 lightweight fictional encounters (half completed, one CBC),
median 110.57 ms, 165.38 ms and 265.01 ms. All cases and learning-progress
counts match; exactly one authority state load per bootstrap. Earlier
shadow before/after comparison showed a reduction from three loads to one.
Do not treat these directional local measurements as browser/network latency
or service-level guarantees; long artifact-heavy histories were not tested.

## Remaining priorities

1. Review the ambiguous synthetic reproduction cases (especially overlapping cardiac, renal, metabolic and respiratory observations). Distinguish intentional uncertainty from missing evidence pathways; preserve immutable prior versions rather than silently making the grading easier.
2. Compare the fictional distributions with carefully matched, reviewed **aggregate** clinical references. Match method, unit, cohort, clinical setting, time and treatment context. Do not mix ward/ICU or arbitrary chart observations and do not tune for superficial diagnosis separation. The new comparison tool is descriptive, not a calibration engine.
3. Expand physiology and clinical validation gradually. Review blood pressure and gas-exchange variation. Improve cross-system feedback and real imaging/waveform integration only when evidence and measurement models support it; existing native Pulse and simulated authored cases are distinct.
4. Independent human/clinician review of model assumptions, case realism, evidence pathways, uncertainty and user experience. Automated tests cannot establish clinical or educational validity. Keep the existing root player as the default until manual and deployment reviews are complete.
5. Measure larger, artifact-heavy and long-interview histories before restructuring storage. The new batch snapshot removes redundant loads, but full serialized authority state still grows with histories. A per-encounter/event storage redesign should be evidence-driven and preserve atomic revision binding and replay.
6. Maintain versioned fixtures and replay compatibility. Review and integrate the isolated branch only after approval; keep current production database and running service untouched until that decision.

## Manual review and rollout gate

The working branch remains isolated; it has not been merged, pushed or
started as the normal game. For manual review, open a **new Windows PowerShell
terminal** (close it after review), verify that port 18790 is unused, and keep
both databases and the local app-data directory separate. The native and
frontend build already exist in the isolated worktree.

```powershell
Set-Location 'D:\projects\Medical-Diagnostics-Game-Overnight-20261224'
Import-Module (Join-Path $PSHOME 'Modules\Microsoft.PowerShell.Utility\Microsoft.PowerShell.Utility.psd1') -ErrorAction Stop
$review = Join-Path $PWD ('.local\manual-review-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $review | Out-Null
$env:LOCALAPPDATA = Join-Path $review 'localappdata'
New-Item -ItemType Directory -Path $env:LOCALAPPDATA | Out-Null
$env:GAME_DEVELOPER_DB_PATH = Join-Path $review 'developer.sqlite3'
Remove-Item Env:GAME_DEVELOPER_TOKEN -ErrorAction SilentlyContinue
.\game.ps1 start -Port 18790 -Database (Join-Path $review 'encounters.sqlite3')
```

Then open `http://127.0.0.1:18790/workspace/`. The isolated startup smoke
passed at 07:46:22 CET: root player, workspace and fresh public bootstrap
all returned HTTP 200; only the new test database was created and the test
listener was verified stopped. A first fresh app-data run exposed a Windows
PowerShell utility-module discovery issue; the explicit pinned-shell module
import above resolves it. An intermediate automated cleanup attempt timed
out; the exact temporary listener was subsequently stopped, and a fresh
run completed with checked shutdown. No normal database, saved credentials,
external model calls or live service were used. Stop with Ctrl+C in the
new terminal when finished; do not sign in to a model for this smoke test. Select
case library, start a familiar and an unfamiliar mixed case, verify question
answers, examination, timed acquisition, serial comparison, evidence review,
uncertainty, result review and reload. The existing root player remains the
engineering fixture entry point. Do not expose the isolated service to the
internet or replace the running version without an approved rollout.

## Evidence

- `docs/platform/CASE-CAPABILITY-MATRIX.md`: exact 14 focused contracts, six mixed-practice protocols and implementation coverage.
- `docs/platform/OVERNIGHT-DEVELOPMENT.md`: detailed checkpoint-by-checkpoint engineering and verification record.
- `docs/platform/FICTIONAL-VALIDATION.md`: reproduce synthetic audit and strict aggregate comparison.
- `docs/platform/RUBRIC-AUDIT-JUDGMENT-20261224.md`: final rubric audit group breakdown.
- Local proof directory `.local/overnight-final-audits/`: raw population aggregate JSON, offline 0 h and 6 h HTML distribution reports, selected six-panel PNG plot, rubric aggregate JSON; no real records.
- Native/provider and browser verifier directories `.local/overnight-verify-*`: reproducible commands, logs, result markers and selected screenshots.
