"""Renal acid excretion estimates and bounded tubular defects for fictional cases.

Urine quantities are rates projected to a day at the current state. The
electrolyte balance is an illustrative charge balance, not a transport model.
"""
import math
from types import MappingProxyType
from pathology_composition import Composition, Variable, Rule
import body_model_v24 as graph
import body_model_v26 as pulmonary
import body_model_v27 as previous

VERSION = "whole-body-renal-acid-excretion/1"
TAU_H = MappingProxyType({"distal_acidification_defect": 24,
                          "proximal_bicarbonate_wasting": 12,
                          "collecting_duct_aldosterone_resistance": 24})
PUBLIC = MappingProxyType({
    "renal_urine_volume": Variable("L/day", .001, 50),
    "renal_urine_ph": Variable("1", 4.5, 8),
    "renal_ammonium_excretion": Variable("mmol/day", 0, 250),
    "renal_titratable_acid": Variable("mmol/day", 0, 80),
    "renal_bicarbonate_excretion": Variable("mmol/day", 0, 100),
    "renal_net_acid_excretion": Variable("mmol/day", -100, 330),
    "renal_urine_sodium": Variable("mmol/L", 0, 200),
    "renal_urine_potassium": Variable("mmol/L", 0, 120),
    "renal_urine_chloride": Variable("mmol/L", 0, 520),
    "renal_urine_ammonium": Variable("mmol/L", 0, 200),
    "renal_urine_anion_gap": Variable("mmol/L", -400, 320),
})

def clip(x, low, high):
    return min(high, max(low, x))

