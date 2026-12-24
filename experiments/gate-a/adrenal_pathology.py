"""Bounded fictional adrenal-axis and fluid/solute composition.

The hormone data are authored basal marker proxies, not an ACTH stimulation
simulation, clinically calibrated measurements, or disease/treatment advice.
Primary and central origin patterns are mutually exclusive. Either may coexist
with extrarenal solute loss. All numerical gains are illustrative.
"""
from __future__ import annotations
from dataclasses import replace
from typing import Mapping
from pathology_composition import Component, Effect, Rule, Variable, compose

PRIMARY="primary_adrenal_axis_deficit"
CENTRAL="central_adrenal_axis_deficit"
SOLUTE_LOSS="extrarenal_solute_loss"

VARIABLES={
    "primary_drive":Variable("1",0,1,0),"central_drive":Variable("1",0,1,0),"loss_drive":Variable("1",0,1,0),
    "baseline_water":Variable("L",32,55,42),"baseline_sodium":Variable("mmol/L",136,144,140),
    "baseline_potassium":Variable("mmol/L",3.65,4.65,4.15),"baseline_chloride":Variable("mmol/L",99,107,103),
    "baseline_glucose":Variable("mmol/L",4.3,6.6,5.2),"baseline_urea":Variable("mmol/L",3,6.5,4.5),
    "baseline_creatinine":Variable("umol/L",55,105,78),"osm_gap_proxy":Variable("mOsm/kg",-4,4,0),
    "baseline_cortisol":Variable("nmol/L",180,500,340),"baseline_acth":Variable("pg/mL",12,48,30),
    "background_stress":Variable("nmol/L",0,125,55),"acth_gain":Variable("pg/mL",25,180,120),
    "cortisol_sensitivity":Variable("1",.75,1.15,1),"mineralocorticoid_sensitivity":Variable("1",.35,1,.75),
    "water_sensitivity":Variable("1",.75,1.2,1),
    "baseline_urine_osmolality":Variable("mOsm/kg",110,300,200),"concentration_gain":Variable("1",.5,1.3,1),
    "baseline_urine_sodium":Variable("mmol/L",20,70,45),
    "baseline_heart_rate":Variable("1/min",65,85,75),"baseline_systolic":Variable("mmHg",108,138,122),
    "baseline_diastolic":Variable("mmHg",62,84,74),
    "glucocorticoid_deficit_drive":Variable("1",0,1),"mineralocorticoid_loss_drive":Variable("1",0,1),
    "volume_deficit_drive":Variable("1",0,1),"antidiuresis_proxy":Variable("1",0,1),
    "exchangeable_solute":Variable("mmol",3500,8100),"body_water":Variable("L",29,62),
    "sodium":Variable("mmol/L",100,145),"potassium":Variable("mmol/L",2.8,6.2),"chloride":Variable("mmol/L",70,110),
    "glucose":Variable("mmol/L",3,7),"urea":Variable("mmol/L",3,12),"creatinine":Variable("umol/L",55,160),
    "calculated_osmolarity":Variable("mOsm/L",205,310),"serum_osmolality":Variable("mOsm/kg",200,315),
    "urine_osmolality":Variable("mOsm/kg",100,850),"urine_sodium":Variable("mmol/L",2,140),
    "cortisol":Variable("nmol/L",0,710),"acth":Variable("pg/mL",1,230),
    "heart_rate":Variable("1/min",65,118),"systolic_pressure":Variable("mmHg",70,138),"diastolic_pressure":Variable("mmHg",44,84),
}
BASELINE_KEYS=frozenset(k for k,spec in VARIABLES.items() if spec.baseline is not None and k not in {"primary_drive","central_drive","loss_drive"})
COMPONENTS={PRIMARY:Component((Effect("primary_drive","1",1),)),CENTRAL:Component((Effect("central_drive","1",1),)),
            SOLUTE_LOSS:Component((Effect("loss_drive","1",1),))}
