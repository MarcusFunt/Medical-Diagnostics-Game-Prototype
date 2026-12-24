"""Bounded fictional renal filtration and creatinine/urea accumulation.

A one-compartment constant-clearance teaching model, not clinical eGFR,
drug dosing, fluid management, or a calibrated model of kidney injury.
The effective renal clearance and separate normalized pathology drives
remain private model variables; observed creatinine lags the clearance loss.
"""
from __future__ import annotations

from dataclasses import replace
import math
from typing import Mapping

from pathology_composition import Component, Effect, Rule, Variable, compose

HYPOPERFUSION = "renal_hypoperfusion"
TUBULAR_INJURY = "tubular_injury"


def kinetic_concentration(initial, production, clearance, volume, elapsed_hours):
    """Concentration after a step to constant clearance; consistent units.

    dC/dt = (production - clearance*C)/volume. Production has
    concentration*volume/hour units; clearance and volume use the same
    volume unit. The stable zero-clearance limit is linear accumulation.
    Numerical limits here guard a fictional bounded engine, not medicine.
    """
    args = (initial, production, clearance, volume, elapsed_hours)
    if (any(type(x) not in (int, float) or not 0 <= x <= 1e6 or not math.isfinite(x) for x in args)
            or volume <= 0):
        raise ValueError("invalid kinetic concentration input")
    time_over_volume = elapsed_hours/volume
    z = clearance*time_over_volume
    if not math.isfinite(time_over_volume) or not math.isfinite(z):
        raise ValueError("invalid kinetic scale")
    scale = time_over_volume * (-math.expm1(-z)/z if z else 1)
    # Preserve exact steady states and avoid cancellation for long washout.
    if production == clearance*initial or elapsed_hours == 0:
        return initial
    result = initial*math.exp(-z) + production*scale
    if not math.isfinite(result) or result < 0:
        raise ValueError("invalid kinetic concentration result")
    return result


VARIABLES = {
    "perfusion_drive": Variable("1",0,1,0),
    "tubular_drive": Variable("1",0,1,0),
    "elapsed_hours": Variable("h",0,72,24),
    "baseline_clearance": Variable("L/h",4,8,6),
    "distribution_volume": Variable("L",30,55,42),
    "baseline_creatinine": Variable("umol/L",55,105,80),
    "baseline_urea_nitrogen": Variable("mg/dL",8,18,13),
    "baseline_urea_clearance": Variable("L/h",2,4,3),
    "baseline_urine_output": Variable("mL/kg/h",.8,1.5,1.1),
    "urine_reserve": Variable("1",.65,1.3,1),
    "solute_gain": Variable("1",.6,1.3,1),
    "baseline_potassium": Variable("mmol/L",3.7,4.6,4.1),
    "baseline_total_co2": Variable("mmol/L",23,27,25),
    "baseline_heart_rate": Variable("1/min",65,85,75),
    "baseline_systolic": Variable("mmHg",105,135,118),
    "baseline_diastolic": Variable("mmHg",60,80,73),
    "perfusion_fraction": Variable("1",.44,1),
    "tubular_fraction": Variable("1",.38,1),
    "clearance_ratio": Variable("1",.17,1),
    "effective_clearance": Variable("L/h",.68,8),
    "creatinine": Variable("umol/L",55,620),
    "urea_clearance_ratio": Variable("1",.128,1),
    "urea_nitrogen": Variable("mg/dL",8,142),
    "urine_output": Variable("mL/kg/h",.1,2.0),
    "retention_progress": Variable("1",0,1),
    "potassium": Variable("mmol/L",3.7,6),
    "serum_total_co2": Variable("mmol/L",16,27),
    "heart_rate": Variable("1/min",65,120),
    "systolic_pressure": Variable("mmHg",80,135),
    "diastolic_pressure": Variable("mmHg",47,80),
}
BASELINE_KEYS = {key for key, spec in VARIABLES.items() if spec.baseline is not None
                 and key not in {"perfusion_drive","tubular_drive"}}
