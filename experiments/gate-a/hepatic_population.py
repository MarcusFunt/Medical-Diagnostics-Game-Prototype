"""Pinned fictional hepatobiliary profiles and bounded untreated progression."""
from __future__ import annotations

import hashlib
import hepatic_pathology as mechanism

HORIZON_MS=21600000


def _draw(seed,key,low,high):
    fraction=int.from_bytes(hashlib.sha256(
        f"adult-hepatic-v12:{seed}:{key}".encode("ascii")).digest()[:8],"big")/2**64
    return round(low+(high-low)*fraction,6)


def profile(seed):
    if type(seed) is not int or not 0<=seed<=2**31-1:
        raise ValueError("invalid hepatobiliary seed")
    draw=lambda k,a,b:_draw(seed,k,a,b)
    sex="female" if draw("sex",0,1)<.5 else "male"
    age=int(draw("age",30,68.999999))
    pattern=seed%3
    selection={}
    if pattern in (0,2):
        selection[mechanism.CELLULAR]=draw("cellular_severity",.30,.90)
    if pattern in (1,2):
        selection[mechanism.EXCRETION]=draw("excretion_severity",.30,.90)
    baseline={k:draw("baseline:"+k,mechanism.VARIABLES[k].minimum,mechanism.VARIABLES[k].maximum)
              for k in sorted(mechanism.BASELINE_KEYS)}
    first=mechanism.evaluate(selection,baseline).values
    cellular=selection.get(mechanism.CELLULAR,0)
    excretion=selection.get(mechanism.EXCRETION,0)
    # Symptom/exam variation is authored, not measured sensitivities.
    # No claim that retained bilirubin directly causes itch.
    bilirubin=min(1,max(0,(first["total_bilirubin"]-15)/60))
    direct=min(1,first["direct_bilirubin"]/45)
    phenotype={"baseline":baseline,
        "temperature":round(draw("temperature",36.3,37.4),1),
        "baseline_heart_rate":draw("baseline_heart_rate",65,86),
        "baseline_resp_rate":draw("baseline_resp_rate",14,19),
        "baseline_spo2":draw("baseline_spo2",96,99),
        "baseline_systolic":draw("baseline_systolic",108,138),
        "baseline_diastolic":draw("baseline_diastolic",63,85),
        "cellular_progression":draw("cellular_progression",-.05,.06),
        "excretion_progression":draw("excretion_progression",-.02,.07),
        "onset_days":int(draw("onset_days",2,14.999999)),
        "itch_report":draw("itch_report",0,1)<.13+.55*excretion+.12*cellular,
        "dark_urine_report":draw("dark_urine_report",0,1)<.12+.65*direct,
        "pale_stool_report":draw("pale_stool_report",0,1)<.10+.55*excretion,
        "jaundice_report":draw("jaundice_report",0,1)<.08+.68*bilirubin,
        "scleral_icterus_exam":draw("scleral_icterus_exam",0,1)<.08+.76*bilirubin,
        "ruq_discomfort_report":draw("ruq_discomfort_report",0,1)<.18+.28*cellular+.25*excretion,
        "ruq_tenderness_exam":draw("ruq_tenderness_exam",0,1)<.10+.26*cellular+.24*excretion,
        "nausea_report":draw("nausea_report",0,1)<.25+.25*cellular+.15*excretion}
    return {"sex":sex,"age":age,"variation":int(draw("variant",0,4.999999)),
            "pathologies":selection,"phenotype":phenotype}


def trajectory(profile,time_ms):
    if type(time_ms) is not int or not 0<=time_ms<=2**31-1:
        raise ValueError("invalid hepatobiliary trajectory time")
    q=profile["phenotype"]
    fraction=min(time_ms,HORIZON_MS)/HORIZON_MS
    selection=dict(profile["pathologies"])
    for name,key in ((mechanism.CELLULAR,"cellular_progression"),(mechanism.EXCRETION,"excretion_progression")):
        if name in selection:
            selection[name]+=fraction*q[key]
    cellular=selection.get(mechanism.CELLULAR,0)
    excretion=selection.get(mechanism.EXCRETION,0)
    return {**mechanism.observations(selection,q["baseline"]),"temperature":q["temperature"],
            "heart_rate":round(q["baseline_heart_rate"]+7*cellular+4*excretion),
            "respiratory_rate":round(q["baseline_resp_rate"]+2*cellular+excretion),
            "oxygen_saturation":round(q["baseline_spo2"]),
            "systolic_pressure":round(q["baseline_systolic"]),
            "diastolic_pressure":round(q["baseline_diastolic"])}


def symptom_report(profile):
    q=profile["phenotype"]
    return {
        "presenting":("I've felt unusually tired and sometimes nauseated."
                      if q["nausea_report"] else "I've been unusually tired and generally unwell."),
        "fatigue":"I've felt unusually tired for a few days.",
        "onset":f"I first noticed this roughly {q['onset_days']} days ago.",
        "nausea":"I've felt nauseated at times." if q["nausea_report"] else "I haven't noticed much nausea.",
        "itch":"My skin has been itching more than usual." if q["itch_report"] else "I haven't noticed new itching.",
        "dark_urine":"My urine looks darker than usual." if q["dark_urine_report"] else "I haven't noticed darker urine.",
        "pale_stool":"My stools look paler than usual." if q["pale_stool_report"] else "I haven't noticed pale stools.",
        "jaundice":"I've noticed a yellowish tinge to my eyes." if q["jaundice_report"] else "I haven't noticed yellowing of my eyes.",
        "abdominal_discomfort":"I've had some discomfort under my right ribs." if q["ruq_discomfort_report"] else "I haven't noticed discomfort under my right ribs.",
    }
