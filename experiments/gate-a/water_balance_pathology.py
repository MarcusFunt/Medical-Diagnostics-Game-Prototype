"""Fictional sodium/water balance and urine concentration composition.

The simplified exchangeable solute/water ratio is a bounded teaching
proxy, not an actual Edelman calibration or treatment/dosing equation.
Urine concentrations are spot-value proxies, not daily excretion or
measured antidiuretic hormone. The two components can coexist.
"""
from __future__ import annotations

from dataclasses import replace
import math
from typing import Mapping

from pathology_composition import Component, Effect, Rule, Variable, compose

SOLUTE_LOSS="extrarenal_solute_loss"
WATER_RETENTION="inappropriate_water_retention"

VARIABLES={
    "solute_loss_drive":Variable("1",0,1,0),
    "water_retention_drive":Variable("1",0,1,0),
    "baseline_water":Variable("L",32,55,42),
    "baseline_sodium":Variable("mmol/L",136,144,140),
    "baseline_potassium":Variable("mmol/L",3.7,4.6,4.2),
    "baseline_chloride":Variable("mmol/L",99,107,103),
    "baseline_glucose":Variable("mmol/L",4.4,6.6,5.2),
    "baseline_urea":Variable("mmol/L",3,6.5,4.5),
    "baseline_creatinine":Variable("umol/L",55,105,78),
    "osm_gap_proxy":Variable("mOsm/kg",-4,4,0),
    "baseline_urine_osmolality":Variable("mOsm/kg",110,300,200),
    "concentration_gain":Variable("1",.5,1.4,1),
    "baseline_urine_sodium":Variable("mmol/L",25,75,45),
    "urine_sodium_background":Variable("mmol/L",-12,12,0),
    "solute_sensitivity":Variable("1",.8,1.2,1),
    "water_sensitivity":Variable("1",.75,1.25,1),
    "baseline_heart_rate":Variable("1/min",65,84,75),
    "baseline_systolic":Variable("mmHg",110,138,122),
    "baseline_diastolic":Variable("mmHg",64,84,74),
    "exchangeable_solute":Variable("mmol",3700,8000),
    "body_water":Variable("L",29,62),
    "volume_deficit_drive":Variable("1",0,1),
    "antidiuresis_proxy":Variable("1",0,1),
    "sodium":Variable("mmol/L",100,145),
    "potassium":Variable("mmol/L",2.8,4.7),
    "chloride":Variable("mmol/L",72,108),
    "glucose":Variable("mmol/L",4,7),
    "urea":Variable("mmol/L",3,12),
    "creatinine":Variable("umol/L",55,160),
    "calculated_osmolarity":Variable("mOsm/L",205,306),
    "serum_osmolality":Variable("mOsm/kg",200,310),
    "urine_osmolality":Variable("mOsm/kg",100,850),
    "urine_sodium":Variable("mmol/L",2,135),
    "heart_rate":Variable("1/min",65,110),
    "systolic_pressure":Variable("mmHg",88,140),
    "diastolic_pressure":Variable("mmHg",52,85),
}
BASELINE_KEYS={k for k,spec in VARIABLES.items() if spec.baseline is not None
               and k not in {"solute_loss_drive","water_retention_drive"}}
