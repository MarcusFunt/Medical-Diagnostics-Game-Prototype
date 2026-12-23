"""A bounded, authored full blood count from the shared patient snapshot."""
from __future__ import annotations

import math
from contracts.platform_v1 import canonical_sha256
import patient_state

METHOD = "authored-cbc/1"
SCHEMA = "clinical-cbc-acquisition/1"
HAEMOGLOBIN_REFERENCE = {"female": ("120–160", 120), "male": ("130–170", 130)}


def measure(values, sex, annotate=True):
    """Return the existing teaching panel, preserving its illustrative intervals."""
    if sex not in HAEMOGLOBIN_REFERENCE:
        raise ValueError("unavailable CBC reference")
    specs = (
        ("state.haemoglobin", "Haemoglobin", "g/L", HAEMOGLOBIN_REFERENCE[sex][0]),
        ("state.mcv", "MCV", "fL", "80–100"),
        ("state.white_cells", "White cell count", "10*9/L", "4–11"),
    )
    measurements = []
    for key, name, unit, reference in specs:
        record = values[key]
        if (record["status"] != "known" or record["unit"] != unit
                or record["owner"] != patient_state.OWNER
                or type(record["value"]) not in (int, float)
                or not math.isfinite(record["value"]) or record["value"] < 0):
            raise ValueError("unavailable CBC input")
        # Preserve the existing player-facing notation for the white cell count.
        display_unit = "×10⁹/L" if key == "state.white_cells" else unit
        measurements.append({"name": name, "value": record["value"], "unit": display_unit, "reference": reference})
    result = {"measurements": measurements}
    if annotate:
        result["notes"] = ["This fictional teaching panel includes haemoglobin, MCV and white cell count only."]
    return result


def evidence_roles(body, sex):
    """A low haemoglobin finding is nonspecific and does not establish its cause."""
    haemoglobin = next(m for m in body["measurements"] if m["name"] == "Haemoglobin")
    if haemoglobin["unit"] != "g/L":
        raise ValueError("invalid haemoglobin unit")
    return ["low_haemoglobin"] if haemoglobin["value"] < HAEMOGLOBIN_REFERENCE[sex][1] else []


def capture(patient, order_id):
    """Bind the sample to the exact accepted patient snapshot and order."""
    if (patient["schema"] != patient_state.SCHEMA or not isinstance(order_id, str) or not order_id
            or patient["sha256"] != canonical_sha256({k: v for k, v in patient.items() if k != "sha256"})):
        raise ValueError("invalid CBC acquisition")
    body = measure(patient["values"], patient["profile"]["sex"])
    identity = {
        "schema": SCHEMA, "method": METHOD, "playthrough_id": patient["playthrough_id"],
        "case_version_id": patient["case_version_id"], "order_id": order_id,
        "source_ms": patient["clinical_time_ms"], "source_revision": patient["revision"],
        "patient_snapshot_sha256": patient["sha256"],
        "body_sha256": canonical_sha256(body),
    }
    acquisition_id = "cbc-" + canonical_sha256({
        key: identity[key] for key in ("playthrough_id", "case_version_id", "order_id")
    })[:24]
    identity["acquisition_id"] = acquisition_id
    return {"body": body, "acquisition": {**identity, "sha256": canonical_sha256(identity)}}


def public_acquisition(acquisition):
    """Release only non-diagnostic acquisition metadata."""
    return {key: acquisition[key] for key in ("acquisition_id", "source_ms", "source_revision", "method")}


def validate_capture(play, order_id, order):
    captured = order["capture"]
    acquisition = captured["acquisition"]
    revision = acquisition["source_revision"]
    if type(revision) is not int or not 0 <= revision <= play["revision"]:
        raise ValueError("invalid CBC source revision")
    model = play["_private_case"]["clinical_model"]
    source = patient_state.snapshot(model, play["playthrough_id"], play["case_version_id"],
                                    order["capture_at_ms"], revision)
    expected = capture(source, order_id)
    if (set(captured) != {"body", "acquisition", "supports"}
            or captured["body"] != expected["body"] or acquisition != expected["acquisition"]):
        raise ValueError("invalid CBC capture binding")
    return public_acquisition(acquisition)
