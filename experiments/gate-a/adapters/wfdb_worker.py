"""Isolated local-only WFDB reader. Its only input is the pinned synthetic fixture."""
import base64
import hashlib
import importlib.util
import json
import math
import re
from pathlib import Path
import struct
import sys
import tempfile

PIN = "bb90e7a0945f373255217555acc5ee513f4691f9"
VERSION = "6.3.0"
SOURCE_HASHES = {
    "__init__.py": "f2de7c1f2904b71d31b33f310d213788e378b2f959b9fe6d3f03f1d3e83623ca",
    "io/_read_model.py": "bc1872f7cd515bd781268585dac0a84746520fcf8bb714555d71965d916b5b6c",
    "io/_signal.py": "b2df43b056a0416a06fcaa07ce711e08b5fa2eed54a0f67d2ac419d1537f3a93",
}
RECORD_SHA256 = "9adfae89a9740613ae04512b57cdfa534f7ae28ab4f64b4a02df0871526d6bc0"
FIXTURE = Path(__file__).resolve().parents[3] / "fixtures/engineering/synthetic-wfdb-v1.json"


def checked_wfdb():
    spec = importlib.util.find_spec("wfdb")
    if spec is None or not spec.submodule_search_locations:
        raise ValueError("WFDB unavailable")
    root = Path(next(iter(spec.submodule_search_locations)))
    for relative, expected in SOURCE_HASHES.items():
        digest = hashlib.sha256((root / relative).read_text(encoding="utf-8").encode()).hexdigest()
        if digest != expected:
            raise ValueError("WFDB source differs from reviewed revision")
    import wfdb
    if wfdb.__version__ != VERSION:
        raise ValueError("WFDB version differs from reviewed revision")
    return wfdb


def read_verified_record(wfdb, *, header, data, sha256, record_name, channels, sample_rate_hz, frames):
    """Read a host-selected, hash-pinned single-segment record without resampling.

    The caller supplies trusted expected metadata. Record names and paths never
    come from a player request.
    """
    if (not isinstance(record_name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", record_name) or
            not isinstance(header, bytes) or not 0 < len(header) <= 65536 or
            not isinstance(data, bytes) or not 0 < len(data) <= 8_000_000 or
            type(frames) is not int or not 1 <= frames <= 5000 or
            type(sample_rate_hz) is not int or not 1 <= sample_rate_hz <= 1000 or
            frames * 1000 % sample_rate_hz or not 1 <= len(channels) <= 12 or
            len({name for name, unit in channels}) != len(channels) or
            any(not isinstance(name, str) or not name or len(name) > 80 or unit not in {"mV", "uV"}
                for name, unit in channels) or
            hashlib.sha256(header + b"\0" + data).hexdigest() != sha256):
        raise ValueError("Invalid or unverified record")
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        data_name = record_name + ".dat"
        (root / (record_name + ".hea")).write_bytes(header)
        (root / data_name).write_bytes(data)
        path = str(root / record_name)
        meta = wfdb.read_header(path)
        if (not isinstance(meta, wfdb.io.headers.SingleSegmentHeader) or meta.fs != sample_rate_hz or
                meta.n_frames != frames or meta.n_signals != len(channels) or
                [(s.name, s.units) for s in meta.signals] != list(channels) or
                any(s.file_name != data_name or s.format != "16" or s.samples_per_frame != 1 or
                    s.skew not in (None, 0) or s.byte_offset not in (None, 0) or
                    s.adc_gain is None or not math.isfinite(s.adc_gain) or s.adc_gain <= 0 or
                    s.baseline is None for s in meta.signals)):
            raise ValueError("Unsupported record layout or calibration")
        record = wfdb.read_record(path, layout="expanded", kind="physical", signal_alignment="aligned")
        if (record.metadata.fs != sample_rate_hz or record.metadata.n_frames != frames or
                tuple(record.signals.samples_per_frame) != (1,) * len(channels) or
                [(s.name, s.units) for s in record.metadata.signals] != list(channels)):
            raise ValueError("Unexpected decoded record layout")
        values = record.signals.values
        if len(values) != len(channels) or any(len(channel) != frames for channel in values):
            raise ValueError("Unexpected decoded record length")
        payload = bytearray()
        for frame in zip(*values):
            if not all(math.isfinite(v) for v in frame):
                raise ValueError("Nonfinite decoded sample")
            payload.extend(struct.pack("<" + "f" * len(channels), *frame))
    return bytes(payload)


def read_fixture(wfdb):
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    if set(fixture) != {"schema", "writer_revision", "header", "data_base64", "sha256"}:
        raise ValueError("Unexpected record fields")
    if (fixture["schema"] != "synthetic-wfdb/1" or fixture["writer_revision"] != PIN or
            fixture["sha256"] != RECORD_SHA256):
        raise ValueError("Unexpected record revision")
    # The pinned header references this single local data file. No player
    # paths, URLs or annotations are accepted.
    return read_verified_record(wfdb, header=fixture["header"].encode("ascii"),
        data=base64.b64decode(fixture["data_base64"], validate=True), sha256=RECORD_SHA256,
        record_name="synthetic", channels=[("I", "mV"), ("II", "mV")], sample_rate_hz=100, frames=100)


def main():
    if len(sys.argv) != 2 or sys.argv[1] not in {"--probe", "--read"}:
        raise SystemExit(2)
    wfdb = checked_wfdb()
    if sys.argv[1] == "--probe":
        print(json.dumps({"revision": PIN, "version": VERSION}))
        return
    data = read_fixture(wfdb)
    header = {"schema": "wfdb-reader/1", "revision": PIN, "sample_rate_hz": 100,
              "frames": 100, "leads": ["I", "II"], "unit": "mV"}
    sys.stdout.buffer.write(json.dumps(header, separators=(",", ":")).encode() + b"\n" + data)


if __name__ == "__main__":
    main()
