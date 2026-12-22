"""Bounded fictional teaching cases. Every public observation derives from one case model.

This is an illustrative, versioned simulation. It has not been clinically validated.
No real patient data, radiograph pixels or waveform assets are represented here.
"""
from __future__ import annotations

import hashlib
import json
import re

MODEL_VERSION = "adult-dyspnoea-v1"
RUBRIC_VERSION = "adult-dyspnoea-rubric-v1"
SOURCES = [
    {"title": "NICE NG250, pneumonia diagnosis and management",
     "url": "https://www.nice.org.uk/guidance/NG250/chapter/recommendations"},
    {"title": "British Society of Gastroenterology, iron deficiency anaemia in adults",
     "url": "https://gut.bmj.com/content/70/11/2030"},
]
DIAGNOSES = {
    "pneumonia": "Community-acquired pneumonia",
    "iron_deficiency_anemia": "Iron deficiency anaemia",
    "viral_respiratory_infection": "Viral respiratory infection",
    "asthma": "Asthma",
    "heart_failure": "Heart failure",
    "anemia_unspecified": "Anaemia, cause unspecified",
}
EXAMS = {
    "general": "General appearance and vital signs",
    "respiratory": "Respiratory examination",
    "cardiovascular": "Cardiovascular examination",
    "pallor": "Examine conjunctivae and hands",
    "abdomen": "Abdominal examination",
}
# Collection and release are simulated times measured from the order.
INVESTIGATIONS = {
    "cbc": {"label": "Full blood count", "delay_ms": 900000},
    "ferritin": {"label": "Serum ferritin", "delay_ms": 3600000},
    "chest_xray": {"label": "Chest radiograph report", "delay_ms": 1800000},
    "crp": {"label": "C-reactive protein", "delay_ms": 1800000},
    "ecg": {"label": "12-lead ECG report", "delay_ms": 900000},
}
TOPICS = [
    ("blood_loss", r"bleed|blood loss|blood in (?:your |the )?(?:stool|urine)|black stool|period|menstrua|heavy flow"),
    ("diet", r"\bdiet\b|vegetarian|vegan|nutrition|iron intake|eat meat"),
    ("sputum", r"sputum|phlegm|mucus|productive|cough up"),
    ("cough", r"\bcough(?:ing)?\b"),
    ("fever", r"fever|temperature|chill|rigor|sweat|shiver"),
    ("chest_pain", r"chest pain|pain.*(?:chest|breath)|pleuritic|hurt.*(?:breath|chest)"),
    ("breath", r"breath|dyspn|short of air|winded|breathing"),
    ("fatigue", r"fatigue|tired|weak|energy|exhaust|dizz|light.?headed"),
    ("medication", r"medicin|medicat|drug|tablet|prescri|supplement"),
    ("smoking", r"smok|vaping|vape|tobacco"),
    ("history", r"medical history|past history|previous|prior|asthma|heart disease|conditions"),
    ("exposure", r"travel|contact|sick|infection|expos"),
    ("onset", r"when|how long|start|began|onset|duration"),
    ("presenting", r"what brings|what.?s wrong|how can|tell me|symptom|presenting"),
]

