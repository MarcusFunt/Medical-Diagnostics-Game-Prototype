"""Deterministic, fictional imaging and signal fixtures for Gate A.

No diagnostic interpretation, physiological prediction, or clinical cases.
"""
from __future__ import annotations

import math
import struct
from copy import deepcopy

from contracts.platform_v1 import require_valid
from contracts.provider import ConstantFixtureProvider, validate_provider_result
from waveform_store import encode_waveform
from volume_store import encode_volume

PROVENANCE = "prov-engineering-modalities"
# Each specification binds the output layout and acquisition window.
SPECS = {
    "engineering_image_stack": {
        "modality": "image", "duration": 1000, "shape": [16, 64, 64], "spacing": [2, 1, 1],
        "channels": [("volume-intensity", "Relative intensity", "1")],
    },
    "engineering_spirometry": {
        "modality": "spirometry", "duration": 5000, "rate": 100,
        "channels": [("exhaled-volume", "Exhaled volume", "L"), ("expiratory-flow", "Expiratory flow", "L/s")],
        "markers": [(0, "Expiration start")],
    },
    "engineering_eeg": {
        "modality": "eeg", "duration": 8000, "rate": 128,
        "channels": [(x.lower() + "-ref", x + "-REF", "uV") for x in ("F3", "F4", "C3", "C4")],
        "markers": [(2000, "Fixture event A"), (5000, "Fixture event B")],
    },
    "engineering_emg": {
        "modality": "emg", "duration": 4000, "rate": 500,
        "channels": [("muscle-a", "Muscle A", "uV"), ("muscle-b", "Muscle B", "uV")],
        "markers": [(1000, "Fixture burst start"), (2500, "Fixture burst end")],
    },
}


def channels_for(spec):
    return [{"code": c, "label": label, "unit": unit, "scale": 1, "offset": 0}
            for c, label, unit in spec["channels"]]


def markers_for(spec):
    return [{"offset_ms": ms, "label": label} for ms, label in spec.get("markers", [])]


def phantom_bytes(seed):
    """Integer geometric test phantom, stored in slice/row/column order."""
    data = bytearray()
    for z in range(16):
        for y in range(64):
            for x in range(64):
                radius = (x - 31) ** 2 + (y - 31) ** 2 + (z - 7) ** 2 * 3
                value = 500 + (x * 13 + y * 7 + z * 11 + seed) % 31
                value += 1600 if 250 <= radius <= 340 else 0
                value += 800 if (x - 20) ** 2 + (y - 38) ** 2 + (z - 8) ** 2 * 4 < 45 else 0
                data.extend(struct.pack("<H", value))
    return bytes(data)


def signal_rows(investigation, seed):
    if investigation == "engineering_spirometry":
        # Positive flow is the derivative of exhaled volume in this synthetic trace.
        tau, duration, capacity = .85, 5, 4
        norm = 1 - math.exp(-duration / tau)
        return [[capacity * (1 - math.exp(-i / 100 / tau)) / norm,
                 capacity / tau * math.exp(-i / 100 / tau) / norm] for i in range(500)]
    if investigation == "engineering_eeg":
        phase = (seed % 16) * math.pi / 8
        return [[18 * math.sin(2 * math.pi * (9 + c * .4) * i / 128 + phase + c * .6)
                 + 3 * math.sin(2 * math.pi * 21 * i / 128 + c) for c in range(4)]
                for i in range(1024)]
    if investigation == "engineering_emg":
        phase = (seed % 16) * math.pi / 8
        rows = []
        for i in range(2000):
            t = i / 500
            envelope = math.sin(math.pi * (t - 1) / 1.5) ** 2 if 1 <= t <= 2.5 else .02
            rows.append([envelope * (100 * math.sin(2 * math.pi * (67 + c * 9) * t + phase)
                                     + 35 * math.sin(2 * math.pi * 113 * t + c)) for c in range(2)])
        return rows
    raise ValueError("unknown signal fixture")


class EngineeringInvestigationProvider(ConstantFixtureProvider):
    """A bounded fixture producer, independent of the native physiology engine."""
    def __init__(self, manifest):
        require_valid("CapabilityManifest", manifest)
        self._manifest = deepcopy(manifest)
        self.provenance_id = PROVENANCE
        self._inputs = {p["code"]: dict(p) for p in manifest["inputs"]}
        self._outputs = {p["code"]: dict(p) for p in manifest["outputs"]}

    def validate_artifacts(self, definition, request, manifests):
        spec = SPECS[definition["investigation_id"]]
        if len(manifests) != 1:
            raise ValueError("one engineering artifact required")
        m = next(iter(manifests.values()))
        if m["modality"] != spec["modality"] or m["channels"] != channels_for(spec) or m["provenance_id"] != self.provenance_id:
            raise ValueError("engineering artifact interpretation mismatch")
        if spec["modality"] == "image":
            if (m["format"] != "u16le-volume" or m["shape"] != spec["shape"] or
                    m["spatial"]["spacing_mm"] != spec["spacing"]):
                raise ValueError("engineering volume geometry mismatch")
        else:
            rate, duration = spec["rate"], spec["duration"]
            if (m["format"] != "f32le" or m["shape"] != [rate * duration // 1000, len(spec["channels"])] or
                    m["sampling"] != {"sample_rate_hz": rate, "start_ms": request["source_time_ms"] - duration,
                                      "duration_ms": duration} or m.get("annotations") != markers_for(spec)):
                raise ValueError("engineering signal timing mismatch")

    def acquire_bundle(self, state, definition, request):
        self._check_state_request(state, request, definition)
        investigation = definition["investigation_id"]
        spec = SPECS[investigation]
        if state.time_ms < spec["duration"]:
            raise ValueError("engineering acquisition window unavailable")
        if spec["modality"] == "image":
            manifest, data = encode_volume(phantom_bytes(state.seed), spec["shape"], spec["spacing"], request, self.provenance_id)
        else:
            duration, rate = spec["duration"], spec["rate"]
            manifest, data = encode_waveform(signal_rows(investigation, state.seed), channels_for(spec), request=request,
                sampling={"sample_rate_hz": rate, "start_ms": state.time_ms - duration, "duration_ms": duration},
                provenance_id=self.provenance_id, modality=spec["modality"], annotations=markers_for(spec))
        result = {"schema_version": 1, **{k: request[k] for k in
                  ("provider_id", "provider_version", "acquisition_id", "encounter_id", "source_revision", "source_time_ms")},
                  "status": "available", "observations": [], "artifact_ids": [manifest["artifact_id"]], "warnings": []}
        artifacts = {manifest["artifact_id"]: (manifest, data)}
        validate_provider_result(result, request, self._manifest, definition, {manifest["artifact_id"]: manifest})
        self.validate_artifacts(definition, request, {manifest["artifact_id"]: manifest})
        return result, artifacts
