"""Time-dependent respiratory acid–base adaptation for fictional cases.

The v26 ventilation estimate is held fixed while its direct dead-space and
muscle-weakness effects acquire a renal bicarbonate response. A separate
primary hyperventilation process can lower PaCO2. This feed-forward model
does not solve a closed ventilatory/renal feedback system.
"""
import math
from types import MappingProxyType

from pathology_composition import Composition, Variable
import body_model_v24 as graph
import body_model_v26 as previous

VERSION = "whole-body-respiratory-acid-base/1"
TAU_H = MappingProxyType({"primary_hyperventilation": .1})
PUBLIC = MappingProxyType({
    "respiratory_expected_acute_hco3": Variable("mmol/L", 4, 48),
    "respiratory_expected_steady_hco3": Variable("mmol/L", 4, 48),
})

def clip(x, low, high):
    return min(high, max(low, x))

def response_fraction(hours, tau):
    return -math.expm1(-hours/tau)

def renal_fraction(hours, respiratory_tau, renal_tau=36):
    """Response of two first-order stages to a sustained step."""
    if hours == 0:
        return 0.0
    return clip(1 - (renal_tau*math.exp(-hours/renal_tau)
                     - respiratory_tau*math.exp(-hours/respiratory_tau))
                / (renal_tau-respiratory_tau), 0, 1)

def expected_hco3(pco2, chronic):
    # Reference slopes are intended for uncomplicated respiratory disorders.
    # Limit the reference calculation to the studied/moderate CO2 range.
    delta = clip(pco2, 20, 70)-40
    slope = (.476 if chronic else .10) if delta >= 0 else (.41 if chronic else .20)
    return clip(24 + slope*delta, 4, 48)

def evaluate(mechanisms, baselines, durations, fio2=.21):
    if (not isinstance(mechanisms, dict) or not isinstance(durations, dict)
            or set(mechanisms) != set(durations)
            or any(type(t) not in (int,float) or not math.isfinite(t) or not 0 <= t <= 87600
                   for t in durations.values())):
        raise ValueError("invalid respiratory acid-base history")
    new = {k:v for k,v in mechanisms.items() if k in TAU_H}
    old = {k:v for k,v in mechanisms.items() if k not in TAU_H}
    if any(type(s) not in (int,float) or not math.isfinite(s) or not 0 < s <= 1 for s in new.values()):
        raise ValueError("invalid hyperventilation severity")
    state, kinetics = previous.evaluate(old, baselines, {k:durations[k] for k in old}, fio2)
    v = dict(state.values)
    contributions = dict(state.contributions)
    hyper = new.get("primary_hyperventilation", 0)
    hyper_age = durations.get("primary_hyperventilation", 0)
    hyper_delta = -20*hyper*response_fraction(hyper_age, TAU_H["primary_hyperventilation"])
    pco2 = clip(v["arterial_pco2"] + hyper_delta, 12, 110)
    # These are the direct v26 CO2 increments. Shared dead-space load is
    # capped at one, so apportion its increment across its contributing causes.
    positive = []
    dead = []
    for k, weight in (("increased_alveolar_dead_space", 1), ("pulmonary_vascular_obstruction", .9)):
        if k in old:
            dead.append((k, weight*old[k], weight*old[k]*response_fraction(durations[k], previous.TAU_H[k])))
    total_dead = sum(current for _,_,current in dead)
    scale = min(1, total_dead)/total_dead if total_dead else 1
    positive.extend((k, 14*current*scale, 14*amplitude*scale, previous.TAU_H[k])
                    for k,amplitude,current in dead)
    k = "respiratory_muscle_weakness"
    if k in old:
        positive.append((k, 24*old[k]*response_fraction(durations[k], previous.TAU_H[k]),
                         24*old[k], previous.TAU_H[k]))
    # Avoid attributing a clipped CO2 increment to renal compensation.
    total_positive = sum(x[1] for x in positive)
    pos_scale = min(1, max(0, v["arterial_pco2"]-12)/total_positive) if total_positive else 1
    reserve = clip(1-.8*v["nephron_loss_drive"], .2, 1)
    shift = 0.0
    for k, current, amplitude, tau in positive:
        shift += pos_scale*(.10*current + (.476-.10)*amplitude
                            *renal_fraction(durations[k], tau)*reserve)
    if hyper:
        actual = pco2-v["arterial_pco2"]
        fraction = actual/hyper_delta if hyper_delta else 0
        shift += fraction*(.20*hyper_delta + (.41-.20)*(-20*hyper)
                           *renal_fraction(hyper_age, TAU_H["primary_hyperventilation"])*reserve)
        contributions["primary_hyperventilation_drive"] = (("primary_hyperventilation", hyper*response_fraction(hyper_age, .1)),)
    v["arterial_pco2"] = pco2
    v["bicarbonate"] = clip(v["bicarbonate"]+shift, 4, 48)
    # Re-evaluate downstream observations with the adjusted bicarbonate and
    # CO2. Keep the two input quantities fixed to avoid a feedback cycle.
    rules = {r.target:r for r in (*graph.RULES, *previous.RULES)
             if r.target not in ("arterial_pco2", "bicarbonate")}
    changed = {"arterial_pco2", "bicarbonate"}
    pending = {}
    while True:
        add = {k:r for k,r in rules.items() if k not in changed and set(r.inputs)&changed}
        if not add:
            break
        pending.update(add)
        changed.update(add)
    while pending:
        ready = sorted(k for k,r in pending.items() if not set(r.inputs)&set(pending))
        if not ready:
            raise ValueError("cyclic respiratory acid-base dependency")
        for k in ready:
            r = pending.pop(k)
            v[k] = r.evaluate({name:v[name] for name in r.inputs})
            if not math.isfinite(v[k]):
                raise ValueError("nonfinite respiratory acid-base quantity: "+k)
    v["respiratory_expected_acute_hco3"] = expected_hco3(pco2, False)
    v["respiratory_expected_steady_hco3"] = expected_hco3(pco2, True)
    return Composition(MappingProxyType(v), MappingProxyType(contributions)), kinetics
