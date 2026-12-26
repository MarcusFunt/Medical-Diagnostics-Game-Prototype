"""Exact, reviewable mappings from chart labels to weak pathology candidates."""
import json
from pathlib import Path

from .catalog import label_key

PATH = Path(__file__).with_name("pathologies.json")
CONFIG = json.loads(PATH.read_text(encoding="utf-8"))
VERSION = CONFIG["version"]


def code_key(code):
    # Preserve leading zeros. Only the exact curated code is accepted.
    return (code or "").strip().upper().replace(".", "")


def text_key(text):
    return "|".join(label_key(part) for part in (text or "").split("|"))


def build_indexes():
    codes, labels, ids = {}, {}, set()
    for group in CONFIG["groups"]:
        group_id = group["id"]
        if group_id in ids:
            raise ValueError(f"Duplicate pathology group {group_id}")
        ids.add(group_id)
        for system in ("icd9", "icd10"):
            for code in group.get(system, []):
                key = code_key(code)
                if key in codes:
                    raise ValueError(f"Ambiguous curated code {code}")
                codes[key] = (group_id, system)
        for source in ("eicu", "vitaldb"):
            for label in group.get(source, []):
                key = (source, text_key(label))
                if key in labels:
                    raise ValueError(f"Ambiguous curated label {label}")
                labels[key] = group_id
    return codes, labels


CODES, LABELS = build_indexes()


def candidates(dataset, raw_text, raw_codes=None):
    """Return evidence links, never a diagnosis or a negative label."""
    found = []
    if dataset == "eicu":
        for token in (raw_codes or "").split(","):
            key = code_key(token)
            if key in CODES:
                group, system = CODES[key]
                found.append((group, system, token.strip()))
    # Keep contradictory exact text visible so the training view can quarantine it.
    group = LABELS.get((dataset, text_key(raw_text)))
    if group and (not found or any(item[0] != group for item in found)):
        found.append((group, "exact_text", raw_text))
    # A repeated code in one source row is one piece of evidence.
    return list(dict.fromkeys(found))
