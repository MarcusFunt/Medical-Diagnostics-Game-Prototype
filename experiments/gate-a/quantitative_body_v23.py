"""Calculated observations and lactate kinetics for the v23 body."""
import math
from types import MappingProxyType

from pathology_composition import Composition, Variable
import quantitative_body_v22 as previous
import timed_body_v23 as timed

VERSION = "whole-body-quantities/2"
KINETICS = MappingProxyType({
    "calc_lactate_target": Variable("mmol/L", .3, 18),
    "calc_lactate_response_half_time": Variable("h", 0, 2),
    "calc_lactate_net_rate": Variable("mmol/L/h", -100, 100),
})
VARIABLES = MappingProxyType({**previous.VARIABLES, **KINETICS})
PANELS = {**previous.PANELS, "lactate_kinetics": (
    ("calc_lactate_target", "Lactate response target", "mmol/L", 2, "Model estimate"),
    ("calc_lactate_response_half_time", "Lactate response half-time", "h", 2, "Model estimate"),
    ("calc_lactate_net_rate", "Lactate net concentration rate", "mmol/L/h", 2, "Model estimate"),
)}


def evaluate(mechanisms, baselines, durations):
    state, kinetics = timed.evaluate(mechanisms, baselines, durations)
    values = {**state.values, **previous.project(state.values),
              "calc_lactate_target": kinetics["target"],
              "calc_lactate_response_half_time": math.log(2) * kinetics["tau_h"],
              "calc_lactate_net_rate": kinetics["net_rate"]}
    for key, spec in KINETICS.items():
        value = values[key]
        if not math.isfinite(value) or not spec.minimum <= value <= spec.maximum:
            raise ValueError("lactate quantity outside bounds: " + key)
    return Composition(MappingProxyType(values), state.contributions)
