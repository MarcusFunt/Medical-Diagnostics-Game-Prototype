"""Fictional respiratory acid–base patterns with independent onset times."""
import math
from types import MappingProxyType
from marker_rubric import MarkerRubric

DIAGNOSES = MappingProxyType({
    "hypercapnic_ventilatory_impairment": "Hypercapnic ventilatory impairment pattern",
    "hypocapnic_ventilatory_pattern": "Hypocapnic ventilatory pattern",
    "lactic_acid_load_pattern": "Elevated lactate and anion gap pattern",
})
SCENARIOS = (
    ({"respiratory_muscle_weakness": .95}, {"respiratory_muscle_weakness": 12}, ("hypercapnic_ventilatory_impairment",)),
    ({"respiratory_muscle_weakness": .95}, {"respiratory_muscle_weakness": 240}, ("hypercapnic_ventilatory_impairment",)),
    ({"primary_hyperventilation": .95}, {"primary_hyperventilation": 1}, ("hypocapnic_ventilatory_pattern",)),
    ({"primary_hyperventilation": .95}, {"primary_hyperventilation": 240}, ("hypocapnic_ventilatory_pattern",)),
    ({"increased_alveolar_dead_space": .95}, {"increased_alveolar_dead_space": 240}, ("hypercapnic_ventilatory_impairment",)),
    ({"respiratory_muscle_weakness": .95, "lactic_acidosis": .9},
     {"respiratory_muscle_weakness": 120, "lactic_acidosis": 12},
     ("hypercapnic_ventilatory_impairment", "lactic_acid_load_pattern")),
    ({"primary_hyperventilation": .85, "lactic_acidosis": .9},
     {"primary_hyperventilation": 12, "lactic_acidosis": 12},
     ("hypocapnic_ventilatory_pattern", "lactic_acid_load_pattern")),
)

def profile(seed, version, base_profile):
    if type(seed) is not int or not 0 <= seed <= 2**31-1:
        raise ValueError("invalid whole-body seed")
    index = seed % len(SCENARIOS)
    variation = (seed // len(SCENARIOS)) % 5
    mechanisms, durations, _ = SCENARIOS[index]
    model = base_profile(seed)
    model.update(version=version, graph_version="whole-body-gate-a/10", scenario=index, variation=variation)
    record = model["patient_spec"]
    record["disease"] = {"mechanisms": {k:round(v*(.96+.01*variation), 4) for k,v in mechanisms.items()},
                         "elapsed_hours": max(durations.values()), "durations": dict(durations)}
    record["exposures"] = {}
    return model

def roles_for(items):
    roles = set()
    lactate_times, gap_times = [], []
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
            v = m.get("value")
            readings[key] = v if type(v) in (int,float) and math.isfinite(v) else None
        co2 = readings.get(("PaCO2", "mmHg"))
        lactate = readings.get(("Lactate", "mmol/L"))
        gap = readings.get(("Anion gap", "mmol/L"))
        if co2 is not None:
            if co2 > 45: roles.add("high_co2")
            if co2 < 35: roles.add("low_co2")
        if lactate is not None and lactate > 2:
            lactate_times.append(item["source_ms"])
        if gap is not None and gap > 16:
            gap_times.append(item["source_ms"])
    # Pair released results collected within one hour.
    if any(abs(a-b) <= 3600000 for a in lactate_times for b in gap_times):
        roles.add("lactate_gap")
    return roles

PATHWAYS = {
    "hypercapnic_ventilatory_impairment": (("high PaCO2", frozenset({"high_co2"})),),
    "hypocapnic_ventilatory_pattern": (("low PaCO2", frozenset({"low_co2"})),),
    "lactic_acid_load_pattern": (("elevated lactate and gap", frozenset({"lactate_gap"})),),
}
REQUIRED = tuple(("abg", "chemistry") if "lactic_acid_load_pattern" in labels else ("abg",)
                 for _,_,labels in SCENARIOS)

def grade(play, submission, catalog):
    index = play["_private_case"]["clinical_model"]["scenario"]
    truth = frozenset(SCENARIOS[index][2])
    rubric = MarkerRubric("whole-body-respiratory-acid-base-rubric/1", PATHWAYS, frozenset(), frozenset(REQUIRED[index]))
    return rubric.grade(play, submission, catalog, truth, roles_for,
        ["The released blood gases describe a ventilatory pattern.",
         "Bicarbonate changes can reflect time-dependent adaptation or a concurrent metabolic process."],
        {"scope": "A blood gas alone cannot establish the cause or duration of a respiratory disorder."}, [])
