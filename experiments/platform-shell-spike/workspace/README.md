# Clinical workspace preview

This opt-in React and TypeScript workspace connects to the existing local player API. It includes a bounded fictional clinical case system alongside the engineering fixtures. The existing player remains at the root URL.

## What works

- Start or reopen a saved encounter and navigate between the encounter, investigations and reasoning views.
- Keep the existing monitor visible across workspace sections when a compatible Pulse projection and the pinned PME renderer are available. The monitor reports unavailable otherwise.
- Order the existing A and T fixtures, advance the authority clock and inspect released results.
- Submit the fixture diagnosis and view the existing debrief and review controls.
- Persist a command before sending it. After a lost response or reload, retry the same command identity. A changed database or unreadable request blocks changes until the saved request is explicitly discarded.

The interface owns navigation and drafts. Gate A owns clinical time, release, revision and persistence. Provider dispatch remains available in explicitly selected engineering encounters. The original fixture's normalized sample plot is a visual aid with no clinical scale.

## Clinical cases

Open **Case library**. The featured **Thirteen-family shared clinical practice**
route selects from thirteen fictional families, using a common initial menu
of 25 investigations and six exams. Fictional measurement variation and
evidence-bound deferral are supported. Focused judgment offers known adrenal,
thyroid or nutritional families; older practice formats, saved and published
cases and engineering fixtures remain accessible separately. The shared menu
does not mean every investigation is available for every underlying case. The [exact capability matrix](../../../docs/platform/CASE-CAPABILITY-MATRIX.md)
shows which observations each version can expose. Learning progress reports
reference agreement, cited evidence and investigation completion separately;
it is not a measure of clinical competence.

Cite released history, exam or investigation evidence directly as you work.
Pending investigations show actual collection timestamps when collected;
only released results become evidence. Cancel an investigation before its
collection cutoff, or use the next-report action to advance the clinical clock.
Completed encounters can export local JSON evidence or Markdown study notes.
These downloads do not include private case state or referenced waveform binaries.
The feedback distinguishes missing cited workup from unsupported modeled conclusions.

Choose **Start seven-family metabolic and endocrine practice** for a narrower fictional training mix of existing metabolic, mixed-system, acid-base, water-balance, adrenal, thyroid and nutritional mechanisms. The same full menu is shown for every selected family; some authored reference causes cannot be established from the available observations. Deferral and evidence support remain separate from reference matching.

For the original adult acute route, choose an **Adult acute assessment** case
or **Generate new clinical case**. The
starter cases and generated variations cover pneumonia, iron deficiency anaemia
and their coexistence. Case labels and initial presentation do not disclose the
underlying diagnosis.

1. Open **Patient interview** to ask about symptoms and history. Local answers
   are drawn from the fictional case. With a connected ChatGPT session, the
   optional model can interpret the question as one of the supported topics.
   Only the question and topic names are sent to the model.
2. Use **Examinations** to record findings at the current clinical time.
3. Order investigations and advance the clock. Collection occurs after five
   simulated minutes. Reports release at their scheduled times. The radiograph
   and ECG entries are fictional written reports, with no associated images or
   waveforms.
4. In **Reasoning**, select the leading and any concurrent diagnosis, cite
   recorded evidence and review the submission. Pending tests close when the
   submission is confirmed.
5. The debrief separately reports diagnostic coverage, differential coverage,
   released core tests and evidence support. Free-text reasoning is saved and
   remains unassessed.

The versioned model is an illustrative teaching prototype. It is not a
validated clinical simulator. Its laboratory values and reference intervals
are illustrative, and its cases have not received clinician review. The
clinical cases do not use the native Pulse runtime. Pulse and the engineering
providers remain available in their existing encounters. See
[the case model notes](../../gate-a/CLINICAL-CASES.md) for scope and provenance.

New cases include an expanded blood count, chemistry panel and arterial blood
gas. Their samples use the same patient state as the clinical case. Earlier
saved cases retain their original definitions. See
[clinical laboratory panels](../../../docs/platform/CLINICAL-LAB-PANELS.md).

