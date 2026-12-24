"""Version-pinned fictional hypotonic sodium/water balance profiles."""
from __future__ import annotations

import hashlib
import water_balance_pathology as mechanism

HORIZON_MS=21600000


def _draw(seed,key,low,high):
    fraction=int.from_bytes(hashlib.sha256(
        f"adult-water-balance-v14:{seed}:{key}".encode("ascii")).digest()[:8],"big")/2**64
    return round(low+(high-low)*fraction,6)


def profile(seed):
    if type(seed) is not int or not 0<=seed<=2**31-1:
        raise ValueError("invalid water balance seed")
    draw=lambda k,a,b:_draw(seed,k,a,b)
    sex="female" if draw("sex",0,1)<.5 else "male"
    age=int(draw("age",30,68.999999))
    pattern=seed%3
    selection={}
    low,high=(.40,.75) if pattern==2 else (.75,.95)
    if pattern in (0,2):
        selection[mechanism.SOLUTE_LOSS]=draw("solute_loss_severity",low,high)
    if pattern in (1,2):
        selection[mechanism.WATER_RETENTION]=draw("water_retention_severity",low,high)
    baseline={k:draw("baseline:"+k,mechanism.VARIABLES[k].minimum,mechanism.VARIABLES[k].maximum)
              for k in sorted(mechanism.BASELINE_KEYS)}
    baseline["baseline_sodium"]=draw("case_baseline_sodium",136,141)
    baseline["solute_sensitivity"]=draw("case_solute_sensitivity",1.05,1.2)
    baseline["water_sensitivity"]=draw("case_water_sensitivity",1,1.25)
    first=mechanism.evaluate(selection,baseline).values
    deficit=first["volume_deficit_drive"]
    dilution=selection.get(mechanism.WATER_RETENTION,0)
    # This is authored symptom variation, not a model of neurological risk.
    low_sodium=min(1,max(0,(135-first["sodium"])/18))
    phenotype={"baseline":baseline,
        "solute_progression":draw("solute_progression",0,.035),
        "water_progression":draw("water_progression",0,.035),
        "temperature":round(draw("temperature",36.3,37.4),1),
        "respiratory_rate":round(draw("respiratory_rate",14,20)),
        "oxygen_saturation":round(draw("oxygen_saturation",96,99)),
        "onset_days":int(draw("onset",2,7.999999)),
        "fluid_loss_report":draw("fluid_loss_report",0,1)<.10+.68*deficit,
        "low_intake_report":draw("low_intake_report",0,1)<.16+.48*deficit,
        "thirst_report":draw("thirst_report",0,1)<.20+.40*deficit,
        "headache_report":draw("headache_report",0,1)<.18+.45*low_sodium,
        "nausea_report":draw("nausea_report",0,1)<.22+.25*low_sodium+.18*deficit,
        "confusion_report":draw("confusion_report",0,1)<.08+.36*low_sodium,
        "dry_mucosa":draw("dry_mucosa",0,1)<.11+.65*deficit,
        "slowed_responses":draw("slowed_responses",0,1)<.07+.35*low_sodium,
        "reduced_urine_report":draw("reduced_urine_report",0,1)<.14+.52*first["antidiuresis_proxy"]}
    return {"sex":sex,"age":age,"variation":int(draw("variant",0,4.999999)),
            "pathologies":selection,"phenotype":phenotype}


def trajectory(profile,time_ms):
    if type(time_ms) is not int or not 0<=time_ms<=2**31-1:
        raise ValueError("invalid water balance trajectory time")
    q=profile["phenotype"]
    fraction=min(time_ms,HORIZON_MS)/HORIZON_MS
    selection=dict(profile["pathologies"])
    for name,key in ((mechanism.SOLUTE_LOSS,"solute_progression"),(mechanism.WATER_RETENTION,"water_progression")):
        if name in selection:
            selection[name]+=fraction*q[key]
    return {**mechanism.observations(selection,q["baseline"]),"temperature":q["temperature"],
            "respiratory_rate":q["respiratory_rate"],"oxygen_saturation":q["oxygen_saturation"]}


def symptom_report(profile):
    q=profile["phenotype"]
    return {
        "presenting":"I've been unusually tired and generally unwell for a few days.",
        "fatigue":"I've felt much more tired than usual.",
        "onset":f"It began roughly {q['onset_days']} days ago.",
        "fluid_loss":"I've had some episodes of loose stools recently." if q["fluid_loss_report"] else
                     "I haven't noticed vomiting or diarrhoea recently.",
        "fluid_intake":"I've had trouble keeping up with fluids since I felt unwell." if q["low_intake_report"] else
                       "I've been drinking about my usual amount.",
        "thirst":"I've felt thirstier than usual." if q["thirst_report"] else "My thirst has been usual.",
        "headache":"I've had a dull headache." if q["headache_report"] else "I haven't noticed a new headache.",
        "nausea":"I've felt nauseated at times." if q["nausea_report"] else "I haven't noticed much nausea.",
        "confusion":"I've found it harder to concentrate than usual." if q["confusion_report"] else
                    "I haven't noticed new trouble concentrating.",
        "urination":"I've been passing less urine than usual." if q["reduced_urine_report"] else
                     "I haven't noticed a clear change in how much urine I pass.",
    }
