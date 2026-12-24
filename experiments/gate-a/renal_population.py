"""Pinned fictional renal profiles with overlapping symptom/sediment markers.

The model is deliberately bounded, does not identify a real patient's
etiology and uses no patient data. Each case describes a constant impairment
during a six-hour game interval, with a pre-presentation exposure period.
"""
from __future__ import annotations

import hashlib
import renal_pathology as mechanism
import metabolic_population

HORIZON_MS=21600000


def _draw(seed,key,low,high):
    fraction=int.from_bytes(hashlib.sha256(
        f"adult-renal-v10:{seed}:{key}".encode("ascii")).digest()[:8],"big")/2**64
    return round(low+(high-low)*fraction,6)


def _ordinal(value, first, second):
    return "not_seen" if value<first else "few" if value<second else "several"


def profile(seed):
    if type(seed) is not int or not 0<=seed<=2**31-1:
        raise ValueError("invalid renal case seed")
    draw=lambda k,a,b:_draw(seed,k,a,b)
    sex="female" if draw("sex",0,1)<.5 else "male"
    age=int(draw("age",30,68.999999))
    pattern=seed%3
    selection={}
    if pattern in (0,2):
        selection[mechanism.HYPOPERFUSION]=draw("perfusion_severity",.52,.92)
    if pattern in (1,2):
        selection[mechanism.TUBULAR_INJURY]=draw("tubular_severity",.52,.92)
    perf=selection.get(mechanism.HYPOPERFUSION,0)
    tubular=selection.get(mechanism.TUBULAR_INJURY,0)
    baseline={k:draw("baseline:"+k,mechanism.VARIABLES[k].minimum,mechanism.VARIABLES[k].maximum)
              for k in sorted(mechanism.BASELINE_KEYS) if k!="elapsed_hours"}
    baseline["baseline_creatinine"]=draw("sex_specific_creatinine",55 if sex=="female" else 70,
                                          88 if sex=="female" else 105)
    onset=draw("exposure_hours",4,40)
    first=mechanism.evaluate(selection,{**baseline,"elapsed_hours":onset}).values
    apparent_reduction=max(0,1-first["urine_output"]/baseline["baseline_urine_output"])
    hb=round(draw("baseline_hb",120 if sex=="female" else 130,158 if sex=="female" else 169))
    mcv=round(draw("baseline_mcv",83,96),1)
    mchc=draw("baseline_mchc",325,348)
    red_cells=round(hb*1000/(mchc*mcv),2)
    albumin=round(draw("albumin",36,45),1)
    background={
        "haemoglobin":hb,"mcv":mcv,"red_cells":red_cells,
        "white_cells":round(draw("white_cells",4.8,9.3),1),
        "platelets":round(draw("platelets",180,350)),
        "albumin":albumin,"total_protein":round(albumin+draw("globulin_proxy",23,31),1),
        "sodium":round(draw("sodium",135,145),1),
        "chloride":round(draw("chloride",98,107),1),
        "glucose":round(draw("glucose",4.2,6.8),2),
        "temperature":round(draw("temperature",36.3,37.3),1),
        "respiratory_rate":round(draw("respiratory_rate",14,20)),
        "oxygen_saturation":round(draw("oxygen_saturation",96,99)),
    }
    phenotype={
        "baseline":baseline,"background":background,"exposure_hours":onset,
        "prior_available":draw("prior_available",0,1)<.76,
        "prior_age_days":int(draw("prior_age_days",14,180.999999)),
        # The subjective reports and objective sediment distributions overlap.
        # These are authored variation parameters, not estimated sensitivities.
        "reported_low_urine":draw("report_urine",0,1)<.16+.68*apparent_reduction,
        "low_intake":draw("report_intake",0,1)<.32+.42*perf,
        "dry_mucosa":draw("exam_dry",0,1)<.18+.58*perf,
        "recent_gi_illness":draw("report_gi",0,1)<.28+.32*perf,
        "recent_pain_relief":draw("report_medicine",0,1)<.28+.30*tubular,
        "granular_casts":_ordinal(draw("casts",0,1)+.40*tubular,.45,.85),
        "tubular_cells":_ordinal(draw("cells",0,1)+.45*tubular,.50,.90),
    }
    return {"sex":sex,"age":age,"variation":int(draw("variant",0,4.999999)),
            "pathologies":selection,"phenotype":phenotype}


def trajectory(model,time_ms):
    if type(time_ms) is not int or not 0<=time_ms<=2**31-1:
        raise ValueError("invalid renal trajectory time")
    p=model["phenotype"]
    hours=p["exposure_hours"]+min(time_ms,HORIZON_MS)/3600000
    values=mechanism.observations(model["pathologies"],{**p["baseline"],"elapsed_hours":hours})
    # One illustrative concentration shift on background CBC/protein only.
    # The kinetic renal compartment uses a fixed distribution volume; it
    # does not simulate dynamic water balance, fluid intervention or dosing.
    background=p["background"]
    concentration=metabolic_population.concentrations(
        background,.65*model["pathologies"].get(mechanism.HYPOPERFUSION,0))
    values.update({k:v for k,v in background.items() if k not in concentration})
    values.update(concentration)
    for k in ("heart_rate","systolic_pressure","diastolic_pressure"):
        values[k]=int(values[k])
    return values


def prior_creatinine(model):
    """Fictional prior chart result; lack of a record is not a normal result."""
    p=model["phenotype"]
    if not p["prior_available"]:
        return None
    return {"value":round(p["baseline"]["baseline_creatinine"],1),
            "days_before":p["prior_age_days"]}


def symptom_report(model):
    p=model["phenotype"]
    return {
        "presenting":"I've felt unusually tired and generally unwell.",
        "fatigue":"I've felt weak and more tired than usual since this started.",
        "onset":("I first started feeling unwell sometime yesterday."
                 if p["exposure_hours"]>=12 else "I started feeling unwell earlier today."),
        "urination":("I've noticed I've been passing less urine than usual." if p["reported_low_urine"]
                     else "I haven't noticed much change in how much urine I pass."),
        "fluid_intake":("I've had trouble keeping up with fluids since I felt unwell." if p["low_intake"]
                        else "I've been drinking my usual amount."),
        "diet":("I recently had an upset stomach and haven't eaten as usual." if p["recent_gi_illness"]
                else "I've been eating about as usual."),
        "medication":("I've taken some pain relief recently, but I can't remember the exact name."
                      if p["recent_pain_relief"] else "I haven't taken any pain relief recently."),
    }
