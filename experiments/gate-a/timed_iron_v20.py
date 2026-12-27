"""Version 20 iron/inflammation timing for a bounded fictional teaching model.

The two mechanisms share current iron availability. The iron-only counterfactual
owns the first part of the production deficit. The additional deficit when
inflammation is present has its own clock. The decomposition is order-dependent
when both causes interact. It is an engineering assumption, not a fitted model.
"""
from dataclasses import replace
import math
from types import MappingProxyType

import body_model_v18 as base
from pathology_composition import Rule, Variable, compose
from renal_kinetics_v20 import CREATININE_RULE

VERSION = "iron-inflammation-timing/1"
ALLOWED = frozenset(("iron_deficiency", "chronic_inflammation"))
# Retain the former 504-hour approach-to-equilibrium time for each contribution.
# This is a legacy engineering parameter, not a clinical estimate.
TIME_CONSTANT_HOURS = 504.0

VARIABLES = MappingProxyType({
    **base.VARIABLES,
    "iron_hours": Variable("h", 0, 87600, 0),
    "inflammation_hours": Variable("h", 0, 87600, 0),
    "iron_progress": Variable("1", 0, 1),
    "inflammation_progress": Variable("1", 0, 1),
    "marrow_without_inflammation": Variable("1", 0.03, 1.3),
})
_ORIGINAL = {rule.target: rule for rule in base.RULES}


def _progress(hours):
    return min(1.0, max(0.0, -math.expm1(-hours / TIME_CONSTANT_HOURS)))


def _without_inflammation(v):
    iron_rule = _ORIGINAL["iron_availability"]
    availability = iron_rule.evaluate({
        "iron_stores": v["iron_stores"],
        "iron_supply_fraction": v["iron_supply_fraction"],
        "inflammation_drive": 0.0,
    })
    inputs = {key: v[key] for key in _ORIGINAL["marrow_output"].inputs}
    inputs.update(iron_availability=availability, inflammation_drive=0.0)
    return _ORIGINAL["marrow_output"].evaluate(inputs)


def _mass(v):
    without = v["marrow_without_inflammation"]
    iron_deficit = max(0.0, 1.0 - without)
    inflammatory_deficit = max(0.0, without - v["marrow_output"])
    return min(1.2, max(0.04, 1.0 - iron_deficit * v["iron_progress"]
                        - inflammatory_deficit * v["inflammation_progress"]))


def _mcv(v):
    result = (v["baseline_mcv"] + (-20 * (1 - v["iron_stores"])
              + 11 * v["megaloblastic_drive"]) * v["iron_progress"]
              - 2.5 * v["inflammation_drive"] * v["inflammation_progress"]
              + 4.5 * v["alcohol_drive"] + 1.5 * v["thyroid_deficit_drive"])
    return min(128, max(58, result))


_NEW = (
    Rule("iron_progress", ("iron_hours",), "1", lambda v: _progress(v["iron_hours"])),
    Rule("inflammation_progress", ("inflammation_hours",), "1",
         lambda v: _progress(v["inflammation_hours"])),
    Rule("marrow_without_inflammation", tuple(dict.fromkeys(
         (*_ORIGINAL["marrow_output"].inputs, "iron_stores", "iron_supply_fraction"))),
         "1", _without_inflammation),
    Rule("red_cell_mass_ratio", ("marrow_without_inflammation", "marrow_output",
         "iron_progress", "inflammation_progress"), "1", _mass),
    Rule("anaemia_progress", ("iron_progress",), "1", lambda v: v["iron_progress"]),
    Rule("mcv", ("baseline_mcv", "iron_stores", "megaloblastic_drive",
         "inflammation_drive", "alcohol_drive", "thyroid_deficit_drive",
         "iron_progress", "inflammation_progress"), "fL", _mcv),
    Rule("mchc", ("iron_stores", "megaloblastic_drive", "iron_progress"), "g/L",
         lambda v: min(400, max(250, 338 + (-32 * (1 - v["iron_stores"])
                                      + 6 * v["megaloblastic_drive"]) * v["iron_progress"]))),
)
_REPLACED = {rule.target for rule in _NEW}
def _haemoglobin(v):
    # The mass ratio is a circulating haemoglobin-mass proxy. Convert that
    # mass to cell volume using current MCHC, then add plasma volume. Baseline
    # MCHC is the legacy graph's 338 g/L set-point.
    baseline = v["baseline_haemoglobin"]
    mass_ratio = v["red_cell_mass_ratio"]
    baseline_cell_fraction = baseline / 338.0
    cell_volume_ratio_to_baseline_blood = baseline * mass_ratio / v["mchc"]
    plasma_volume_ratio_to_baseline_blood = (1 - baseline_cell_fraction) * v["plasma_volume_ratio"]
    total_volume_ratio = cell_volume_ratio_to_baseline_blood + plasma_volume_ratio_to_baseline_blood
    return min(225, max(10, baseline * mass_ratio / total_volume_ratio))


HAEMOGLOBIN_RULE = Rule("haemoglobin", ("baseline_haemoglobin", "red_cell_mass_ratio",
                       "mchc", "plasma_volume_ratio"), "g/L", _haemoglobin)
GENERAL_RULES = tuple(rule for rule in base.RULES if rule.target not in {"creatinine", "haemoglobin"}) + (
    CREATININE_RULE, HAEMOGLOBIN_RULE)
RULES = tuple(rule for rule in GENERAL_RULES if rule.target not in _REPLACED) + _NEW


def evaluate_general(mechanisms, baselines):
    """The v20 graph outside the bounded iron/inflammation timing slice."""
    if not isinstance(baselines, dict) or set(baselines) - base.BASELINE_KEYS:
        raise ValueError("invalid v20 baseline")
    variables = {**base.VARIABLES, **{key: replace(base.VARIABLES[key], baseline=value)
                                     for key, value in baselines.items()}}
    return compose(mechanisms, variables, base.MECHANISMS, GENERAL_RULES)


def evaluate(mechanisms, baselines, durations):
    """Evaluate only iron deficiency and chronic inflammation, with ages in hours."""
    if (not isinstance(mechanisms, dict) or set(mechanisms) - ALLOWED
            or not isinstance(durations, dict) or set(durations) != set(mechanisms)
            or not isinstance(baselines, dict) or set(baselines) - base.BASELINE_KEYS):
        raise ValueError("invalid timed iron/inflammation input")
    for hours in durations.values():
        if type(hours) not in (int, float) or not math.isfinite(hours) or not 0 <= hours <= 87600:
            raise ValueError("invalid mechanism duration in hours")
    hours = {"iron_hours": durations.get("iron_deficiency", 0.0),
             "inflammation_hours": durations.get("chronic_inflammation", 0.0)}
    variables = {**VARIABLES, **{key: replace(VARIABLES[key], baseline=value)
                                for key, value in {**baselines, **hours}.items()}}
    return compose(mechanisms, variables, base.MECHANISMS, RULES)
