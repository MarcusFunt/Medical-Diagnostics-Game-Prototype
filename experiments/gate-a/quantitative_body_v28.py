"""Renal acid-excretion projections from the shared patient state."""
from types import MappingProxyType
import math
from pathology_composition import Composition
import body_model_v28 as body
import quantitative_body_v27 as previous
import quantitative_body_v22 as quantities

VARIABLES = MappingProxyType({**previous.VARIABLES, **body.PUBLIC})
def entries(items):
    return tuple((key, label, body.PUBLIC[key].unit, decimals, "Model estimate")
                 for key,label,decimals in items)
PANELS = MappingProxyType({
    "renal_acid_excretion": entries((
        ("renal_urine_volume", "Estimated daily urine volume", 2),
        ("renal_ammonium_excretion", "Estimated daily urinary ammonium", 1),
        ("renal_titratable_acid", "Estimated daily titratable acid", 1),
        ("renal_bicarbonate_excretion", "Estimated daily urinary bicarbonate", 1),
        ("renal_net_acid_excretion", "Estimated daily net acid excretion", 1))),
    "urine_acid_electrolytes": entries((
        ("renal_urine_ph", "Urine pH", 2), ("renal_urine_sodium", "Urine sodium", 1),
        ("renal_urine_potassium", "Urine potassium", 1), ("renal_urine_chloride", "Urine chloride", 1),
        ("renal_urine_ammonium", "Urine ammonium", 1),
        ("renal_urine_anion_gap", "Urine anion gap (calculated)", 1))),
})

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
