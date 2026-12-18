# Clinical shell spike

This isolated preview compares the current JavaScript approach with an
incremental React and TypeScript approach. Both use the same fixed engineering
profiles and existing PME adapter. No player session or database is connected.

From this directory, with Node 24 and npm available, run

```powershell
npm ci --ignore-scripts --no-audit --no-fund
npm run build
npm test
npm run serve
```

The local server listens on `127.0.0.1:4178` by default. Open
`/index.html` for JavaScript, `/react.html` for React,
`/sandbox.html` for the JavaScript sandbox or `/react-sandbox.html` for the
React sandbox. Set `PORT` to choose another port. The optional `PME_BUNDLE`
environment variable must point to the verified pinned
`patient-monitor.iife.js`. An incorrect hash stops startup. Without it,
the monitor explicitly reports that the renderer is unavailable.

For browser verification, build first and set `CHROME_PATH` if an installed
Chromium browser is not automatically found. `EVIDENCE_DIR` can point to an
external output directory. Set `PME_BUNDLE` to exercise the real renderer.

```powershell
$env:PME_BUNDLE = 'D:\pulse-stage1-20261124\pme-pinned\packages\renderer\dist\patient-monitor.iife.js'
$env:EVIDENCE_DIR = 'D:\MedicalGame-Platform-Evidence\shell-rerun'
npm run test:browser
```

The browser script creates a fresh evidence subdirectory. It checks keyboard
skip, navigation, monitor creation and disposal, sandbox controls, narrow
layouts and JavaScript errors. It records local timing observations and
screenshots. It does not certify accessibility or clinical accuracy.
