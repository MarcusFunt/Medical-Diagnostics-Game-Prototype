"""Additional procedural investigation fixtures. No clinical models or interpretation."""
import math
import struct

from contracts.provider import validate_provider_result
from cine_store import encode_cine
from engineering_investigations import EngineeringInvestigationProvider, SPECS, channels_for, markers_for
from waveform_store import encode_waveform

PROVENANCE = "prov-engineering-advanced"
ADVANCED = {
    "engineering_ultrasound_cine": {
        "modality": "echo", "duration": 2000, "shape": [21, 64, 64],
        "spacing": [0.5, 0.5], "interval": 100,
        "channels": [("echo-intensity", "Relative echo intensity", "1")],
    },
    "engineering_doppler": {
        "modality": "waveform", "duration": 4000, "rate": 100,
        "channels": [("axial-velocity", "Axial velocity", "cm/s")],
        "markers": [(0, "Fixture cycle A"), (2000, "Fixture cycle B")],
    },
    "engineering_capnography": {
        "modality": "waveform", "duration": 8000, "rate": 50,
        "channels": [("co2-pressure", "CO2 pressure", "mm[Hg]")],
        "markers": [(0, "Fixture breath A"), (4000, "Fixture breath B")],
    },
    "engineering_evoked_potential": {
        "modality": "eeg", "duration": 2000, "rate": 500,
        "channels": [("cortex-a", "Cortex A", "uV"), ("cortex-b", "Cortex B", "uV"),
                     ("cortex-c", "Cortex C", "uV")],
        "markers": [(100, "Fixture stimulus 1"), (600, "Fixture stimulus 2"),
                    (1100, "Fixture stimulus 3"), (1600, "Fixture stimulus 4")],
    },
}


def cine_bytes(seed):
    """Integer moving geometric phantom, frame-major u16le."""
    data = bytearray()
    for frame in range(21):
        shift = abs(10 - frame) // 2
        for row in range(64):
            for col in range(64):
                radius = (col - 31 - shift) ** 2 + (row - 31) ** 2
                intensity = 350 + (col * 17 + row * 11 + frame * 3 + seed) % 70
                if 230 <= radius <= 300:
                    intensity += 1800
                if (col - 21 + shift) ** 2 + (row - 37) ** 2 < 36:
                    intensity += 700
                data.extend(struct.pack("<H", intensity))
    return bytes(data)


def advanced_rows(name, seed):
    if name == "engineering_doppler":
        phase = (seed % 8) * math.pi / 4
        return [[30 * math.sin(2 * math.pi * i / 200 + phase)
                 + 7 * math.sin(4 * math.pi * i / 200)] for i in range(400)]
    if name == "engineering_capnography":
        rows = []
        for i in range(400):
            phase = (i % 200) / 200
            rise = min(1, max(0, (phase - .2) / .12))
            fall = min(1, max(0, (1 - phase) / .12))
            rows.append([max(0, min(rise, fall)) * (36 + 2 * math.sin(math.pi * phase))])
        return rows
    if name == "engineering_evoked_potential":
        rows = []
        for i in range(1000):
            t = i / 500
            phase = (seed % 8) * math.pi / 4
            row = []
            for channel in range(3):
                value = .4 * math.sin(2 * math.pi * (9 + channel) * t + phase)
                for onset in (.1, .6, 1.1, 1.6):
                    dt = t - onset
                    value += (3 + channel * .4) * math.exp(-((dt - .045 - channel * .004) / .012) ** 2)
                    value -= 2 * math.exp(-((dt - .085 - channel * .004) / .018) ** 2)
                row.append(value)
            rows.append(row)
        return rows
    raise ValueError("unknown advanced signal")


class AdvancedInvestigationProvider(EngineeringInvestigationProvider):
    def __init__(self, manifest):
        super().__init__(manifest)
        self.provenance_id = PROVENANCE

    def validate_artifacts(self, definition, request, manifests):
        name = definition["investigation_id"]
        if name in SPECS:
            return super().validate_artifacts(definition, request, manifests)
        spec = ADVANCED[name]
        if len(manifests) != 1:
            raise ValueError("one advanced artifact required")
        m = next(iter(manifests.values()))
        if (m["modality"] != spec["modality"] or m["channels"] != channels_for(spec)
                or m["provenance_id"] != self.provenance_id):
            raise ValueError("advanced artifact interpretation mismatch")
        if "shape" in spec:
            geometry = {"axis_order": "frame,row,column", "pixel_spacing_mm": spec["spacing"],
                        "start_ms": request["source_time_ms"] - spec["duration"],
                        "frame_interval_ms": spec["interval"]}
            if m["format"] != "u16le-cine" or m["shape"] != spec["shape"] or m["cine"] != geometry:
                raise ValueError("advanced cine geometry mismatch")
        else:
            rate, duration = spec["rate"], spec["duration"]
            if (m["format"] != "f32le" or m["shape"] != [rate * duration // 1000, len(spec["channels"])]
                    or m["sampling"] != {"sample_rate_hz": rate, "start_ms": request["source_time_ms"] - duration,
                                         "duration_ms": duration} or m.get("annotations") != markers_for(spec)):
                raise ValueError("advanced signal timing mismatch")

    def acquire_bundle(self, state, definition, request):
        name = definition["investigation_id"]
        if name in SPECS:
            return super().acquire_bundle(state, definition, request)
        self._check_state_request(state, request, definition)
        spec = ADVANCED[name]
        if state.time_ms < spec["duration"]:
            raise ValueError("advanced acquisition window unavailable")
        if "shape" in spec:
            manifest, data = encode_cine(cine_bytes(state.seed), spec["shape"], spec["spacing"], spec["interval"],
                                         request, self.provenance_id)
        else:
            manifest, data = encode_waveform(advanced_rows(name, state.seed), channels_for(spec), request=request,
                sampling={"sample_rate_hz": spec["rate"], "start_ms": state.time_ms - spec["duration"],
                          "duration_ms": spec["duration"]}, provenance_id=self.provenance_id,
                modality=spec["modality"], annotations=markers_for(spec))
        result = {"schema_version": 1, **{k: request[k] for k in
                  ("provider_id", "provider_version", "acquisition_id", "encounter_id", "source_revision", "source_time_ms")},
                  "status": "available", "observations": [], "artifact_ids": [manifest["artifact_id"]], "warnings": []}
        validate_provider_result(result, request, self._manifest, definition, {manifest["artifact_id"]: manifest})
        self.validate_artifacts(definition, request, {manifest["artifact_id"]: manifest})
        return result, {manifest["artifact_id"]: (manifest, data)}
