"""Fictional renal acid-excretion patterns. Findings do not establish cause."""
import math
from types import MappingProxyType
from marker_rubric import MarkerRubric

DIAGNOSES = MappingProxyType({
    "normal_gap_low_bicarbonate": "Normal-gap low bicarbonate pattern",
    "low_ammonium_response": "Low urinary ammonium during low bicarbonate",
    "elevated_urine_ph_pattern": "Elevated urine pH during low bicarbonate",
    "hyperkalemic_low_bicarbonate": "Hyperkalaemic low bicarbonate pattern",
    "bicarbonate_spill_pattern": "Urinary bicarbonate spill pattern",
})
SCENARIOS = (
    ({"gastrointestinal_alkali_loss": .95}, {"gastrointestinal_alkali_loss": 240},
     ("normal_gap_low_bicarbonate",)),
    ({"distal_acidification_defect": .95}, {"distal_acidification_defect": 240},
     ("normal_gap_low_bicarbonate", "low_ammonium_response", "elevated_urine_ph_pattern")),
    ({"proximal_bicarbonate_wasting": .95}, {"proximal_bicarbonate_wasting": 240},
     ("normal_gap_low_bicarbonate", "bicarbonate_spill_pattern", "elevated_urine_ph_pattern")),
    ({"collecting_duct_aldosterone_resistance": .95}, {"collecting_duct_aldosterone_resistance": 240},
     ("normal_gap_low_bicarbonate", "low_ammonium_response", "hyperkalemic_low_bicarbonate")),
    ({"distal_acidification_defect": .7, "gastrointestinal_alkali_loss": .6},
     {"distal_acidification_defect": 240, "gastrointestinal_alkali_loss": 72},
     ("normal_gap_low_bicarbonate", "elevated_urine_ph_pattern")),
    ({"collecting_duct_aldosterone_resistance": .8, "chronic_nephropathy": .5},
     {"collecting_duct_aldosterone_resistance": 240, "chronic_nephropathy": 8760},
     ("normal_gap_low_bicarbonate", "low_ammonium_response", "hyperkalemic_low_bicarbonate")),
    ({"gastrointestinal_alkali_loss": .95}, {"gastrointestinal_alkali_loss": 12},
     ("normal_gap_low_bicarbonate",)),
)

def profile(seed, version, base_profile):
    if type(seed) is not int or not 0 <= seed <= 2**31-1:
        raise ValueError("invalid whole-body seed")
    index = seed % len(SCENARIOS)
    variation = (seed // len(SCENARIOS)) % 5
    mechanisms, durations, _ = SCENARIOS[index]
    model = base_profile(seed)
    model.update(version=version, graph_version="whole-body-gate-a/11", scenario=index, variation=variation)
    record = model["patient_spec"]
    record["disease"] = {"mechanisms": {k:round(v*(.96+.01*variation), 4) for k,v in mechanisms.items()},
                         "elapsed_hours": max(durations.values()), "durations": dict(durations)}
    record["exposures"] = {}
    return model

def roles_for(items):
    samples = []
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
            readings[key] = value if type(value) in (int,float) and math.isfinite(value) else None
        samples.append((item["source_ms"], readings))
    roles = set()
    serum = [(t,r) for t,r in samples if r.get(("Serum total CO2", "mmol/L")) is not None
             and r[("Serum total CO2", "mmol/L")] < 22]
    for t,r in serum:
        gap = r.get(("Anion gap", "mmol/L"))
        potassium = r.get(("Potassium", "mmol/L"))
        if gap is not None and 8 <= gap <= 16: roles.add("normal_gap_low")
        if potassium is not None and potassium > 5.2: roles.add("high_potassium_low")
        for u,urine in samples:
            if abs(u-t) > 3600000:
                continue
            ammonium = urine.get(("Estimated daily urinary ammonium", "mmol/day"))
            ph = urine.get(("Urine pH", "1"))
            spill = urine.get(("Estimated daily urinary bicarbonate", "mmol/day"))
            if ammonium is not None and ammonium < 40: roles.add("low_ammonium")
            if ph is not None and ph > 5.5: roles.add("high_urine_ph")
            if spill is not None and spill > 5: roles.add("bicarbonate_spill")
    return roles

PATHWAYS = {
    "normal_gap_low_bicarbonate": (("low serum CO2 and normal gap", frozenset({"normal_gap_low"})),),
    "low_ammonium_response": (("low urinary ammonium", frozenset({"low_ammonium"})),),
    "elevated_urine_ph_pattern": (("elevated urine pH", frozenset({"high_urine_ph"})),),
    "hyperkalemic_low_bicarbonate": (("high potassium", frozenset({"high_potassium_low"})),),
    "bicarbonate_spill_pattern": (("urinary bicarbonate", frozenset({"bicarbonate_spill"})),),
}
REQUIRED = tuple(("chemistry",) +
    (("renal_acid_excretion",) if set(labels)&{"low_ammonium_response", "bicarbonate_spill_pattern"} else ()) +
    (("urine_acid_electrolytes",) if "elevated_urine_ph_pattern" in labels else ())
    for _,_,labels in SCENARIOS)

def grade(play, submission, catalog):
    index = play["_private_case"]["clinical_model"]["scenario"]
    rubric = MarkerRubric("whole-body-renal-acid-rubric/1", PATHWAYS, frozenset(), frozenset(REQUIRED[index]))
    return rubric.grade(play, submission, catalog, frozenset(SCENARIOS[index][2]), roles_for,
        ["The released serum and urine measurements describe an acid-excretion pattern.",
         "Urine pH and the urine anion gap alone do not establish a specific renal tubular disorder."],
        {"scope": "Daily excretion values are model estimates. Other causes of low serum CO2 remain possible."}, [])
