# ADR 004 — Waveform adapters

## Decision

Add an opt-in `waveform-adapters-1` engineering configuration alongside the
existing `waveform-1` configuration. Gate A selects the dispatcher from the
persisted configuration and remains the authority for acquisition, processing,
release, storage and submission. Existing checkpoints retain their original
registry identity and can be reopened.

The 12-Lead Generator supplies a fixed, seeded, 500 Hz, ten-second, twelve-channel
synthetic trace. The host chooses the bounded parameters. Upstream scheduling,
measurements, templates and configuration are never projected to the learner.
WFDB reads a two-channel, one-second synthetic local record. Both paths produce
frame-major f32le samples with explicit channel order, units, sample clock and
calibration. The generic viewer displays either path.

## Source and rights

| Component | Reviewed revision | Integration |
|---|---|---|
| [12-Lead Generator](https://github.com/arpitre/12-Lead-Generator/tree/0db754d5a30e826d7662d1ba76961e088a315a91) | `0db754d5a30e826d7662d1ba76961e088a315a91` | Four MIT signal modules in `third_party/12-lead-generator`. The license and source hashes are included. |
| [WFDB Python](https://github.com/MIT-LCP/wfdb-python/tree/bb90e7a0945f373255217555acc5ee513f4691f9) | `bb90e7a0945f373255217555acc5ee513f4691f9` | Optional isolated Python runtime. The worker checks version 6.3.0 and three reviewed source hashes. Install from the pinned checkout. |

The earlier evaluation is recorded in
[`2026-12-18-waveform-candidates.md`](../../research/platform-components/2026-12-18-waveform-candidates.md).
The generator's catalog, UI, interpretation and caliper code are excluded.
The WFDB fixture is an internally generated sine/cosine record, with its header,
bytes and checksum in `fixtures/engineering/synthetic-wfdb-v1.json`. No external
recordings or annotations are included. The fixture can be recreated with
`tools/waveform-evaluation/make_synthetic_wfdb.py` in the pinned environment.

## Boundaries

The WFDB worker accepts no player-supplied paths or URLs. The reader accepts
host-selected, hash-pinned, single-segment 16-bit records with one local data
file, uniform samples per frame, no skew or byte offset, positive calibration,
and mV or uV units. It reads physical values with expanded layout and checks
the declared channel order, rate and frame count. Unsupported layouts are
rejected without resampling. The current registered investigation uses only
the included synthetic record. Additional records require separate rights and
provenance review before registration.

The generated trace is deterministic for the same runtime and seed. Seed zero
maps to one because upstream treats zero as a default. Cross-engine numerical
equivalence has not been established. Stored bytes are replayed without
regeneration. Gate A verifies source-specific shape, calibration, provenance
and checksum when validating candidates and recovering checkpoints.

If the reviewed WFDB runtime is absent, its order is omitted from the workspace
catalog. A previously placed order becomes unavailable if the runtime cannot
be invoked. Released artifacts remain readable after runtime removal.
Checksums detect corruption and mismatched metadata. They do not authenticate
an adversarial database.

These are engineering fixtures. They carry no clinical validation and do not
connect generated rhythms to native Pulse physiology. The existing player and
Pulse laboratory remain separate.

## Enable the optional WFDB runtime

Node is already required for the React workspace. To enable WFDB, install the
reviewed source into a separate Python 3.11 or later environment. For example,
in PowerShell from the repository root

~~~powershell
$deps = Join-Path $HOME "medical-waveform-dependencies"
New-Item -ItemType Directory -Force $deps | Out-Null
git clone --filter=blob:none --no-checkout https://github.com/MIT-LCP/wfdb-python.git "$deps\wfdb-source"
git -C "$deps\wfdb-source" sparse-checkout init --cone
git -C "$deps\wfdb-source" sparse-checkout set src/wfdb
git -C "$deps\wfdb-source" checkout --detach bb90e7a0945f373255217555acc5ee513f4691f9
python -m venv "$deps\venv"
& "$deps\venv\Scripts\python.exe" -m pip install "$deps\wfdb-source"
$env:GAME_WFDB_PYTHON = "$deps\venv\Scripts\python.exe"
python -m unittest discover -s experiments/gate-a -p test_waveform_adapters.py -v
~~~

Launch the workspace using the existing launcher in the same shell. Select
**New waveform adapter encounter**, then open **Investigations**. Order the
synthetic generator or WFDB record, advance the clock through release and
inspect the result. Select released waveforms under **Reasoning** to cite them.

The optional environment variable selects a trusted local interpreter.
Without it, the worker uses the current Python only if the reviewed WFDB
package is installed there. Review resolved Python dependencies and native
libraries before distribution. The project does not vendor WFDB or its datasets.

After building the React package, run `npm run test:workspace-browser` with
`GAME_WFDB_PYTHON` set to exercise both adapters in the browser. The browser
test always covers the generator and covers WFDB when the variable is set.
