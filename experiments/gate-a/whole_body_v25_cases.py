"""Fictional differential-count patterns, with explicit evidence requirements."""
import math
from types import MappingProxyType
from marker_rubric import MarkerRubric

DIAGNOSES = MappingProxyType({
    "neutropenia_pattern": "Neutropenia pattern",
    "neutrophilia_pattern": "Neutrophilia pattern",
    "lymphopenia_pattern": "Lymphopenia pattern",
    "lymphocytosis_pattern": "Lymphocytosis pattern",
    "eosinophilia_pattern": "Eosinophilia pattern",
    "monocytosis_pattern": "Monocytosis pattern",
    "multilineage_leukopenia_pattern": "Multilineage leukopenia pattern",
    "peripheral_platelet_pattern_v25": "Thrombocytopenia pattern",
})
SCENARIOS = (
    ({"neutrophil_production_loss": .98}, {"neutrophil_production_loss": 720}, ("neutropenia_pattern",)),
    ({"neutrophil_consumption": .95}, {"neutrophil_consumption": 48}, ("neutropenia_pattern",)),
    ({"neutrophil_demargination": .95}, {"neutrophil_demargination": 8}, ("neutrophilia_pattern",)),
    ({"lymphocyte_depletion": .95}, {"lymphocyte_depletion": 240}, ("lymphopenia_pattern",)),
    ({"lymphocyte_expansion": .85}, {"lymphocyte_expansion": 720}, ("lymphocytosis_pattern",)),
    ({"eosinophil_expansion": .85}, {"eosinophil_expansion": 720}, ("eosinophilia_pattern",)),
    ({"monocyte_expansion": .85}, {"monocyte_expansion": 720}, ("monocytosis_pattern",)),
    ({"leukocyte_production_loss": .95}, {"leukocyte_production_loss": 720}, ("multilineage_leukopenia_pattern",)),
    ({"eosinophil_expansion": .85, "neutrophil_production_loss": .98},
     {"eosinophil_expansion": 720, "neutrophil_production_loss": 720}, ("eosinophilia_pattern", "neutropenia_pattern")),
    ({"systemic_infection": .85, "lymphocyte_depletion": .95},
     {"systemic_infection": 48, "lymphocyte_depletion": 240}, ("neutrophilia_pattern", "lymphopenia_pattern")),
    ({"immune_platelet_destruction": .88, "neutrophil_production_loss": .98},
     {"immune_platelet_destruction": 96, "neutrophil_production_loss": 720},
     ("peripheral_platelet_pattern_v25", "neutropenia_pattern")),
)


def profile(seed, version, base_profile):
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("invalid whole-body seed")
    index = seed % len(SCENARIOS)
    variation = (seed // len(SCENARIOS)) % 5
    mechanisms, durations, _ = SCENARIOS[index]
    model = base_profile(seed)
    model.update(version=version, graph_version="whole-body-gate-a/8",
                 scenario=index, variation=variation)
    record = model["patient_spec"]
    record["disease"] = {"mechanisms": {k:round(v*(.96+.01*variation), 4) for k,v in mechanisms.items()},
                         "elapsed_hours": max(durations.values()), "durations": dict(durations)}
    record["exposures"] = {}
    return model


def roles_for(items):
    roles = set()
    rules = {
        ("Absolute neutrophils", "10^9/L"): (("neutropenia", lambda x:x < 1.5), ("neutrophilia", lambda x:x > 7.5)),
        ("Absolute lymphocytes", "10^9/L"): (("lymphopenia", lambda x:x < 1), ("lymphocytosis", lambda x:x > 4)),
        ("Absolute eosinophils", "10^9/L"): (("eosinophilia", lambda x:x > .5),),
        ("Absolute monocytes", "10^9/L"): (("monocytosis", lambda x:x > 1),),
        ("Platelet count", "10^9/L"): (("thrombocytopenia", lambda x:x < 120),),
    }
    for item in items:
        if item.get("kind") != "investigation" or type(item.get("source_ms")) is not int or item["source_ms"] < 0:
            continue
        readings = {}
        for m in item.get("body", {}).get("measurements", []):
            if not isinstance(m, dict):
                continue
            key = (m.get("name"), m.get("unit"))
            if key in readings:
                readings = {}
                break
            value = m.get("value")
            readings[key] = value if type(value) in (int, float) and math.isfinite(value) else None
        local = set()
        for key, checks in rules.items():
            value = readings.get(key)
            if value is not None:
                local.update(role for role, test in checks if test(value))
        if {"neutropenia", "lymphopenia"} <= local:
            local.add("multilineage_leukopenia")
        roles.update(local)
    return roles


def checks(role):
    return ((role.replace("_", " "), frozenset((role,))),)


PATHWAYS = {
    "neutropenia_pattern": checks("neutropenia"),
    "neutrophilia_pattern": checks("neutrophilia"),
    "lymphopenia_pattern": checks("lymphopenia"),
    "lymphocytosis_pattern": checks("lymphocytosis"),
    "eosinophilia_pattern": checks("eosinophilia"),
    "monocytosis_pattern": checks("monocytosis"),
    "multilineage_leukopenia_pattern": checks("multilineage_leukopenia"),
    "peripheral_platelet_pattern_v25": checks("thrombocytopenia"),
}


def grade(play, submission, catalog):
    model = play["_private_case"]["clinical_model"]
    truth = frozenset(SCENARIOS[model["scenario"]][2])
    rubric = MarkerRubric("whole-body-leukocytes-rubric/1", PATHWAYS, frozenset(), frozenset(("leukocyte_differential",)))
    return rubric.grade(play, submission, catalog, truth, roles_for,
        ["The differential shows a compatible fictional cell-count pattern.",
         "A count pattern alone does not establish its cause."],
        {"scope": "Educational count patterns only. Additional testing and clinical context may be necessary."}, [])
