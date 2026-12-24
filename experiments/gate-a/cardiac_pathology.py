"""Bounded fictional ventricular pump/filling composition.

The volumes and output are algebraically coupled. Filling pressure, lung
water and BNP are illustrative proxies, not measured catheterization,
validated patient hemodynamics, an echo image or a treatment model.
"""
from __future__ import annotations

from dataclasses import replace
import math
from typing import Mapping

from pathology_composition import Component, Effect, Rule, Variable, compose

SYSTOLIC="systolic_pump_impairment"
FILLING="filling_pressure_impairment"

VARIABLES={
    "systolic_drive":Variable("1",0,1,0),
    "filling_drive":Variable("1",0,1,0),
    "baseline_edv":Variable("mL",90,145,120),
    "baseline_ef":Variable("1",.55,.68,.62),
    "baseline_heart_rate":Variable("1/min",65,85,75),
    "baseline_filling_pressure":Variable("mmHg",8,13,10),
    "filling_gain":Variable("1",.65,1.35,1),
    "congestion_gain":Variable("1",.6,1.3,1),
    "baseline_bnp":Variable("pg/mL",15,75,35),
    "bnp_background":Variable("pg/mL",0,90,25),
    "bnp_gain":Variable("1",.35,1.6,1),
    "baseline_oxygen_saturation":Variable("%",96,99,98),
    "oxygen_sensitivity":Variable("1",0,1.2,.65),
    "baseline_respiratory_rate":Variable("1/min",14,20,17),
    "baseline_systolic":Variable("mmHg",110,140,123),
    "baseline_diastolic":Variable("mmHg",65,85,75),
    "ventricular_edv":Variable("mL",79,178),
    "ejection_fraction":Variable("1",.27,.68),
    "ventricular_esv":Variable("mL",20,150),
    "stroke_volume":Variable("mL",20,115),
    "heart_rate":Variable("1/min",65,118),
    "baseline_output":Variable("L/min",3,9),
    "cardiac_output":Variable("L/min",1.5,12),
    "output_fraction":Variable("1",.45,1.6),
    "filling_pressure_proxy":Variable("mmHg",8,48),
    "congestion_index":Variable("1",0,1),
    "bnp":Variable("pg/mL",15,850),
    "oxygen_saturation":Variable("%",88,99),
    "respiratory_rate":Variable("1/min",14,34),
    "systolic_pressure":Variable("mmHg",85,150),
    "diastolic_pressure":Variable("mmHg",50,95),
}
BASELINE_KEYS={k for k,spec in VARIABLES.items() if spec.baseline is not None
               and k not in {"systolic_drive","filling_drive"}}
