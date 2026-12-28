"""Version-pinned fictional whole-body cases and projections for Gate A.

All observations are generated from one PatientSpec. Marker rules and grading
thresholds are illustrative engineering assumptions, not clinical criteria.
"""
from types import MappingProxyType

import body_model_v16 as body
import body_observations_v16 as observations
import body_model as current_body
import body_spec as current_spec
import body_model_v18 as pinned_body
import body_spec_v18 as pinned_spec
import timed_iron_v20
import timed_body_v21
import quantitative_body_v22 as quantitative
import quantitative_body_v23 as quantitative23
import quantitative_body_v24 as quantitative24
import whole_body_v24_cases as cases24
import quantitative_body_v25 as quantitative25
import whole_body_v25_cases as cases25
import quantitative_body_v26 as quantitative26
import whole_body_v26_cases as cases26
import quantitative_body_v27 as quantitative27
import whole_body_v27_cases as cases27
import quantitative_body_v28 as quantitative28
import whole_body_v28_cases as cases28
from pathology_composition import Component, Effect, Rule, Variable
from marker_rubric import MarkerRubric

VERSION = "adult-whole-body-v16"
VERSION_V2 = "adult-whole-body-v19"
VERSION_V3 = "adult-whole-body-v20"
VERSION_V4 = "adult-whole-body-v21"
VERSION_V5 = "adult-whole-body-v22"
VERSION_V6 = "adult-whole-body-v23"
VERSION_V7 = "adult-whole-body-v24"
VERSION_V8 = "adult-whole-body-v25"
VERSION_V9 = "adult-whole-body-v26"
VERSION_V10 = "adult-whole-body-v27"
VERSION_V11 = "adult-whole-body-v28"
VERSIONS = frozenset((VERSION_V2, VERSION_V3, VERSION_V4, VERSION_V5, VERSION_V6, VERSION_V7, VERSION_V8, VERSION_V9, VERSION_V10, VERSION_V11))
GRAPH = "whole-body-gate-a/1"
RUBRIC = "whole-body-gate-a-rubric/1"
RUBRIC_V2 = "whole-body-gate-a-rubric/2"

# The original whole-body graph does not distinguish B12 from other causes of
# megaloblastosis. This version adds a specific mechanism and clearance-sensitive
# markers without changing the earlier graph.
VARIABLES = MappingProxyType({
    **body.VARIABLES,
    "cobalamin_load": Variable("1", 0, 6, 0),
    "cobalamin_drive": Variable("1", 0, 1),
    "serum_b12": Variable("pmol/L", 20, 650),
    "mma": Variable("umol/L", 0.05, 5),
    "homocysteine": Variable("umol/L", 2, 80),
})
COMPONENTS = MappingProxyType({
    **body.MECHANISMS,
    "cobalamin_deficiency": Component((
        Effect("cobalamin_load", "1", 1),
        Effect("megaloblastic_load", "1", 1),
    )),
})
RULES = body.RULES + (
    Rule("cobalamin_drive", ("cobalamin_load",), "1", lambda v: min(1, v["cobalamin_load"])),
    Rule("serum_b12", ("cobalamin_drive",), "pmol/L",
         lambda v: 390 * (1 - 0.86 * v["cobalamin_drive"])),
    Rule("mma", ("cobalamin_drive", "effective_clearance", "baseline_clearance"), "umol/L",
         lambda v: min(5, 0.20 + 0.85 * v["cobalamin_drive"]
                       + 0.30 * max(0, 1 - v["effective_clearance"] / v["baseline_clearance"]))),
    Rule("homocysteine", ("cobalamin_drive", "effective_clearance", "baseline_clearance"), "umol/L",
         lambda v: min(80, 9 + 11 * v["cobalamin_drive"]
                       + 8 * max(0, 1 - v["effective_clearance"] / v["baseline_clearance"]))),
)

# Mechanisms and reference conclusions are separate. No reference conclusion
# is used to calculate a measurement.
SCENARIOS = (
    ({"iron_deficiency": .95, "chronic_inflammation": .55},
     ("iron_deficiency_anemia", "anemia_of_inflammation")),
    ({}, ("chronic_kidney_disease", "renal_anemia")),
    ({"systolic_dysfunction": .85, "impaired_filling": .35},
     ("heart_failure", "renal_hypoperfusion")),
    ({"lactic_acidosis": .9, "alveolar_hypoventilation": .8},
     ("metabolic_acidosis", "impaired_respiratory_compensation")),
    ({"cobalamin_deficiency": .85},
     ("cobalamin_deficit_pattern", "renal_marker_clearance_confound")),
)
SCENARIOS = tuple((MappingProxyType(dict(mechanisms)), labels) for mechanisms, labels in SCENARIOS)
SCENARIOS_V4 = SCENARIOS + ((MappingProxyType({"iron_deficiency": .85, "chronic_inflammation": .65,
    "chronic_nephropathy": .8}), ("iron_deficiency_anemia", "anemia_of_inflammation",
                                  "chronic_kidney_disease")),)

