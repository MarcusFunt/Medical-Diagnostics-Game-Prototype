"""Recreate the fictional, two-channel WFDB fixture with the reviewed writer."""
import base64
import hashlib
import json
import math
from pathlib import Path
import tempfile

import numpy as np
import wfdb

PIN = "bb90e7a0945f373255217555acc5ee513f4691f9"
DEST = Path(__file__).resolve().parents[2] / "fixtures/engineering/synthetic-wfdb-v1.json"


def main():
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "experiments/gate-a/adapters"))
    from wfdb_worker import checked_wfdb
    checked_wfdb()
    t = np.arange(100) / 100
    signal = np.column_stack([np.sin(t * 2 * math.pi), 0.6 * np.cos(t * 2 * math.pi)])
    with tempfile.TemporaryDirectory() as directory:
        wfdb.wrsamp("synthetic", fs=100, units=["mV", "mV"], sig_name=["I", "II"],
                    p_signal=signal, fmt=["16", "16"], write_dir=directory)
        root = Path(directory)
        header = (root / "synthetic.hea").read_text(encoding="ascii")
        data = (root / "synthetic.dat").read_bytes()
    digest = hashlib.sha256(header.encode("ascii") + b"\0" + data).hexdigest()
    fixture = {"schema": "synthetic-wfdb/1", "writer_revision": PIN, "header": header,
               "data_base64": base64.b64encode(data).decode("ascii"), "sha256": digest}
    DEST.write_text(json.dumps(fixture, indent=2) + "\n", encoding="utf-8")
    print(digest)


if __name__ == "__main__":
    main()
