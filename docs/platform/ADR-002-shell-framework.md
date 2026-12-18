# ADR 002 — Clinical shell framework spike

## Decision

Prefer incremental React with TypeScript and Vite for new workspace components,
subject to a later integration gate. Keep the existing player application and
its recovery behavior in place. The spike is an isolated local preview with
fixed engineering data and a separate sandbox page.

## Comparison

Both implementations use the same fixture model, CSS, result layout and the
existing PME lifecycle adapter. Both passed browser checks for keyboard skip,
320 px and 640 px layouts, sandbox controls and monitor disposal. The pinned
PME bundle was available during the run. The screenshots are under
`docs/platform/evidence/shell`.

| Measure | Existing-style JavaScript | React and TypeScript |
|---|---:|---:|
| Loaded script bytes, uncompressed | 20,341 | 240,121 |
| DOM content loaded, three local runs | 19, 13, 12 ms | 39, 17, 16 ms |
| Main build output, gzip | 2.44 KB | 70.42 KB |
| Shared monitor adapter, gzip | 4.75 KB | 4.75 KB |
| Browser page errors | 0 | 0 |

These are small, local, sequential observations in Chrome 159.0.8154.59.
They are not a controlled performance benchmark. The script total includes
the shared adapter and excludes CSS and the separately loaded PME bundle.
The production player has not been migrated.

The JavaScript route has the smaller initial footprint and fewer build
dependencies. React supplies component boundaries, typed props and
declarative state useful for the growing number of workspaces. TypeScript
also checks generated contract types and shared fixture assignments. This
benefit justifies a small incremental trial. Keep the existing request,
retry, session-reopen and monitor behavior under regression tests during
that trial.

## Scope and limitations

The sandbox changes in-memory fixture values only. It validates ranges and
the pressure ordering rule, and bounds preview time. It does not issue
authority commands or open a player database. Its time controls are a UI
preview. The fixed illustration is not a diagnostic ECG. The optional PME
view uses the existing adapter and is disposed when changing workspaces.
When the PME view is open, the fixed illustration is hidden. The observed
PME device-style respiratory readout could remain unavailable despite the
fixture containing a respiratory target. Its derived output needs separate
qualification.

No complete screen-reader walkthrough was performed for this spike.
The existing player has its own separate accessibility regression suite.
The spike's 640 px check is a narrow viewport check, and the baseline
Stage 4 suite separately exercised actual 200% browser zoom. Production
developer authorization, authoritative sandbox commands, draft recovery
and the full workstation suite remain future work.

## Reproduction

See `experiments/platform-shell-spike/README.md`. Reference documentation
includes [React incremental adoption](https://react.dev/learn/add-react-to-an-existing-project),
[Vite](https://vite.dev/guide/) and
[TypeScript noEmit](https://www.typescriptlang.org/tsconfig/noEmit.html).
