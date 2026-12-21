"""Reviewed, bounded derivatives of public simulated data for Gate A."""
import hashlib
from pathlib import Path
import struct

from contracts.provider import validate_provider_result
from engineering_investigations import EngineeringInvestigationProvider, SPECS
from volume_store import encode_volume
from waveform_store import encode_waveform

ROOT = Path(__file__).resolve().parents[2] / "fixtures/reference"
SPECS_BY_ID = {
    "reference_fecgsyn": {
        "file": "fecgsyn-abdominal.f32le", "sha256": "bb891efd6fef6bbca77898bb2092d670daa55fdc3155c17c360381e839759bdc",
        "bytes": 10000, "provenance": "prov-fecgsyn", "duration": 5000, "rate": 250,
        "channels": [
            {"code": "fecg-abdominal-one", "label": "Abdominal projection 1", "unit": "1", "scale": 1, "offset": 0},
            {"code": "fecg-abdominal-two", "label": "Abdominal projection 2", "unit": "1", "scale": 1, "offset": 0},
        ],
    },
    "reference_cirs_ultrasound": {
        "file": "cirs-ultrasound.u16le", "sha256": "5cfc994baed522be29f3e7b8cd6b08e3fd1608f2c067e0666ede293073637391",
        "bytes": 51042, "provenance": "prov-cirs-ultrasound", "shape": [1, 181, 141], "spacing": [1, .5, .5],
    },
}


def read_reference(spec, root=ROOT):
    data = (root / spec["file"]).read_bytes()
    if len(data) != spec["bytes"] or hashlib.sha256(data).hexdigest() != spec["sha256"]:
        raise ValueError("Reference data checksum mismatch")
    return data


class ReferenceInvestigationProvider(EngineeringInvestigationProvider):
    """Fixed reference derivatives, released under the normal provider contract."""
    def __init__(self, manifest):
        super().__init__(manifest)
        self.provenance_id = "prov-reference-fixtures"

    def validate_artifacts(self, definition, request, manifests):
        name = definition["investigation_id"]
        if name in SPECS:
            return super().validate_artifacts(definition, request, manifests)
        spec = SPECS_BY_ID[name]
        if len(manifests) != 1:
            raise ValueError("One reference artifact required")
        m = next(iter(manifests.values()))
        if m["sha256"] != spec["sha256"] or m["byte_length"] != spec["bytes"] or m["provenance_id"] != spec["provenance"]:
            raise ValueError("Reference artifact checksum or provenance mismatch")
        if "shape" in spec:
            if (m["format"] != "u16le-volume" or m["modality"] != "image" or m["shape"] != spec["shape"]
                    or m["spatial"] != {"axis_order": "slice,row,column", "spacing_mm": spec["spacing"]}
                    or m["channels"] != [{"code": "volume-intensity", "label": "Relative intensity",
                                           "unit": "1", "scale": 1, "offset": 0}]):
                raise ValueError("Reference image geometry mismatch")
        elif (m["format"] != "f32le" or m["modality"] != "ecg" or m["shape"] != [1250, 2]
              or m["channels"] != spec["channels"] or m["sampling"] != {
                  "sample_rate_hz": spec["rate"], "start_ms": request["source_time_ms"] - spec["duration"],
                  "duration_ms": spec["duration"]}):
            raise ValueError("Reference signal calibration mismatch")

    def acquire_bundle(self, state, definition, request):
        name = definition["investigation_id"]
        if name in SPECS:
            return super().acquire_bundle(state, definition, request)
        self._check_state_request(state, request, definition)
        spec = SPECS_BY_ID[name]
        data = read_reference(spec)
        if "shape" in spec:
            manifest, data = encode_volume(data, spec["shape"], spec["spacing"], request, spec["provenance"])
        else:
            if state.time_ms < spec["duration"]:
                raise ValueError("Reference window unavailable")
            rows = list(struct.iter_unpack("<ff", data))
            manifest, data = encode_waveform(rows, spec["channels"], request=request,
                sampling={"sample_rate_hz": spec["rate"], "start_ms": state.time_ms - spec["duration"],
                          "duration_ms": spec["duration"]}, provenance_id=spec["provenance"], modality="ecg")
        result = {"schema_version": 1, **{k: request[k] for k in
                  ("provider_id", "provider_version", "acquisition_id", "encounter_id", "source_revision", "source_time_ms")},
                  "status": "available", "observations": [], "artifact_ids": [manifest["artifact_id"]], "warnings": []}
        validate_provider_result(result, request, self._manifest, definition, {manifest["artifact_id"]: manifest})
        self.validate_artifacts(definition, request, {manifest["artifact_id"]: manifest})
        return result, {manifest["artifact_id"]: (manifest, data)}
