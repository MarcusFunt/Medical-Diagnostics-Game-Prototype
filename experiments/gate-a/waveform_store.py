"""Transactional content-addressed storage for bounded, frame-major f32le waveforms."""
from __future__ import annotations

import hashlib
import math
import sqlite3
import struct

from contracts.platform_v1 import canonical_sha256, require_valid

MAX_BYTES = 8_000_000


def _layout(manifest):
    private = "schema_version" in manifest
    require_valid("ArtifactManifest" if private else "PublicArtifact", manifest)
    if not {"byte_length", "sha256", "sampling"} <= manifest.keys():
        raise ValueError("incomplete waveform metadata")
    if manifest["format"] != "f32le" or manifest["byte_length"] > MAX_BYTES:
        raise ValueError("unsupported waveform format or size")
    frames, channels = manifest["shape"]
    sampling = manifest["sampling"]
    duration = sampling["duration_ms"]
    expected = duration * sampling["sample_rate_hz"] / 1000
    if (frames * channels * 4 != manifest["byte_length"] or
            abs(frames - expected) > 0.000001 or
            (private and sampling["start_ms"] + duration > manifest["acquired_at_ms"]) or
            any(c["scale"] == 0 for c in manifest["channels"]) or
            (private and manifest["visibility"] == "private" and manifest["released_at_ms"] is not None)):
        raise ValueError("invalid waveform timing or calibration")
    return frames, channels


def verify_waveform(manifest, data):
    frames, channels = _layout(manifest)
    if (type(data) is not bytes or len(data) != manifest["byte_length"] or
            hashlib.sha256(data).hexdigest() != manifest["sha256"] or
            any(not math.isfinite(v[0]) for v in struct.iter_unpack("<f", data))):
        raise ValueError("waveform checksum, length or samples invalid")
    return frames, channels


def encode_waveform(rows, channels, *, request, sampling, provenance_id, modality="waveform"):
    """Build a private manifest. Rows contain raw samples, in channel order."""
    if not isinstance(rows, (list, tuple)) or not rows or not channels:
        raise ValueError("waveform requires frames and channels")
    if len(rows) * len(channels) * 4 > MAX_BYTES:
        raise ValueError("waveform exceeds size limit")
    data = bytearray()
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) != len(channels):
            raise ValueError("inconsistent channel count")
        for value in row:
            if type(value) not in (int, float) or not math.isfinite(value):
                raise ValueError("nonfinite waveform sample")
            try:
                data.extend(struct.pack("<f", value))
            except (OverflowError, struct.error) as exc:
                raise ValueError("sample outside f32 range") from exc
    payload = bytes(data)
    digest = hashlib.sha256(payload).hexdigest()
    manifest = {
        "schema_version": 1,
        "artifact_id": "art-" + canonical_sha256([request["acquisition_id"], digest]),
        "encounter_id": request["encounter_id"], "acquisition_id": request["acquisition_id"],
        "source_revision": request["source_revision"], "modality": modality, "format": "f32le",
        "byte_length": len(payload), "sha256": digest, "shape": [len(rows), len(channels)],
        "channels": channels, "sampling": sampling, "acquired_at_ms": request["source_time_ms"],
        "released_at_ms": None, "provenance_id": provenance_id, "visibility": "private",
    }
    verify_waveform(manifest, payload)
    return manifest, payload


def decode_waveform(manifest, data):
    frames, channels = verify_waveform(manifest, data)
    values = struct.iter_unpack("<" + "f" * channels, data)
    return [tuple(raw * channel["scale"] + channel["offset"]
                  for raw, channel in zip(row, manifest["channels"])) for row in values]


def create_tables(connection: sqlite3.Connection):
    connection.execute("CREATE TABLE IF NOT EXISTS waveform_blobs ("
                       "sha256 TEXT PRIMARY KEY, payload BLOB NOT NULL)")


def put(connection: sqlite3.Connection, manifest, data):
    """Use the caller's transaction, including for deduplicated writes."""
    verify_waveform(manifest, data)
    connection.execute("INSERT OR IGNORE INTO waveform_blobs(sha256,payload) VALUES (?,?)",
                       (manifest["sha256"], data))
    stored = connection.execute("SELECT payload FROM waveform_blobs WHERE sha256=?",
                                (manifest["sha256"],)).fetchone()
    if stored is None:
        raise ValueError("waveform write missing")
    verify_waveform(manifest, bytes(stored[0]))


def get(connection: sqlite3.Connection, manifest):
    row = connection.execute("SELECT payload FROM waveform_blobs WHERE sha256=?",
                             (manifest["sha256"],)).fetchone()
    if row is None:
        raise ValueError("waveform blob missing")
    data = bytes(row[0])
    verify_waveform(manifest, data)
    return data


def public_manifest(manifest):
    require_valid("ArtifactManifest", manifest)
    if manifest["visibility"] != "released":
        raise ValueError("private waveform")
    return require_valid("PublicArtifact", {key: manifest[key] for key in
                         ("artifact_id", "modality", "format", "shape", "channels", "sampling", "byte_length", "sha256")})
