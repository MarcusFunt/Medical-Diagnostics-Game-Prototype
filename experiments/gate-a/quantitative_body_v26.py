"""Public pulmonary quantities and shared whole-body projections."""
from types import MappingProxyType
import math
from pathology_composition import Composition
import body_model_v26 as body
import quantitative_body_v22 as quantities

VERSION = "whole-body-quantities/5"
VARIABLES = body.PUBLIC
PANELS = MappingProxyType({"pulmonary_gas_exchange": tuple(
    (k, label, body.PUBLIC[k].unit, decimals, "Model estimate") for k,label,decimals in (
        ("inspired_oxygen_fraction", "Inspired oxygen fraction", 2),
        ("pulmonary_alveolar_po2", "Alveolar oxygen pressure (calculated)", 1),
        ("pulmonary_aa_gradient", "Alveolar–arterial oxygen gradient", 1),
        ("pulmonary_pf_ratio", "PaO2/FiO2 ratio", 1),
        ("arterial_oxygen_content", "Arterial oxygen content (calculated)", 2)) ),
    "volumetric_capnography": tuple(
    (k,label,body.PUBLIC[k].unit,3 if body.PUBLIC[k].unit == "1" else 1,"Model estimate") for k,label in (
        ("mixed_expired_pco2", "Mixed expired CO2 pressure (model estimate)"),
        ("physiologic_dead_space_fraction", "Dead-space fraction (model estimate)"),
        ("enghoff_fraction", "Enghoff fraction (calculated)"))),
})

def evaluate(mechanisms, baselines, durations):
    state, kinetics = body.evaluate(mechanisms, baselines, durations)
    values = {**state.values, **quantities.project(state.values),
              "calc_lactate_target": kinetics["target"],
              "calc_lactate_response_half_time": math.log(2)*kinetics["tau_h"],
              "calc_lactate_net_rate": kinetics["net_rate"]}
    return Composition(MappingProxyType(values), state.contributions)

def baselines_for(spec, contract):
    import body_model_v24
    import body_model_v25
    disease = spec.disease
    old = {k:v for k,v in disease.mechanisms.items()
           if k not in body.TAU_H and k not in body_model_v24.COMPONENTS and k not in body_model_v25.TAU_H}
    old_spec = contract.PatientSpec(spec.constitution,
        contract.DiseaseLoad(old, disease.elapsed_hours, {k:v for k,v in disease.durations.items() if k in old}),
        spec.exposures, spec.spec_schema)
    return contract.baselines_for(old_spec)
