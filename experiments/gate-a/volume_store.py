"""Bounded, single-channel synthetic volumes in slice/row/column order."""
from __future__ import annotations

import hashlib
import math
from copy import deepcopy

from contracts.platform_v1 import require_valid
from contracts.provider import waveform_artifact_id

MAX_BYTES = 8_000_000


def validate_volume(manifest):
    private = "schema_version" in manifest
    require_valid("ArtifactManifest" if private else "PublicArtifact", manifest)
    if (manifest["format"] != "u16le-volume" or manifest["byte_length"] > MAX_BYTES or
            (private and manifest["artifact_id"] != waveform_artifact_id(manifest))):
        raise ValueError("invalid volume identity or size")


def verify_volume(manifest, data):
    validate_volume(manifest)
    if (type(data) is not bytes or len(data) != manifest["byte_length"] or
            hashlib.sha256(data).hexdigest() != manifest["sha256"]):
        raise ValueError("volume checksum or length mismatch")


def encode_volume(data, shape, spacing, request, provenance_id):
    manifest = {
        "schema_version": 1, "encounter_id": request["encounter_id"],
        "acquisition_id": request["acquisition_id"], "source_revision": request["source_revision"],
        "modality": "image", "format": "u16le-volume", "byte_length": len(data),
        "sha256": hashlib.sha256(data).hexdigest(), "shape": list(shape),
        "channels": [{"code": "volume-intensity", "label": "Relative intensity", "unit": "1", "scale": 1, "offset": 0}],
        "spatial": {"axis_order": "slice,row,column", "spacing_mm": list(spacing)},
        "acquired_at_ms": request["source_time_ms"], "released_at_ms": None,
        "provenance_id": provenance_id, "visibility": "private",
    }
    manifest["artifact_id"] = waveform_artifact_id(manifest)
    verify_volume(manifest, data)
    return manifest, data


def public_volume(manifest):
    validate_volume(manifest)
    if manifest["visibility"] != "released":
        raise ValueError("private volume")
    keys = ("artifact_id", "modality", "format", "shape", "channels", "spatial", "byte_length", "sha256",
            "acquired_at_ms", "released_at_ms")
    return require_valid("PublicArtifact", {key: deepcopy(manifest[key]) for key in keys})


def create_tables(connection):
    connection.execute("CREATE TABLE IF NOT EXISTS volume_blobs (sha256 TEXT PRIMARY KEY, payload BLOB NOT NULL)")


def put(connection, manifest, data):
    verify_volume(manifest, data)
    connection.execute("INSERT OR IGNORE INTO volume_blobs(sha256,payload) VALUES (?,?)", (manifest["sha256"], data))
    get(connection, manifest)


def get(connection, manifest):
    row = connection.execute("SELECT payload FROM volume_blobs WHERE sha256=?", (manifest["sha256"],)).fetchone()
    if row is None:
        raise ValueError("volume blob missing")
    data = bytes(row[0])
    verify_volume(manifest, data)
    return data
