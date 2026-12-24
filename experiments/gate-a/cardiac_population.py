"""Pinned fictional cardiac assessment profiles; no clinical calibration."""
from __future__ import annotations

import hashlib
import cardiac_pathology as mechanism

HORIZON_MS=21600000


def _draw(seed,key,low,high):
    fraction=int.from_bytes(hashlib.sha256(
        f"adult-cardiac-v11:{seed}:{key}".encode("ascii")).digest()[:8],"big")/2**64
    return round(low+(high-low)*fraction,6)


def profile(seed):
    if type(seed) is not int or not 0<=seed<=2**31-1:
        raise ValueError("invalid cardiac seed")
    draw=lambda k,a,b:_draw(seed,k,a,b)
    sex="female" if draw("sex",0,1)<.5 else "male"
    age=int(draw("age",30,68.999999))
    pattern=seed%3
    selection={}
    if pattern in (0,2):
        selection[mechanism.SYSTOLIC]=draw("systolic_severity",.52,.9)
    if pattern in (1,2):
        selection[mechanism.FILLING]=draw("filling_severity",.52,.9)
    baseline={k:draw("baseline:"+k,mechanism.VARIABLES[k].minimum,mechanism.VARIABLES[k].maximum)
              for k in sorted(mechanism.BASELINE_KEYS)}
    first=mechanism.evaluate(selection,baseline).values
    congestion=first["congestion_index"]
    filling=selection.get(mechanism.FILLING,0)
    # Authored overlapping clues, never measured sensitivities.
    phenotype={"baseline":baseline,
        "temperature":round(draw("temperature",36.3,37.3),1),
        "systolic_progression":draw("systolic_progression",.01,.05),
        "filling_progression":draw("filling_progression",.01,.06),
        "onset_days":int(draw("onset_days",2,14.999999)),
        "orthopnea_report":draw("report_orthopnea",0,1)<.22+.58*congestion,
        "swelling_report":draw("report_swelling",0,1)<.18+.5*congestion,
        "crackles":draw("exam_crackles",0,1)<.14+.65*congestion,
        "oedema_exam":draw("exam_oedema",0,1)<.10+.55*congestion,
        "radiographic_congestion":draw("radiograph",0,1)<.12+.65*congestion,
        "filling_clue":draw("echo_filling_clue",0,1)<.14+.62*filling+.12*congestion}
    return {"sex":sex,"age":age,"variation":int(draw("variant",0,4.999999)),
            "pathologies":selection,"phenotype":phenotype}


def trajectory(profile,time_ms):
    if type(time_ms) is not int or not 0<=time_ms<=2**31-1:
        raise ValueError("invalid cardiac trajectory time")
    q=profile["phenotype"]
    fraction=min(time_ms,HORIZON_MS)/HORIZON_MS
    selection=dict(profile["pathologies"])
    if mechanism.SYSTOLIC in selection:
        selection[mechanism.SYSTOLIC]+=fraction*q["systolic_progression"]
    if mechanism.FILLING in selection:
        selection[mechanism.FILLING]+=fraction*q["filling_progression"]
    return {**mechanism.observations(selection,q["baseline"]),"temperature":q["temperature"]}


def symptom_report(profile):
    q=profile["phenotype"]
    return {
        "presenting":("I've been getting out of breath much more easily, and I've noticed my ankles swelling."
                      if q["swelling_report"] else
                      "I've been getting out of breath much more easily. I haven't noticed new ankle swelling."),
        "breath":("I get breathless when I walk, and lying flat makes it worse. I've been sleeping propped up."
                  if q["orthopnea_report"] else
                  "I get breathless when I walk. I haven't noticed it getting worse when I lie flat."),
        "fatigue":"I tire much more easily than usual.",
        "onset":f"It's gradually got worse over roughly the last {q['onset_days']} days.",
    }
