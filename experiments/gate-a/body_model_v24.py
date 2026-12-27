"""Bounded haemostasis, mineral and hypoglycaemia extensions for fictional cases.

The v23 histories remain the authority for existing processes. New mechanisms
have independent onset clocks. Equations and time constants are teaching
assumptions, with no clinical predictive or treatment validity.
"""
from dataclasses import replace
import math
from types import MappingProxyType

import body_model_v18 as base
import timed_body_v21 as history
import timed_body_v23 as previous
from pathology_composition import Component, Effect, Rule, Variable, compose

VERSION = "whole-body-extended/1"

# Each process has a separate load. Mechanisms can share a load without
# duplicating the rule that owns the corresponding observation.
_EFFECTS = {
    "immune_platelet_destruction": {"platelet_immune": 1},
    "consumptive_coagulopathy": {"factor_consumption": 1, "fibrin_turnover": 1},
    "vitamin_k_factor_impairment": {"vitamin_k_loss": 1},
    "factor_viii_deficiency": {"factor_viii_loss": 1},
    "fibrinolytic_activation": {"fibrin_turnover": .8},
    "primary_parathyroid_excess": {"pth_autonomy": 1},
    "parathyroid_failure": {"pth_failure": 1},
    "vitamin_d_deficiency": {"vitamin_d_loss": 1},
    "magnesium_depletion": {"magnesium_loss": 1},
    "calcium_load_excess": {"calcium_load": 1},
    "endogenous_insulin_excess": {"endogenous_insulin": 1},
    "exogenous_insulin_excess": {"exogenous_insulin": 1},
    "hepatic_glucose_output_loss": {"glucose_output_loss": 1},
}
# Hours to approach the mechanism's specified strength. These are assumed
# response scales, not measured half-lives.
TAU_H = MappingProxyType({
    "immune_platelet_destruction": 18, "consumptive_coagulopathy": 4,
    "vitamin_k_factor_impairment": 24, "factor_viii_deficiency": .01,
    "fibrinolytic_activation": 2, "primary_parathyroid_excess": 2,
    "parathyroid_failure": 2, "vitamin_d_deficiency": 336,
    "magnesium_depletion": 48, "calcium_load_excess": 12,
    "endogenous_insulin_excess": .05, "exogenous_insulin_excess": .05,
    "hepatic_glucose_output_loss": 12,
})
LOADS = tuple(sorted({k for effects in _EFFECTS.values() for k in effects}))
COMPONENTS = MappingProxyType({name: Component(tuple(Effect(k + "_load", "1", x)
                             for k, x in effects.items())) for name, effects in _EFFECTS.items()})

# Only these quantities are exposed as new laboratory measurements.
MARKERS = MappingProxyType({
    "pt_seconds": Variable("s", 8, 90),
    "inr_estimate": Variable("1", .8, 8),
    "aptt_seconds": Variable("s", 18, 180),
    "fibrinogen": Variable("g/L", .4, 8),
    "d_dimer": Variable("mg/L FEU", .05, 35),
    "immature_platelet_fraction": Variable("%", 0.5, 35),
    "factor_viii_activity": Variable("%", 1, 200),
    "factor_v_activity": Variable("%", 1, 200),
    "factor_vii_activity": Variable("%", 1, 200),
    "pth": Variable("pg/mL", 3, 1200),
    "vitamin_d_25": Variable("nmol/L", 5, 220),
    "ionized_calcium": Variable("mmol/L", .6, 1.8),
    "bone_alp": Variable("U/L", 3, 400),
    "insulin": Variable("mIU/L", .1, 160),
    "c_peptide": Variable("nmol/L", .02, 5),
})

def clip(x, low, high):
    return min(high, max(low, x))


def rule(target, inputs, unit, fn):
    return Rule(target, tuple(inputs.split()), unit, fn)


DRIVES = tuple(rule(k + "_drive", k + "_load", "1", lambda v, k=k: min(1, v[k + "_load"]))
               for k in LOADS)

