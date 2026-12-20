"""Bounded single-channel cine frames with spatial and temporal calibration."""
import hashlib
from copy import deepcopy

from contracts.platform_v1 import require_valid
from contracts.provider import waveform_artifact_id

MAX_BYTES = 8_000_000


def validate_cine(manifest):
    private = "schema_version" in manifest
    require_valid("ArtifactManifest" if private else "PublicArtifact", manifest)
    if (manifest["format"] != "u16le-cine" or manifest["byte_length"] > MAX_BYTES or
            (private and manifest["artifact_id"] != waveform_artifact_id(manifest))):
        raise ValueError("invalid cine identity or size")


def verify_cine(manifest, data):
    validate_cine(manifest)
    if (type(data) is not bytes or len(data) != manifest["byte_length"] or
            hashlib.sha256(data).hexdigest() != manifest["sha256"]):
        raise ValueError("cine checksum or length mismatch")


def encode_cine(data, shape, spacing, interval, request, provenance_id):
    manifest = {
        "schema_version": 1, "encounter_id": request["encounter_id"],
        "acquisition_id": request["acquisition_id"], "source_revision": request["source_revision"],
        "modality": "echo", "format": "u16le-cine", "byte_length": len(data),
        "sha256": hashlib.sha256(data).hexdigest(), "shape": list(shape),
        "channels": [{"code": "echo-intensity", "label": "Relative echo intensity",
                      "unit": "1", "scale": 1, "offset": 0}],
        "cine": {"axis_order": "frame,row,column", "pixel_spacing_mm": list(spacing),
                 "start_ms": request["source_time_ms"] - (shape[0] - 1) * interval,
                 "frame_interval_ms": interval},
        "acquired_at_ms": request["source_time_ms"], "released_at_ms": None,
        "provenance_id": provenance_id, "visibility": "private",
    }
    manifest["artifact_id"] = waveform_artifact_id(manifest)
    verify_cine(manifest, data)
    return manifest, data


def public_cine(manifest):
    validate_cine(manifest)
    if manifest["visibility"] != "released":
        raise ValueError("private cine")
    keys = ("artifact_id", "modality", "format", "shape", "channels", "cine", "byte_length", "sha256",
            "acquired_at_ms", "released_at_ms")
    return require_valid("PublicArtifact", {key: deepcopy(manifest[key]) for key in keys})


def create_tables(connection):
    connection.execute("CREATE TABLE IF NOT EXISTS cine_blobs (sha256 TEXT PRIMARY KEY, payload BLOB NOT NULL)")


def put(connection, manifest, data):
    verify_cine(manifest, data)
    connection.execute("INSERT OR IGNORE INTO cine_blobs(sha256,payload) VALUES (?,?)", (manifest["sha256"], data))
    get(connection, manifest)


def get(connection, manifest):
    row = connection.execute("SELECT payload FROM cine_blobs WHERE sha256=?", (manifest["sha256"],)).fetchone()
    if row is None:
        raise ValueError("cine blob missing")
    data = bytes(row[0])
    verify_cine(manifest, data)
    return data
