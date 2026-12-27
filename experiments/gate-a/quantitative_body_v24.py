"""Public quantities for the extended fictional whole-body model."""
from types import MappingProxyType
import math

from pathology_composition import Composition
import body_model_v18 as base
import body_model_v24 as body
import quantitative_body_v22 as quantities
import quantitative_body_v23 as previous

VERSION = "whole-body-quantities/3"
# Existing quantities are reused, with the same units as their owning model.
SHARED_KEYS = frozenset(("platelets", "calcium", "phosphate", "magnesium", "glucose",
                         "ketones", "creatinine", "albumin", "alkaline_phosphatase"))
PUBLIC_VARIABLES = MappingProxyType({**{k: base.VARIABLES[k] for k in SHARED_KEYS}, **body.MARKERS})
VARIABLES = MappingProxyType({**previous.VARIABLES, **PUBLIC_VARIABLES})
PANELS = MappingProxyType({
    "coagulation_screen": (
        ("platelets", "Platelet count", "10^9/L", 0, "150-400"),
        ("pt_seconds", "Prothrombin time", "s", 1, "Assay dependent"),
        ("inr_estimate", "INR (model estimate)", "1", 2, "Assay dependent"),
        ("aptt_seconds", "Activated partial thromboplastin time", "s", 1, "Assay dependent"),
        ("fibrinogen", "Fibrinogen", "g/L", 2, "Assay dependent")),
    "platelet_fibrin_markers": (
        ("immature_platelet_fraction", "Immature platelet fraction", "%", 1, "Assay dependent"),
        ("d_dimer", "D-dimer", "mg/L FEU", 2, "Assay dependent"),
        ("factor_viii_activity", "Factor VIII activity", "%", 1, "Assay dependent"),
        ("factor_v_activity", "Factor V activity", "%", 1, "Assay dependent"),
        ("factor_vii_activity", "Factor VII activity", "%", 1, "Assay dependent")),
    "mineral_metabolism": (
        ("calcium", "Total calcium", "mmol/L", 2, "2.15-2.55"),
        ("ionized_calcium", "Ionized calcium (model estimate)", "mmol/L", 2, "Assay dependent"),
        ("phosphate", "Phosphate", "mmol/L", 2, "0.75-1.45"),
        ("magnesium", "Magnesium", "mmol/L", 2, "0.70-1.05")),
    "mineral_hormones": (
        ("pth", "Parathyroid hormone", "pg/mL", 1, "Assay dependent"),
        ("vitamin_d_25", "25-hydroxyvitamin D", "nmol/L", 1, "Context dependent"),
        ("bone_alp", "Bone alkaline phosphatase", "U/L", 1, "Assay dependent")),
    "hypoglycaemia_sample": (
        ("glucose", "Glucose", "mmol/L", 2, "Context dependent"),
        ("insulin", "Insulin", "mIU/L", 2, "Context dependent"),
        ("c_peptide", "C-peptide", "nmol/L", 2, "Context dependent"),
        ("ketones", "Beta-hydroxybutyrate", "mmol/L", 2, "Context dependent")),
})

def evaluate(mechanisms, baselines, durations):
    state, kinetics = body.evaluate(mechanisms, baselines, durations)
    values = {**state.values, **quantities.project(state.values),
              "calc_lactate_target": kinetics["target"],
              "calc_lactate_response_half_time": math.log(2) * kinetics["tau_h"],
              "calc_lactate_net_rate": kinetics["net_rate"]}
    return Composition(MappingProxyType(values), state.contributions)


def baselines_for(spec, contract):
    """The frozen baseline clock registry only knows the older mechanisms."""
    disease = spec.disease
    old = {k:v for k,v in disease.mechanisms.items() if k not in body.COMPONENTS}
    old_spec = contract.PatientSpec(spec.constitution,
        contract.DiseaseLoad(old, disease.elapsed_hours,
                             {k:v for k,v in disease.durations.items() if k in old}),
        spec.exposures, spec.spec_schema)
    return contract.baselines_for(old_spec)
