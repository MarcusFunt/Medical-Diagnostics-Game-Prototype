# Reconciled development baseline — 27 December 2026

## Decision

Use `main` at the reconciliation base `e299e03ed46c92ccafc566662ef7a9dc8571c646`, plus this documentation and inventory commit, for subsequent work. The baseline contains the committed histories found in the initial audit. No old branch was merged wholesale and no original worktree was cleaned or reset.

The clean reconciliation worktree on Marcus-Computer is `D:\projects\Medical-Diagnostics-Game-Reconciled-Baseline-20261227`. The original prototype checkout contained uncommitted changes and was preserved. Do not use its old working files as the new baseline.

The original local main was renamed to `archive/reconciliation-20261227/original-local-main` with its six uncommitted entries intact. The clean worktree now checks out local `main` tracking `origin/main`. Four recovered commits also have local archive branch names.

## Scope and evidence

The initial audit fetched origin without pruning and compared all local branch tips, remote-tracking tips and worktree heads with the then-current `origin/main`. It also queried the actual GitHub heads. The [inventory](RECONCILIATION-INVENTORY-2026-12-27.json) records the exact SHAs, divergence, worktree status and file-level review decisions.

- 28 local branches and eight GitHub branches were inspected. All tips were ancestors of, or equal to, the baseline. Their committed work was already reachable from main.
- 30 worktrees were inspected. 24 were clean and six contained changes, including the adult physiology work started in this session.
- The two older source worktrees contained 36 changed files. For 28, the work was already present in main or a three-way merge produced main unchanged. Six files conflicted and two new-file paths collided.
- The repository contained four unreachable commits and no active stash. They are retained under local `refs/archive/reconciliation-20261227/` references and in the verified backup bundle.
- No branch or worktree was deleted. GitHub history was not force-pushed.

## Preserved work

The following archive branches retain the exact worktree snapshots as commits on their original parents. They are reference copies and should be reviewed before any cherry-pick.

| Snapshot | Commit | Location |
|---|---|---|
| `archive/reconciliation-20261227/main-working-tree` | `7b11abf3003a9b4805f6c516cf0069b17d6b6626` | Local and GitHub |
| `archive/reconciliation-20261227/evening-ui-working-tree` | `de03aca918d86729c102e70b0c1e6de060c39c19` | Local and GitHub |
| `archive/reconciliation-20261227/adult-physiology-m0-m1` | `f2dc57edfb0f4b31937cc39af14ef8e9fb6327d9` | Local and GitHub |
| `archive/reconciliation-20261227/gui-evidence-20261225` | `f5de5685a57913f3dc838ee8b7a16eee65edc88d` | Local only |

The GUI snapshot contains 1,210 untracked evidence files, about 194 MB before compression. It is intentionally kept local to avoid publishing raw screenshots. The two preview worktrees also contained one runtime PID file each. Their original files and raw backups remain local.

The local backup directory is `D:\projects\Medical-Diagnostics-Game-Reconciliation-20261227-131710`. It contains a verified `all-snapshots.bundle`, the earlier all-ref bundle, raw per-worktree ZIPs and a SHA-256 manifest. The raw archives preserve line endings and untracked files. Recovery references can include old attachments, so they were not published.

## Source decisions

The old prototype's `clinical_cases.py` conflicted with the current file. Its history scoping, strict model-output checks and acute rubric changes have evolved in main. The current implementation includes version-aware history handling and the v3 rubric. The existing grounding tests cover unrelated history, partial evidence and wrong diagnoses. The old implementation was preserved on its archive branch and was not applied over the newer code.

The evening UI worktree also conflicted in `clinical_cases.py`, the workspace package manifest, `clinical-workspace.tsx`, `workspace.css` and `workspace.tsx`. Main already contains the overlap practice scripts, sample comparison and model-horizon display. The two colliding verification scripts differ only by a trailing blank line. The newer main versions were retained. No stale UI files were copied over the current workspace.

The adult physiology changes are a separate work in progress. They are preserved on the archive branch and have not been integrated into the reconciled baseline. Its targeted tests and full Python checks passed, but the timing and save-identity limitations recorded in its report remain open. Resume that work only after this baseline is accepted.

## Verification

The clean baseline code at the base SHA was checked on Windows with Python 3.11.4 and Node 24.15.0.

- Gate A: 690 tests passed with 26 skipped.
- Platform: 82 tests passed with one skipped.
- The capability matrix check passed.
- The focused clinical grounding suite passed nine tests.
- After `npm ci`, the workspace Node suite passed 160 tests and the production build passed.
- Native Pulse, live model and browser end-to-end checks were not run for this reconciliation.

The archived adult physiology work independently passed 695 Gate A tests with 26 skipped, 82 platform tests with one skipped, its five new targeted tests, and its inventory checks.

## Recheck and resume

From the repository root, run `python tools/reconciliation_inventory.py --base origin/main --remote origin` to inspect current refs and worktree counts. The command is read-only and does not fetch. Fetch origin separately when a current local tracking reference is needed.

Work from the clean baseline worktree. Before importing an archive change, compare its commit with its parent and the current main version, identify any newer equivalent, and run the relevant tests. Keep private evidence and recovery attachments local unless their contents are reviewed for publication. Do not delete the old worktrees or archive branches as part of routine cleanup.