RULES=(
 Rule("glucocorticoid_deficit_drive",("primary_drive","central_drive"),"1",lambda v:max(v["primary_drive"],v["central_drive"])),
 Rule("mineralocorticoid_loss_drive",("primary_drive","mineralocorticoid_sensitivity"),"1",lambda v:v["primary_drive"]*v["mineralocorticoid_sensitivity"]),
 Rule("volume_deficit_drive",("mineralocorticoid_loss_drive","loss_drive"),"1",lambda v:1-(1-.58*v["mineralocorticoid_loss_drive"])*(1-.75*v["loss_drive"])),
 Rule("antidiuresis_proxy",("glucocorticoid_deficit_drive","volume_deficit_drive"),"1",lambda v:1-(1-.6*v["glucocorticoid_deficit_drive"])*(1-.55*v["volume_deficit_drive"])),
 Rule("exchangeable_solute",("baseline_water","baseline_sodium","loss_drive","mineralocorticoid_loss_drive"),"mmol",lambda v:v["baseline_water"]*v["baseline_sodium"]*(1-.075*v["loss_drive"]-.07*v["mineralocorticoid_loss_drive"])),
 Rule("body_water",("baseline_water","loss_drive","mineralocorticoid_loss_drive","glucocorticoid_deficit_drive","water_sensitivity"),"L",lambda v:v["baseline_water"]*(1-.04*v["loss_drive"]-.03*v["mineralocorticoid_loss_drive"]+.09*v["glucocorticoid_deficit_drive"]*v["water_sensitivity"])),
 Rule("sodium",("exchangeable_solute","body_water"),"mmol/L",lambda v:v["exchangeable_solute"]/v["body_water"]),
 Rule("potassium",("baseline_potassium","mineralocorticoid_loss_drive","glucocorticoid_deficit_drive","loss_drive"),"mmol/L",lambda v:v["baseline_potassium"]+1.25*v["mineralocorticoid_loss_drive"]+.13*v["glucocorticoid_deficit_drive"]-.65*v["loss_drive"]),
 Rule("chloride",("baseline_chloride","sodium","baseline_sodium"),"mmol/L",lambda v:v["baseline_chloride"]*v["sodium"]/v["baseline_sodium"]),
 Rule("glucose",("baseline_glucose","glucocorticoid_deficit_drive"),"mmol/L",lambda v:v["baseline_glucose"]-1.25*v["glucocorticoid_deficit_drive"]),
 Rule("urea",("baseline_urea","volume_deficit_drive"),"mmol/L",lambda v:v["baseline_urea"]*(1+.7*v["volume_deficit_drive"])),
 Rule("creatinine",("baseline_creatinine","volume_deficit_drive"),"umol/L",lambda v:v["baseline_creatinine"]*(1+.35*v["volume_deficit_drive"])),
 Rule("calculated_osmolarity",("sodium","glucose","urea"),"mOsm/L",lambda v:2*v["sodium"]+v["glucose"]+v["urea"]),
 Rule("serum_osmolality",("calculated_osmolarity","osm_gap_proxy"),"mOsm/kg",lambda v:v["calculated_osmolarity"]+v["osm_gap_proxy"]),
 Rule("urine_osmolality",("baseline_urine_osmolality","concentration_gain","antidiuresis_proxy"),"mOsm/kg",lambda v:v["baseline_urine_osmolality"]+430*v["concentration_gain"]*v["antidiuresis_proxy"]),
 Rule("urine_sodium",("baseline_urine_sodium","mineralocorticoid_loss_drive","loss_drive","glucocorticoid_deficit_drive"),"mmol/L",lambda v:max(2,v["baseline_urine_sodium"]+42*v["mineralocorticoid_loss_drive"]-28*v["loss_drive"]+18*v["glucocorticoid_deficit_drive"])),
 Rule("cortisol",("baseline_cortisol","background_stress","loss_drive","glucocorticoid_deficit_drive","cortisol_sensitivity"),"nmol/L",lambda v:(v["baseline_cortisol"]+v["background_stress"]+80*v["loss_drive"])*(1-.83*v["glucocorticoid_deficit_drive"]*v["cortisol_sensitivity"])),
 Rule("acth",("baseline_acth","primary_drive","central_drive","acth_gain"),"pg/mL",lambda v:v["baseline_acth"]*(1-.83*v["central_drive"])+v["acth_gain"]*v["primary_drive"]),
 Rule("heart_rate",("baseline_heart_rate","volume_deficit_drive","glucocorticoid_deficit_drive"),"1/min",lambda v:v["baseline_heart_rate"]+26*v["volume_deficit_drive"]+6*v["glucocorticoid_deficit_drive"]),
 Rule("systolic_pressure",("baseline_systolic","volume_deficit_drive","glucocorticoid_deficit_drive"),"mmHg",lambda v:v["baseline_systolic"]-25*v["volume_deficit_drive"]-10*v["glucocorticoid_deficit_drive"]),
 Rule("diastolic_pressure",("baseline_diastolic","volume_deficit_drive","glucocorticoid_deficit_drive"),"mmHg",lambda v:v["baseline_diastolic"]-12*v["volume_deficit_drive"]-5*v["glucocorticoid_deficit_drive"]),
)


def evaluate(selection,baseline=None):
    if baseline is None:baseline={}
    if not isinstance(selection,Mapping) or PRIMARY in selection and CENTRAL in selection:
        raise ValueError("conflicting adrenal origin pattern")
    if not isinstance(baseline,Mapping) or any(k not in BASELINE_KEYS or v is None for k,v in baseline.items()):
        raise ValueError("invalid adrenal baseline")
    variables={**VARIABLES,**{k:replace(VARIABLES[k],baseline=v) for k,v in baseline.items()}}
    return compose(selection,variables,COMPONENTS,RULES)


def observations(selection,baseline=None):
    v=evaluate(selection,baseline).values
    sodium=round(v["sodium"],1);glucose=round(v["glucose"],2);urea=round(v["urea"],1)
    return {"sodium":sodium,"glucose":glucose,"urea":urea,
            "calculated_osmolarity":round(2*sodium+glucose+urea,1),"effective_osmolarity":round(2*sodium+glucose,1),
            "serum_osmolality":round(v["serum_osmolality"],1),
            **{k:round(v[k],n) for k,n in (("potassium",2),("chloride",1),("creatinine",1),("urine_osmolality",0),
                ("urine_sodium",1),("cortisol",1),("acth",1),("heart_rate",0),("systolic_pressure",0),("diastolic_pressure",0))}}
