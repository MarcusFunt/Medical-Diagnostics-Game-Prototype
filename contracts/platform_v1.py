"""Validator and canonical encoding for the portable platform v1 schema.

The schema intentionally uses a small, checked subset of JSON Schema.
Python and JavaScript read the same schema and conformance fixtures.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import struct
from pathlib import Path

SCHEMA = json.loads(Path(__file__).with_name("platform-v1.schema.json").read_text(encoding="utf-8"))
DEFS = SCHEMA["$defs"]
KEYWORDS = {
    "$ref", "type", "const", "enum", "properties", "required",
    "additionalProperties", "items", "minItems", "maxItems", "uniqueItems",
    "minLength", "maxLength", "pattern", "minimum", "maximum",
}
MAX_SAFE = 2**53 - 1


def check_schema_subset(node):
    """Fail closed if a schema uses a keyword this portable validator cannot enforce."""
    unknown = set(node) - KEYWORDS
    if unknown:
        raise ValueError(f"unsupported schema keywords: {sorted(unknown)}")
    if "$ref" in node:
        ref = node["$ref"]
        if not ref.startswith("#/$defs/") or ref[8:] not in DEFS:
            raise ValueError(f"invalid schema reference: {ref}")
    for child in node.get("properties", {}).values():
        check_schema_subset(child)
    if "items" in node:
        check_schema_subset(node["items"])


for _definition in DEFS.values():
    check_schema_subset(_definition)


def _number(value):
    return (type(value) in (int, float) and abs(value) <= MAX_SAFE
            and math.isfinite(value))


def _type_matches(value, kind):
    return {
        "null": lambda: value is None,
        "boolean": lambda: type(value) is bool,
        "string": lambda: type(value) is str,
        "number": lambda: _number(value),
        "integer": lambda: _number(value) and value == int(value),
        "array": lambda: type(value) is list,
        "object": lambda: type(value) is dict,
    }[kind]()


def _check(node, value, path, errors):
    if "$ref" in node:
        return _check(DEFS[node["$ref"][8:]], value, path, errors)
    kinds = node.get("type")
    if kinds and not any(_type_matches(value, k) for k in (kinds if isinstance(kinds, list) else [kinds])):
        errors.append(f"{path}:type")
        return
    if "const" in node and value != node["const"]:
        errors.append(f"{path}:const")
    if "enum" in node and value not in node["enum"]:
        errors.append(f"{path}:enum")
    if type(value) is str:
        try:
            value.encode("utf-8", errors="strict")
        except UnicodeEncodeError:
            errors.append(f"{path}:unicode")
        if len(value) < node.get("minLength", 0) or len(value) > node.get("maxLength", MAX_SAFE):
            errors.append(f"{path}:length")
        if "pattern" in node and re.fullmatch(node["pattern"], value) is None:
            errors.append(f"{path}:pattern")
    elif type(value) in (int, float) and _number(value):
        if value < node.get("minimum", -MAX_SAFE) or value > node.get("maximum", MAX_SAFE):
            errors.append(f"{path}:range")
    elif type(value) is list:
        if len(value) < node.get("minItems", 0) or len(value) > node.get("maxItems", MAX_SAFE):
            errors.append(f"{path}:length")
        if node.get("uniqueItems"):
            try:
                keys = [canonical_text(item) for item in value]
            except (ValueError, UnicodeError, OverflowError):
                errors.append(f"{path}:nonportable")
                keys = []
            if len(keys) != len(set(keys)):
                errors.append(f"{path}:duplicate")
        for i, item in enumerate(value):
            if "items" in node:
                _check(node["items"], item, f"{path}[{i}]", errors)
    elif type(value) is dict:
        props = node.get("properties", {})
        for key in node.get("required", []):
            if key not in value:
                errors.append(f"{path}.{key}:required")
        for key, item in value.items():
            if key not in props:
                if node.get("additionalProperties") is False:
                    errors.append(f"{path}.{key}:unknown")
            else:
                _check(props[key], item, f"{path}.{key}", errors)


def _unique(rows, field):
    values = [row[field] for row in rows]
    return len(values) == len(set(values))


def _artifact_extensions(value):
    errors = []
    volume = value["format"] == "u16le-volume"
    cine = value["format"] == "u16le-cine"
    if cine:
        shape = value["shape"]
        geometry = value.get("cine", {})
        if (value["modality"] != "echo" or len(shape) != 3 or not 2 <= shape[0] <= 256
                or any(n > 256 for n in shape) or len(value["channels"]) != 1
                or value["channels"][0]["unit"] != "1" or value["channels"][0]["scale"] != 1
                or value["channels"][0]["offset"] != 0 or not geometry
                or any(key in value for key in ("spatial", "sampling", "annotations"))
                or "byte_length" not in value or "sha256" not in value
                or value.get("byte_length", 0) > 8_000_000 or math.prod(shape) * 2 != value.get("byte_length")
                or geometry["start_ms"] + (shape[0] - 1) * geometry["frame_interval_ms"] != value["acquired_at_ms"]):
            errors.append("$:cine_layout")
    elif volume:
        shape = value["shape"]
        if (value["modality"] != "image" or len(shape) != 3 or any(n > 256 for n in shape)
                or len(value["channels"]) != 1 or value["channels"][0]["unit"] != "1"
                or value["channels"][0]["scale"] != 1 or value["channels"][0]["offset"] != 0
                or "spatial" not in value or "sampling" in value or "annotations" in value
                or "byte_length" not in value or "sha256" not in value
                or value.get("byte_length", 0) > 8_000_000 or math.prod(shape) * 2 != value.get("byte_length")):
            errors.append("$:volume_layout")
    else:
        if "spatial" in value:
            errors.append("$:unexpected_spatial")
        if "annotations" in value:
            markers = value["annotations"]
            if (value["format"] != "f32le" or "sampling" not in value
                    or any(m["offset_ms"] >= value["sampling"]["duration_ms"] for m in markers)
                    or any(a["offset_ms"] > b["offset_ms"] for a, b in zip(markers, markers[1:]))):
                errors.append("$:marker_window")
    if not cine and "cine" in value:
        errors.append("$:unexpected_cine")
    return errors


def _semantics(kind, value):
    errors = []
    if kind == "InputDefinition" and value["min"] > value["max"]:
        errors.append("$:range_order")
    if kind == "ReferenceInterval" and value["low"] > value["high"]:
        errors.append("$:range_order")
    if kind in {"Observation", "PublicObservation"}:
        if (value["status"] == "available") != (value["value"] is not None):
            errors.append("$:status_value")
        if value["observed_at_ms"] > value["acquired_at_ms"]:
            errors.append("$:observation_time")
        if value["released_at_ms"] is not None and value["released_at_ms"] < value["acquired_at_ms"]:
            errors.append("$:release_time")
        if "reference_interval" in value:
            ref = value["reference_interval"]
            if ref["low"] > ref["high"] or ref["unit"] != value["unit"]:
                errors.append("$:reference_interval")
    if kind == "CapabilityManifest":
        if not _unique(value["inputs"], "code") or not _unique(value["outputs"], "code"):
            errors.append("$:duplicate_code")
        if any(x["min"] > x["max"] for x in value["inputs"]):
            errors.append("$:range_order")
    if kind == "PatientProfile" and not _unique(value["initial_parameters"], "code"):
        errors.append("$:duplicate_code")
    if kind == "EncounterState":
        if not _unique(value["checkpoints"], "provider_id"):
            errors.append("$:duplicate_provider")
        if any(c["source_time_ms"] > value["time_ms"] for c in value["checkpoints"]):
            errors.append("$:future_checkpoint")
        if any(c["encounter_id"] != value["encounter_id"] or c["profile_id"] != value["profile_id"]
               or c["profile_version"] != value["profile_version"] or c["seed"] != value["seed"]
               or c["source_revision"] > value["revision"] for c in value["checkpoints"]):
            errors.append("$:checkpoint_binding")
    if kind == "Checkpoint" and value["reference"] != "cp-" + value["sha256"]:
        errors.append("$:checkpoint_reference")
    if kind in {"ArtifactManifest", "PublicArtifact"}:
        errors.extend(_artifact_extensions(value))
    if kind == "ArtifactManifest":
        if value["format"] not in {"u16le-volume", "u16le-cine"} and "sampling" not in value:
            errors.append("$:waveform_metadata")
        if not _unique(value["channels"], "code"):
            errors.append("$:duplicate_channel")
        release = value["released_at_ms"]
        if ((value["visibility"] == "released" and release is None) or
                (value["visibility"] == "private" and release is not None) or
                (release is not None and release < value["acquired_at_ms"])):
            errors.append("$:release_time")
        if value["format"] == "f32le":
            shape = value["shape"]
            if len(shape) != 2 or shape[1] != len(value["channels"]) or math.prod(shape) * 4 != value["byte_length"] or "sampling" not in value:
                errors.append("$:array_layout")
            elif (abs(shape[0] - value["sampling"]["duration_ms"] * value["sampling"]["sample_rate_hz"] / 1000) > 0.000001
                  or value["sampling"]["start_ms"] + value["sampling"]["duration_ms"] > value["acquired_at_ms"]):
                errors.append("$:sampling_window")
            if any(channel["scale"] == 0 for channel in value["channels"]):
                errors.append("$:calibration")
    if kind == "PublicArtifact":
        if not _unique(value["channels"], "code"):
            errors.append("$:duplicate_channel")
        if value["format"] == "f32le" and (len(value["shape"]) != 2 or value["shape"][1] != len(value["channels"])):
            errors.append("$:array_layout")
        metadata = {"sampling", "byte_length", "sha256"} & value.keys()
        if value["format"] not in {"u16le-volume", "u16le-cine"} and metadata and len(metadata) != 3:
            errors.append("$:waveform_metadata")
        if value["format"] == "f32le" and len(metadata) != 3:
            errors.append("$:waveform_metadata")
        if value["format"] == "f32le" and any(channel["scale"] == 0 for channel in value["channels"]):
            errors.append("$:calibration")
        if value["format"] == "f32le" and len(metadata) == 3 and len(value["shape"]) == 2:
            sampling = value["sampling"]
            if (math.prod(value["shape"]) * 4 != value["byte_length"] or
                    abs(value["shape"][0] - sampling["duration_ms"] * sampling["sample_rate_hz"] / 1000) > 0.000001):
                errors.append("$:array_layout")
    if kind == "Configuration":
        if not _unique(value["owners"], "code") or not _unique(value["providers"], "provider_id"):
            errors.append("$:duplicate_owner_or_provider")
    if kind == "InvestigationDefinition":
        keys = [(r["provider_id"], r["code"]) for r in value["requirements"]]
        if len(keys) != len(set(keys)):
            errors.append("$:duplicate_requirement")
    if kind == "ProviderResult":
        if value["status"] != "available" and (value["observations"] or value["artifact_ids"] or "checkpoint" in value):
            errors.append("$:partial_failure")
        if not _unique(value["observations"], "observation_id"):
            errors.append("$:duplicate_id")
        for obs in value["observations"]:
            if (obs["encounter_id"] != value["encounter_id"] or obs["source_revision"] != value["source_revision"]
                    or obs["acquisition_id"] != value["acquisition_id"]
                    or obs["acquired_at_ms"] != value["source_time_ms"]):
                errors.append("$:binding")
            if obs["released_at_ms"] is not None:
                errors.append("$:provider_cannot_release")
        if "checkpoint" in value:
            cp = value["checkpoint"]
            if (cp["provider_id"] != value["provider_id"] or cp["provider_version"] != value["provider_version"]
                    or cp["source_time_ms"] > value["source_time_ms"]
                    or cp["encounter_id"] != value["encounter_id"]
                    or cp["source_revision"] != value["source_revision"]):
                errors.append("$:checkpoint_binding")
    if kind == "PublicProjection":
        if not _unique(value["observations"], "observation_id") or not _unique(value["artifacts"], "artifact_id"):
            errors.append("$:duplicate_id")
        if any(order["ordered_at_ms"] > value["time_ms"] for order in value["orders"]):
            errors.append("$:future_order")
        order_ids = [order["order_id"] for order in value["orders"] if "order_id" in order]
        if len(order_ids) != len(set(order_ids)):
            errors.append("$:duplicate_order")
        for obs in value["observations"]:
            if obs["released_at_ms"] is None or obs["released_at_ms"] > value["time_ms"]:
                errors.append("$:unreleased")
        for artifact in value["artifacts"]:
            if (artifact["format"] == "f32le" and "sampling" in artifact and
                    artifact["sampling"]["start_ms"] + artifact["sampling"]["duration_ms"] > value["time_ms"]):
                errors.append("$:future_waveform")
    return errors


def _semantic_tree(node, value, path, errors):
    """Run each named contract's rules at every depth after structural validation."""
    if "$ref" in node:
        kind = node["$ref"][8:]
        errors.extend(path + error[1:] for error in _semantics(kind, value))
        return _semantic_tree(DEFS[kind], value, path, errors)
    if isinstance(value, dict):
        for key, child in node.get("properties", {}).items():
            if key in value:
                _semantic_tree(child, value[key], f"{path}.{key}", errors)
    elif isinstance(value, list) and "items" in node:
        for i, item in enumerate(value):
            _semantic_tree(node["items"], item, f"{path}[{i}]", errors)


