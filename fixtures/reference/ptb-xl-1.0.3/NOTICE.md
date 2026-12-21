# PTB-XL recorded ECG references

Source: [PTB-XL 1.0.3, PhysioNet](https://physionet.org/content/ptb-xl/1.0.3/).
Licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).

Wagner, P. et al., *PTB-XL, a large publicly available electrocardiography dataset*,
Scientific Data 7, 154 (2020). Dataset DOI
[10.13026/kfzx-aw45](https://doi.org/10.13026/kfzx-aw45).

The two original low-rate WFDB records are reproduced unchanged. The importer
converts signed 16-bit digital samples to mV using the source gain and baseline,
then stores frame-major f32le samples. The original source files and their
SHA-256 hashes are recorded in [sources.json](sources.json). No diagnostic labels
are imported. These recordings have no validated relationship to the fictional
encounter or Pulse state.
