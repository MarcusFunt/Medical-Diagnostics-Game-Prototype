"""Fictional marker-pattern cases for the extended physiology graph."""
import math
from types import MappingProxyType
from marker_rubric import MarkerRubric

DIAGNOSES = MappingProxyType({
    "platelet_destruction_pattern": "Peripheral platelet destruction pattern",
    "consumptive_coagulopathy_pattern": "Consumptive coagulopathy pattern",
    "vitamin_k_factor_pattern": "Vitamin K dependent factor impairment pattern",
    "factor_viii_deficiency_pattern": "Factor VIII deficiency pattern",
    "fibrin_turnover_pattern": "Increased fibrin turnover pattern",
    "pth_dependent_hypercalcaemia": "PTH-dependent hypercalcaemia pattern",
    "pth_independent_hypercalcaemia": "PTH-independent hypercalcaemia pattern",
    "pth_deficiency_pattern": "PTH deficiency pattern",
    "vitamin_d_deficit_pattern": "Vitamin D deficit marker pattern",
    "magnesium_deficit_pattern": "Magnesium deficit pattern",
    "secondary_mineral_axis_pattern": "Renal mineral-axis disturbance pattern",
    "endogenous_insulin_pattern": "Endogenous insulin-associated hypoglycaemia pattern",
    "exogenous_insulin_pattern": "Exogenous insulin-compatible hypoglycaemia pattern",
    "noninsulin_hypoglycaemia_pattern": "Non-insulin-associated hypoglycaemia pattern",
})

# Mechanism strengths, independent ages in hours, and reference patterns.
SCENARIOS = (
    ({"immune_platelet_destruction": .88}, {"immune_platelet_destruction": 96}, ("platelet_destruction_pattern",)),
    ({"consumptive_coagulopathy": .88, "systemic_infection": .65},
     {"consumptive_coagulopathy": 24, "systemic_infection": 48}, ("consumptive_coagulopathy_pattern",)),
    ({"vitamin_k_factor_impairment": .8}, {"vitamin_k_factor_impairment": 120}, ("vitamin_k_factor_pattern",)),
    ({"factor_viii_deficiency": .95}, {"factor_viii_deficiency": 24}, ("factor_viii_deficiency_pattern",)),
    ({"fibrinolytic_activation": .9}, {"fibrinolytic_activation": 24}, ("fibrin_turnover_pattern",)),
    ({"primary_parathyroid_excess": .9}, {"primary_parathyroid_excess": 240}, ("pth_dependent_hypercalcaemia",)),
    ({"calcium_load_excess": .95}, {"calcium_load_excess": 120}, ("pth_independent_hypercalcaemia",)),
    ({"parathyroid_failure": .98}, {"parathyroid_failure": 240}, ("pth_deficiency_pattern",)),
    ({"vitamin_d_deficiency": .98}, {"vitamin_d_deficiency": 2160}, ("vitamin_d_deficit_pattern",)),
    ({"magnesium_depletion": .95, "vitamin_d_deficiency": .85},
     {"magnesium_depletion": 120, "vitamin_d_deficiency": 2160},
     ("magnesium_deficit_pattern", "vitamin_d_deficit_pattern")),
    ({"chronic_nephropathy": .9, "vitamin_d_deficiency": .55},
     {"chronic_nephropathy": 8760, "vitamin_d_deficiency": 2160}, ("secondary_mineral_axis_pattern",)),
    ({"endogenous_insulin_excess": .55}, {"endogenous_insulin_excess": 1}, ("endogenous_insulin_pattern",)),
    ({"exogenous_insulin_excess": .55}, {"exogenous_insulin_excess": 1}, ("exogenous_insulin_pattern",)),
    ({"hepatic_glucose_output_loss": .95}, {"hepatic_glucose_output_loss": 72}, ("noninsulin_hypoglycaemia_pattern",)),
    ({"immune_platelet_destruction": .85, "vitamin_k_factor_impairment": .8},
     {"immune_platelet_destruction": 96, "vitamin_k_factor_impairment": 120},
     ("platelet_destruction_pattern", "vitamin_k_factor_pattern")),
)


