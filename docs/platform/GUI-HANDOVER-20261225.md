# Medical Diagnostics Game — GUI development handover, 25 December 2026

## Delivery

Development stopped at Marcus's request. The final implementation commit is `422adf572f49aaefa4e5f0abd72b18a6887d162d`; the subsequent documentation-only commit records this handover. All 13 GUI commits are on [pip/overnight-20261224](https://github.com/MarcusFunt/Medical-Diagnostics-Game-Prototype/tree/pip/overnight-20261224), retaining the preceding clinical/game development on the same branch. The [exact implementation snapshot](https://github.com/MarcusFunt/Medical-Diagnostics-Game-Prototype/tree/422adf572f49aaefa4e5f0abd72b18a6887d162d) is immutable. GUI baseline: `c66205f20a577e94dcad08dae880f753ce44ed24`. Net GUI diff: 39 files, 1,957 insertions, 111 deletions. The remote main was verified unchanged at `851e36e32ea9921993736f6bea23d9dc0e363250` after the final code push. No merge, PR, live-game deployment, or real-patient data changes were performed. Automation is paused; no continuing work is scheduled for this task.

## What the player gets

- A substantially more graphical 2D clinical game, with original Blender Cycles artwork for the training ward, laboratory and clinical reasoning desk, rather than a full 3D runtime. The artwork is decorative, fixed between cases and not clinical evidence.
- Direct launch of the existing recommended fictional practice from the first screen without scrolling, respecting search filters and resumable encounters. Existing practice cards, protocol selection and case library remain available.
- An interactive patient room with four labelled assessment stations, patient summary and bedside measurements drawn from existing released observations. Laboratory dispatch shows actual pending/released counts.
- A clearer desktop interview, investigation and reasoning layout, compact two-row phone navigation (44 px touch targets), focus/jump controls and keyboard access. All important actions still use the existing game commands.
- A chronological activity feed, evidence notebook and pinned-source tray with exact, read-only source inspection, unpinning, persistence and up to 64 citations. No suggestions are ranked by diagnosis.
- Optional visual reference-interval tracks from exact reported values and two-sided reference intervals: fixed bounds for repeated results, explicit off-scale arrows, original exact values and units, no new diagnostic classification. Ambiguous/contextual inputs are omitted.
- Graphical feedback and accurate progress charts. The prior false conflict between omitted optional fields and equivalent empty strings in a submission was fixed and regression-tested.

## Commits

| Commit | Scope |
|---|---|
| `fcd14e8` | Clinical navigation and patient chart |
| `91b9be2` | Interview/reasoning layout and false submission conflict fix |
| `254f9af` | Illustrated ward and diagnostic stations |
| `0e3a3bd` | Cycles-rendered hospital diorama and bedside/lab status |
| `8d446ef` | Scorecards and proportionally correct progress charts |
| `f645247` | Interactive room hotspots and responsive assessment stations |
| `72fe99f` | Original lab and reasoning desk artwork |
| `53ce616` | Exact lab reference interval tracks |
| `88cd4f6` | Timeline, evidence notebook and Linux narrow-report overflow correction |
| `c0491df` | Compact mobile navigation and jump controls |
| `b97fa4c` | Stable interval bounds and off-scale readings |
| `5f5ff9a` | Pinned evidence/source viewer with exact citations |
| `422adf5` | First-screen recommended practice launch |

## Verification and reproduction