COMPONENTS = {
    HYPOPERFUSION: Component((Effect("perfusion_drive","1",1),)),
    TUBULAR_INJURY: Component((Effect("tubular_drive","1",1),)),
}
RULES = (
    Rule("perfusion_fraction",("perfusion_drive",),"1",lambda v:1-.55*v["perfusion_drive"]),
    Rule("tubular_fraction",("tubular_drive",),"1",lambda v:1-.62*v["tubular_drive"]),
    # Multiplicative remaining capacity, not two incompatible additive GFR estimates.
    Rule("clearance_ratio",("perfusion_fraction","tubular_fraction"),"1",
         lambda v:v["perfusion_fraction"]*v["tubular_fraction"]),
    Rule("effective_clearance",("baseline_clearance","clearance_ratio"),"L/h",
         lambda v:v["baseline_clearance"]*v["clearance_ratio"]),
    Rule("creatinine",("baseline_creatinine","baseline_clearance","effective_clearance",
                      "distribution_volume","elapsed_hours"),"umol/L",
         lambda v:kinetic_concentration(v["baseline_creatinine"],v["baseline_creatinine"]*v["baseline_clearance"],
                     v["effective_clearance"],v["distribution_volume"],v["elapsed_hours"])),
    # Urea has distinct effective clearance and a simplified retention term.
    # This intentionally does not make the BUN:creatinine ratio pathognomonic.
    Rule("urea_clearance_ratio",("clearance_ratio","perfusion_drive"),"1",
         lambda v:v["clearance_ratio"]*(1-.25*v["perfusion_drive"])),
    Rule("urea_nitrogen",("baseline_urea_nitrogen","baseline_urea_clearance","urea_clearance_ratio",
                        "distribution_volume","elapsed_hours"),"mg/dL",
         lambda v:kinetic_concentration(10*v["baseline_urea_nitrogen"],
                      10*v["baseline_urea_nitrogen"]*v["baseline_urea_clearance"],
                      v["baseline_urea_clearance"]*v["urea_clearance_ratio"],
                      v["distribution_volume"],v["elapsed_hours"])/10),
    # Fictional instantaneous urine-flow proxy, not a timed collection.
    # Independent concentrating/flow reserve allows nonoliguric injury.
    Rule("urine_output",("baseline_urine_output","urine_reserve","perfusion_drive","tubular_drive"),"mL/kg/h",
         lambda v:v["baseline_urine_output"]*(1-.62*v["perfusion_drive"])*(1-.39*v["tubular_drive"])
         *(1+(v["urine_reserve"]-1)*max(v["perfusion_drive"],v["tubular_drive"]))),
    Rule("retention_progress",("elapsed_hours",),"1",lambda v:-math.expm1(-v["elapsed_hours"]/12)),
    Rule("potassium",("baseline_potassium","clearance_ratio","retention_progress","solute_gain"),"mmol/L",
         lambda v:v["baseline_potassium"]+1.2*(1-v["clearance_ratio"])*v["retention_progress"]*v["solute_gain"]),
    Rule("serum_total_co2",("baseline_total_co2","clearance_ratio","retention_progress","solute_gain"),"mmol/L",
         lambda v:v["baseline_total_co2"]-6*(1-v["clearance_ratio"])*v["retention_progress"]*v["solute_gain"]),
    Rule("heart_rate",("baseline_heart_rate","perfusion_drive","tubular_drive"),"1/min",
         lambda v:v["baseline_heart_rate"]+28*v["perfusion_drive"]+5*v["tubular_drive"]),
    Rule("systolic_pressure",("baseline_systolic","perfusion_drive"),"mmHg",
         lambda v:v["baseline_systolic"]-25*v["perfusion_drive"]),
    Rule("diastolic_pressure",("baseline_diastolic","perfusion_drive"),"mmHg",
         lambda v:v["baseline_diastolic"]-13*v["perfusion_drive"]),
)


def evaluate(selection, baseline=None):
    if baseline is None:
        baseline={}
    if (not isinstance(baseline,Mapping) or any(key not in BASELINE_KEYS or value is None
                                               for key,value in baseline.items())):
        raise ValueError("invalid renal baseline")
    variables={**VARIABLES,**{key:replace(VARIABLES[key],baseline=value) for key,value in baseline.items()}}
    return compose(selection,variables,COMPONENTS,RULES)


def observations(selection, baseline=None):
    """Rounded observations only, no effective clearance exposed as eGFR."""
    v=evaluate(selection,baseline).values
    return {key:round(v[key],decimals) for key,decimals in (
        ("creatinine",1),("urea_nitrogen",1),("urine_output",2),
        ("potassium",2),("serum_total_co2",1),("heart_rate",0),
        ("systolic_pressure",0),("diastolic_pressure",0))}