The desktop layout places the navigation on the left; case generation,
saved encounters and search are in the separate library. The main area shows
the requested workspace and clinical time where appropriate. Restore-blocked
readback hides an unconfirmed clock/monitor until recovery. Narrow screens
use a compact three-column navigation with 44 px controls. In Reasoning,
filter and expand recorded observations before citing them; filtering never
removes citations. The UI prevents selecting a 65th citation, while removal
remains available. The authority still validates the submission. The monitor
advances with committed clinical actions and does not run an independent
clinical clock.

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

For a reproducible comprehensive workspace run on Windows, from the project
root use `powershell -NoProfile -File .\tools\verify-workspace.ps1 -Native -BrowserTests`.
Omit `-Native -BrowserTests` for build/unit/projection checks only. The native
launcher uses synthetic fixtures and does not rerun the recorded PTB-XL
reference browser segment. Running the individual reference test remains
separate.

## Next work

1. Exercise the preview with the native Pulse and PME configuration and verify monitor disposal when switching encounters.
2. Extend the engineering viewer and catalog tests to additional artifact formats when those formats are available.
3. Use the separate authorized developer sandbox for bounded edits, checkpoints and restore. See `docs/platform/DEVELOPER-SANDBOX-AND-PULSE-LAB.md`.
4. The local keyboard and responsive-width regression exercises two fictional routes at 320, 390 and 1280 pixels; independent screen-reader, touch-device and extended usability checks remain outstanding. See the [performance audit](../../../docs/platform/WORKSPACE-PERFORMANCE.md).

## Reuse and licenses

The package already pins React and React DOM 19.3.1, Vite 8.4.4 and TypeScript 7.0.2. The installed React, React DOM, scheduler and Vite license files identify MIT. TypeScript identifies Apache-2.0 and is a build tool. The Vite build emits the installed React, React DOM, scheduler and Vite license texts into `workspace-third-party-notices.txt`. Keep that file with distributed builds.