def validate(kind, value):
    if kind not in DEFS:
        return ["$:unknown_contract"]
    errors = []
    _check(DEFS[kind], value, "$", errors)
    if not errors:
        _semantic_tree({"$ref": "#/$defs/" + kind}, value, "$", errors)
    return errors


def require_valid(kind, value):
    errors = validate(kind, value)
    if errors:
        raise ValueError(f"{kind}: {', '.join(errors)}")
    return value


def _tag(value):
    if value is None:
        return ["z"]
    if type(value) is bool:
        return ["b", value]
    if type(value) in (int, float):
        if not _number(value):
            raise ValueError("nonportable number")
        n = float(value) if value != 0 else 0.0
        return ["n", struct.pack(">d", n).hex()]
    if type(value) is str:
        value.encode("utf-8", errors="strict")
        return ["s", value]
    if type(value) is list:
        return ["a", [_tag(item) for item in value]]
    if type(value) is dict and all(type(k) is str for k in value):
        keys = sorted(value, key=lambda k: k.encode("utf-16-be", errors="strict"))
        return ["o", [[key, _tag(value[key])] for key in keys]]
    raise ValueError("nonportable value")


def canonical_text(value):
    """platform-canonical/1, UTF-8 encoded when hashing."""
    return json.dumps(_tag(value), ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def canonical_sha256(value):
    return hashlib.sha256(canonical_text(value).encode("utf-8")).hexdigest()
