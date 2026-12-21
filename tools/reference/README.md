# Rebuilding the simulated reference derivatives

The checked-in derivatives can be used without Python scientific packages or a
network connection. Build them in a separate environment with NumPy, SciPy and
h5py. Obtain the following public files from their original sources.

- [FECGSYNDB header](https://physionet.org/files/fecgsyndb/1.0.0/sub01/snr00dB/sub01_snr00dB_l1_c0_fecg1.hea)
- [FECGSYNDB signal](https://physionet.org/files/fecgsyndb/1.0.0/sub01/snr00dB/sub01_snr00dB_l1_c0_fecg1.dat)
- [Simulated CIRS RF data](https://zenodo.org/records/14925758/files/cirs_simulated.hdf5?download=1)

The builder verifies each original SHA-256 before processing. The FECGSYNDB
hashes also appear in the upstream `SHA256SUMS.txt`. Run

```powershell
python tools/reference/build-fixtures.py --fecg-header fecg.hea --fecg-data fecg.dat --ultrasound cirs_simulated.hdf5 --output reference-output
```

Compare the resulting hashes with `experiments/gate-a/reference_investigations.py`.
Floating-point reconstruction can vary between scientific library builds.
Review any differences before updating pins. The builder never downloads files.
See [source attribution and rights](../../fixtures/reference/NOTICE.md).