COMPONENTS={
    SYSTOLIC:Component((Effect("systolic_drive","1",1),)),
    FILLING:Component((Effect("filling_drive","1",1),)),
}
RULES=(
    # A dilated weak-pump proxy and a constrained filling proxy coexist.
    Rule("ventricular_edv",("baseline_edv","systolic_drive","filling_drive"),"mL",
         lambda v:v["baseline_edv"]*(1+.22*v["systolic_drive"])*(1-.12*v["filling_drive"])),
    Rule("ejection_fraction",("baseline_ef","systolic_drive"),"1",
         lambda v:v["baseline_ef"]*(1-.5*v["systolic_drive"])),
    Rule("ventricular_esv",("ventricular_edv","ejection_fraction"),"mL",
         lambda v:v["ventricular_edv"]*(1-v["ejection_fraction"])),
    Rule("stroke_volume",("ventricular_edv","ventricular_esv"),"mL",
         lambda v:v["ventricular_edv"]-v["ventricular_esv"]),
    Rule("heart_rate",("baseline_heart_rate","systolic_drive","filling_drive"),"1/min",
         lambda v:v["baseline_heart_rate"]+22*v["systolic_drive"]+10*v["filling_drive"]),
    Rule("baseline_output",("baseline_edv","baseline_ef","baseline_heart_rate"),"L/min",
         lambda v:v["baseline_edv"]*v["baseline_ef"]*v["baseline_heart_rate"]/1000),
    Rule("cardiac_output",("stroke_volume","heart_rate"),"L/min",
         lambda v:v["stroke_volume"]*v["heart_rate"]/1000),
    Rule("output_fraction",("cardiac_output","baseline_output"),"1",
         lambda v:v["cardiac_output"]/v["baseline_output"]),
    # A qualitative filling-pressure proxy, not a pressure-volume solver.
    Rule("filling_pressure_proxy",("baseline_filling_pressure","systolic_drive","filling_drive","filling_gain"),"mmHg",
         lambda v:v["baseline_filling_pressure"]+v["filling_gain"]*
         (9*v["systolic_drive"]+13*v["filling_drive"]+3*v["systolic_drive"]*v["filling_drive"])),
    Rule("congestion_index",("filling_pressure_proxy","baseline_filling_pressure","congestion_gain"),"1",
         lambda v:-math.expm1(-max(0,v["filling_pressure_proxy"]-v["baseline_filling_pressure"])*v["congestion_gain"]/20)),
    # Wall-stress association with independent nuisance background/response.
    # No universal BNP cutoff or calibration is implied.
    Rule("bnp",("baseline_bnp","bnp_background","bnp_gain","congestion_index","systolic_drive"),"pg/mL",
         lambda v:v["baseline_bnp"]+v["bnp_background"]+v["bnp_gain"]*
         (280*v["congestion_index"]+120*v["systolic_drive"])),
    Rule("oxygen_saturation",("baseline_oxygen_saturation","oxygen_sensitivity","congestion_index"),"%",
         lambda v:v["baseline_oxygen_saturation"]-6*v["oxygen_sensitivity"]*v["congestion_index"]),
    Rule("respiratory_rate",("baseline_respiratory_rate","congestion_index","systolic_drive"),"1/min",
         lambda v:v["baseline_respiratory_rate"]+10*v["congestion_index"]+2*v["systolic_drive"]),
    Rule("systolic_pressure",("baseline_systolic","output_fraction","filling_drive"),"mmHg",
         lambda v:v["baseline_systolic"]-32*max(0,1-v["output_fraction"])+8*v["filling_drive"]),
    Rule("diastolic_pressure",("baseline_diastolic","output_fraction","filling_drive"),"mmHg",
         lambda v:v["baseline_diastolic"]-16*max(0,1-v["output_fraction"])+6*v["filling_drive"]),
)


def evaluate(selection,baseline=None):
    if baseline is None:
        baseline={}
    if (not isinstance(baseline,Mapping) or any(k not in BASELINE_KEYS or value is None
                                               for k,value in baseline.items())):
        raise ValueError("invalid cardiac baseline")
    variables={**VARIABLES,**{k:replace(VARIABLES[k],baseline=value) for k,value in baseline.items()}}
    return compose(selection,variables,COMPONENTS,RULES)


def observations(selection,baseline=None):
    """Output reported volume-derived quantities without claiming measured pressure."""
    v=evaluate(selection,baseline).values
    edv,esv=round(v["ventricular_edv"],1),round(v["ventricular_esv"],1)
    sv=round(edv-esv,1)
    pulse=round(v["heart_rate"])
    return {"ventricular_edv":edv,"ventricular_esv":esv,"stroke_volume":sv,
            "ejection_fraction":round(100*sv/edv,1),
            "cardiac_output":round(pulse*sv/1000,2),"heart_rate":pulse,
            "bnp":round(v["bnp"],1),"oxygen_saturation":round(v["oxygen_saturation"]),
            "respiratory_rate":round(v["respiratory_rate"]),
            "systolic_pressure":round(v["systolic_pressure"]),
            "diastolic_pressure":round(v["diastolic_pressure"])}