COMPONENTS={
    SOLUTE_LOSS:Component((Effect("solute_loss_drive","1",1),)),
    WATER_RETENTION:Component((Effect("water_retention_drive","1",1),)),
}
RULES=(
    Rule("exchangeable_solute",("baseline_water","baseline_sodium","solute_loss_drive","solute_sensitivity"),"mmol",
         lambda v:v["baseline_water"]*v["baseline_sodium"]*(1-.10*v["solute_loss_drive"]*v["solute_sensitivity"])),
    Rule("body_water",("baseline_water","solute_loss_drive","water_retention_drive","water_sensitivity"),"L",
         lambda v:v["baseline_water"]*(1-.035*v["solute_loss_drive"]+.085*v["water_retention_drive"]*v["water_sensitivity"])),
    Rule("volume_deficit_drive",("solute_loss_drive","water_retention_drive"),"1",
         lambda v:max(0,v["solute_loss_drive"]-.20*v["water_retention_drive"])),
    Rule("antidiuresis_proxy",("solute_loss_drive","water_retention_drive"),"1",
         lambda v:1-(1-.55*v["solute_loss_drive"])*(1-.70*v["water_retention_drive"])),
    Rule("sodium",("exchangeable_solute","body_water"),"mmol/L",
         lambda v:v["exchangeable_solute"]/v["body_water"]),
    Rule("potassium",("baseline_potassium","solute_loss_drive","water_retention_drive"),"mmol/L",
         lambda v:v["baseline_potassium"]-.60*v["solute_loss_drive"]-.15*v["water_retention_drive"]),
    Rule("chloride",("baseline_chloride","sodium","baseline_sodium"),"mmol/L",
         lambda v:v["baseline_chloride"]*v["sodium"]/v["baseline_sodium"]),
    Rule("glucose",("baseline_glucose",),"mmol/L",lambda v:v["baseline_glucose"]),
    Rule("urea",("baseline_urea","volume_deficit_drive"),"mmol/L",
         lambda v:v["baseline_urea"]*(1+.65*v["volume_deficit_drive"])),
    Rule("creatinine",("baseline_creatinine","volume_deficit_drive"),"umol/L",
         lambda v:v["baseline_creatinine"]*(1+.35*v["volume_deficit_drive"])),
    Rule("calculated_osmolarity",("sodium","glucose","urea"),"mOsm/L",
         lambda v:2*v["sodium"]+v["glucose"]+v["urea"]),
    # The separately authored measured-osmolality proxy is not a real analyzer.
    Rule("serum_osmolality",("calculated_osmolarity","osm_gap_proxy"),"mOsm/kg",
         lambda v:v["calculated_osmolarity"]+v["osm_gap_proxy"]),
    Rule("urine_osmolality",("baseline_urine_osmolality","concentration_gain","antidiuresis_proxy"),"mOsm/kg",
         lambda v:v["baseline_urine_osmolality"]+390*v["concentration_gain"]*v["antidiuresis_proxy"]),
    # Bounded sodium concentration can overlap. It is not excretion per time.
    Rule("urine_sodium",("baseline_urine_sodium","urine_sodium_background","solute_loss_drive","water_retention_drive"),
         "mmol/L",lambda v:max(2,v["baseline_urine_sodium"]+v["urine_sodium_background"]
                                -32*v["solute_loss_drive"]+40*v["water_retention_drive"])),
    Rule("heart_rate",("baseline_heart_rate","volume_deficit_drive"),"1/min",
         lambda v:v["baseline_heart_rate"]+22*v["volume_deficit_drive"]),
    Rule("systolic_pressure",("baseline_systolic","volume_deficit_drive"),"mmHg",
         lambda v:v["baseline_systolic"]-21*v["volume_deficit_drive"]),
    Rule("diastolic_pressure",("baseline_diastolic","volume_deficit_drive"),"mmHg",
         lambda v:v["baseline_diastolic"]-11*v["volume_deficit_drive"]),
)


def evaluate(selection,baseline=None):
    if baseline is None:
        baseline={}
    if (not isinstance(baseline,Mapping) or any(k not in BASELINE_KEYS or value is None
                                               for k,value in baseline.items())):
        raise ValueError("invalid water balance baseline")
    variables={**VARIABLES,**{k:replace(VARIABLES[k],baseline=value) for k,value in baseline.items()}}
    return compose(selection,variables,COMPONENTS,RULES)


def observations(selection,baseline=None):
    v=evaluate(selection,baseline).values
    sodium=round(v["sodium"],1);glucose=round(v["glucose"],2);urea=round(v["urea"],1)
    return {"sodium":sodium,"glucose":glucose,"urea":urea,
            "calculated_osmolarity":round(2*sodium+glucose+urea,1),
            "effective_osmolarity":round(2*sodium+glucose,1),
            "serum_osmolality":round(v["serum_osmolality"],1),
            **{k:round(v[k],n) for k,n in (("potassium",2),("chloride",1),("creatinine",1),
                ("urine_osmolality",0),("urine_sodium",1),("heart_rate",0),("systolic_pressure",0),("diastolic_pressure",0))}}
