"""Public projections for respiratory acid–base assessment."""
from types import MappingProxyType
import math
from pathology_composition import Composition
import body_model_v27 as body
import quantitative_body_v26 as previous
import quantitative_body_v22 as quantities

VARIABLES = MappingProxyType({**previous.VARIABLES, **body.PUBLIC})
PANELS = MappingProxyType({"respiratory_acid_base": tuple(
    (key, label, body.PUBLIC[key].unit, 1, "Isolated respiratory reference estimate")
    for key,label in (("respiratory_expected_acute_hco3", "Expected acute respiratory bicarbonate"),
                      ("respiratory_expected_steady_hco3", "Expected steady-state respiratory bicarbonate")))})

def evaluate(mechanisms, baselines, durations):
    state, kinetics = body.evaluate(mechanisms, baselines, durations)
    values = {**state.values, **quantities.project(state.values),
              "calc_lactate_target": kinetics["target"],
              "calc_lactate_response_half_time": math.log(2)*kinetics["tau_h"],
              "calc_lactate_net_rate": kinetics["net_rate"]}
    return Composition(MappingProxyType(values), state.contributions)

def baselines_for(spec, contract):
    disease = spec.disease
    old = {k:v for k,v in disease.mechanisms.items() if k not in body.TAU_H}
    old_spec = contract.PatientSpec(spec.constitution,
        contract.DiseaseLoad(old, disease.elapsed_hours, {k:v for k,v in disease.durations.items() if k in old}),
        spec.exposures, spec.spec_schema)
    return previous.baselines_for(old_spec, contract)
