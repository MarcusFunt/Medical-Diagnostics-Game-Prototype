"""Bounded fictional pulmonary gas exchange over the v25 whole-body state.

The oxygen-content mixing model assumes fixed mixed venous saturation. The
non-shunt gradient and ventilatory response coefficients are teaching
assumptions. No treatment or clinical prediction is intended.
"""
import math
from types import MappingProxyType
from pathology_composition import Composition, Variable, Rule
import body_model_v24 as graph
import body_model_v25 as previous

VERSION = "whole-body-pulmonary-exchange/1"
TAU_H = MappingProxyType({
    "low_vq_mismatch": 2, "alveolar_diffusion_limitation": 24,
    "intrapulmonary_shunt": 2, "increased_alveolar_dead_space": 2,
    "pulmonary_vascular_obstruction": 2, "respiratory_muscle_weakness": 24,
})
EFFECTS = MappingProxyType({
    "low_vq_mismatch": {"low_vq": 1},
    "alveolar_diffusion_limitation": {"diffusion": 1},
    "intrapulmonary_shunt": {"shunt": 1},
    "increased_alveolar_dead_space": {"dead_space": 1},
    "pulmonary_vascular_obstruction": {"dead_space": .9, "low_vq": .4},
    "respiratory_muscle_weakness": {"muscle_weakness": 1},
})
PUBLIC = MappingProxyType({
    "inspired_oxygen_fraction": Variable("1", .21, 1),
    "pulmonary_alveolar_po2": Variable("mmHg", 0, 713),
    "pulmonary_aa_gradient": Variable("mmHg", 0, 713),
    "pulmonary_pf_ratio": Variable("mmHg", 0, 700),
    "physiologic_dead_space_fraction": Variable("1", 0, .95),
    "mixed_expired_pco2": Variable("mmHg", 0, 110),
    "enghoff_fraction": Variable("1", 0, .95),
    "arterial_oxygen_content": Variable("mL/dL", 0, 40),
})

def clip(x, low, high):
    return min(high, max(low, x))

def oxygen_content(po2, p50, hb):
    saturation = 0 if po2 <= 0 else 1 / (1 + (p50/po2)**2.7)
    return 1.34 * (hb/10) * saturation + .0031*po2

def mixed_arterial_po2(capillary_po2, shunt, p50, hb):
    # Fixed mixed venous saturation of 70%, with dissolved oxygen included.
    venous_po2 = min(capillary_po2, p50 * (.7/.3)**(1/2.7))
    target = ((1-shunt)*oxygen_content(capillary_po2, p50, hb)
              + shunt*oxygen_content(venous_po2, p50, hb))
    low, high = 0.0, max(capillary_po2, venous_po2)
    for _ in range(50):
        mid = (low+high)/2
        if oxygen_content(mid, p50, hb) < target:
            low = mid
        else:
            high = mid
    return (low+high)/2

def rule(target, inputs, unit, fn):
    return Rule(target, tuple(inputs.split()), unit, fn)

original = {r.target:r for r in graph.RULES}
def extend(target, extra, fn):
    old = original[target]
    inputs = tuple(dict.fromkeys((*old.inputs, *extra.split())))
    return Rule(target, inputs, old.unit, lambda v: fn(old.evaluate(v), v))

