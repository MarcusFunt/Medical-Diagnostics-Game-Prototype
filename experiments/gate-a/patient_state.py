"""Versioned shared state for the bounded, fictional clinical cases.

The authored trajectory preserves the v1 teaching values. It is not a
validated physiological engine or a mapping to Pulse.
"""
from __future__ import annotations

from contracts.platform_v1 import canonical_sha256

SCHEMA = "shared-patient/1"
MODEL = "adult-dyspnoea-v1"
OWNER = "authored-case/1"
MAX_TIME_MS = 2**31 - 1

# Units describe the authored values. Categories have no numeric unit.
UNITS = {
    "state.temperature": "Cel", "state.respiratory_rate": "1/min",
    "state.oxygen_saturation": "%", "state.heart_rate": "1/min",
    "state.systolic_pressure": "mm[Hg]", "state.diastolic_pressure": "mm[Hg]",
    "state.haemoglobin": "g/L", "state.mcv": "fL",
    "state.white_cells": "10*9/L", "state.ferritin": "ug/L",
    "state.crp": "mg/L", "state.iron_stores": None,
    "state.iron_availability": None, "state.inflammation": None,
    "state.focal_lung_finding": None, "state.pallor": None, "state.rhythm": None,
}
CATEGORIES = {
    "state.iron_stores": {"reduced", "adequate"},
    "state.iron_availability": {"reduced", "adequate"},
    "state.inflammation": {"present", "absent"},
    "state.focal_lung_finding": {"right_base", "none"},
    "state.pallor": {"present", "absent"},
    "state.rhythm": {"regular_sinus"},
}


def _check_model(model, time_ms):
    if (not isinstance(model, dict) or model.get("version") != MODEL
            or type(time_ms) is not int or not 0 <= time_ms <= MAX_TIME_MS
            or type(model.get("seed")) is not int or not 0 <= model["seed"] <= MAX_TIME_MS
            or type(model.get("age")) is not int or not 30 <= model["age"] <= 68
            or model.get("sex") not in {"female", "male"}
            or type(model.get("infection")) is not bool
            or type(model.get("iron_deficiency")) is not bool
            or type(model.get("variation")) is not int or not 0 <= model["variation"] < 5):
        raise ValueError("invalid shared patient input")