def scenarios_for(version):
    if version == VERSION_V11:
        return tuple((m, labels) for m, _, labels in cases28.SCENARIOS)
    if version == VERSION_V10:
        return tuple((m, labels) for m, _, labels in cases27.SCENARIOS)
    if version == VERSION_V9:
        return tuple((m, labels) for m, _, labels in cases26.SCENARIOS)
    if version == VERSION_V8:
        return tuple((m, labels) for m, _, labels in cases25.SCENARIOS)
    if version == VERSION_V7:
        return tuple((m, labels) for m, _, labels in cases24.SCENARIOS)
    return SCENARIOS_V4 if version in (VERSION_V4, VERSION_V5, VERSION_V6) else SCENARIOS

DIAGNOSES = MappingProxyType({
    "iron_deficiency_anemia": "Iron deficiency anaemia",
    "anemia_of_inflammation": "Anaemia of inflammation",
    "chronic_kidney_disease": "Chronic kidney impairment",
    "renal_anemia": "Anaemia associated with kidney impairment",
    "heart_failure": "Heart failure",
    "renal_hypoperfusion": "Renal hypoperfusion",
    "metabolic_acidosis": "Metabolic acidosis",
    "impaired_respiratory_compensation": "Impaired respiratory compensation",
    "cobalamin_deficit_pattern": "Cobalamin deficit marker pattern",
    "renal_marker_clearance_confound": "Renal contribution to functional marker abnormalities",
})

PANEL_MAP = MappingProxyType({
    "cbc": "cbc", "chemistry": "chemistry", "abg": "abg",
    "iron_studies": "iron_studies", "crp": "inflammatory_markers",
    "bnp": "natriuretic_peptide", "echo_measurements": "echo_measurements",
    "ferritin": None, "nutritional_vitamin_markers": None,
    "nutritional_functional_markers": None,
})
QUANT_PANELS = MappingProxyType({
    "oxygen_transport": {"label": "Calculated oxygen transport", "delay_ms": 900000},
    "renal_calculations": {"label": "Renal mass-balance calculations", "delay_ms": 900000},
    "acid_base_calculations": {"label": "Calculated acid-base assessment", "delay_ms": 900000},
    "reticulocyte_calculations": {"label": "Calculated reticulocyte indices", "delay_ms": 900000},
})

LACTATE_PANELS = MappingProxyType({
    "lactate_kinetics": {"label": "Calculated lactate kinetics", "delay_ms": 900000},
})


V24_PANELS = MappingProxyType({k: {"label": label, "delay_ms": 900000} for k, label in (
    ("coagulation_screen", "Coagulation screen"), ("platelet_fibrin_markers", "Platelet and fibrin markers"),
    ("mineral_metabolism", "Mineral metabolism"), ("mineral_hormones", "Mineral hormone markers"),
    ("hypoglycaemia_sample", "Paired hypoglycaemia sample"))})

V25_PANELS = MappingProxyType({"leukocyte_differential": {"label": "Absolute leukocyte differential", "delay_ms": 900000}})

V26_PANELS = MappingProxyType({k: {"label": label, "delay_ms": 900000} for k,label in (
    ("pulmonary_gas_exchange", "Pulmonary gas exchange"), ("volumetric_capnography", "Volumetric capnography"))})

V27_PANELS = MappingProxyType({k: {"label": "Respiratory acid-base estimates", "delay_ms": 900000}
                               for k in quantitative27.PANELS})

V28_PANELS = MappingProxyType({k: {"label": label, "delay_ms": 900000} for k,label in (
    ("renal_acid_excretion", "Renal acid excretion estimates"),
    ("urine_acid_electrolytes", "Urine acid and electrolyte estimates"))})

def panels_for(version):
    if version == VERSION_V11:
        return {**panels_for(VERSION_V10), **V28_PANELS}
    if version == VERSION_V10:
        return {**panels_for(VERSION_V9), **V27_PANELS}
    if version == VERSION_V9:
        return {**PANEL_MAP, **QUANT_PANELS, **LACTATE_PANELS, **V24_PANELS, **V25_PANELS, **V26_PANELS}
    if version == VERSION_V8:
        return {**PANEL_MAP, **QUANT_PANELS, **LACTATE_PANELS, **V24_PANELS, **V25_PANELS}
    if version == VERSION_V7:
        return {**PANEL_MAP, **QUANT_PANELS, **LACTATE_PANELS, **V24_PANELS}
    if version == VERSION_V6:
        return {**PANEL_MAP, **QUANT_PANELS, **LACTATE_PANELS}
    return {**PANEL_MAP, **QUANT_PANELS} if version == VERSION_V5 else PANEL_MAP