# A feed-forward calcium pressure describes the stimulus before the PTH
# response. It avoids an algebraic feedback loop in this bounded graph.
NEW_RULES = (
    rule("calcium_pressure", "baseline_calcium vitamin_d_loss_drive nephron_loss_drive calcium_load_drive pth_autonomy_drive pth_failure_drive",
         "mmol/L", lambda v: clip(v["baseline_calcium"] - .30*v["vitamin_d_loss_drive"]
             - .20*v["nephron_loss_drive"] + .45*v["calcium_load_drive"]
             + .32*v["pth_autonomy_drive"] - .25*v["pth_failure_drive"], 1.3, 3.3)),
    rule("pth", "calcium_pressure baseline_calcium pth_autonomy_drive pth_failure_drive magnesium_loss_drive",
         "pg/mL", lambda v: clip(40 * (math.exp(2.4*(v["baseline_calcium"]-v["calcium_pressure"]))
             * (1-.9*v["pth_autonomy_drive"]) + 4*v["pth_autonomy_drive"]) * (1-.95*v["pth_failure_drive"])
             * (1-.65*v["magnesium_loss_drive"]**2), 3, 1200)),
    rule("vitamin_d_25", "vitamin_d_loss_drive", "nmol/L",
         lambda v: clip(75*(1-.88*v["vitamin_d_loss_drive"]), 5, 220)),
    rule("ionized_calcium", "calcium albumin arterial_ph", "mmol/L",
         lambda v: clip(1.20 + .43*(v["calcium"]-2.35) - .008*(v["albumin"]-42)
                         - .5*(v["arterial_ph"]-7.4), .6, 1.8)),
    rule("bone_alp", "pth vitamin_d_loss_drive baseline_alkaline_phosphatase", "U/L",
         lambda v: clip(.42*v["baseline_alkaline_phosphatase"]*(1 + .65*max(0, v["pth"]/40-1)
                         + 1.5*v["vitamin_d_loss_drive"]), 3, 400)),
    rule("pt_seconds", "prothrombin_ratio", "s", lambda v: clip(12*v["prothrombin_ratio"], 8, 90)),
    rule("inr_estimate", "prothrombin_ratio", "1", lambda v: clip(v["prothrombin_ratio"]**1.05, .8, 8)),
    rule("aptt_seconds", "factor_viii_loss_drive factor_consumption_drive synthetic_drive vitamin_k_loss_drive",
         "s", lambda v: clip(30*(1 + 2.8*v["factor_viii_loss_drive"]
             + 1.6*v["factor_consumption_drive"] + .8*v["synthetic_drive"]
             + .35*v["vitamin_k_loss_drive"]), 18, 180)),
    rule("fibrinogen", "inflammation_drive infection_drive factor_consumption_drive fibrin_turnover_drive synthetic_drive",
         "g/L", lambda v: clip(3*(1 + .65*v["inflammation_drive"] + .4*v["infection_drive"])
             * (1-.85*v["factor_consumption_drive"]) * (1-.3*v["fibrin_turnover_drive"])
             * (1-.65*v["synthetic_drive"]), .4, 8)),
    rule("d_dimer", "fibrin_turnover_drive factor_consumption_drive inflammation_drive", "mg/L FEU",
         lambda v: clip(.2 + 5*v["fibrin_turnover_drive"] + 1.5*v["factor_consumption_drive"]
                         + .45*v["inflammation_drive"], .05, 35)),
    rule("immature_platelet_fraction", "platelet_immune_drive factor_consumption_drive marrow_suppression_drive",
         "%", lambda v: clip(3*(1+4*v["platelet_immune_drive"]+2*v["factor_consumption_drive"])
                             *(1-.7*v["marrow_suppression_drive"]), .5, 35)),
    rule("factor_viii_activity", "factor_viii_loss_drive factor_consumption_drive inflammation_drive",
         "%", lambda v: clip(100*(1-.98*v["factor_viii_loss_drive"])
             *(1-.55*v["factor_consumption_drive"])*(1+.25*v["inflammation_drive"]), 1, 200)),
    rule("factor_v_activity", "factor_consumption_drive synthetic_drive", "%",
         lambda v: clip(100*(1-.85*v["factor_consumption_drive"])*(1-.85*v["synthetic_drive"]), 1, 200)),
    rule("factor_vii_activity", "vitamin_k_loss_drive factor_consumption_drive synthetic_drive", "%",
         lambda v: clip(100*(1-.96*v["vitamin_k_loss_drive"])*(1-.8*v["factor_consumption_drive"])
                         *(1-.85*v["synthetic_drive"]), 1, 200)),
    rule("insulin", "glucose endogenous_insulin_drive exogenous_insulin_drive", "mIU/L",
         lambda v: clip((4 if v["glucose"] >= 3.5 else 1.2) + 32*v["endogenous_insulin_drive"]
                         + 38*v["exogenous_insulin_drive"], .1, 160)),
    rule("c_peptide", "glucose endogenous_insulin_drive exogenous_insulin_drive", "nmol/L",
         lambda v: clip((.45 if v["glucose"] >= 3.5 else .08)
                         * (1-.8*v["exogenous_insulin_drive"]) + 1.8*v["endogenous_insulin_drive"], .02, 5)),
)

