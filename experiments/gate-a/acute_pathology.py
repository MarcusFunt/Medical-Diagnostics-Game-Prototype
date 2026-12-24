"""Mechanism-only non-ketotic volume/glucose teaching model.

These normalized drives and coefficients are engineering assumptions, not
estimated clinical relationships or treatment advice. This module is not
responsible for case orchestration; it provides an independently testable
composition consumed by the versioned metabolic teaching case adapter.
"""
from __future__ import annotations

from dataclasses import replace
import math
from typing import Mapping

from pathology_composition import Component, Effect, Rule, Variable, compose

VOLUME = "primary_volume_deficit"
GLUCOSE = "excess_glucose_drive"

VARIABLES = {
    "intake_deficit": Variable("1", 0, 1, 0),
    "glycaemic_drive": Variable("1", 0, 1, 0),
    "baseline_glucose": Variable("mmol/L", 3.9, 7, 5.2),
    "osmotic_exposure": Variable("1", 0, 1, 1),
    "urea_response": Variable("mg/dL", 12, 38, 30),
    "glucose": Variable("mmol/L", 3.9, 22),
    "glucose_excess": Variable("mmol/L", 0, 12),
    "osmotic_loss": Variable("1", 0, .35),
    "fluid_deficit": Variable("1", 0, 1),
    "renal_perfusion": Variable("1", .5, 1),
    "pulse_delta": Variable("1/min", 0, 35),
    "systolic_delta": Variable("mm[Hg]", -32, 0),
    "diastolic_delta": Variable("mm[Hg]", -20, 0),
    "creatinine_delta": Variable("umol/L", 0, 50),
    "urea_nitrogen_delta": Variable("mg/dL", 0, 38),
    "urine_specific_gravity_delta": Variable("1", 0, .017),
}
COMPONENTS = {
    VOLUME: Component((Effect("intake_deficit", "1", 1),)),
    GLUCOSE: Component((Effect("glycaemic_drive", "1", 1),)),
}
RULES = (
    Rule("glucose", ("baseline_glucose", "glycaemic_drive"), "mmol/L",
         lambda v: v["baseline_glucose"] + 15 * v["glycaemic_drive"]),
    Rule("glucose_excess", ("glucose",), "mmol/L", lambda v: max(0, v["glucose"] - 10)),
    Rule("osmotic_loss", ("glucose_excess", "osmotic_exposure"), "1",
         lambda v: .35 * v["glucose_excess"] / 12 * v["osmotic_exposure"]),
    # Multiplicative remaining volume proxy: each pathway contributes without
    # adding two incompatible estimates of the same volume deficit.
    Rule("fluid_deficit", ("intake_deficit", "osmotic_loss"), "1",
         lambda v: 1 - (1 - .8 * v["intake_deficit"]) * (1 - v["osmotic_loss"])),
    Rule("renal_perfusion", ("fluid_deficit",), "1", lambda v: 1 - .5 * v["fluid_deficit"]),
    Rule("pulse_delta", ("fluid_deficit",), "1/min", lambda v: 35 * v["fluid_deficit"]),
    Rule("systolic_delta", ("fluid_deficit",), "mm[Hg]", lambda v: -32 * v["fluid_deficit"]),
    Rule("diastolic_delta", ("fluid_deficit",), "mm[Hg]", lambda v: -20 * v["fluid_deficit"]),
    Rule("creatinine_delta", ("renal_perfusion",), "umol/L", lambda v: 100 * (1 - v["renal_perfusion"])),
    Rule("urea_nitrogen_delta", ("fluid_deficit", "urea_response"), "mg/dL",
         lambda v: v["urea_response"] * v["fluid_deficit"]),
    Rule("urine_specific_gravity_delta", ("fluid_deficit", "glucose_excess"), "1",
         lambda v: .012 * v["fluid_deficit"] + .005 * v["glucose_excess"] / 12),
)


def evaluate(selection, *, baseline_glucose=5.2, osmotic_exposure=1, urea_response=30):
    if type(baseline_glucose) not in (int, float):
        raise ValueError("invalid baseline glucose")
    variables = {**VARIABLES,
                 "baseline_glucose": replace(VARIABLES["baseline_glucose"], baseline=baseline_glucose),
                 "osmotic_exposure": replace(VARIABLES["osmotic_exposure"], baseline=osmotic_exposure),
                 "urea_response": replace(VARIABLES["urea_response"], baseline=urea_response)}
    return compose(selection, variables, COMPONENTS, RULES)


BASELINE_BOUNDS = {
    "heart_rate": (50, 110), "systolic_pressure": (95, 155), "diastolic_pressure": (55, 100),
    "creatinine": (40, 125), "urea_nitrogen": (6, 22), "glucose": (3.9, 7),
    "urine_specific_gravity": (1.003, 1.020),
}


def observations(selection, baseline, *, osmotic_exposure=1, urea_response=30):
    """Project one model into compatible fictional circulation/chemistry/urine observations."""
    if not isinstance(baseline, Mapping):
        raise ValueError("invalid acute baseline")
    for key, (low, high) in BASELINE_BOUNDS.items():
        value = baseline.get(key)
        if type(value) not in (int, float) or not low <= value <= high:
            raise ValueError("invalid acute baseline: " + key)
        if not math.isfinite(value):
            raise ValueError("invalid acute baseline: " + key)
    if baseline["systolic_pressure"] <= baseline["diastolic_pressure"]:
        raise ValueError("invalid baseline pressure relationship")
    v = evaluate(selection, baseline_glucose=baseline["glucose"], osmotic_exposure=osmotic_exposure,
                 urea_response=urea_response).values
    excess = v["glucose_excess"]
    # Bounded illustrative bins; zero excess does not produce glycosuria.
    glucose_category = "negative" if excess == 0 else "1+" if excess < 3 else "2+" if excess < 7 else "3+"
    systolic = round(baseline["systolic_pressure"] + v["systolic_delta"])
    diastolic = round(baseline["diastolic_pressure"] + v["diastolic_delta"])
    if systolic <= diastolic:
        raise ValueError("invalid projected pressure relationship")
    return {
        "heart_rate": round(baseline["heart_rate"] + v["pulse_delta"]),
        "systolic_pressure": systolic,
        "diastolic_pressure": diastolic,
        "glucose": round(v["glucose"], 2),
        "creatinine": round(baseline["creatinine"] + v["creatinine_delta"], 1),
        "urea_nitrogen": round(baseline["urea_nitrogen"] + v["urea_nitrogen_delta"], 1),
        "urine_specific_gravity": round(baseline["urine_specific_gravity"] + v["urine_specific_gravity_delta"], 3),
        "renal_glucose_threshold": 10.0,
        "volume_status": "depleted" if v["fluid_deficit"] >= .4 else "normal",
        "urine_glucose": glucose_category,
    }