def profile(seed, version, base_profile):
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("invalid whole-body seed")
    index = seed % len(SCENARIOS)
    variation = (seed // len(SCENARIOS)) % 5
    mechanisms, durations, _ = SCENARIOS[index]
    model = base_profile(seed)
    model.update(version=version, graph_version="whole-body-gate-a/7",
                 scenario=index, variation=variation)
    record = model["patient_spec"]
    record["disease"] = {
        "mechanisms": {k: round(v*(.96 + .01*variation), 4) for k,v in mechanisms.items()},
        "elapsed_hours": max(durations.values()), "durations": dict(durations)}
    record["exposures"] = {}
    return model


def roles_for(items):
    times = {}
    predicates = (
        ("Platelet count", "10^9/L", "low_platelets", lambda x: x < 120),
        ("Platelet count", "10^9/L", "normal_platelets", lambda x: 150 <= x <= 400),
        ("Immature platelet fraction", "%", "high_ipf", lambda x: x > 8),
        ("INR (model estimate)", "1", "high_inr", lambda x: x > 1.5),
        ("INR (model estimate)", "1", "normal_inr", lambda x: .85 <= x <= 1.2),
        ("Activated partial thromboplastin time", "s", "long_aptt", lambda x: x > 45),
        ("Fibrinogen", "g/L", "low_fibrinogen", lambda x: x < 2),
        ("D-dimer", "mg/L FEU", "high_ddimer", lambda x: x > 1),
        ("Factor VIII activity", "%", "low_factor_viii", lambda x: x < 30),
        ("Factor VIII activity", "%", "normal_factor_viii", lambda x: 50 <= x <= 150),
        ("Factor V activity", "%", "normal_factor_v", lambda x: 50 <= x <= 150),
        ("Factor VII activity", "%", "low_factor_vii", lambda x: x < 40),
        ("Total calcium", "mmol/L", "high_calcium", lambda x: x > 2.6),
        ("Total calcium", "mmol/L", "low_calcium", lambda x: x < 2.15),
        ("Phosphate", "mmol/L", "high_phosphate", lambda x: x > 1.45),
        ("Magnesium", "mmol/L", "low_magnesium", lambda x: x < .55),
        ("Parathyroid hormone", "pg/mL", "high_pth", lambda x: x > 65),
        ("Parathyroid hormone", "pg/mL", "low_pth", lambda x: x < 15),
        ("25-hydroxyvitamin D", "nmol/L", "low_vitamin_d", lambda x: x < 30),
        ("Creatinine", "umol/L", "high_creatinine", lambda x: x > 110),
        ("Glucose", "mmol/L", "low_glucose", lambda x: x < 3.2),
        ("Insulin", "mIU/L", "high_insulin", lambda x: x >= 3),
        ("Insulin", "mIU/L", "low_insulin", lambda x: x < 3),
        ("C-peptide", "nmol/L", "high_cpeptide", lambda x: x >= .5),
        ("C-peptide", "nmol/L", "low_cpeptide", lambda x: x < .2),
    )
    for item in items:
        if item.get("kind") != "investigation":
            continue
        source = item.get("source_ms")
        if type(source) is not int or source < 0:
            continue
        readings = {}
        for m in item.get("body", {}).get("measurements", []):
            if not isinstance(m, dict):
                continue
            key = (m.get("name"), m.get("unit"))
            value = m.get("value")
            if key in readings:
                readings = {}
                break
            if type(value) in (int, float) and math.isfinite(value):
                readings[key] = value
        for name, unit, role, predicate in predicates:
            value = readings.get((name, unit))
            if value is not None and predicate(value):
                times.setdefault(role, []).append(source)
    roles = set(times)
    # A paired finding requires measurements collected near the same time.
    for left, right, role in (
        ("low_glucose", "high_insulin", "paired_insulin_hypoglycaemia"),
        ("low_glucose", "low_insulin", "paired_noninsulin_hypoglycaemia"),
        ("high_calcium", "high_pth", "paired_high_calcium_pth"),
        ("high_calcium", "low_pth", "paired_high_calcium_low_pth"),
        ("low_calcium", "low_pth", "paired_low_calcium_low_pth"),
        ("high_creatinine", "high_pth", "paired_renal_pth"),
    ):
        if any(abs(a-b) <= 900000 for a in times.get(left, ()) for b in times.get(right, ())):
            roles.add(role)
    for peptide, role in (("high_cpeptide", "paired_high_cpeptide"),
                          ("low_cpeptide", "paired_low_cpeptide")):
        if any(max(a,b,c)-min(a,b,c) <= 900000
               for a in times.get("low_glucose", ())
               for b in times.get("high_insulin", ())
               for c in times.get(peptide, ())):
            roles.add(role)
    return roles


def checks(*roles):
    return tuple((r.replace("_", " "), frozenset((r,))) for r in roles)


PATHWAYS = {
    "platelet_destruction_pattern": checks("low_platelets", "high_ipf"),
    "consumptive_coagulopathy_pattern": checks("low_platelets", "high_inr", "low_fibrinogen", "high_ddimer"),
    "vitamin_k_factor_pattern": checks("high_inr", "normal_factor_v", "low_factor_vii"),
    "factor_viii_deficiency_pattern": checks("long_aptt", "normal_inr", "low_factor_viii"),
    "fibrin_turnover_pattern": checks("high_ddimer", "normal_platelets", "normal_inr"),
    "pth_dependent_hypercalcaemia": checks("paired_high_calcium_pth"),
    "pth_independent_hypercalcaemia": checks("paired_high_calcium_low_pth"),
    "pth_deficiency_pattern": checks("paired_low_calcium_low_pth"),
    "vitamin_d_deficit_pattern": checks("low_vitamin_d"),
    "magnesium_deficit_pattern": checks("low_magnesium"),
    "secondary_mineral_axis_pattern": checks("high_phosphate", "paired_renal_pth"),
    "endogenous_insulin_pattern": checks("paired_high_cpeptide"),
    "exogenous_insulin_pattern": checks("paired_low_cpeptide"),
    "noninsulin_hypoglycaemia_pattern": checks("paired_noninsulin_hypoglycaemia"),
}

REQUIRED = (
    ("coagulation_screen", "platelet_fibrin_markers"),
    ("coagulation_screen", "platelet_fibrin_markers"),
    ("coagulation_screen", "platelet_fibrin_markers"),
    ("coagulation_screen", "platelet_fibrin_markers"),
    ("coagulation_screen", "platelet_fibrin_markers"),
    ("mineral_metabolism", "mineral_hormones"),
    ("mineral_metabolism", "mineral_hormones"),
    ("mineral_metabolism", "mineral_hormones"),
    ("mineral_metabolism", "mineral_hormones"),
    ("mineral_metabolism", "mineral_hormones"),
    ("chemistry", "mineral_metabolism", "mineral_hormones"),
    ("hypoglycaemia_sample",), ("hypoglycaemia_sample",), ("hypoglycaemia_sample",),
    ("coagulation_screen", "platelet_fibrin_markers"),
)


def grade(play, submission, catalog):
    model = play["_private_case"]["clinical_model"]
    index = model["scenario"]
    truth = frozenset(SCENARIOS[index][2])
    rubric = MarkerRubric("whole-body-extended-rubric/1", PATHWAYS, frozenset(), frozenset(REQUIRED[index]))
    return rubric.grade(play, submission, catalog, truth, roles_for,
        ["The reference describes a compatible fictional marker pattern. Multiple causes may produce similar findings.",
         "The measurements share a physiological model and retain their collection times."],
        {"scope": "Educational patterns only. Additional clinical history and testing may be needed to identify a cause."}, [])