RULES = (
    extend("shunt_fraction", "pulm_shunt", lambda x,v: clip(x + .42*v["pulm_shunt"], .01, .6)),
    extend("hypoxic_drive", "pulm_low_vq pulm_diffusion",
           lambda x,v: clip(x + .6*v["pulm_low_vq"] + .4*v["pulm_diffusion"], 0, 1)),
    extend("ventilatory_capacity", "pulm_muscle_weakness",
           lambda x,v: clip(x*(1-.8*v["pulm_muscle_weakness"]), .1, 1.05)),
    extend("arterial_pco2", "pulm_dead_space pulm_muscle_weakness",
           lambda x,v: clip(x + 14*v["pulm_dead_space"] + 24*v["pulm_muscle_weakness"], 12, 110)),
    rule("alveolar_po2", "inspired_oxygen_fraction arterial_pco2", "mmHg",
         lambda v: clip(v["inspired_oxygen_fraction"]*713 - v["arterial_pco2"]*
                         (v["inspired_oxygen_fraction"]+(1-v["inspired_oxygen_fraction"])/.8), 0, 713)),
    rule("pulm_nonshunt_gradient", "age_years obstruction_drive respiratory_fatigue pulm_low_vq pulm_diffusion", "mmHg",
         lambda v: clip(v["age_years"]/4 + 4 + 25*v["obstruction_drive"]*(1-.6*v["respiratory_fatigue"])
                        + 38*v["pulm_low_vq"] + 30*v["pulm_diffusion"], 0, 180)),
    rule("pulm_capillary_po2", "alveolar_po2 pulm_nonshunt_gradient", "mmHg",
         lambda v: max(0, v["alveolar_po2"]-v["pulm_nonshunt_gradient"])),
    rule("arterial_po2", "pulm_capillary_po2 shunt_fraction p50 haemoglobin", "mmHg",
         lambda v: mixed_arterial_po2(v["pulm_capillary_po2"], v["shunt_fraction"], v["p50"], v["haemoglobin"])),
    rule("alveolar_arterial_gradient", "alveolar_po2 arterial_po2", "mmHg",
         lambda v: max(0, v["alveolar_po2"]-v["arterial_po2"])),
    rule("pulmonary_alveolar_po2", "alveolar_po2", "mmHg", lambda v:v["alveolar_po2"]),
    rule("pulmonary_aa_gradient", "alveolar_arterial_gradient", "mmHg", lambda v:v["alveolar_arterial_gradient"]),
    rule("pulmonary_pf_ratio", "arterial_po2 inspired_oxygen_fraction", "mmHg",
         lambda v: clip(v["arterial_po2"]/v["inspired_oxygen_fraction"], 0, 700)),
    rule("physiologic_dead_space_fraction", "pulm_dead_space pulm_low_vq obstruction_drive", "1",
         lambda v: clip(.30+.40*v["pulm_dead_space"]+.12*v["pulm_low_vq"]+.08*v["obstruction_drive"], 0, .95)),
    rule("mixed_expired_pco2", "arterial_pco2 physiologic_dead_space_fraction", "mmHg",
         lambda v: v["arterial_pco2"]*(1-v["physiologic_dead_space_fraction"])),
    rule("enghoff_fraction", "arterial_pco2 mixed_expired_pco2", "1",
         lambda v: clip((v["arterial_pco2"]-v["mixed_expired_pco2"])/v["arterial_pco2"], 0, .95)),
    rule("arterial_oxygen_content", "arterial_po2 p50 haemoglobin", "mL/dL",
         lambda v: oxygen_content(v["arterial_po2"], v["p50"], v["haemoglobin"])),
)

def evaluate(mechanisms, baselines, durations, fio2=.21):
    if (not isinstance(mechanisms, dict) or not isinstance(durations, dict)
            or set(mechanisms) != set(durations) or type(fio2) not in (int,float)
            or not math.isfinite(fio2) or not .21 <= fio2 <= 1
            or any(type(t) not in (int,float) or not math.isfinite(t) or not 0 <= t <= 87600
                   for t in durations.values())):
        raise ValueError("invalid pulmonary history or inspired oxygen fraction")
    new = {k:v for k,v in mechanisms.items() if k in TAU_H}
    old = {k:v for k,v in mechanisms.items() if k not in TAU_H}
    if any(type(s) not in (int,float) or not math.isfinite(s) or not 0 < s <= 1 for s in new.values()):
        raise ValueError("invalid pulmonary mechanism severity")
    old_state, kinetics = previous.evaluate(old, baselines, {k:durations[k] for k in old})
    v = dict(old_state.values)
    drives = {name:0.0 for name in ("low_vq", "diffusion", "shunt", "dead_space", "muscle_weakness")}
    contributions = dict(old_state.contributions)
    for name in sorted(new):
        strength = new[name]*-math.expm1(-durations[name]/TAU_H[name])
        contributions[name+"_drive"] = ((name, strength),)
        for key, weight in EFFECTS[name].items():
            drives[key] = min(1, drives[key]+weight*strength)
    v.update({"pulm_"+k:x for k,x in drives.items()})
    v["inspired_oxygen_fraction"] = fio2
    # Re-evaluate the affected dependency closure, including existing downstream
    # oxygen delivery, acid-base, vital signs and symptom projections.
    rules = {r.target:r for r in graph.RULES}
    rules.update({r.target:r for r in RULES})
    pending = {r.target:r for r in RULES}
    changed = set(pending) | {"inspired_oxygen_fraction", *("pulm_"+k for k in drives)}
    while True:
        additions = {k:r for k,r in rules.items() if k not in changed and set(r.inputs)&changed}
        if not additions:
            break
        pending.update(additions)
        changed.update(additions)
    while pending:
        ready = sorted(k for k,r in pending.items() if not set(r.inputs)&set(pending))
        if not ready:
            raise ValueError("cyclic pulmonary dependency")
        for key in ready:
            r = pending.pop(key)
            v[key] = r.evaluate({name:v[name] for name in r.inputs})
            if not math.isfinite(v[key]):
                raise ValueError("nonfinite pulmonary quantity: "+key)
    for key, spec in PUBLIC.items():
        if not spec.minimum-1e-8 <= v[key] <= spec.maximum+1e-8:
            raise ValueError("pulmonary quantity outside bounds: "+key)
    return Composition(MappingProxyType(v), MappingProxyType(contributions)), kinetics