Upstream sources are [React](https://github.com/react/react/blob/main/LICENSE) and [Vite](https://github.com/vitejs/vite/blob/main/LICENSE). The existing [Patient Monitor Engine](https://github.com/samhv-dev/patient-monitor-engine) is MIT for code and includes separately attributed ODC-By and Apache-2.0 material. The workspace reuses the repository's monitor adapter and does not bundle the external PME runtime. Follow the pinned runtime's `NOTICES.md` and `LICENSES` when redistributing it. No third-party medical cases or images are added here.

## Provider-backed engineering encounters

Choose **New provider encounter · Fixture-A** in the React workspace. The
ordinary root player continues to start its original fixture. Provider encounters
are available in the workspace's saved-encounter list.

Open **Investigations** to order a registered engineering investigation and
advance the authority clock. A waveform becomes available only after collection,
processing and release. **Inspect** opens the calibrated viewer, with channel
selection, time-window controls and an accessible sample table. The viewer
checks the payload checksum and applies the manifest's per-channel scale and
offset. The axes use the declared sample clock and physical units.

Under **Reasoning**, select released waveforms to cite with the submission.
Gate A snapshots released acquisition identities, versions, timestamps and
checksums at submission. The engineering debrief records the cited artifacts.
Pending investigations are closed at submission. This fixture uses synthetic
signals and fictional diagnosis labels and carries no clinical interpretation.

The workspace saves each mutation's identity before sending it. If restoration
is blocked after a lost response, the request remains pending because it may
already have committed. Retry the same request after restoring the runtime or
database, or explicitly discard it after checking the encounter and backup.
The root player follows the same uncertain-response rule.

## Drafts and submission review

The reasoning form saves the leading and alternative labels, reasoning and
selected waveform IDs in browser IndexedDB. Drafts are scoped to the local
database identity and encounter. A per-tab recovery copy protects edits while
the IndexedDB transaction is in progress. Drafts remain in this browser profile
and are not synchronized between devices.

Tabs compare draft revisions in an IndexedDB transaction. If two edits share a
base revision, both copies are retained. The conflict screen lets the learner
keep a conflicting copy or use the saved copy. A submitted encounter is read-only
and retains any later conflicting copy for inspection.

**Review submission** shows the exact draft, cited artifacts and outstanding
investigations against the current encounter revision. Confirmation refreshes
the authority projection and requires another review if the revision changed.
Reloading restores the review in the same tab only when the encounter revision
and saved draft still match. A changed review returns to the reasoning form.
The authority also checks the expected revision. If a submission response is
lost, the existing request recovery retries the same command identity and
payload. A changed database identity blocks that retry until the saved request
is explicitly discarded after checking.

An unavailable or unreadable local draft store displays recovery controls.
Resetting deletes the local draft and its conflicting copies after confirmation.
It leaves the encounter authority and committed submissions unchanged.

## Verification

Run the repository's `game.ps1 test` and the workspace package's `npm test` and
`npm run build`. The workspace browser check exercises both the legacy and
provider-backed flows, including lost responses, a blocked retry, waveform
viewing, reload and evidence submission. Use `npm run test:workspace-browser`
from `experiments/platform-shell-spike` after building. Run `npm run test:drafts-browser`
for IndexedDB reload, cross-tab conflict, database replacement, stale review and
submission retry checks. Set
`WORKSPACE_TEST_NATIVE=1` and the documented native dependency paths to include
Pulse and PME. The browser check uses an isolated temporary database.

The deterministic provider and the Pulse runtime have independent state.
The generated signal is a calibrated engineering fixture and has no physiological
relationship to the native monitor. Manual-release investigations remain
authority-controlled and are omitted from the player catalog.

## Authorized patient interview

Open **Patient interview** in a saved encounter. Sign in through the existing
consent flow to ask a question. The server sends only authorized fixture facts
to the existing patient dialogue adapter. Gate A validates the response before
adding it to the player-visible history. The history labels each response as a
subjective report.

The question draft is saved in this tab's session storage, scoped to the local
database and encounter. It survives reload and the consent redirect. A failed
or unverified response keeps the draft and adds no history. A lost response
uses the existing pending-command journal. Retry the same request to recover
the committed result without creating a duplicate. Session storage is local
to the browser tab and may be removed when the tab or browser session ends.

The workspace returns to the selected encounter after consent. The original
player keeps its existing sign-in destination. Live consent and model access
require an authorized account and the existing server configuration.

Run `npm run test:interview-browser` after building. The browser test uses an
isolated database and a test-only deterministic dialogue double for successful
and invalid responses. It also checks the real server's unauthenticated response,
consent navigation, reload and retry after a committed response is lost. Live
consent and model inference are not exercised by this offline test.

## Waveform adapters

Select **New waveform adapter encounter** for the versioned generator and
optional local WFDB investigations. See
[`ADR-004-waveform-adapters.md`](../../../docs/platform/ADR-004-waveform-adapters.md)
for installation, source pins, restrictions and verification. The existing
provider encounter and root player remain available.

## Additional investigation fixtures

Start a **New investigation fixture** encounter in the React workspace. Open
Investigations to order the synthetic image stack, spirometry, EEG or EMG.
Advance the encounter until results are released, then open an artifact and cite
it in submission review. The image viewer uses the stored voxel spacing for
distance measurements. The signal viewers display stored units and event markers.

With the native Pulse runtime enabled, the laboratory also offers chemistry and
blood gas panels. Their measurements come from a verified checkpoint. These
fixtures exercise the engineering workflow and have no clinical validation.
See [ADR 005](../../../docs/platform/ADR-005-investigation-modalities.md).

## Extended investigation fixtures

Choose **New extended investigation fixture** to order the earlier fixtures
and synthetic ultrasound cine, Doppler velocity, capnography and evoked
potentials. Advance time until release, then inspect the cine or waveform.
Cine playback affects the viewer only. Its pixel ruler uses the stored spacing.
Cite released artifacts in submission review.

The outputs are engineering fixtures without clinical validation. See
[ADR 006](../../../docs/platform/ADR-006-extended-investigations.md) for boundaries.

## Synchronized physiology and recorded ECGs

See [Pulse cardiovascular signals and PTB-XL references](../../../docs/platform/PULSE-CARDIO-PTBXL-REFERENCE.md) for the shared native clock, the independent recorded ECG importer, and verification instructions.