def values_at(model, time_ms):
    """Evaluate the pinned authored trajectory at an encounter time."""
    _check_model(model, time_ms)
    infection, iron, v = model["infection"], model["iron_deficiency"], model["variation"]
    step = min(time_ms // 7200000, 3) if infection else 0
    raw = {
        "state.temperature": round(38.1 + v * .15 + step * .1, 1) if infection else round(36.7 + v * .05, 1),
        "state.respiratory_rate": 23 + v + step if infection else 17 + v % 2,
        "state.oxygen_saturation": max(90, 95 - v // 2 - step) if infection else 98,
        "state.heart_rate": 98 + 2 * v + 3 * int(iron) + step * 2 if infection else 94 + v * 2,
        "state.systolic_pressure": 118 if infection else 122,
        "state.diastolic_pressure": 72 if infection else 76,
        "state.haemoglobin": 91 + 2 * v if iron else 139 + 2 * v,
        "state.mcv": 72 + v if iron else 87 + v,
        "state.ferritin": 7 + v if iron else 96 + 5 * v,
        "state.white_cells": round(12.1 + .6 * v, 1) if infection else round(6.1 + .2 * v, 1),
        "state.crp": 78 + 8 * v if infection else 3 + v,
        "state.iron_stores": "reduced" if iron else "adequate",
        "state.iron_availability": "reduced" if iron else "adequate",
        "state.inflammation": "present" if infection else "absent",
        "state.focal_lung_finding": "right_base" if infection else "none",
        "state.pallor": "present" if iron else "absent",
        "state.rhythm": "regular_sinus",
    }
    return {key: {"value": value, "unit": UNITS[key], "owner": OWNER, "status": "known"}
            for key, value in raw.items()}


def knowledge_for(model):
    """Author the patient's reports separately from biological measurements."""
    _check_model(model, 0)
    infection, iron = model["infection"], model["iron_deficiency"]
    reports = {
        "blood_loss": ("My periods have been heavier than usual. I haven't noticed blood in my stools."
                       if model["sex"] == "female" and iron else
                       "I haven't noticed blood in my stools or urine, or other unusual bleeding."),
        "diet": "I eat a mixed diet. I haven't made a major change recently.",
        "sputum": "I bring up a little yellowish phlegm." if infection else "I haven't been coughing anything up.",
        "cough": "I've had a cough for about four days." if infection else "I haven't had a persistent cough.",
        "fever": "I've felt feverish and shivery for the last few days." if infection else "I haven't felt feverish or shivery.",
        "chest_pain": "It sometimes hurts on one side when I take a deep breath." if infection else "I haven't had chest pain.",
        "breath": ("I've become more short of breath over the last four days."
                   if infection else "I've been getting out of breath on stairs for several weeks."),
        "fatigue": ("I've felt unusually tired for several weeks, even before this visit."
                    if iron else "I've felt tired since this illness started."),
        "medication": "I don't take regular prescription medicines or iron supplements.",
        "smoking": "I don't smoke or vape.",
        "history": "I haven't been diagnosed with asthma or heart disease.",
        "exposure": "I haven't travelled recently and don't know of anyone sick around me.",
        "onset": ("The breathing problem got worse about four days ago. The tiredness had been there for weeks."
                  if infection and iron else "It started about four days ago."
                  if infection else "It has gradually built up over several weeks."),
        "presenting": ("I've been short of breath and tired. The breathing got worse over the last few days."
                       if infection and iron else "I've been coughing and feeling short of breath for a few days."
                       if infection else "I've been tired and getting short of breath when I walk upstairs."),
        "unknown": "I'm not sure about that.",
    }
    approximate = {"cough", "fever", "breath", "fatigue", "onset", "presenting"}
    history = {"blood_loss", "diet", "medication", "smoking", "history", "exposure"}
    return {topic: {"text": text, "source": "patient_report",
                    "kind": "recollection" if topic in history else "experience",
                    "certainty": "unknown" if topic == "unknown" else "approximate" if topic in approximate else "known"}
            for topic, text in reports.items()}


def snapshot(model, play_id, case_version_id, time_ms, revision):
    if (not isinstance(play_id, str) or not play_id or not isinstance(case_version_id, str)
            or not case_version_id or type(revision) is not int or revision < 0):
        raise ValueError("invalid shared patient binding")
    values = values_at(model, time_ms)
    body = {
        "schema": SCHEMA, "model_version": MODEL, "owner": OWNER,
        "playthrough_id": play_id, "case_version_id": case_version_id,
        "clinical_time_ms": time_ms, "revision": revision, "seed": model["seed"],
        "profile": {"age": model["age"], "sex": model["sex"]},
        "conditions": {"pneumonia": model["infection"], "iron_deficiency_anemia": model["iron_deficiency"]},
        "values": values, "knowledge": knowledge_for(model),
    }
    return {**body, "sha256": canonical_sha256(body)}


def synchronize(play):
    model = play["_private_case"]["clinical_model"]
    play["shared_patient"] = snapshot(model, play["playthrough_id"], play["case_version_id"],
                                      play["elapsed_ms"], play["revision"])


def validate(play):
    expected = snapshot(play["_private_case"]["clinical_model"], play["playthrough_id"],
                        play["case_version_id"], play["elapsed_ms"], play["revision"])
    if play["shared_patient"] != expected:
        raise ValueError("invalid shared patient continuation")


def values_for(model, time_ms, patient=None):
    if patient is None:
        return values_at(model, time_ms)
    if (patient["schema"] != SCHEMA or patient["model_version"] != model["version"]
            or patient["clinical_time_ms"] != time_ms):
        raise ValueError("shared patient time or version mismatch")
    return patient["values"]


def legacy_values(values):
    """Project shared values into the existing clinical UI's field names."""
    def value(key):
        record = values["state." + key]
        if record["status"] != "known" or record["unit"] != UNITS["state." + key]:
            raise ValueError("unavailable shared patient value")
        return record["value"]
    return {
        "temperature_c": value("temperature"), "respiratory_rate": value("respiratory_rate"),
        "spo2_percent": value("oxygen_saturation"), "heart_rate": value("heart_rate"),
        "blood_pressure": f'{value("systolic_pressure")}/{value("diastolic_pressure")}',
        "haemoglobin": value("haemoglobin"), "mcv": value("mcv"), "ferritin": value("ferritin"),
        "white_cells": value("white_cells"), "crp": value("crp"),
        "focal_opacity": value("focal_lung_finding") != "none",
    }
