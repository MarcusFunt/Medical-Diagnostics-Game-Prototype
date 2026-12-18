"""Run in a separate environment with the pinned WFDB clone installed."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

import numpy as np
import wfdb

PIN = "bb90e7a0945f373255217555acc5ee513f4691f9"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clone", type=Path)
    clone = parser.parse_args().clone.resolve()
    head = subprocess.check_output(["git", "-C", str(clone), "rev-parse", "HEAD"], text=True).strip()
    if head != PIN:
        raise SystemExit("Unexpected WFDB revision")
    # Verify the installed reader came from the reviewed checkout.
    for name in ("__init__.py", "io/_read_model.py", "io/_signal.py"):
        installed = (Path(wfdb.__file__).parent / name).read_text(encoding="utf-8")
        source = (clone / "src/wfdb" / name).read_text(encoding="utf-8")
        if hashlib.sha256(installed.encode()).digest() != hashlib.sha256(source.encode()).digest():
            raise SystemExit(f"Installed source differs from checkout: {name}")
    with tempfile.TemporaryDirectory() as directory:
        t = np.arange(100) / 100
        signal = np.column_stack([np.sin(t * 2 * np.pi), 0.6 * np.cos(t * 2 * np.pi)])
        wfdb.wrsamp("synthetic", fs=100, units=["mV", "mV"], sig_name=["wave-a", "wave-b"],
                    p_signal=signal, fmt=["16", "16"], write_dir=directory)
        record = wfdb.read_record(str(Path(directory) / "synthetic"), layout="uniform")
        header = wfdb.read_header(str(Path(directory) / "synthetic"))
        metadata = record.metadata
        names = [s.name for s in metadata.signals]
        units = [s.units for s in metadata.signals]
        assert metadata.fs == header.fs == 100 and header.n_frames == 100
        assert names == ["wave-a", "wave-b"] and units == ["mV", "mV"]
        error = float(np.max(np.abs(record.signals.values - signal)))
        assert error < 0.001, error
        print(json.dumps({"pin":head, "wfdb_version":wfdb.__version__, "sample_rate_hz":metadata.fs,
              "shape":list(record.signals.values.shape), "units":units, "channels":names,
              "max_absolute_error_mv":error, "header_samples":header.n_frames,
              "scope":"self-generated signals only"}, indent=2))


if __name__ == "__main__":
    main()
