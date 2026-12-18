# First platform work packet — validation

## Result

Steps 1–4 of the implementation plan are complete within the work packet's
scope. The new contracts, compatibility bridge, shell spike and read-only
Pulse probes are present on the local feature worktree. The existing player
remains unchanged. The broader P0, P1 and P2 acceptance gates remain open.

The worktree is `D:\projects\Medical-Diagnostics-Game-Platform` on
`feat/general-medical-simulation-platform`. Its base is
`f3a69cb07f66373d2965161db983899595a27153`. Changes are local and
uncommitted. No pull request was opened.

## Validation matrix

| Area | Check | Result and boundary |
|---|---|---|
| Baseline | Launcher doctor | Passed. Verified native binding, initial state and PME hashes |
| Baseline | Launcher test | Passed. 50 Gate A/native, 10 application Python and 21 Node tests |
| Baseline | Launcher browser tests | Passed. 9 PME and 14 Stage 4 checks, plus the same 81 nonbrowser tests |
| Contracts | Python | 11 tests passed, including 40 shared fixtures, canonical vectors, registry errors, isolated candidates, Gate A bridge and copied-database recovery |
| Contracts | Node | 42 tests passed, including the same 40 fixtures, invalid numbers and canonical vectors |
| Types | Generated file check and TypeScript | Passed. Generated schema types and valid fixture assignments typecheck |
| Shell | Production build and model tests | Passed. Four model tests cover clinical immutability, bounds, profile changes and monitor mapping |
| Shell | Chrome browser run | Passed for both implementations. Keyboard skip, navigation, 320 px and 640 px layouts, sandbox controls, missing targets, real pinned PME initialization and disposal, zero page errors |
| Pulse | Direct requests | 32 finite candidates from 33 requests at 0 s and 1 s. The intentionally unknown request remained missing |
| Pulse | Profile restore | StandardMale, StandardFemale and Bradycardic matched the one-second partition and restore comparison |

An independent Draft 2020-12 validator also accepted the schema and all
16 structurally valid fixtures in staging using jsonschema 4.26.0. The portable
validators additionally enforce semantic rules.

The existing Stage 4 browser suite separately checked actual 200% zoom,
keyboard recovery, lost responses and a 900-second native advance. The shell
spike checks narrow viewport widths and keyboard skip. A complete manual
screen-reader walkthrough for the new shell has not been performed.

## Contract and authority checks

The shared schema rejects unknown fields, unsupported versions, nonfinite
values, incorrect units and inconsistent times. A provider result cannot
release its own observations. Public projections reject future orders and
unreleased observations. Shared examples exercise missing values and valid
zero values separately. The TypeScript declarations are generated from the
same schema and checked against valid fixture literals.

Two versioned profiles and two investigations pass through the registry.
Tests reject conflicting ownership, missing dependencies, cycles, wrong
units, out-of-range values and unsupported restore. The fixture provider
returns immutable candidates and binds checkpoints to profile, provider and
seed. The Gate A bridge was tested before and after the legacy point release,
with stale revisions, replay and denied access. A legacy trace is rejected
until an artifact adapter exists.

The SQLite migration test uses a newly created legacy test database.
Migration and recovery create new files, rotate database identity and preserve
the legacy authority payload. Source bytes were unchanged. Existing targets,
source-equals-target requests and failed migrations were checked. No live
saved game was used.

## Shell evidence

The [browser report](evidence/shell/browser-report.json) records Chrome
159.0.8154.59, local timings and loaded script sizes. Screenshots in the same
directory show both implementations, result tables, sandbox controls and
320 px layouts, monitor views and unavailable states. The desktop and narrow
screenshots were visually inspected.
The [framework decision](ADR-002-shell-framework.md) records the tradeoff.
The browser timings are three sequential local loads, without statistical
performance claims.

The preview uses fixed engineering data. Its static trace is illustrative.
The optional PME renderer uses the existing monitor adapter and verified
bundle. The sandbox has local in-memory controls and a separate preview page.
It is not connected to the authority or a privileged developer API.

## Pulse evidence

The [field-level report](../../research/platform-components/2026-12-16-pulse-capabilities.md)
and [machine-readable results](../../research/platform-components/2026-12-16-pulse-capabilities-v1.json)
record names, units, sample values, profile hashes and restore checks.
The installed Python interface has no exposed assessment method. The native
source review is recorded separately from runtime observations. No native
patch or replacement build was made. Finite values are not proof of clinical
accuracy or a validated panel.

## Dependencies and decisions

The spike uses the lockfile in `experiments/platform-shell-spike`.
React and React DOM 19.3.1, Vite 8.4.4, plugin-react 6.3.1 and the React
types 19.3.4 and 19.3.0 are MIT licensed according to installed package
metadata. TypeScript 7.0.2 and Playwright Core 1.66.0 report Apache-2.0.
The lockfile records package integrity. The existing native identities are
listed in [the baseline](BASELINE.md).

The first TypeScript contract check encountered TS5112 because a project
configuration was present alongside explicit input files. The script now uses
`--ignoreConfig` and the final build passed. PowerShell's initial baseline
wrapper also treated normal Python stderr as an error. The rerun captured
the launcher exit status and passed.

## Commands and evidence

Run from the worktree root with Python 3.11 and Node 24.

```powershell
python contracts/generate_types.py --check
python -m unittest discover -s platform_tests -v
node --test platform_tests/contracts.test.mjs
Set-Location experiments/platform-shell-spike
npm ci --ignore-scripts --no-audit --no-fund
npm run build
npm test
```

The [shell README](../../experiments/platform-shell-spike/README.md) gives
browser reproduction instructions. The Pulse report includes its probe
command. The existing launcher commands are in [the baseline](BASELINE.md).

Full logs are under
`D:\MedicalGame-Platform-Evidence\20261216-platform-01`. The final
contract and build results are in `final-contracts.log` and
`final-spike.log`. The final shell browser evidence was generated under
`shell-LhsimC` and copied into the repository. The final Pulse output is
`pulse-capabilities-v1.json`. GitHub Actions was added for portable checks
and the shell build, but has not run remotely because this work is unpushed.

## Remaining work

General registry dispatch inside Gate A, multi-provider atomic commits,
production artifact storage, a production migration path and authoritative
developer commands still require implementation and tests. The clinical
workspaces beyond overview and results remain future work. The native
assessment binding, unit mapping and full clinical qualification are open.
No clinical case, diagnostic scoring, full assessment panel or new native
binary was introduced.

The next work packet is the generic waveform round trip and independent
provider harness, followed by isolated WFDB and 12-Lead Generator
qualification. The commit and pull-request work is the later packet in the
plan.