EXAMS = ("general", "respiratory", "cardiovascular", "abdomen")
EXTRA_PANELS = {
    "ferritin": (("ferritin", "Ferritin", "ug/L", 1, "15-150"),),
    "nutritional_vitamin_markers": (("serum_b12", "Vitamin B12", "pmol/L", 1, "Assay dependent"),),
    "nutritional_functional_markers": (
        ("mma", "Methylmalonic acid", "umol/L", 3, "Context dependent"),
        ("homocysteine", "Homocysteine", "umol/L", 1, "Context dependent"),
        ("creatinine", "Creatinine", "umol/L", 0, "Context dependent"),
    ),
}


def profile(seed, version=VERSION_V2):
    if version == VERSION_V11:
        return cases28.profile(seed, version, lambda s: profile(s, VERSION_V10))
    if version == VERSION_V10:
        return cases27.profile(seed, version, lambda s: profile(s, VERSION_V9))
    if version == VERSION_V9:
        return cases26.profile(seed, version, lambda s: profile(s, VERSION_V8))
    if version == VERSION_V8:
        return cases25.profile(seed, version, lambda s: profile(s, VERSION_V7))
    if version == VERSION_V7:
        return cases24.profile(seed, version, lambda s: profile(s, VERSION_V6))
    if version not in VERSIONS:
        raise ValueError("invalid whole-body version")
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("invalid whole-body seed")
    scenarios = scenarios_for(version)
    index = seed % len(scenarios)
    variation = (seed // len(scenarios)) % 5
    sex = "female" if (seed // 25) % 2 == 0 else "male"
    age = 38 + (seed * 7) % 31
    mechanisms = dict(scenarios[index][0])
    # Small, bounded variation keeps each case within its declared pattern.
    mechanisms = {k: round(v * (0.96 + .01 * variation), 4) for k, v in mechanisms.items()}
    model = {
        "version": version, "seed": seed, "sex": sex, "age": age,
        "infection": False, "iron_deficiency": False, "variation": variation,
        "graph_version": ("whole-body-gate-a/6" if version == VERSION_V6 else "whole-body-gate-a/5" if version == VERSION_V5 else "whole-body-gate-a/4" if version == VERSION_V4 else "whole-body-gate-a/3" if version == VERSION_V3 else "whole-body-gate-a/2"), "scenario": index,
        "patient_spec": {
            "constitution": {"age_years": age, "sex": sex,
                             "height_cm": 165.0 if sex == "female" else 178.0,
                             "weight_kg": 68.0 if sex == "female" else 78.0,
                             "baselines": {}},
            "disease": {"mechanisms": mechanisms,
                        "elapsed_hours": 8760 if index in (0, 1, 4) else 48},
            "exposures": ({"established_kidney_disease": .85} if index == 1 else
                          {"established_kidney_disease": .8} if index == 4 else {}),
            "spec_schema": "whole-body-spec/1",
        },
    }

    if version == VERSION_V3 and index == 0:
        # Keep the iron history fixed while varying the inflammatory history.
        disease = model["patient_spec"]["disease"]
        disease["elapsed_hours"] = 2160
        disease["durations"] = {"iron_deficiency": 2160,
                                "chronic_inflammation": 24 if (seed // len(SCENARIOS)) % 2 == 0 else 2160}
    if version in (VERSION_V4, VERSION_V5, VERSION_V6):
        disease = model["patient_spec"]["disease"]
        if index in (0, 5):
            disease["elapsed_hours"] = 2160
        if index == 0:
            disease["durations"] = {"iron_deficiency": 2160,
                                    "chronic_inflammation": 24 if variation % 2 == 0 else 2160}
        elif index == 5:
            disease["durations"] = {"iron_deficiency": 2160, "chronic_inflammation": 48,
                                    "chronic_nephropathy": 8760}
            model["patient_spec"]["exposures"] = {"established_kidney_disease": .8}
    if version == VERSION_V6 and index == 3:
        disease = model["patient_spec"]["disease"]
        disease["elapsed_hours"] = 2.0
        disease["durations"] = {"lactic_acidosis": 2.0, "alveolar_hypoventilation": .5}
    return model


def patient_spec(model):
    version = model["version"]
    if version not in VERSIONS:
        raise ValueError("unsupported whole-body version")
    spec = pinned_spec if version in (VERSION_V3, VERSION_V4, VERSION_V5, VERSION_V6, VERSION_V7, VERSION_V8, VERSION_V9, VERSION_V10, VERSION_V11) else current_spec
    record = model["patient_spec"]
    return spec.PatientSpec(
        spec.Constitution(**record["constitution"]),
        spec.DiseaseLoad(**record["disease"]),
        record["exposures"], record["spec_schema"])


def evaluate(model, time_ms):
    spec = patient_spec(model)
    if type(time_ms) is not int or not 0 <= time_ms <= 2**31 - 1:
        raise ValueError("invalid whole-body time")
    hours = time_ms / 3600000
    if model["version"] in (VERSION_V4, VERSION_V5, VERSION_V6, VERSION_V7, VERSION_V8, VERSION_V9, VERSION_V10, VERSION_V11):
        baselines = (quantitative28.baselines_for(spec, pinned_spec) if model["version"] == VERSION_V11
                     else quantitative27.baselines_for(spec, pinned_spec) if model["version"] == VERSION_V10
                     else quantitative26.baselines_for(spec, pinned_spec) if model["version"] == VERSION_V9
                     else quantitative25.baselines_for(spec, pinned_spec) if model["version"] == VERSION_V8
                     else quantitative24.baselines_for(spec, pinned_spec) if model["version"] == VERSION_V7
                     else pinned_spec.baselines_for(spec))
        mechanisms = pinned_spec.mechanisms_for(spec)
        durations = {name: min(pinned_spec.MAX_HOURS, spec.disease.duration_of(name) + hours)
                     for name in mechanisms}
        raw = (quantitative28.evaluate(mechanisms, baselines, durations).values if model["version"] == VERSION_V11
               else quantitative27.evaluate(mechanisms, baselines, durations).values if model["version"] == VERSION_V10
               else quantitative26.evaluate(mechanisms, baselines, durations).values if model["version"] == VERSION_V9
               else quantitative25.evaluate(mechanisms, baselines, durations).values if model["version"] == VERSION_V8
               else quantitative24.evaluate(mechanisms, baselines, durations).values if model["version"] == VERSION_V7
               else quantitative23.evaluate(mechanisms, baselines, durations).values if model["version"] == VERSION_V6
               else quantitative.evaluate(mechanisms, baselines, durations).values if model["version"] == VERSION_V5
               else timed_body_v21.evaluate(mechanisms, baselines, durations).values)
    elif model["version"] == VERSION_V3:
        baselines = pinned_spec.baselines_for(spec)
        mechanisms = pinned_spec.mechanisms_for(spec)
        for key in ("marrow_hours", "haemolysis_hours", "acute_hours"):
            if key in baselines:
                baselines[key] = min(pinned_body.VARIABLES[key].maximum, baselines[key] + hours)
        if model["scenario"] == 0:
            durations = {name: min(pinned_spec.MAX_HOURS, spec.disease.duration_of(name) + hours)
                         for name in mechanisms}
            raw = timed_iron_v20.evaluate(mechanisms, baselines, durations).values
        else:
            raw = timed_iron_v20.evaluate_general(mechanisms, baselines).values
    else:
        baselines = current_spec.baselines_for(spec)
        for key in ("marrow_hours", "haemolysis_hours", "acute_hours"):
            if key in baselines:
                baselines[key] = min(current_body.VARIABLES[key].maximum, baselines[key] + hours)
        raw = current_body.evaluate(current_spec.mechanisms_for(spec), baselines).values
    return {**raw, "serum_b12": raw["serum_cobalamin"], "mma": raw["methylmalonic_acid"]}


def panel_entries(panel):
    if panel in V28_PANELS:
        return quantitative28.PANELS[panel]
    if panel in V27_PANELS:
        return quantitative27.PANELS[panel]
    if panel in V26_PANELS:
        return quantitative26.PANELS[panel]
    if panel in V25_PANELS:
        return quantitative25.PANELS[panel]
    if panel in V24_PANELS:
        return quantitative24.PANELS[panel]
    if panel in LACTATE_PANELS:
        return quantitative23.PANELS[panel]
    if panel in quantitative.PANELS:
        return quantitative.PANELS[panel]
    if panel in EXTRA_PANELS:
        return EXTRA_PANELS[panel]
    if panel not in PANEL_MAP:
        raise ValueError("unknown whole-body panel")
    return observations.PANELS[PANEL_MAP[panel]]


def observation_keys():
    keys = set(observations.SYMPTOM_TOPICS.values())
    keys.update(("symptom_pallor", "symptom_abdominal_pain", "plasma_volume_ratio",
                 "capillary_refill", "heart_rate", "systolic_pressure", "diastolic_pressure",
                 "respiratory_rate", "temperature", "pulse_oximetry", "postural_drop",
                 "jugular_pressure", "oedema_score", "consolidation_drive", "congestion_drive",
                 "obstruction_drive", "cholestasis_drive", "symptom_itch", "renal_perfusion_factor", "neutrophil_fraction", "symptom_polyuria"))
    for panel in PANEL_MAP:
        keys.update(entry[0] for entry in panel_entries(panel))
    return frozenset(keys - {"neutrophil_count"})


KEYS = observation_keys()
QUANT_KEYS = frozenset(quantitative.VARIABLES)
QUANT23_KEYS = frozenset(quantitative23.KINETICS)
V24_KEYS = frozenset(quantitative24.PUBLIC_VARIABLES)
V25_KEYS = frozenset(quantitative25.VARIABLES)
V26_KEYS = frozenset(quantitative26.VARIABLES)
V27_KEYS = frozenset(quantitative27.VARIABLES) - V26_KEYS
V28_KEYS = frozenset(quantitative28.VARIABLES) - (V26_KEYS | V27_KEYS)
STATE_UNITS = MappingProxyType({**{"state.wb_" + key: VARIABLES[key].unit for key in KEYS},
                              **{"state.wb_" + key: quantitative23.VARIABLES[key].unit for key in QUANT_KEYS | QUANT23_KEYS},
                              **{"state.wb_" + key: quantitative24.PUBLIC_VARIABLES[key].unit for key in V24_KEYS},
                              **{"state.wb_" + key: quantitative25.VARIABLES[key].unit for key in V25_KEYS},
                              **{"state.wb_" + key: quantitative26.VARIABLES[key].unit for key in V26_KEYS},
                              **{"state.wb_" + key: quantitative27.VARIABLES[key].unit for key in V27_KEYS},
                              **{"state.wb_" + key: quantitative28.VARIABLES[key].unit for key in V28_KEYS}})


def state_values(model, time_ms, owner):
    values = evaluate(model, time_ms)
    keys = (KEYS | QUANT_KEYS | QUANT23_KEYS | V24_KEYS | V25_KEYS | V26_KEYS | V27_KEYS | V28_KEYS if model["version"] == VERSION_V11
            else KEYS | QUANT_KEYS | QUANT23_KEYS | V24_KEYS | V25_KEYS | V26_KEYS | V27_KEYS if model["version"] == VERSION_V10
            else KEYS | QUANT_KEYS | QUANT23_KEYS | V24_KEYS | V25_KEYS | V26_KEYS if model["version"] == VERSION_V9
            else KEYS | QUANT_KEYS | QUANT23_KEYS | V24_KEYS | V25_KEYS if model["version"] == VERSION_V8
            else KEYS | QUANT_KEYS | QUANT23_KEYS | V24_KEYS if model["version"] == VERSION_V7
            else KEYS | QUANT_KEYS | QUANT23_KEYS if model["version"] == VERSION_V6
            else KEYS | QUANT_KEYS if model["version"] == VERSION_V5 else KEYS)
    return {"state.wb_" + key: {"value": values[key], "unit": STATE_UNITS["state.wb_" + key],
                              "owner": owner, "status": "known"} for key in sorted(keys)}


def unpack(values, owner):
    result = {}
    for key in KEYS:
        record = values.get("state.wb_" + key)
        if (not isinstance(record, dict) or record.get("owner") != owner
                or record.get("status") != "known" or record.get("unit") != VARIABLES[key].unit
                or type(record.get("value")) not in (int, float)):
            raise ValueError("unavailable whole-body observation")
        result[key] = record["value"]
    return result


def measure(values, sex, panel, owner, annotate=True):
    raw = unpack(values, owner)
    measurements = []
    for key, label, unit, decimals, reference in panel_entries(panel):
        if isinstance(reference, dict):
            reference = reference[sex]
        if key in QUANT_KEYS | QUANT23_KEYS | V24_KEYS | V25_KEYS | V26_KEYS | V27_KEYS | V28_KEYS:
            import math
            record = values.get("state.wb_" + key)
            spec = (quantitative28.VARIABLES[key] if key in V28_KEYS else quantitative27.VARIABLES[key] if key in V27_KEYS else quantitative26.VARIABLES[key] if key in V26_KEYS else quantitative25.VARIABLES[key] if key in V25_KEYS else quantitative24.PUBLIC_VARIABLES[key]
                    if key in V24_KEYS else quantitative23.VARIABLES[key])
            if (not isinstance(record, dict) or record.get("owner") != owner or record.get("status") != "known"
                    or record.get("unit") != spec.unit or type(record.get("value")) not in (int, float)
                    or not math.isfinite(record["value"]) or not spec.minimum <= record["value"] <= spec.maximum):
                raise ValueError("unavailable calculated observation")
            value = record["value"]
        else:
            value = observations.quantity(raw, key)
        value = round(value, decimals) if decimals else round(value)
        measurements.append({"name": label, "value": value, "unit": unit, "reference": reference})
    result = {"measurements": measurements}
    if annotate:
        result["notes"] = ["Fictional whole-body measurements with illustrative reference intervals."]
    return result


def vitals(values, owner):
    raw = unpack(values, owner)
    return {"temperature_c": round(raw["temperature"], 1),
            "respiratory_rate": round(raw["respiratory_rate"]),
            "spo2_percent": round(raw["pulse_oximetry"]),
            "heart_rate": round(raw["heart_rate"]),
            "blood_pressure": f'{round(raw["systolic_pressure"])}/{round(raw["diastolic_pressure"])}'}


def examine(values, exam, owner):
    raw = unpack(values, owner)
    result = observations.examination(raw, exam)
    findings = []
    for name, value in result.items():
        findings.append(name.replace("_", " ").capitalize() + ": " + str(value) + ".")
    report = {"findings": findings}
    if exam == "general":
        report["vitals"] = vitals(values, owner)
    return report, []


_SYMPTOM_TEXT = {
    "breath": ("I haven't noticed unusual breathlessness.", "I've been getting out of breath more easily."),
    "fatigue": ("My energy has been usual.", "I've been unusually tired."),
    "chest_pain": ("I haven't had chest pain.", "I've had some chest discomfort."),
    "cough": ("I haven't had a persistent cough.", "I've been coughing more than usual."),
    "sputum": ("I haven't been coughing anything up.", "I've been bringing up some phlegm."),
    "fever": ("I haven't felt feverish.", "I've felt feverish."),
    "thirst": ("My thirst has been usual.", "I've been unusually thirsty."),
    "urination": ("I haven't noticed a change in passing urine.", "I've noticed a change in passing urine."),
    "nausea": ("I haven't felt nauseated.", "I've been feeling sick."),
    "confusion": ("I haven't noticed confusion.", "I've felt confused at times."),
    "dizziness": ("I haven't felt dizzy.", "I've felt light-headed."),
    "palpitations": ("I haven't noticed palpitations.", "I've noticed my heart racing."),
    "itch": ("I haven't had unusual itching.", "I've been itchy."),
    "jaundice": ("I haven't noticed yellowing.", "I've noticed some yellowing."),
    "dark_urine": ("I haven't noticed dark urine.", "My urine has looked darker."),
    "pale_stool": ("I haven't noticed pale stools.", "My stools have looked pale."),
    "swelling": ("I haven't noticed swelling.", "I've noticed swelling around my ankles."),
    "salt_craving": ("I haven't craved salt.", "I've been craving salty food."),
    "weight_change": ("I haven't noticed a weight change.", "I've been losing weight."),
    "cold_intolerance": ("I haven't felt unusually cold.", "I've been feeling unusually cold."),
    "heat_intolerance": ("I haven't felt unusually hot.", "I've been feeling unusually hot."),
    "abdominal_discomfort": ("I haven't had abdominal discomfort.", "I've had some abdominal discomfort."),
}


def knowledge(values, owner, model):
    raw = unpack(values, owner)
    reports = {}
    for topic in observations.TOPIC_IDS:
        symptom = observations.symptom_report(raw, topic)
        if topic == "urination" and symptom["present"]:
            text = "I've been passing urine less than usual." if raw["symptom_polyuria"] == 0 else _SYMPTOM_TEXT[topic][1]
        else:
            text = _SYMPTOM_TEXT[topic][int(symptom["present"])]
        reports[topic] = {"text": text, "source": "patient_report", "kind": "experience",
                          "certainty": "approximate"}
    complaints = observations.presenting_complaints(raw)
    reports["presenting"] = {"text": " ".join(reports[t]["text"] for t in complaints)
                             or "I haven't noticed a specific symptom.", "source": "patient_report",
                             "kind": "experience", "certainty": "approximate"}
    for topic, text in {
        "unknown": "I'm not sure about that.",
        "history": "I can describe my symptoms, but I don't remember a specific diagnosis.",
        "onset": ("It started in the last few hours." if model["version"] == VERSION_V6 and model["scenario"] == 3 else
                  "It has built up over months." if model["patient_spec"]["disease"]["elapsed_hours"] >= 8760 else "It started in the last few days."),
        "blood_loss": "I'm not sure about unusual bleeding.",
        "diet": "I'm not sure about relevant dietary changes.",
        "medication": "I'm not sure about my medicines.",
        "smoking": "I'm not sure about my smoking history.",
        "exposure": "I'm not sure about relevant exposures.",
        "fluid_intake": "I'm not sure whether my fluid intake has changed.",
    }.items():
        reports[topic] = {"text": text, "source": "patient_report", "kind": "recollection",
                          "certainty": "unknown" if topic in ("unknown", "history") else "approximate"}
    if model["patient_spec"]["exposures"].get("established_kidney_disease"):
        reports["history"] = {"text": "I have been told I have long-term kidney problems.",
                              "source": "patient_report", "kind": "recollection", "certainty": "approximate"}
    return reports

# These role gates inspect released values only. They are intentionally
# conservative, fictional teaching gates and do not establish clinical causes.
def roles_for(items, sex):
    if sex not in ("female", "male"):
        raise ValueError("invalid sex")
    roles = set()
    times = {}
    for item in items:
        if item.get("kind") == "interview":
            text = item.get("body", {}).get("answer", "")
            if "told I have long-term kidney problems" in text:
                roles.add("chronic_renal_history")
            continue
        if item.get("kind") != "investigation":
            continue
        readings = {}
        for m in item.get("body", {}).get("measurements", []):
            if isinstance(m, dict) and type(m.get("value")) in (int, float):
                key = (m.get("name"), m.get("unit"))
                if key in readings:
                    readings = {}
                    break
                readings[key] = m["value"]
        def get(name, unit):
            return readings.get((name, unit))
        local = set()
        hb = get("Haemoglobin", "g/L")
        ferritin = get("Ferritin", "ug/L")
        crp = get("C-reactive protein", "mg/L")
        creatinine = get("Creatinine", "umol/L")
        saturation = get("Transferrin saturation", "%")
        receptor = get("Soluble transferrin receptor", "mg/L")
        b12 = get("Vitamin B12", "pmol/L")
        mma = get("Methylmalonic acid", "umol/L")
        if hb is not None and hb < (120 if sex == "female" else 130):
            local.add("low_hb")
        if ferritin is not None and ferritin < 15:
            local.add("low_ferritin")
        if crp is not None and crp > 5:
            local.add("high_crp")
        if saturation is not None and saturation < 20:
            local.add("low_saturation")
        if receptor is not None and receptor > 3:
            local.add("high_receptor")
        if creatinine is not None and creatinine > (90 if sex == "female" else 110):
            local.add("high_creatinine")
        if b12 is not None and b12 < 160:
            local.add("low_b12")
        if mma is not None and mma > .4:
            local.add("high_mma")
        bnp = get("BNP", "pg/mL")
        ef = get("Left ventricular ejection fraction", "%")
        if bnp is not None and bnp > 150:
            local.add("high_bnp")
        if ef is not None and ef < 45:
            local.add("low_ef")
        ph = get("Arterial pH", "1")
        bicarbonate = get("Calculated bicarbonate", "mmol/L")
        pco2 = get("PaCO2", "mmHg")
        if ph is not None and bicarbonate is not None and ph < 7.35 and bicarbonate < 22:
            local.add("metabolic_acid_pattern")
            if pco2 is not None and pco2 > 1.5 * bicarbonate + 10:
                local.add("inadequate_compensation")
        roles.update(local)
        source = item.get("source_ms")
        if type(source) is int and source >= 0:
            for role in local:
                times.setdefault(role, []).append(source)

    # Paired evidence must come from nearby collection times. This is a
    # fictional rubric window, not a clinical sampling recommendation.
    def paired(left, right):
        return any(abs(a - b) <= 900000 for a in times.get(left, ())
                   for b in times.get(right, ()))
    for left, right, role in (
        ("low_hb", "low_saturation", "paired_iron_anaemia"),
        ("low_hb", "high_crp", "paired_inflammatory_anaemia"),
        ("low_hb", "high_creatinine", "paired_renal_anaemia"),
        ("low_ef", "high_bnp", "paired_cardiac"),
        ("low_ef", "high_creatinine", "paired_cardiorenal"),
        ("low_b12", "high_mma", "paired_cobalamin"),
        ("high_creatinine", "high_mma", "paired_renal_markers"),
    ):
        if paired(left, right):
            roles.add(role)
    return roles


def truth(model):
    return frozenset(scenarios_for(model["version"])[model["scenario"]][1])


def grade(play, submission, catalog):
    if play["_private_case"]["clinical_model"]["version"] == VERSION_V11:
        return cases28.grade(play, submission, catalog)
    if play["_private_case"]["clinical_model"]["version"] == VERSION_V10:
        return cases27.grade(play, submission, catalog)
    if play["_private_case"]["clinical_model"]["version"] == VERSION_V9:
        return cases26.grade(play, submission, catalog)
    if play["_private_case"]["clinical_model"]["version"] == VERSION_V8:
        return cases25.grade(play, submission, catalog)
    if play["_private_case"]["clinical_model"]["version"] == VERSION_V7:
        return cases24.grade(play, submission, catalog)
    model = play["_private_case"]["clinical_model"]
    required = (
        ("cbc", "iron_studies", "crp"), ("cbc", "chemistry"),
        ("bnp", "echo_measurements", "chemistry"), ("chemistry", "abg"),
        ("cbc", "chemistry", "nutritional_vitamin_markers", "nutritional_functional_markers"),
        ("cbc", "iron_studies", "crp", "chemistry"),
    )[model["scenario"]]
    pathways = {
        "iron_deficiency_anemia": (("low haemoglobin", frozenset({"low_hb"})),
                                   ("iron depletion", frozenset({"low_ferritin", "high_receptor"})),
                                   ("paired low iron availability", frozenset({"paired_iron_anaemia"}))),
        "anemia_of_inflammation": (("low haemoglobin", frozenset({"low_hb"})),
                                   ("paired inflammation marker", frozenset({"paired_inflammatory_anaemia"})),
                                   ("restricted iron availability", frozenset({"low_saturation"}))),
        "chronic_kidney_disease": (("raised creatinine", frozenset({"high_creatinine"})),
                                   ("chronic renal history", frozenset({"chronic_renal_history"}))),
        "renal_anemia": (("low haemoglobin", frozenset({"low_hb"})),
                         ("paired renal impairment context", frozenset({"paired_renal_anaemia"}))),
        "heart_failure": (("reduced ejection fraction", frozenset({"low_ef"})),
                          ("paired raised BNP", frozenset({"paired_cardiac"}))),
        "renal_hypoperfusion": (("cardiac dysfunction context", frozenset({"low_ef"})),
                                ("paired raised creatinine", frozenset({"paired_cardiorenal"}))),
        "metabolic_acidosis": (("acidotic blood gas with low bicarbonate", frozenset({"metabolic_acid_pattern"})),),
        "impaired_respiratory_compensation": (("inadequate carbon dioxide reduction", frozenset({"inadequate_compensation"})),),
        "cobalamin_deficit_pattern": (("low B12", frozenset({"low_b12"})),
                                      ("paired raised MMA", frozenset({"paired_cobalamin"}))),
        "renal_marker_clearance_confound": (("raised creatinine", frozenset({"high_creatinine"})),
                                            ("paired raised MMA", frozenset({"paired_renal_markers"}))),
    }
    rubric = MarkerRubric(rubric_for(model["version"]), pathways, frozenset(), frozenset(required))
    explanations = (
        "Iron depletion and inflammation both restrict iron availability. Inflammation also changes ferritin.",
        "Chronic nephron loss reduces modeled erythropoietin support for red-cell production.",
        "Reduced cardiac output lowers modeled renal perfusion and clearance.",
        "Metabolic acid accumulation lowers bicarbonate. Limited ventilation prevents the expected fall in carbon dioxide.",
        "Cobalamin deficit raises functional markers, and reduced renal clearance contributes independently.",
        "Iron depletion, inflammation and chronic renal impairment can each contribute to anaemia.",
    )
    return rubric.grade(play, submission, catalog, truth(model),
                        lambda items: roles_for(items, model["sex"]),
                        [explanations[model["scenario"]],
                         "These are bounded fictional mechanisms and illustrative observations."],
                        {"scope": "No clinical validation or treatment guidance. A single creatinine or marker pattern cannot establish a real cause."},
                        [])


def rubric_for(version):
    if version not in VERSIONS:
        raise ValueError("invalid whole-body version")
    if version == VERSION_V11:
        return "whole-body-renal-acid-rubric/1"
    if version == VERSION_V10:
        return "whole-body-respiratory-acid-base-rubric/1"
    if version == VERSION_V9:
        return "whole-body-pulmonary-rubric/1"
    if version == VERSION_V8:
        return "whole-body-leukocytes-rubric/1"
    return "whole-body-extended-rubric/1" if version == VERSION_V7 else RUBRIC_V2


def method_for(version):
    if version not in VERSIONS:
        raise ValueError("invalid whole-body version")
    if version == VERSION_V11:
        return "whole-body-gate-a/11"
    if version == VERSION_V10:
        return "whole-body-gate-a/10"
    if version == VERSION_V9:
        return "whole-body-gate-a/9"
    if version == VERSION_V8:
        return "whole-body-gate-a/8"
    if version == VERSION_V7:
        return "whole-body-gate-a/7"
    return "whole-body-gate-a/6" if version == VERSION_V6 else "whole-body-gate-a/5" if version == VERSION_V5 else "whole-body-gate-a/4" if version == VERSION_V4 else "whole-body-gate-a/3" if version == VERSION_V3 else "whole-body-gate-a/2"