def _extend(original, target, extra, adjust):
    old = original[target]
    inputs = tuple(dict.fromkeys((*old.inputs, *extra.split())))
    return Rule(target, inputs, old.unit, lambda v: adjust(old.evaluate(v), v))


ORIGINAL = {r.target: r for r in previous.RULES}
REPLACEMENTS = (
    _extend(ORIGINAL, "platelets", "platelet_immune_drive factor_consumption_drive",
        lambda x,v: clip(x*(1-.94*v["platelet_immune_drive"])*(1-.8*v["factor_consumption_drive"]), 10, 950)),
    _extend(ORIGINAL, "prothrombin_ratio", "vitamin_k_loss_drive factor_consumption_drive",
        lambda x,v: clip(x + 2.4*v["vitamin_k_loss_drive"] + 2*v["factor_consumption_drive"], .85, 7)),
    _extend(ORIGINAL, "calcium", "calcium_pressure baseline_calcium pth",
        lambda x,v: clip(x + v["calcium_pressure"]-v["baseline_calcium"]
                         + .16*math.tanh((v["pth"]-40)/120), 1.3, 3.3)),
    _extend(ORIGINAL, "phosphate", "pth vitamin_d_loss_drive",
        lambda x,v: clip(x - .12*max(0, v["pth"]/40-1)*(1-.8*v["nephron_loss_drive"])
                         + .18*max(0, 1-v["pth"]/40) - .15*v["vitamin_d_loss_drive"], .2, 4.2)),
    _extend(ORIGINAL, "magnesium", "magnesium_loss_drive",
        lambda x,v: clip(x*(1-.65*v["magnesium_loss_drive"]), .3, 2.2)),
    _extend(ORIGINAL, "glucose", "endogenous_insulin_drive exogenous_insulin_drive glucose_output_loss_drive",
        lambda x,v: clip(x - 4.5*v["endogenous_insulin_drive"] - 4.8*v["exogenous_insulin_drive"]
                         - 3*v["glucose_output_loss_drive"], 1.5, 50)),
    _extend(ORIGINAL, "ketones", "endogenous_insulin_drive exogenous_insulin_drive",
        lambda x,v: clip(x*(1-.85*max(v["endogenous_insulin_drive"],v["exogenous_insulin_drive"])), .02, 15)),
    _extend(ORIGINAL, "potassium", "magnesium_loss_drive endogenous_insulin_drive exogenous_insulin_drive",
        lambda x,v: clip(x-.65*v["magnesium_loss_drive"]
                         -.7*max(v["endogenous_insulin_drive"],v["exogenous_insulin_drive"]), 1.8, 8.5)),
)
_REPLACED = {r.target for r in REPLACEMENTS}
RULES = tuple(r for r in previous.RULES if r.target not in _REPLACED) + DRIVES + NEW_RULES + REPLACEMENTS
EXTRA_VARIABLES = {
    **{k + "_load": Variable("1", 0, 6, 0) for k in LOADS},
    **{k + "_drive": Variable("1", 0, 1) for k in LOADS},
    "calcium_pressure": Variable("mmol/L", 1.3, 3.3),
    **MARKERS,
}


def evaluate(mechanisms, baselines, durations):
    if (not isinstance(mechanisms, dict) or not isinstance(durations, dict)
            or set(mechanisms) != set(durations)
            or any(type(t) not in (int, float) or not math.isfinite(t) or not 0 <= t <= 87600
                   for t in durations.values())):
        raise ValueError("invalid extended history")
    new = {k: v for k,v in mechanisms.items() if k in COMPONENTS}
    old = {k: v for k,v in mechanisms.items() if k not in COMPONENTS}
    for v in new.values():
        if type(v) not in (int, float) or not math.isfinite(v) or not 0 < v <= 1:
            raise ValueError("invalid extended mechanism severity")
    old_state, kinetics = previous.evaluate(old, baselines, {k: durations[k] for k in old})
    original_vars = {**history.VARIABLES,
                     "history_lactate": replace(previous.HISTORY, baseline=old_state.values["history_lactate"])}
    variables = {k: replace(v, baseline=old_state.values[k]) if v.baseline is not None else v
                 for k,v in original_vars.items()}
    variables.update(EXTRA_VARIABLES)
    effective = {k: v * -math.expm1(-durations[k]/TAU_H[k]) for k,v in new.items()}
    result = compose({k:v for k,v in effective.items() if v > 0}, variables, COMPONENTS, RULES)
    return result, kinetics
