"""Fictional gas-exchange patterns. Findings do not establish an aetiology."""
import math
from types import MappingProxyType
from marker_rubric import MarkerRubric

DIAGNOSES = MappingProxyType({
    "oxygen_transfer_impairment": "Impaired oxygen transfer pattern",
    "hypercapnic_ventilatory_impairment": "Hypercapnic ventilatory impairment pattern",
    "increased_dead_space_pattern": "Increased dead-space estimate pattern",
})
SCENARIOS = (
    ({"low_vq_mismatch": .85}, {"low_vq_mismatch": 24}, ("oxygen_transfer_impairment",)),
    ({"alveolar_diffusion_limitation": .95}, {"alveolar_diffusion_limitation": 720}, ("oxygen_transfer_impairment",)),
    ({"intrapulmonary_shunt": .85}, {"intrapulmonary_shunt": 24}, ("oxygen_transfer_impairment",)),
    ({"increased_alveolar_dead_space": .85}, {"increased_alveolar_dead_space": 24}, ("increased_dead_space_pattern", "hypercapnic_ventilatory_impairment")),
    ({"pulmonary_vascular_obstruction": .9}, {"pulmonary_vascular_obstruction": 24}, ("increased_dead_space_pattern", "hypercapnic_ventilatory_impairment")),
    ({"respiratory_muscle_weakness": .9}, {"respiratory_muscle_weakness": 240}, ("hypercapnic_ventilatory_impairment",)),
    ({"low_vq_mismatch": .7, "respiratory_muscle_weakness": .9},
     {"low_vq_mismatch": 24, "respiratory_muscle_weakness": 240},
     ("oxygen_transfer_impairment", "hypercapnic_ventilatory_impairment")),
    ({"intrapulmonary_shunt": .8, "increased_alveolar_dead_space": .8},
     {"intrapulmonary_shunt": 24, "increased_alveolar_dead_space": 24},
     ("oxygen_transfer_impairment", "increased_dead_space_pattern")),
    ({"respiratory_muscle_weakness": .85, "increased_alveolar_dead_space": .8},
     {"respiratory_muscle_weakness": 240, "increased_alveolar_dead_space": 24},
     ("hypercapnic_ventilatory_impairment", "increased_dead_space_pattern")),
)

def profile(seed, version, base_profile):
    if type(seed) is not int or not 0 <= seed <= 2**31-1:
        raise ValueError("invalid whole-body seed")
    index = seed % len(SCENARIOS)
    variation = (seed // len(SCENARIOS)) % 5
    mechanisms, durations, _ = SCENARIOS[index]
    model = base_profile(seed)
    model.update(version=version, graph_version="whole-body-gate-a/9", scenario=index, variation=variation)
    record = model["patient_spec"]
    record["disease"] = {"mechanisms": {k:round(v*(.96+.01*variation), 4) for k,v in mechanisms.items()},
                         "elapsed_hours": max(durations.values()), "durations": dict(durations)}
    record["exposures"] = {}
    return model

def roles_for(items):
    times = {}
    rules = {
        ("Alveolar–arterial oxygen gradient", "mmHg"): ("high_aa", lambda v:v > 30),
        ("PaCO2", "mmHg"): ("high_co2", lambda v:v > 45),
        ("Enghoff fraction (calculated)", "1"): ("high_enghoff", lambda v:v > .5),
    }
    for item in items:
        if item.get("kind") != "investigation":
            continue
        t = item.get("source_ms")
        if type(t) is not int or t < 0:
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
            readings[key] = value if type(value) in (int,float) and math.isfinite(value) else None
        for key,(role,test) in rules.items():
            value = readings.get(key)
            if value is not None and test(value):
                times.setdefault(role, []).append(t)
    return set(times)

def checks(role):
    return ((role.replace("_", " "), frozenset((role,))),)

PATHWAYS = {
    "oxygen_transfer_impairment": checks("high_aa"),
    "hypercapnic_ventilatory_impairment": checks("high_co2"),
    "increased_dead_space_pattern": checks("high_enghoff"),
}
REQUIRED = tuple(tuple(p for p, needed in (
    ("pulmonary_gas_exchange", "oxygen_transfer_impairment" in labels),
    ("abg", "hypercapnic_ventilatory_impairment" in labels),
    ("volumetric_capnography", "increased_dead_space_pattern" in labels)) if needed)
    for _,_,labels in SCENARIOS)

def grade(play, submission, catalog):
    model = play["_private_case"]["clinical_model"]
    index = model["scenario"]
    truth = frozenset(SCENARIOS[index][2])
    rubric = MarkerRubric("whole-body-pulmonary-rubric/1", PATHWAYS, frozenset(), frozenset(REQUIRED[index]))
    return rubric.grade(play, submission, catalog, truth, roles_for,
        ["The released measurements support a fictional gas-exchange pattern.",
         "Several mechanisms can produce similar blood-gas findings."],
        {"scope": "A blood gas or estimated dead-space fraction cannot establish a specific pulmonary cause."}, [])