def evaluate(mechanisms, baselines, durations, fio2=.21):
    if (not isinstance(mechanisms, dict) or not isinstance(durations, dict)
            or set(mechanisms) != set(durations)
            or any(type(t) not in (int,float) or not math.isfinite(t) or not 0 <= t <= 87600
                   for t in durations.values())):
        raise ValueError("invalid renal acid history")
    new = {k:v for k,v in mechanisms.items() if k in TAU_H}
    old = {k:v for k,v in mechanisms.items() if k not in TAU_H}
    if any(type(s) not in (int,float) or not math.isfinite(s) or not 0 < s <= 1 for s in new.values()):
        raise ValueError("invalid tubular defect severity")
    state, kinetics = previous.evaluate(old, baselines, {k:durations[k] for k in old}, fio2)
    v = dict(state.values)
    contributions = dict(state.contributions)
    drives = {k:s*-math.expm1(-durations[k]/TAU_H[k]) for k,s in new.items()}
    d = lambda k: drives.get(k, 0)
    distal = d("distal_acidification_defect")
    proximal = d("proximal_bicarbonate_wasting")
    resistance = d("collecting_duct_aldosterone_resistance")
    for k,value in drives.items():
        contributions[k+"_drive"] = ((k, value),)
    old_hco3 = v["bicarbonate"]
    v["bicarbonate"] = clip(old_hco3 - 8*distal - 7*proximal - 7*resistance, 4, 48)
    # Apply only the new metabolic change to the prior ventilatory estimate.
    v["arterial_pco2"] = clip(v["arterial_pco2"] + 1.15*(v["bicarbonate"]-old_hco3)
                               *v["ventilatory_capacity"], 12, 110)
    originals = {r.target:r for r in graph.RULES}
    rules = {r.target:r for r in (*graph.RULES, *pulmonary.RULES)
             if r.target not in ("arterial_pco2", "bicarbonate")}
    for key, delta in (("potassium", -1.0*distal-.8*proximal+1.6*resistance
                                   -.8*v["bicarbonate_loss_drive"]),
                       ("urine_sodium", 18*resistance)):
        base = originals[key]
        rules[key] = Rule(key, base.inputs, base.unit,
                          lambda x, base=base, delta=delta: base.evaluate(x)+delta)
    changed = {"arterial_pco2", "bicarbonate", "potassium", "urine_sodium"}
    # Re-evaluate the overrides as well as their downstream observations.
    pending = {key:rules[key] for key in ("potassium", "urine_sodium")}
    while True:
        add = {k:r for k,r in rules.items() if k not in changed and set(r.inputs)&changed}
        if not add:
            break
        pending.update(add)
        changed.update(add)
    while pending:
        ready = sorted(k for k,r in pending.items() if not set(r.inputs)&set(pending))
        if not ready:
            raise ValueError("cyclic renal acid dependency")
        for k in ready:
            r = pending.pop(k)
            value = r.evaluate({name:v[name] for name in r.inputs})
            v[k] = clip(value, 1.8, 8.5) if k == "potassium" else clip(value, 1, 180) if k == "urine_sodium" else value
    v["respiratory_expected_acute_hco3"] = previous.expected_hco3(v["arterial_pco2"], False)
    v["respiratory_expected_steady_hco3"] = previous.expected_hco3(v["arterial_pco2"], True)
    # Acid stimuli have separate histories. Respiratory alkalosis alone does
    # not stimulate ammonium production in this model.
    def adaptation(*causes):
        age = max((durations[k] for k in causes if k in durations), default=0)
        return -math.expm1(-age/36)
    adapted_signal = (
        10.5*v["bicarbonate_loss_drive"]*adaptation("gastrointestinal_alkali_loss")
        + 8*v["uraemic_acid_load"]*adaptation("chronic_nephropathy", "acute_tubular_injury")
        + 1.35*max(0, v["lactate"]-1)*adaptation("lactic_acidosis")
        + 1.9*max(0, v["ketones"]-.3)*adaptation("ketoacidosis")
        + 2.5*v["aldosterone_loss_drive"]*adaptation("primary_adrenal_insufficiency")
        + 8*distal*adaptation("distal_acidification_defect")
        + 7*proximal*adaptation("proximal_bicarbonate_wasting")
        + 7*resistance*adaptation("collecting_duct_aldosterone_resistance"))
    reserve = clip(1-.8*v["nephron_loss_drive"], .2, 1)
    ammonium = clip((35+9*adapted_signal)*reserve*(1-.85*distal)*(1-.85*resistance), 0, 250)
    titratable = clip((20+1.2*adapted_signal)*(1-.6*distal)*reserve, 0, 80)
    threshold = 25-10*proximal
    volume = clip(v["urine_output"]*v["weight_kg"]*24/1000, .001, 50)
    spill = min(100, 3*max(0, v["bicarbonate"]-threshold)*proximal, volume*100)
    ammonium = min(ammonium, volume*200)
    sodium = v["urine_sodium"]
    potassium = min(120, (45*(1-.7*resistance)-12*proximal+8*distal)/volume)
    nh4 = ammonium/volume
    cations = (sodium+potassium+nh4)*volume
    spill = min(spill, .7*cations)
    other_anions = min(70*(1+.3*v["nephron_loss_drive"]), .8*(cations-spill))
    chloride = (cations-spill-other_anions)/volume
    urine_ph = clip(5.8-.55*min(1, adapted_signal/6) + .95*distal
                    + 1.5*min(1, spill/max(1, volume*8)), 4.5, 8)
    v.update(renal_urine_volume=volume, renal_urine_ph=urine_ph,
             renal_ammonium_excretion=ammonium, renal_titratable_acid=titratable,
             renal_bicarbonate_excretion=spill, renal_net_acid_excretion=ammonium+titratable-spill,
             renal_urine_sodium=sodium, renal_urine_potassium=potassium,
             renal_urine_chloride=chloride, renal_urine_ammonium=nh4,
             renal_urine_anion_gap=sodium+potassium-chloride)
    for key, spec in PUBLIC.items():
        if not math.isfinite(v[key]) or not spec.minimum-1e-8 <= v[key] <= spec.maximum+1e-8:
            raise ValueError("renal acid quantity outside bounds: "+key)
    return Composition(MappingProxyType(v), MappingProxyType(contributions)), kinetics
