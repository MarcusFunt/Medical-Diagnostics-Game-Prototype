"""Bounded PTB-XL 1.0.3 WFDB format-16 importer for two pinned records.

The source is independent of the simulated patient. No diagnostic annotations
are imported. Only the exact reviewed record format and bytes are accepted.
"""
import hashlib
from pathlib import Path
import re
import struct

from reference_investigations import ReferenceInvestigationProvider
from contracts.provider import validate_provider_result
from waveform_store import encode_waveform

ROOT = Path(__file__).resolve().parents[2] / "fixtures/reference/ptb-xl-1.0.3"
LEADS = ("I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6")
RECORDS = {
    "ptb_xl_00001_lr": {
        "record": "00001_lr",
        "hea_sha256": "051aa38ee3f530df1f2dd35ec097439a54befceef18c60d4157da2a5628aefbb",
        "dat_sha256": "308012fb657e1eea29a86902a8576e2e173594bd16f11ec1f45c7445cec97572",
    },
    "ptb_xl_00002_lr": {
        "record": "00002_lr",
        "hea_sha256": "031eafd383317f3849f8c9737ae15ab0ad817dbf3669dabb377df5367cfaa74b",
        "dat_sha256": "b4c507d5e9b3350743b06ed3d91a33f35474b3ef873f09e1d7183fee44837346",
    },
}
CHANNELS = [{"code": "lead-" + lead.lower(), "label": "Lead " + lead, "unit": "mV", "scale": 1, "offset": 0}
            for lead in LEADS]
PROVENANCE = "prov-ptb-xl-1-0-3"
RATE, FRAMES, DURATION_MS = 100, 1000, 10000


def parse_record(header, data, record):
    """Parse only the reviewed 12-lead, 100 Hz, interleaved WFDB subset."""
    lines = header.decode("ascii").splitlines()
    if not lines or lines[0].split() != [record, "12", "100", "1000"]:
        raise ValueError("unsupported PTB-XL record header")
    signal_lines = [line for line in lines[1:] if line and not line.startswith("#")]
    if len(signal_lines) != 12 or len(data) != FRAMES * 12 * 2:
        raise ValueError("invalid PTB-XL record dimensions")
    gains, baselines, checksums, initial = [], [], [], []
    for line, lead in zip(signal_lines, LEADS):
        fields = line.split()
        if (len(fields) != 9 or fields[0] != record + ".dat" or fields[1] != "16"
                or fields[3:5] != ["16", "0"] or fields[7] != "0"
                or fields[8] != lead.upper()):
            raise ValueError("unsupported PTB-XL signal layout")
        match = re.fullmatch(r"(\d+(?:\.\d+)?)\((-?\d+)\)/mV", fields[2])
        if not match or float(match[1]) != 1000 or int(match[2]) != 0:
            raise ValueError("unsupported PTB-XL calibration")
        gains.append(float(match[1]))
        baselines.append(int(match[2]))
        initial.append(int(fields[5]))
        checksums.append(int(fields[6]) & 0xffff)
    digital = list(struct.iter_unpack("<12h", data))
    if (list(digital[0]) != initial or
            any((sum(row[c] for row in digital) & 0xffff) != checksums[c] for c in range(12))):
        raise ValueError("PTB-XL WFDB checksum mismatch")
    return [[(value - baseline) / gain for value, baseline, gain in zip(row, baselines, gains)]
            for row in digital]


def load_record(identifier, root=ROOT):
    spec = RECORDS[identifier]
    record = spec["record"]
    header = (root / (record + ".hea")).read_bytes()
    data = (root / (record + ".dat")).read_bytes()
    if (hashlib.sha256(header).hexdigest() != spec["hea_sha256"]
            or hashlib.sha256(data).hexdigest() != spec["dat_sha256"]):
        raise ValueError("PTB-XL source checksum mismatch")
    return parse_record(header, data, record)


def encoded_record(identifier, request):
    rows = load_record(identifier)
    end = request["source_time_ms"]
    if end < DURATION_MS:
        raise ValueError("PTB-XL acquisition window unavailable")
    return encode_waveform(rows, CHANNELS, request=request, modality="ecg",
        sampling={"sample_rate_hz": RATE, "start_ms": end - DURATION_MS, "duration_ms": DURATION_MS},
        provenance_id=PROVENANCE)


class PTBXLReferenceProvider(ReferenceInvestigationProvider):
    """Release recorded ECGs with the normal Gate A provider contract."""
    def __init__(self, manifest):
        super().__init__(manifest)
        self.provenance_id = "prov-engineering-reference"

    def validate_artifacts(self, definition, request, manifests):
        identifier = definition["investigation_id"]
        if identifier not in RECORDS:
            return super().validate_artifacts(definition, request, manifests)
        if len(manifests) != 1:
            raise ValueError("one PTB-XL artifact required")
        expected, _ = encoded_record(identifier, request)
        actual = next(iter(manifests.values()))
        # Release changes visibility and release time after acquisition.
        stable = ("artifact_id", "encounter_id", "acquisition_id", "source_revision", "modality", "format",
                  "byte_length", "sha256", "shape", "channels", "sampling", "acquired_at_ms", "provenance_id")
        if any(actual.get(key) != expected[key] for key in stable):
            raise ValueError("PTB-XL source identity or calibration mismatch")

    def acquire_bundle(self, state, definition, request):
        identifier = definition["investigation_id"]
        if identifier not in RECORDS:
            return super().acquire_bundle(state, definition, request)
        self._check_state_request(state, request, definition)
        manifest, data = encoded_record(identifier, request)
        result = {"schema_version": 1, **{k: request[k] for k in
                  ("provider_id", "provider_version", "acquisition_id", "encounter_id",
                   "source_revision", "source_time_ms")},
                  "status": "available", "observations": [], "artifact_ids": [manifest["artifact_id"]], "warnings": []}
        validate_provider_result(result, request, self._manifest, definition, {manifest["artifact_id"]: manifest})
        self.validate_artifacts(definition, request, {manifest["artifact_id"]: manifest})
        return result, {manifest["artifact_id"]: (manifest, data)}
