"""Explicit public DTOs for the synthetic player application.

Historical raw Gate A fixture tests intentionally exercise trusted assessments.
The ordinary player adapter must instantiate the authority with player_safe=True.
This module is a closed allowlist for the existing fixture, not a future clinical
artifact schema. Unknown fields do not cross the learner boundary.
"""
from dataclasses import replace
from contracts.platform_v1 import require_valid

RESULT_FIELDS = {
    "value", "units", "samples", "sample_offsets", "media_available",
    "primary_media_available", "accessible_text", "item_id", "acquisition_id",
    "collected_at_ms", "processed_at_ms", "eligible_at_ms", "released_at_ms",
    "quality",
}
RECEIPT_FIELDS = {
    "case_id", "case_version_id", "playthrough_id", "reason", "cause",
    "ordered", "item_id", "elapsed_ms", "committed_time_ms", "submitted_at_ms",
    "at_ms", "acquisition_id", "artifact_id", "order_id", "status", "rating", "comment", "utterance",
}
PROJECTION_FIELDS = {
    "case_id", "case_version_id", "monitor", "continuation_status", "orders",
    "history", "subjective_reports", "dialogue_history", "clinical",
}
WAVEFORM_FIELDS = {"kind", "sample_rate_hz", "duration_seconds",
                   "paper_speed_mm_s", "gain_mm_per_fixture_mv", "units",
                   "lead_order", "leads"}


def select(record, fields):
    return {key: record[key] for key in fields if key in record}


def unavailable_assessment():
    return {
        "status": "unavailable",
        "summary": "This synthetic software fixture has no clinical reference interpretation.",
        "limitations": "The displayed values are fictional and have no diagnostic meaning.",
    }


def public_result(result):
    data = select(result, RESULT_FIELDS)
    if isinstance(result.get("display_waveform"), dict):
        waveform = select(result["display_waveform"], WAVEFORM_FIELDS)
        if isinstance(waveform.get("leads"), dict):
            waveform["leads"] = select(waveform["leads"],
                {"I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"})
        data["display_waveform"] = waveform
    if isinstance(result.get("provenance"), dict):
        data["provenance"] = select(result["provenance"],
            {"investigation_version", "adapter_version", "input_hash"})
    if isinstance(result.get("validation"), dict):
        data["validation"] = select(result["validation"],
            {"policy_version", "outcome", "input_hash"})
    return data


def public_projection(projection):
    data = projection.data
    if projection.target_id == "catalog":
        return replace(projection, data=select(data, {"playable_case_ids", "publication_count", "clinical_cases"}))
    result = select(data, PROJECTION_FIELDS)
    if "platform" in data:
        result["platform"] = require_valid("PublicProjection", data["platform"])
        if "platform_configuration" in data:
            result["platform_configuration"] = require_valid("Identifier", data["platform_configuration"])
    if "laboratory" in data:
        # Constructed by pulse_laboratory.projection, which withholds private samples.
        result["laboratory"] = data["laboratory"]
    if "pulse_investigations" in data:
        # The trace projection contains released public manifests only.
        result["pulse_investigations"] = data["pulse_investigations"]
    if "released_results" in data:
        result["released_results"] = {
            key: public_result(value) for key, value in data["released_results"].items()
        }
    if "interpretation_aids" in data:
        result["interpretation_aids"] = [
            {**select(aid, {"item_id", "delivered_at_ms", "acquisition_id"}),
             "assessment": unavailable_assessment(),
             "explanation": None,
             "explanation_status": ("not_requested" if aid.get("explanation_status") == "not_requested" else "unavailable")}
            for aid in data["interpretation_aids"]
        ]
    for key in ("submission", "debrief", "review"):
        if key in data:
            result[key] = data[key] if projection.status == "encounter_complete" else None
    return replace(projection, data=result)


def public_receipt(receipt):
    data = select(receipt.data, RECEIPT_FIELDS)
    if "assessment" in receipt.data:
        data["assessment"] = unavailable_assessment()
    if "explanation_status" in receipt.data:
        data["explanation_status"] = ("not_requested" if receipt.data["explanation_status"] == "not_requested" else "unavailable")
    return replace(receipt, data=data)
