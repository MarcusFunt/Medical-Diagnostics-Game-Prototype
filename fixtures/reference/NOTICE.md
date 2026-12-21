# Public simulated reference derivatives

## FECGSYNDB

The two-channel derivative is from the first five seconds of
`sub01/snr00dB/sub01_snr00dB_l1_c0_fecg1` in
[FECGSYNDB 1.0.0](https://physionet.org/content/fecgsyndb/1.0.0/).
The database is available under the [ODC Attribution License 1.0](https://opendatacommons.org/licenses/by/1-0/).
Credit Fernando Andreotti, Joachim Behar, Stefan Zaunseder, Jens Oster and
Gari D. Clifford, *An Open-Source Framework for Stress-Testing Non-Invasive
Foetal ECG Extraction Algorithms*, Physiological Measurement, 2016.
Dataset DOI [10.13026/C21P4T](https://doi.org/10.13026/C21P4T).

Channels 1 and 2 are the simulated fetal component projected onto abdominal
channels. The WFDB source declares dimensionless `nu`. The conversion divides
signed 16-bit samples by the source gain of 3000 and preserves that dimensionless
interpretation. The result is not a measured voltage or a mixture recording.

## CIRS ultrasound simulation

The image is derived from `cirs_simulated.hdf5` in
[Off-Grid Ultrasound Imaging by Stochastic Optimization](https://doi.org/10.5281/zenodo.14925758),
Vincent van de Schaft, 2025, available under MIT. The copyright and permission
notice is included in [LICENSE-ultrasound-MIT.txt](LICENSE-ultrasound-MIT.txt).

The three simulated RF transmissions are reconstructed with a delay-and-sum
method on a 0.5 mm grid. The reconstruction uses a rectangular dynamic receive
aperture, no lens correction and a 50 dB relative log envelope. The image
contains one slice and is not a clinical B-mode examination. Its lateral
grid spans −35 to 35 mm and its depth spans 5 to 95 mm. The reference
implementation and assumptions are in [the build script](../../tools/reference/build-fixtures.py).
The geometric approach was informed by [JAXUS 0.2.1](https://github.com/vincentvdschaft/jaxus),
also MIT licensed. No JAXUS runtime is required.
