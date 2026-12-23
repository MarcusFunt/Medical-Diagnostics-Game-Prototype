"""A bounded synthetic 12-lead recording driven by the shared sinus state.

The generator supplies illustrative morphology. It is not a measured ECG or a
validated electrophysiology model. Rate is held at the collection snapshot.
"""
from __future__ import annotations

from contracts.platform_v1 import canonical_sha256
import patient_state
from waveform_adapters import AdapterUnavailable, CODES, LEADS, generator_rows
from waveform_store import encode_waveform, public_manifest, validate_waveform_manifest

METHOD = "synthetic-sinus-12-lead/1"
PROVENANCE = "prov-clinical-sinus-v1"
CHANNELS = [{"code": code, "label": lead, "unit": "mV", "scale": 1, "offset": 0}
            for code, lead in zip(CODES, LEADS)]
SAMPLING = {"sample_rate_hz": 500, "duration_ms": 10000}


def _inputs(patient):
    if (patient["schema"] != patient_state.SCHEMA
            or patient["model_version"] not in patient_state.SIGNAL_MODELS
            or patient["sha256"] != canonical_sha256({k: v for k, v in patient.items() if k != "sha256"})):
        raise ValueError("invalid ECG patient snapshot")
    values = patient["values"]
    def value(key):
        record = values.get("state." + key)
        if (not isinstance(record, dict) or record.get("status") != "known"
                or record.get("owner") != patient_state.OWNER
                or record.get("unit") != patient_state.UNITS["state." + key]):
            raise ValueError("unavailable ECG input")
        return record["value"]
    rate, rhythm = value("heart_rate"), value("rhythm")
    if type(rate) is not int or not 40 <= rate <= 180 or rhythm != "regular_sinus":
        raise ValueError("unsupported ECG rate or rhythm")
    return rate, rhythm


def report(patient):
    rate, _ = _inputs(patient)
    rhythm = "Sinus tachycardia" if rate > 100 else "Sinus rhythm"
    return {"findings": [f"{rhythm} at {rate} /min."],
            "notes": ["Synthetic 12-lead signal. Morphology is illustrative and cannot establish a diagnosis.",
                      "Rate is held at the collection snapshot for the 10-second recording."]}


def _request(patient, order_id):
    if not isinstance(order_id, str) or not order_id:
        raise ValueError("invalid ECG order")
    acquisition_id = "ecg-" + canonical_sha256(
        [patient["playthrough_id"], patient["case_version_id"], order_id])[:24]
    return {"encounter_id": patient["playthrough_id"], "acquisition_id": acquisition_id,
            "source_revision": patient["revision"], "source_time_ms": patient["clinical_time_ms"]}


def _acquisition(patient, order_id, manifest, body):
    request = _request(patient, order_id)
    identity = {"schema": "clinical-ecg-acquisition/1", "method": METHOD,
                "playthrough_id": patient["playthrough_id"], "case_version_id": patient["case_version_id"],
                "order_id": order_id, "acquisition_id": request["acquisition_id"],
                "source_ms": request["source_time_ms"], "source_revision": request["source_revision"],
                "patient_snapshot_sha256": patient["sha256"], "body_sha256": canonical_sha256(body),
                "artifact_id": manifest["artifact_id"]}
    return {**identity, "sha256": canonical_sha256(identity)}


def capture(patient, order_id):
    rate, _ = _inputs(patient)
    request = _request(patient, order_id)
    if request["source_time_ms"] < SAMPLING["duration_ms"]:
        raise ValueError("ECG collection time is too early")
    rows = generator_rows(patient["seed"], rate)
    manifest, payload = encode_waveform(rows, CHANNELS, request=request, modality="ecg",
        sampling={**SAMPLING, "start_ms": request["source_time_ms"] - SAMPLING["duration_ms"]},
        provenance_id=PROVENANCE)
    body = report(patient)
    return {"body": body, "acquisition": _acquisition(patient, order_id, manifest, body),
            "manifest": manifest}, payload


def released_body(captured, release_ms):
    manifest = {**captured["manifest"], "visibility": "released", "released_at_ms": release_ms}
    return {**captured["body"], "artifact": public_manifest(manifest)}


def validate_capture(play, order_id, order, connection):
    captured = order["capture"]
    if set(captured) != {"body", "acquisition", "manifest", "supports"} or captured["supports"] != []:
        raise ValueError("invalid ECG capture")
    revision = captured["acquisition"]["source_revision"]
    if type(revision) is not int or not 0 <= revision <= play["revision"]:
        raise ValueError("invalid ECG source revision")
    source = patient_state.snapshot(play["_private_case"]["clinical_model"], play["playthrough_id"],
                                    play["case_version_id"], order["capture_at_ms"], revision)
    _inputs(source)
    request = _request(source, order_id)
    manifest = captured["manifest"]
    validate_waveform_manifest(manifest)
    if (manifest["encounter_id"] != request["encounter_id"]
            or manifest["acquisition_id"] != request["acquisition_id"]
            or manifest["source_revision"] != request["source_revision"]
            or manifest["acquired_at_ms"] != request["source_time_ms"]
            or manifest["modality"] != "ecg" or manifest["format"] != "f32le"
            or manifest["shape"] != [5000, 12] or manifest["channels"] != CHANNELS
            or manifest["provenance_id"] != PROVENANCE or manifest["visibility"] != "private"
            or manifest["sampling"] != {**SAMPLING, "start_ms": request["source_time_ms"] - 10000}
            or captured["body"] != report(source)
            or captured["acquisition"] != _acquisition(source, order_id, manifest, captured["body"])):
        raise ValueError("invalid ECG source binding")
    from waveform_store import get
    get(connection, manifest)
