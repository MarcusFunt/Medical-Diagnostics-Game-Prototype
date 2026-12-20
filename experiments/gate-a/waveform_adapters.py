"""Narrow, fictional waveform adapters for the opt-in engineering workspace."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys

from contracts.platform_v1 import require_valid
from contracts.provider import ConstantFixtureProvider, validate_provider_result
from waveform_store import encode_waveform

HERE = Path(__file__).resolve().parent
LEAD_PIN = "0db754d5a30e826d7662d1ba76961e088a315a91"
WFDB_PIN = "bb90e7a0945f373255217555acc5ee513f4691f9"
LEADS = ("I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6")
CODES = tuple("lead-" + lead.lower() for lead in LEADS)


class AdapterUnavailable(Exception):
    """The configured, reviewed runtime could not produce a verified signal."""


def _run_packet(command, expected_header, input_bytes=None):
    try:
        env = os.environ.copy()
        env.pop("NODE_OPTIONS", None)
        result = subprocess.run(command, input=input_bytes, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, timeout=20, check=True, env=env)
        header, data = result.stdout.split(b"\n", 1)
        if len(header) > 1024 or json.loads(header) != expected_header:
            raise ValueError("unexpected adapter metadata")
        frames, leads = expected_header["frames"], expected_header["leads"]
        if len(data) != frames * len(leads) * 4:
            raise ValueError("unexpected adapter length")
        rows = list(struct.iter_unpack("<" + "f" * len(leads), data))
        # encode_waveform also rejects nonfinite values.
        return rows
    except (OSError, ValueError, TypeError, subprocess.SubprocessError) as exc:
        raise AdapterUnavailable("Reviewed waveform runtime unavailable") from exc


def generator_rows(seed, rate):
    node = shutil.which("node")
    if node is None:
        raise AdapterUnavailable("Node is unavailable")
    header = {"schema": "lead-generator/1", "revision": LEAD_PIN, "sample_rate_hz": 500,
              "frames": 5000, "leads": list(LEADS), "unit": "mV"}
    return _run_packet([node, str(HERE / "adapters/lead_generator.cjs")], header,
                       json.dumps({"seed": seed, "rate": rate}).encode())


def _wfdb_command(operation):
    python = os.environ.get("GAME_WFDB_PYTHON")
    if not python:
        if importlib.util.find_spec("wfdb") is None:
            raise AdapterUnavailable("WFDB runtime is not configured")
        python = sys.executable
    return [python, "-I", str(HERE / "adapters/wfdb_worker.py"), operation]


def wfdb_available():
    try:
        result = subprocess.run(_wfdb_command("--probe"), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                timeout=20, check=True)
        return json.loads(result.stdout) == {"revision": WFDB_PIN, "version": "6.3.0"}
    except (AdapterUnavailable, OSError, ValueError, subprocess.SubprocessError):
        return False


def wfdb_rows():
    header = {"schema": "wfdb-reader/1", "revision": WFDB_PIN, "sample_rate_hz": 100,
              "frames": 100, "leads": ["I", "II"], "unit": "mV"}
    return _run_packet(_wfdb_command("--read"), header)


class AdapterWaveformProvider(ConstantFixtureProvider):
    """One clock and checkpoint contract, with two bounded acquisition adapters."""
    def __init__(self, manifest):
        require_valid("CapabilityManifest", manifest)
        from copy import deepcopy
        self._manifest = deepcopy(manifest)
        self._inputs = {p["code"]: dict(p) for p in manifest["inputs"]}
        self._outputs = {p["code"]: dict(p) for p in manifest["outputs"]}

    def validate_artifacts(self, definition, request, manifests):
        """Check source-specific interpretation on acquisition and recovery."""
        investigation = definition["investigation_id"]
        if investigation == "engineering_generated_leads":
            leads, frames, rate, duration, provenance = LEADS, 5000, 500, 10000, "prov-lead-generator"
        elif investigation == "engineering_recorded_leads":
            leads, frames, rate, duration, provenance = LEADS[:2], 100, 100, 1000, "prov-synthetic-wfdb"
        else:
            raise ValueError("unknown adapter investigation")
        channels = [{"code": code, "label": lead, "unit": "mV", "scale": 1, "offset": 0}
                    for code, lead in zip(CODES, leads)]
        if len(manifests) != 1:
            raise ValueError("expected one adapter waveform")
        manifest = next(iter(manifests.values()))
        if (manifest["modality"] != "ecg" or manifest["format"] != "f32le" or
                manifest["shape"] != [frames, len(leads)] or manifest["channels"] != channels or
                manifest["provenance_id"] != provenance or manifest["sampling"] !=
                {"sample_rate_hz": rate, "start_ms": request["source_time_ms"] - duration, "duration_ms": duration} or
                (investigation == "engineering_recorded_leads" and
                 manifest["sha256"] != "e61fb10151e0fe95a45329545f5f9079dc1e287406003ed856766b85c5cf2b6d")):
            raise ValueError("adapter waveform source or calibration mismatch")

    def acquire_bundle(self, state, definition, request):
        self._check_state_request(state, request, definition)
        investigation = definition["investigation_id"]
        if investigation == "engineering_generated_leads":
            leads, rate_hz, duration, provenance = LEADS, 500, 10000, "prov-lead-generator"
            rate = dict((code, value) for code, unit, value in state.quantities)["trace-rate"]
            if int(rate) != rate:
                raise ValueError("fractional fixture rate")
            read = lambda: generator_rows(state.seed, int(rate))
        elif investigation == "engineering_recorded_leads":
            leads, rate_hz, duration, provenance = LEADS[:2], 100, 1000, "prov-synthetic-wfdb"
            read = wfdb_rows
        else:
            raise ValueError("unsupported adapter investigation")
        expected = [(code, "mV") for code in CODES[:len(leads)]]
        actual = [(r["code"], r["unit"]) for r in definition["requirements"]
                  if r["provider_id"] == state.provider_id]
        if (actual != expected or state.time_ms < duration or
                int(rate_hz * duration / 1000) * len(leads) > self._manifest["resource_limits"]["max_samples"]):
            raise ValueError("unsupported adapter dimensions or time")
        try:
            rows = read()
        except AdapterUnavailable:
            result = {"schema_version": 1, **{k: request[k] for k in
                      ("provider_id", "provider_version", "acquisition_id", "encounter_id",
                       "source_revision", "source_time_ms")},
                      "status": "unavailable", "observations": [], "artifact_ids": [],
                      "warnings": ["Reviewed waveform runtime unavailable"]}
            return validate_provider_result(result, request, self._manifest, definition, {}), {}
        channels = [{"code": code, "label": lead, "unit": "mV", "scale": 1, "offset": 0}
                    for code, lead in zip(CODES, leads)]
        manifest, data = encode_waveform(rows, channels, request=request, modality="ecg",
            sampling={"sample_rate_hz": rate_hz, "start_ms": state.time_ms - duration, "duration_ms": duration},
            provenance_id=provenance)
        result = {"schema_version": 1, **{k: request[k] for k in
                  ("provider_id", "provider_version", "acquisition_id", "encounter_id",
                   "source_revision", "source_time_ms")},
                  "status": "available", "observations": [], "artifact_ids": [manifest["artifact_id"]],
                  "warnings": []}
        artifacts = {manifest["artifact_id"]: (manifest, data)}
        validate_provider_result(result, request, self._manifest, definition, {manifest["artifact_id"]: manifest})
        return result, artifacts
