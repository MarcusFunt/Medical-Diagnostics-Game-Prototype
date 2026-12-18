# Clinical workspace preview

This opt-in React and TypeScript workspace connects to the existing local player API. It uses Fixture-A, a fictional software test. Its readings, labels and plots have no clinical meaning. The existing player remains at the root URL.

## What works

- Start or reopen a saved encounter and navigate between the encounter, investigations and reasoning views.
- Keep the existing monitor visible across workspace sections when a compatible Pulse projection and the pinned PME renderer are available. The monitor reports unavailable otherwise.
- Order the existing A and T fixtures, advance the authority clock and inspect released results.
- Submit the fixture diagnosis and view the existing debrief and review controls.
- Persist a command before sending it. After a lost response or reload, retry the same command identity. A changed database or unreadable request blocks changes until the saved request is explicitly discarded.

The interface owns navigation and drafts. Gate A owns clinical time, release, revision and persistence. The preview does not enable provider dispatch, add real cases or connect patient dialogue. The normalized sample plot is a visual aid and has no clinical scale.

The desktop layout places navigation and saved encounters on the left. The main area shows the encounter clock, monitor and selected workspace. Narrow screens wrap navigation above the content. The monitor advances with committed clinical actions and does not run an independent clinical clock.

## Run on Windows

From the repository root, build the existing shell package first.

~~~powershell
Set-Location .\experiments\platform-shell-spike
npm ci --ignore-scripts --no-audit --no-fund
npm run build
npm test
npm run test:workspace-browser
Set-Location ..\..
powershell -NoProfile -File .\game.ps1 start -FixtureOnly
~~~

Open [the workspace](http://127.0.0.1:8787/workspace/). The existing player remains at [the root](http://127.0.0.1:8787/). The browser test uses a new temporary database and an installed Chromium browser. Set `CHROME_PATH` or `GAME_TEST_PYTHON` if the defaults do not find them. For the optional native monitor, use the existing launcher without `-FixtureOnly` and its verified dependencies.

The browser test can also verify the pinned native monitor. Set `WORKSPACE_TEST_NATIVE=1`, `GAME_PULSE_INSTALL`, `GAME_PME_DIR` and `GAME_TEST_PYTHON` to the verified installation paths. Set `WORKSPACE_EVIDENCE_DIR` to retain screenshots in a new subdirectory.

## Next work

1. Exercise the preview with the native Pulse and PME configuration and verify monitor disposal when switching encounters.
2. Connect the existing authorized interview flow and preserve draft and sign-in recovery behavior.
3. Add a general investigation catalog and released artifact viewer against the platform contracts. Replace the A and T labels once those contracts are connected to the player router.
4. Build the developer sandbox against a separate authorized interface with bounded edits, checkpoints and restore.
5. Add keyboard and screen-reader walkthroughs, wider viewport checks and performance measurements before considering a default-player switch.

## Reuse and licenses

The package already pins React and React DOM 19.3.1, Vite 8.4.4 and TypeScript 7.0.2. The installed React, React DOM, scheduler and Vite license files identify MIT. TypeScript identifies Apache-2.0 and is a build tool. The Vite build emits the installed React, React DOM, scheduler and Vite license texts into `workspace-third-party-notices.txt`. Keep that file with distributed builds.

Upstream sources are [React](https://github.com/react/react/blob/main/LICENSE) and [Vite](https://github.com/vitejs/vite/blob/main/LICENSE). The existing [Patient Monitor Engine](https://github.com/samhv-dev/patient-monitor-engine) is MIT for code and includes separately attributed ODC-By and Apache-2.0 material. The workspace reuses the repository's monitor adapter and does not bundle the external PME runtime. Follow the pinned runtime's `NOTICES.md` and `LICENSES` when redistributing it. No third-party medical cases or images are added here.
