# Platform work packet baseline

## Source and worktrees

The work packet was started on 16 December 2026 on Marcus-Computer. The
canonical reconciled worktree at
`D:\projects\Medical-Diagnostics-Game-Reconciled` was clean on
`docs/general-simulation-platform` at
`a9ff96f0f01b70172e74bbd18ba9009173f8dc26`. After fetching, `origin/main`
resolved to `f3a69cb07f66373d2965161db983899595a27153`. The two commits
have the same file tree. The new worktree
`D:\projects\Medical-Diagnostics-Game-Platform` starts at that main
commit on `feat/general-medical-simulation-platform`.

The original checkout, reconciled worktree, former playable slice, Gate A
worktree, recovery material and native installations were preserved. No
repository reset, cleanup, force push or live database migration was performed.
No applicable AGENTS.md was found in the repository. The uploaded project
instructions were followed.

## Fresh baseline

The launcher was run from the new worktree with an external evidence directory
and isolated browser test data. These are fresh results.

| Check | Result |
|---|---|
| `game.ps1 doctor` | Passed. Python 3.11 x64, Node 24.15.0, native initial state restored |
| `game.ps1 test` | Passed. 50 Gate A/native, 10 application Python and 21 Node tests |
| `game.ps1 test -BrowserTests` | Passed. The same 81 tests plus 9 PME and 14 Stage 4 browser checks |

The browser run also checked keyboard paths, actual 200% zoom, 320 px layout,
lost responses, recovery and the native long advance. The PME failure test
intentionally generated failed resource requests. Its result has no CSP
violations. PowerShell captured Python's normal stderr as native command
diagnostic records in the log. The launcher's exit status was zero.

The external evidence is at
`D:\MedicalGame-Platform-Evidence\20261216-platform-01`. The main logs are
`doctor.log`, `test-rerun.log` and `browser-rerun.log`. Browser result JSON
and isolated screenshots are under `browser-artifacts\pme` and
`browser-artifacts\stage4`. The full external directory can contain temporary
browser profiles and test databases and should remain outside Git.

## Dependency identity

| Component | Verified identity |
|---|---|
| Pulse installed binding | SHA-256 `98d508df18094801477c9cd49bd18cefda2cd791089f62abb4882d6ce92dcc86` |
| StandardMale initial state | SHA-256 `796bf4253381c249ea8d0a1e15f106024a7a321c76495ecbeda0a6b93949ab91` |
| PME bundle | SHA-256 `4899f6454a770362b3db426ab10cfa73e18f5b03a33b315b864d31429af287f4` |
| Pulse binary identity | `a1b46e061e400209cc5782068709153c7d487fbf` |

The recovered Pulse source has a different commit identity from the tested
binary. The installation was left unchanged. See `tools/pulse/README.md` and
the [capability report](../../research/platform-components/2026-12-16-pulse-capabilities.md).