def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def make_case(seed):
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("invalid seed")
    profile = ("pneumonia", "iron_deficiency_anemia", "both")[seed % 3]
    sex = "female" if (seed // 3) % 2 == 0 else "male"
    age = 30 + ((seed * 17 + 11) % 39)
    model = {
        "version": MODEL_VERSION, "seed": seed, "sex": sex, "age": age,
        "infection": profile in ("pneumonia", "both"),
        "iron_deficiency": profile in ("iron_deficiency_anemia", "both"),
        "variation": (seed // 6) % 5,
    }
    case_id = "clinical-" + digest([MODEL_VERSION, seed])[:16]
    return {
        "case_id": case_id, "case_version_id": case_id + ":" + MODEL_VERSION,
        "schema_version": 1, "initial_state": {}, "trajectory": [],
        "dialogue_mode": "clinical_grounded", "clinical_model": model, "published": True,
    }

def diagnoses(model):
    return [key for key, present in (("pneumonia", model["infection"]),
            ("iron_deficiency_anemia", model["iron_deficiency"])) if present]

def state_at(model, time_ms):
    if model["version"] != MODEL_VERSION or type(time_ms) is not int or time_ms < 0:
        raise ValueError("invalid clinical state")
    infection, iron, v = model["infection"], model["iron_deficiency"], model["variation"]
    # A small bounded change over the first six simulated hours.
    progression = min(time_ms // 7200000, 3) if infection else 0
    return {
        "temperature_c": round(38.1 + v * .15 + progression * .1, 1) if infection else round(36.7 + v * .05, 1),
        "respiratory_rate": 23 + v + progression if infection else 17 + v % 2,
        "spo2_percent": max(90, 95 - v // 2 - progression) if infection else 98,
        "heart_rate": (98 + 2 * v + 3 * int(iron) + progression * 2) if infection else 94 + v * 2,
        "blood_pressure": "118/72" if infection else "122/76",
        "haemoglobin": (91 + 2 * v) if iron else 139 + 2 * v,
        "mcv": (72 + v) if iron else 87 + v,
        "ferritin": 7 + v if iron else 96 + 5 * v,
        "white_cells": round(12.1 + .6 * v, 1) if infection else round(6.1 + .2 * v, 1),
        "crp": 78 + 8 * v if infection else 3 + v,
        "focal_opacity": infection,
    }

def vitals(state):
    return {"temperature_c": state["temperature_c"], "respiratory_rate": state["respiratory_rate"],
            "spo2_percent": state["spo2_percent"], "heart_rate": state["heart_rate"],
            "blood_pressure": state["blood_pressure"]}

def presentation(model):
    return {
        "age": model["age"], "sex": model["sex"],
        "chief_complaint": "Shortness of breath and tiredness",
        "setting": "Adult acute assessment unit",
        "initial_vitals": vitals(state_at(model, 0)),
        "model_version": MODEL_VERSION,
    }

def classify(question):
    return next((name for name, pattern in TOPICS if re.search(pattern, question.lower())), "unknown")

def topic_ids():
    return [name for name, _ in TOPICS] + ["unknown"]

def answer(model, question, topic=None):
    if topic is None:
        topic = classify(question)
    if topic not in topic_ids():
        raise ValueError("unknown interview topic")
    infection, iron = model["infection"], model["iron_deficiency"]
    answers = {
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
    support = []
    if infection and topic in ("cough", "sputum", "fever", "chest_pain", "breath", "onset", "presenting"):
        support.append("pneumonia")
    if iron and topic in ("fatigue", "blood_loss", "breath", "onset", "presenting"):
        support.append("iron_deficiency_anemia")
    return topic, answers[topic], support

def exam(model, time_ms, exam_id):
    if exam_id not in EXAMS:
        raise ValueError("unknown examination")
    s = state_at(model, time_ms)
    infection, iron = model["infection"], model["iron_deficiency"]
    findings = {
        "general": [f"Temperature {s['temperature_c']} °C", f"Respiratory rate {s['respiratory_rate']} /min",
                    f"SpO₂ {s['spo2_percent']}%", f"Pulse {s['heart_rate']} /min",
                    f"Blood pressure {s['blood_pressure']} mmHg",
                    "Appears unwell and mildly breathless." if infection else "Alert and comfortable at rest."],
        "respiratory": (["Focal inspiratory crackles at the right base.", "Reduced air entry at the right base."]
                        if infection else ["Breath sounds vesicular and equal.", "No focal crackles or wheeze."]),
        "cardiovascular": [f"Pulse {s['heart_rate']} /min, regular.", "Heart sounds normal.",
                           "No peripheral oedema or raised jugular venous pressure."],
        "pallor": ["Conjunctival and palmar pallor present." if iron else "No evident conjunctival or palmar pallor."],
        "abdomen": ["Abdomen soft and non-tender.", "No palpable organ enlargement."],
    }[exam_id]
    support = []
    if infection and exam_id in ("general", "respiratory"):
        support.append("pneumonia")
    if iron and exam_id in ("general", "pallor"):
        support.append("iron_deficiency_anemia")
    body = {"findings": findings}
    if exam_id == "general":
        body["vitals"] = vitals(s)
    return body, support

def report(model, time_ms, test_id):
    if test_id not in INVESTIGATIONS:
        raise ValueError("unknown investigation")
    s = state_at(model, time_ms)
    iron, infection = model["iron_deficiency"], model["infection"]
    hb_range = "120–160" if model["sex"] == "female" else "130–170"
    def measurement(name, value, unit, reference):
        return {"name": name, "value": value, "unit": unit, "reference": reference}
    if test_id == "cbc":
        body = {"measurements": [
            measurement("Haemoglobin", s["haemoglobin"], "g/L", hb_range),
            measurement("MCV", s["mcv"], "fL", "80–100"),
            measurement("White cell count", s["white_cells"], "×10⁹/L", "4–11"),
        ]}
    elif test_id == "ferritin":
        body = {"measurements": [measurement("Ferritin", s["ferritin"], "µg/L", "15–150")],
                "notes": ["Ferritin can rise with inflammation."]}
    elif test_id == "chest_xray":
        body = {"findings": ["Right lower-zone air-space opacity.", "No pleural effusion."]
                if infection else ["No focal air-space opacity.", "No pleural effusion."],
                "notes": ["Fictional written report. No radiograph image is available."]}
    elif test_id == "crp":
        body = {"measurements": [measurement("CRP", s["crp"], "mg/L", "0–5")]}
    else:
        body = {"findings": [f"Regular sinus rhythm at {s['heart_rate']} /min.",
                             "No acute ST-segment abnormality in this fictional report."],
                "notes": ["Fictional written report. No ECG waveform is available."]}
    support = []
    if iron and test_id in ("cbc", "ferritin"):
        support.append("iron_deficiency_anemia")
    if infection and test_id in ("chest_xray", "crp", "cbc"):
        support.append("pneumonia")
    return body, support

def initialize():
    return {"evidence": [], "orders": {}}

def add_evidence(play, kind, label, body, supports, source_ms=None, roles=()):
    clinical = play["clinical"]
    item = {
        "id": "evidence-" + digest([play["playthrough_id"], len(clinical["evidence"]) + 1])[:20],
        "kind": kind, "label": label,
        "at_ms": play["elapsed_ms"], "source_ms": play["elapsed_ms"] if source_ms is None else source_ms,
        "body": body, "supports": supports, "roles": list(roles),
    }
    item["sha256"] = digest({k: v for k, v in item.items() if k not in ("supports", "roles")})
    clinical["evidence"].append(item)
    return item

def public_evidence(item):
    return {k: item[k] for k in ("id", "kind", "label", "at_ms", "source_ms", "body", "sha256")}

def projection(play):
    model = play["_private_case"]["clinical_model"]
    clinical = play["clinical"]
    orders = [{k: order[k] for k in ("order_id", "test_id", "status", "ordered_at_ms", "release_at_ms", "evidence_id")
               if k in order} for order in clinical["orders"].values()]
    return {
        "presentation": presentation(model), "current_vitals": vitals(state_at(model, play["elapsed_ms"])),
        "exams": [{"id": k, "label": v} for k, v in EXAMS.items()],
        "investigations": [{"id": k, "label": v["label"]} for k, v in INVESTIGATIONS.items()],
        "diagnosis_catalog": [{"id": k, "label": v} for k, v in DIAGNOSES.items()],
        "orders": orders, "evidence": [public_evidence(e) for e in clinical["evidence"]],
    }

def public_case(case):
    return {"id": case["case_id"], "label": "Adult acute assessment",
            "complaint": "Shortness of breath and tiredness"}

def validate_submission(play, payload):
    leading = payload.get("leading_diagnosis")
    differential = payload.get("differential")
    concurrent = payload.get("concurrent_diagnoses", [])
    cited = payload.get("evidence_ids", [])
    reasoning = payload.get("reasoning")
    if (not isinstance(leading, str) or leading not in DIAGNOSES or
        not isinstance(differential, list) or not differential or differential[0] != leading or
        not all(isinstance(d, str) and d in DIAGNOSES for d in differential) or
        len(differential) != len(set(differential)) or
        not isinstance(concurrent, list) or len(concurrent) > 2 or
        not all(isinstance(d, str) and d in DIAGNOSES for d in concurrent) or
        len(set(differential + concurrent)) != len(differential) + len(concurrent) or
        not isinstance(cited, list) or len(cited) > 64 or
        not all(isinstance(i, str) for i in cited) or len(cited) != len(set(cited)) or
        not set(cited).issubset({e["id"] for e in play["clinical"]["evidence"]}) or
        not (reasoning is None or isinstance(reasoning, str) and len(reasoning) <= 1200)):
        raise ValueError("invalid clinical submission")
    return {
        "leading_diagnosis": leading, "differential": list(differential),
        "concurrent_diagnoses": list(concurrent), "reasoning": reasoning,
        "cited_evidence_ids": list(cited),
        "evidence_snapshot": [public_evidence(e) for e in play["clinical"]["evidence"]],
        "submitted_at_ms": play["elapsed_ms"], "evidence_cutoff_ms": play["elapsed_ms"],
    }

def grade(play, submission):
    model = play["_private_case"]["clinical_model"]
    truth = set(diagnoses(model))
    selected = {submission["leading_diagnosis"], *submission["concurrent_diagnoses"]}
    cited = set(submission["cited_evidence_ids"])
    evidence = play["clinical"]["evidence"]
    roles = {role for item in evidence if item["id"] in cited for role in item["roles"]}
    supported = set()
    if "focal_opacity" in roles and roles.intersection({"respiratory_history", "focal_chest_signs", "febrile_respiratory"}):
        supported.add("pneumonia")
    if {"low_haemoglobin", "low_iron_stores"}.issubset(roles):
        supported.add("iron_deficiency_anemia")
    required = ({"chest_xray"} if model["infection"] else set()) | (
        {"cbc", "ferritin"} if model["iron_deficiency"] else set())
    orders = list(play["clinical"]["orders"].values())
    ordered = {o["test_id"] for o in orders}
    released = {o["test_id"] for o in orders if o["status"] == "released"}
    status = "correct" if selected == truth else "partial" if selected & truth else "incorrect"
    return {
        "rubric_version": RUBRIC_VERSION, "submitted_at_ms": submission["submitted_at_ms"],
        "reference_diagnoses": [d for d in DIAGNOSES if d in truth],
        "reference_explanation": ([ "The acute respiratory illness and focal air-space opacity support pneumonia." ]
                                  if model["infection"] else []) + (
                                  [ "Low haemoglobin, small red cells and low ferritin support iron deficiency anaemia." ]
                                  if model["iron_deficiency"] else []),
        "dimensions": {
            "diagnostic_accuracy": {"status": status, "missed": sorted(truth - selected),
                                    "unsupported": sorted(selected - truth)},
            "differential_quality": {"status": "covers_reference" if truth.issubset(
                set(submission["differential"]) | set(submission["concurrent_diagnoses"])) else "partial",
                "ranked": submission["differential"]},
            "test_selection": {"status": "core_released" if required.issubset(released) else "incomplete",
                               "required": sorted(required), "ordered": sorted(ordered),
                               "released": sorted(released), "missing_released": sorted(required - released)},
            "evidence_binding": {"status": "none_cited" if not cited else "supported" if truth.issubset(supported) else "partial",
                                 "cited_count": len(cited), "supported_diagnoses": sorted(supported),
                                 "missing_diagnoses": sorted(truth - supported)},
            "reasoning": {"status": "recorded_unassessed" if submission.get("reasoning") else "not_recorded"},
        },
        "key_evidence": [{"item_id": e["id"], "observation": e["label"],
                          "cited": e["id"] in cited, "supports": e["supports"]} for e in evidence],
        "uncertainty": {"scope": "Fictional, bounded teaching model. Free-text reasoning is not automatically assessed.",
                        "cause": "The underlying cause of iron deficiency is not established by this encounter."
                        if model["iron_deficiency"] else "The organism is not established by this encounter."},
        "sources": SOURCES,
    }

def validate_state(play):
    model = play["_private_case"]["clinical_model"]
    if make_case(model["seed"]) != play["_private_case"]:
        raise ValueError("case version mismatch")
    state_at(model, play["elapsed_ms"])
    clinical = play["clinical"]
    evidence = clinical["evidence"]
    if len({e["id"] for e in evidence}) != len(evidence):
        raise ValueError("duplicate evidence")
    by_id = {}
    for item in evidence:
        if (item["kind"] not in ("interview", "examination", "investigation") or
            not 0 <= item["source_ms"] <= item["at_ms"] <= play["elapsed_ms"] or
            item["sha256"] != digest({k: v for k, v in item.items() if k not in ("sha256", "supports", "roles")})):
            raise ValueError("invalid evidence")
        by_id[item["id"]] = item
    for order_id, order in clinical["orders"].items():
        if (order_id != order["order_id"] or order["test_id"] not in INVESTIGATIONS or
            order["status"] not in ("ordered", "processing", "released", "closed_at_submission") or
            order["ordered_at_ms"] > play["elapsed_ms"] or order["release_at_ms"] < order["capture_at_ms"]):
            raise ValueError("invalid clinical order")
        if order["status"] == "released":
            item = by_id.get(order.get("evidence_id"))
            if (not item or item["kind"] != "investigation" or item["at_ms"] != order["release_at_ms"] or
                item["source_ms"] != order["capture_at_ms"] or item["body"] != order["capture"]["body"]):
                raise ValueError("invalid released clinical order")
        elif order["status"] == "processing" and "capture" not in order:
            raise ValueError("missing clinical capture")
    if play["submission"] is not None:
        sub = play["submission"]
        if (sub["evidence_snapshot"] != [public_evidence(e) for e in evidence
                if e["at_ms"] <= sub["evidence_cutoff_ms"]] or
            not set(sub["cited_evidence_ids"]).issubset(by_id) or play["debrief"] != grade(play, sub)):
            raise ValueError("invalid clinical submission")

def interview_roles(topic, supports):
    return ["respiratory_history"] if "pneumonia" in supports and topic in (
        "cough", "sputum", "fever", "chest_pain", "breath", "onset", "presenting") else []

def examination_roles(exam_id, supports):
    return (["focal_chest_signs"] if exam_id == "respiratory" and "pneumonia" in supports else
            ["febrile_respiratory"] if exam_id == "general" and "pneumonia" in supports else [])

def investigation_roles(test_id, supports):
    roles = []
    if "pneumonia" in supports and test_id == "chest_xray":
        roles.append("focal_opacity")
    if "iron_deficiency_anemia" in supports:
        if test_id == "cbc":
            roles.append("low_haemoglobin")
        elif test_id == "ferritin":
            roles.append("low_iron_stores")
    return roles
