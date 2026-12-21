"""Pinned, synthetic Pulse condition states. No clinical case definitions."""
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2] / "fixtures/pulse"
PIN = "a1b46e061e400209cc5782068709153c7d487fbf"
BINDING_SHA = "98d508df18094801477c9cd49bd18cefda2cd791089f62abb4882d6ce92dcc86"
PATIENT_SHA = "df99d070d06ae3b7f81e863e991499eabbe092f7c72c884146f293bf4c87eaa2"
PROFILE = "pulse-condition-engineering/1"
MAX_BYTES = 8_000_000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def descriptors(root=ROOT):
    profiles = json.loads((root / "condition-profiles-v1.json").read_text(encoding="utf-8"))
    lock = json.loads((root / "states/state-lock-v1.json").read_text(encoding="utf-8"))
    if (profiles["schema"] != "pulse-condition-profiles/1" or lock["schema"] != "pulse-condition-states/1"
            or any(profiles[key] != value or lock[key] != value for key, value in
                   (("engine_pin", PIN), ("binding_sha256", BINDING_SHA), ("patient_sha256", PATIENT_SHA)))
            or lock["profiles_sha256"] != digest(canonical(profiles))
            or set(lock["states"]) != set(profiles["profiles"])):
        raise ValueError("invalid Pulse condition lock")
    for key, descriptor in lock["states"].items():
        if (re.fullmatch(r"[a-z][a-z-]{0,40}", key) is None or
                set(descriptor) != {"sha256", "byte_length"} or
                re.fullmatch(r"[0-9a-f]{64}", descriptor["sha256"]) is None or
                type(descriptor["byte_length"]) is not int or not 0 < descriptor["byte_length"] <= MAX_BYTES):
            raise ValueError("invalid Pulse state descriptor")
    return profiles["profiles"], lock["states"]


def descriptor(condition_id, root=ROOT):
    profiles, states = descriptors(root)
    if not isinstance(condition_id, str) or condition_id not in states:
        raise ValueError("unknown Pulse condition")
    return profiles[condition_id], states[condition_id]


def load_state(condition_id, root=ROOT):
    _, state = descriptor(condition_id, root)
    data = (root / "states" / (condition_id + ".bin")).read_bytes()
    if len(data) != state["byte_length"] or digest(data) != state["sha256"]:
        raise ValueError("Pulse condition state checksum mismatch")
    return data


def catalog(root=ROOT):
    try:
        profiles, _ = descriptors(root)
        return [{"id": key, "label": spec["label"]} for key, spec in profiles.items()]
    except (OSError, KeyError, TypeError, ValueError):
        return []
