"""Version-pinned fictional adrenal-axis and fluid-loss assessment population.

All prevalence, progression, symptom likelihoods and marker gains are authored
for engineering variation, not estimates of clinical probabilities.
"""
from __future__ import annotations
import hashlib
import adrenal_pathology as mechanism

VERSION="adult-adrenal-v15"
HORIZON_MS=21600000
PATTERNS=((mechanism.PRIMARY,),(mechanism.CENTRAL,),(mechanism.SOLUTE_LOSS,),
          (mechanism.PRIMARY,mechanism.SOLUTE_LOSS),(mechanism.CENTRAL,mechanism.SOLUTE_LOSS))


def _draw(seed,key,low,high):
    fraction=int.from_bytes(hashlib.sha256(f"{VERSION}:{seed}:{key}".encode("ascii")).digest()[:8],"big")/2**64
    return round(low+(high-low)*fraction,6)


def profile(seed):
    if type(seed) is not int or not 0<=seed<=2**31-1:raise ValueError("invalid adrenal seed")
    draw=lambda k,a,b:_draw(seed,k,a,b)
    selected=PATTERNS[seed%len(PATTERNS)]
    severity={k:draw("severity:"+k,.25,.94 if len(selected)==1 else .82) for k in selected}
    baseline={k:draw("baseline:"+k,mechanism.VARIABLES[k].minimum,mechanism.VARIABLES[k].maximum) for k in sorted(mechanism.BASELINE_KEYS)}
    first=mechanism.evaluate(severity,baseline).values
    deficit=first['volume_deficit_drive'];gc=first['glucocorticoid_deficit_drive'];mc=first['mineralocorticoid_loss_drive']
    lost=severity.get(mechanism.SOLUTE_LOSS,0)
    dilution=min(1.,max(0.,(135-first['sodium'])/18))
    phenotype={"baseline":baseline,"progression":{k:draw("progression:"+k,0,.035) for k in selected},
        "onset_days":int(draw("onset",3,18.999999)),"temperature":round(draw("temperature",36.1,37.5),1),
        "respiratory_rate":round(draw("respiratory_rate",14,20)+2*deficit),"oxygen_saturation":round(draw("oxygen_saturation",95,99)),
        "fluid_loss_report":draw("fluid_loss_report",0,1)<.12+.60*lost+.13*gc,
        "low_intake_report":draw("low_intake_report",0,1)<.18+.45*deficit+.11*gc,
        "thirst_report":draw("thirst_report",0,1)<.25+.40*deficit,
        "nausea_report":draw("nausea_report",0,1)<.20+.40*gc+.20*lost,
        "confusion_report":draw("confusion_report",0,1)<.09+.35*dilution+.13*gc,
        "weight_change_report":draw("weight_change_report",0,1)<.15+.45*gc+.15*lost,
        "skin_change_report":draw("skin_change_report",0,1)<.08+.50*mc,
        "salt_craving_report":draw("salt_craving_report",0,1)<.10+.42*mc+.12*lost,"dry_mucosa":draw("dry_mucosa",0,1)<.14+.62*deficit,
        "slowed_responses":draw("slowed_responses",0,1)<.08+.35*dilution+.14*gc,
        "abdominal_tenderness":draw("abdominal_tenderness",0,1)<.12+.15*gc+.30*lost,
        "reduced_urine_report":draw("reduced_urine_report",0,1)<.16+.50*first['antidiuresis_proxy']}
    return {"age":int(draw("age",30,68.999999)),"sex":"female" if draw("sex",0,1)<.5 else "male",
            "variation":int(draw("variant",0,4.999999)),"pathologies":severity,"phenotype":phenotype}


def trajectory(profile,time_ms):
    if type(time_ms) is not int or not 0<=time_ms<=2**31-1:raise ValueError("invalid adrenal time")
    q=profile['phenotype'];fraction=min(time_ms,HORIZON_MS)/HORIZON_MS
    selected={k:v+fraction*q['progression'][k] for k,v in profile['pathologies'].items()}
    return {**mechanism.observations(selected,q['baseline']),"temperature":q['temperature'],
            "respiratory_rate":q['respiratory_rate'],"oxygen_saturation":q['oxygen_saturation']}


def symptom_report(profile):
    q=profile['phenotype']
    return {"presenting":"I've been unusually tired and generally unwell.","fatigue":"I haven't had much energy recently.",
        "onset":f"I've felt this way for roughly {q['onset_days']} days.",
        "fluid_loss":"I've had some episodes of loose stools recently." if q['fluid_loss_report'] else "I haven't noticed vomiting or diarrhoea recently.",
        "fluid_intake":"I've had trouble keeping up with fluids since I felt unwell." if q['low_intake_report'] else "I've been drinking about my usual amount.",
        "thirst":"I've been thirstier than usual." if q['thirst_report'] else "My thirst has been usual.",
        "nausea":"I've felt nauseated at times." if q['nausea_report'] else "I haven't noticed much nausea.",
        "confusion":"I've found it more difficult to concentrate." if q['confusion_report'] else "I haven't noticed new trouble concentrating.",
        "weight_change":"My clothes have felt looser recently." if q['weight_change_report'] else "I haven't noticed a clear recent change in weight.",
        "skin_change":"Some areas of my skin seem darker than before." if q['skin_change_report'] else "I haven't noticed a clear change in skin colour.",
        "salt_craving":"I've wanted saltier food unusually often." if q['salt_craving_report'] else "I haven't noticed a change in what salty foods I want.",
        "urination":"I've been passing less urine than usual." if q['reduced_urine_report'] else "I haven't noticed a clear change in the amount of urine I pass."}
