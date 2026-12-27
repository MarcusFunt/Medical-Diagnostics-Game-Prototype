"""Public absolute leukocyte differential quantities."""
from types import MappingProxyType
from pathology_composition import Composition
import body_model_v25 as body
import quantitative_body_v24 as previous

VERSION = "whole-body-quantities/4"
VARIABLES = body.MARKERS
PANELS = MappingProxyType({"leukocyte_differential": tuple(
    (k, label, "10^9/L", 2, "Assay dependent") for k,label in (
        ("neutrophil_absolute", "Absolute neutrophils"),
        ("lymphocyte_absolute", "Absolute lymphocytes"),
        ("monocyte_absolute", "Absolute monocytes"),
        ("eosinophil_absolute", "Absolute eosinophils"),
        ("basophil_absolute", "Absolute basophils"))) })


def evaluate(mechanisms, baselines, durations):
    state, kinetics = body.evaluate(mechanisms, baselines, durations)
    import math
    values = {**state.values, **previous.quantities.project(state.values),
              "calc_lactate_target": kinetics["target"],
              "calc_lactate_response_half_time": math.log(2)*kinetics["tau_h"],
              "calc_lactate_net_rate": kinetics["net_rate"]}
    return Composition(MappingProxyType(values), state.contributions)


def baselines_for(spec, contract):
    import body_model_v24
    disease = spec.disease
    old = {k:v for k,v in disease.mechanisms.items() if k not in body.TAU_H and k not in body_model_v24.COMPONENTS}
    old_spec = contract.PatientSpec(spec.constitution,
        contract.DiseaseLoad(old, disease.elapsed_hours, {k:v for k,v in disease.durations.items() if k in old}),
        spec.exposures, spec.spec_schema)
    return contract.baselines_for(old_spec)