The final code built successfully and passed all 160 frontend tests. The production clinical GUI workflow passed in both native Windows and WSL Linux Chromium at desktop 1440 px, phone 390 px and narrow 320 px. The final Linux pass additionally checked 23 actual fictional saved encounters, 32 published cases, search/reload and bounded library windows; keyboard tests passed 66 responsive section/width checks across focused and shared practice. The immediately preceding milestone passed the full clinical browser workflow across 20 routes, citation-limit stress, draft persistence/recovery/conflicts, evidence annotation, focused judgment and keyboard checks; pinning an actual patient reply and released lab report was tested through reload, source inspection and final submission. Earlier in this GUI block, 840 cross-language projections and the then-current 19 browser suites passed. These are milestone-specific results, not a claim that every earlier suite was rerun on the final SHA. GitHub CI for the final code is separately traceable at [Engineering regression](https://github.com/MarcusFunt/Medical-Diagnostics-Game-Prototype/actions/runs/51854229072) and [Platform contracts](https://github.com/MarcusFunt/Medical-Diagnostics-Game-Prototype/actions/runs/51854229053). The final status is reported separately after checking the exact run results. The preceding completed milestones passed hosted CI except the reference-track change's first Linux run, corrected in `88cd4f6` and verified on both platforms. No live patient or clinical validation is implied.

Reproduce on Marcus Computer from an isolated checkout of the exact implementation SHA, with Node 24+ and 64-bit Python 3.11:

```powershell
Set-Location 'D:\projects\Medical-Diagnostics-Game-GUI-20261225'
Set-Location 'experiments\platform-shell-spike'
npm ci
npm run build
npm test
npm run test:gui-presentation-browser
npm run test:library-scale-browser
npm run test:workspace-keyboard-browser
```

The browser scripts use disposable fictional databases. For full regression coverage, see the root `game.ps1`, `tools/verify-workspace.ps1`, and both GitHub workflows. Local native prerequisites are documented in the root README and pinned launcher. Do not reuse the live database for evaluation. An existing older fixture-only preview remains available on Marcus Computer at `http://127.0.0.1:8791/workspace/` (`c0491df`); it is not the final build. To inspect the final implementation, build the exact version as above, go to the root, pick an unused port and fresh database path, and run (example):

```powershell
.\game.ps1 start -FixtureOnly -PythonPath 'D:\pulse-stage1-20261124\venv-isolated\Scripts\python.exe' -Port 8792 -Database 'D:\projects\Medical-Diagnostics-Game-GUI-20261225\gui-evidence\handover-fixture.sqlite3'
```

Open `http://127.0.0.1:8792/workspace/` on the PC. This is a launch instruction, not a claim that port 8792 has been started or that the app is remotely reachable. The original engineering player remains at `/` and model lab at `/models/`; the canonical clinical React player is `/workspace/`.

## Where everything lives

- Source: `experiments/platform-shell-spike/workspace/` (React components, stylesheet, original artwork); visual/keyboard tests are in the same folder. `experiments/playable-slice/server.mjs` serves the small, explicitly named art assets locally. No new dependencies or relaxed CSP.
- Artwork and reproduction: `experiments/platform-shell-spike/workspace/artwork/README.md` and the accompanying Blender source/render assets, with checksums. Three WebP assets total about 89 kB; no external assets, no 3D runtime.
- Design/implementation log: [CLINICAL-GUI-20261225.md](CLINICAL-GUI-20261225.md).
- Local evidence: `D:\projects\Medical-Diagnostics-Game-GUI-20261225\gui-evidence\`; final screenshots in `game-visual-pass-11` and `game-visual-pass-11-linux`. These are untracked by design, preserved on the PC, as are earlier iteration screenshots. Local generated test data must not be added to Git.
- Earlier overnight, research and model work remain available on the same GitHub branch; this GUI pass did not overwrite their medical model or source database.

## Remaining work / release decision

This version is suitable for human evaluation of the GUI with fictional encounters, not a validated clinical tool. Independent review of the final code, actual-device/browser testing, subjective accessibility and visual polish review, and independent clinical validation remain necessary before release. Browser emulation is not an Android/iOS device test. The underlying pathology/physiology/evidence-model limitations and clinical case validation remain separate from this visual milestone; GTAgentClinic/dataset ingestion research was not converted into a new clinical model here. No new treatment workflow or clinical inference was introduced. A future UI maintenance pass could split the growing stylesheet into logical modules, but this was deliberately not started after the stop request. Do not merge this branch or deploy over the normal game until Marcus reviews and explicitly requests it.
