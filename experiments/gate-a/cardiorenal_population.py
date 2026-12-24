"""Version-pinned fictional cardiorenal profiles with one kinetic renal trajectory."""
from __future__ import annotations

import hashlib
import cardiac_pathology as cardiac
import renal_pathology as renal
import cardiorenal_pathology as mechanism

HORIZON_MS=21600000


def _draw(seed,key,low,high):
    fraction=int.from_bytes(hashlib.sha256(
        f"adult-cardiorenal-v13:{seed}:{key}".encode("ascii")).digest()[:8],"big")/2**64
    return round(low+(high-low)*fraction,6)


def _category(x,few,several):
    # Probabilities independently authored, not diagnostic accuracy.
    return "several" if x<several else "few" if x<several+few else "not_seen"


def profile(seed):
    if type(seed) is not int or not 0<=seed<=2**31-1:
        raise ValueError("invalid cardiorenal seed")
    draw=lambda k,a,b:_draw(seed,k,a,b)
    sex="female" if draw("sex",0,1)<.5 else "male"
    age=int(draw("age",30,68.999999))
    pattern=seed%3
    selection={}
    if pattern in (0,2):
        selection[cardiac.SYSTOLIC]=draw("systolic_severity",.52,.90)
    if pattern in (1,2):
        selection[cardiac.FILLING]=draw("filling_severity",.52,.90)
    if (seed//3)%2:
        selection[renal.TUBULAR_INJURY]=draw("tubular_severity",.30,.90)
    heart={k:draw("cardiac:"+k,cardiac.VARIABLES[k].minimum,cardiac.VARIABLES[k].maximum)
           for k in sorted(cardiac.BASELINE_KEYS)}
    kidney={k:draw("renal:"+k,renal.VARIABLES[k].minimum,renal.VARIABLES[k].maximum)
            for k in sorted(renal.BASELINE_KEYS)
            if k not in {"elapsed_hours","baseline_heart_rate","baseline_systolic","baseline_diastolic"}}
    coupling={"forward_gain":draw("forward_gain",.4,1.7),"congestion_gain":draw("congestion_gain",.7,1.7)}
    onset=draw("renal_onset_hours",8,48)
    first=mechanism.evaluate(selection,cardiac_baseline=heart,renal_baseline=kidney,
                             coupling=coupling,elapsed_hours=onset)
    congestion=first.cardiac["congestion_index"]
    filling=selection.get(cardiac.FILLING,0)
    tubular=selection.get(renal.TUBULAR_INJURY,0)
    low_flow=max(0,1-first.renal["urine_output"]/kidney["baseline_urine_output"])
    profile={"cardiac_baseline":heart,"renal_baseline":kidney,"coupling":coupling,
             "renal_onset_hours":onset,"temperature":round(draw("temperature",36.3,37.4),1),
             "orthopnea_report":draw("report_orthopnea",0,1)<.22+.58*congestion,
             "swelling_report":draw("report_swelling",0,1)<.18+.5*congestion,
             "crackles":draw("exam_crackles",0,1)<.14+.65*congestion,
             "oedema_exam":draw("exam_oedema",0,1)<.10+.55*congestion,
             "radiographic_congestion":draw("radiograph",0,1)<.12+.65*congestion,
             "filling_clue":draw("echo_filling_clue",0,1)<.14+.62*filling+.12*congestion,
             "reduced_urine_report":draw("report_urine",0,1)<.15+.68*low_flow,
             "granular_casts":_category(draw("sediment_casts",0,1),.18+.22*tubular,.05+.39*tubular),
             "tubular_cells":_category(draw("sediment_cells",0,1),.20+.18*tubular,.04+.35*tubular),
             "prior_available":draw("prior_available",0,1)<.73,
             "prior_age_days":int(draw("prior_age_days",14,180.999999)),
             "prior_creatinine":round(kidney["baseline_creatinine"]*draw("prior_variation",.97,1.03),1)}
    return {"sex":sex,"age":age,"variation":int(draw("variant",0,4.999999)),
            "pathologies":selection,"phenotype":profile}


def trajectory(profile,time_ms):
    if type(time_ms) is not int or not 0<=time_ms<=2**31-1:
        raise ValueError("invalid cardiorenal trajectory time")
    q=profile["phenotype"]
    hours=q["renal_onset_hours"]+min(time_ms,HORIZON_MS)/3600000
    return {**mechanism.observations(profile["pathologies"],cardiac_baseline=q["cardiac_baseline"],
                                     renal_baseline=q["renal_baseline"],coupling=q["coupling"],elapsed_hours=hours),
            "temperature":q["temperature"]}


def prior_creatinine(profile):
    q=profile["phenotype"]
    return {"value":q["prior_creatinine"],"days_before":q["prior_age_days"]} if q["prior_available"] else None


def symptom_report(profile):
    q=profile["phenotype"]
    return {
        "presenting":("I've been getting out of breath much more easily, and I've noticed my ankles swelling."
                      if q["swelling_report"] else "I've been getting out of breath much more easily. I haven't noticed new ankle swelling."),
        "breath":("I get breathless when I walk, and lying flat makes it worse. I've been sleeping propped up."
                  if q["orthopnea_report"] else
                  "I get breathless when I walk. I haven't noticed it getting worse when I lie flat."),
        "fatigue":"I tire much more easily than usual.",
        "urination":"I've been passing less urine than usual." if q["reduced_urine_report"] else
                      "I haven't noticed a clear change in how much urine I pass.",
        "onset":"I've felt worse over the past few days."
    }
