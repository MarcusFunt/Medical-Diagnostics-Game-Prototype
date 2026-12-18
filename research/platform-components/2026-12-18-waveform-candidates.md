# Waveform candidate evaluation — 18 December 2026

## Outcome

Both candidates were cloned outside the project worktree and checked out at
the revisions below. Both smoke tests ran on Windows. The tests used synthetic
signals. They establish technical feasibility for a narrow adapter, with no
clinical validation or coupling to Pulse.

| Candidate | Exact revision | Result | Decision |
|---|---|---|---|
| [WFDB Python](https://github.com/MIT-LCP/wfdb-python/tree/bb90e7a0945f373255217555acc5ee513f4691f9) | `bb90e7a0945f373255217555acc5ee513f4691f9` | WFDB 6.3.0 wrote and read 100 frames, two channels, 100 Hz, mV. Maximum absolute error was 0.000014953 mV. | Use as an optional recorded-waveform ingestion library after rights and dependency review. |
| [12-Lead Generator](https://github.com/arpitre/12-Lead-Generator/tree/0db754d5a30e826d7662d1ba76961e088a315a91) | `0db754d5a30e826d7662d1ba76961e088a315a91` | 12 standard leads, 500 Hz, 5,000 frames per lead. Repeating seed 7 produced the same hash. Changing the seed or rhythm changed the hash. | Evaluate a narrow synthetic adapter separately. No upstream code is imported in this packet. |

The sinus test produced SHA-256
`3af33e2b4b3a77e65b79fdbe867bc4a65a4c7ad885d38c650ac03cdba5fd8566`
for the ordered, little-endian float32 lead arrays. The AF fixture produced
`7a5c2f7d1a28cd356ff5a3d076e102aa76761a82d89bf45539b7231bfcb6ccc9`.
These hashes describe the evaluated JavaScript runtime. Cross-engine numerical
equivalence has not been established.

## Licenses and extraction boundaries

- WFDB's root [LICENSE](https://github.com/MIT-LCP/wfdb-python/blob/bb90e7a0945f373255217555acc5ee513f4691f9/LICENSE)
  is MIT. Its package metadata also declares MIT. The proposed boundary is
  `wfdb.read_record` and `wfdb.read_header` for explicitly selected local
  records, with annotations read separately when authorized. Preserve channel
  names, physical units, sampling frequency and source provenance. The pinned
  reader requires a layout choice. Uniform layout averages multi-frequency
  channels, so the adapter must check source rates or use expanded layout. The tested
  `rdrecord` alias emitted a deprecation warning, so the reproduction uses
  `read_record`. Keep network access and annotation import outside the player
  path. The Python package depends on NumPy, SciPy, pandas, soundfile, requests
  and fsspec. Review the resolved dependencies and native libraries before
  distribution.
- The generator's root [LICENSE](https://github.com/arpitre/12-Lead-Generator/blob/0db754d5a30e826d7662d1ba76961e088a315a91/LICENSE)
  is MIT, copyright 2026 12-Lead EKG Generator contributors. The smoke test
  loaded `assets/js/leads.js`, `morphology.js`, `rhythm.js` and
  `generator.js` together in an isolated JavaScript context. These are the
  proposed extraction boundary. Replace `window.EKG` with a host-controlled
  interface and retain the MIT notice if code is copied. Exclude
  `catalog.js`, `interpret.js`, `explain.js`, `app.js`, UI, rendering and
  calipers from the initial extraction. The returned configuration, schedule,
  template and measurements can reveal the intended diagnosis. Project only
  approved waveform fields to the player. A seed of zero triggers upstream
  defaults, so the adapter must define seed handling explicitly.
- Repository licenses do not establish dataset rights. The WFDB clone includes
  sample data and annotations, which were not used or copied. The
  [MIT-BIH database](https://physionet.org/content/mitdb/1.0.0/) identifies
  ODC Attribution 1.0. [PTB-XL](https://physionet.org/content/ptb-xl/1.0.3/)
  identifies CC BY 4.0. Review each dataset's version, attribution, permitted
  use and provenance before importing any record. Recorded signals must retain
  their source context.

The generator uses a procedural vector model with fixed default duration and
sampling. Its rhythm settings and measurements are teaching outputs. A
synthetic AF trace does not establish a corresponding Pulse hemodynamic state.
Validate morphology, calibration and source-state coupling independently
before making clinical claims.

## Reproduction

Use separate clones and a separate Python environment. The scripts verify the
reviewed commit. Install WFDB from the reviewed clone into that environment.

```sh
git clone https://github.com/MIT-LCP/wfdb-python.git /tmp/wfdb-review
git -C /tmp/wfdb-review checkout --detach bb90e7a0945f373255217555acc5ee513f4691f9
python -m venv /tmp/wfdb-review-venv
/tmp/wfdb-review-venv/bin/python -m pip install /tmp/wfdb-review
/tmp/wfdb-review-venv/bin/python tools/waveform-evaluation/wfdb_roundtrip.py /tmp/wfdb-review
git clone https://github.com/arpitre/12-Lead-Generator.git /tmp/12lead-review
git -C /tmp/12lead-review checkout --detach 0db754d5a30e826d7662d1ba76961e088a315a91
node tools/waveform-evaluation/evaluate_12lead.cjs /tmp/12lead-review
```

On Windows use the virtual environment's `Scripts/python.exe`. The scripts
print JSON evidence and do not modify the project or the reviewed source.
