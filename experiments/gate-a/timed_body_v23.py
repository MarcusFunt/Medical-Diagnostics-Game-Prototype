"""Time-dependent lactate response over the frozen v21 body.

The v21 lactate rule supplies the instantaneous teaching target. A bounded
first-order response delays that target. The time constants are engineering
assumptions, not a validated clinical clearance model.
"""
from dataclasses import replace
from functools import lru_cache
import math

import body_model_v18 as base
import timed_body_v21 as previous
import timed_iron_v20 as graph
from pathology_composition import Rule, Variable, compose
from renal_trajectory_v21 import tubular_at

VERSION = "whole-body-lactate-history/1"
BASELINE = 0.9
TAU_H = 0.5
LOOKBACK_H = 24.0
HISTORY = Variable("mmol/L", 0.3, 18)
LACTATE_RULE = Rule("lactate", ("history_lactate",), "mmol/L", lambda v: v["history_lactate"])
RULES = tuple(r for r in previous.RULES if r.target != "lactate") + (LACTATE_RULE,)


def response_tau(values):
    """Slower response with hepatic injury or nephron loss, in hours."""
    return TAU_H / max(0.25, 1 - .60 * values["hepatocellular_drive"]
                       - .15 * values["nephron_loss_drive"])


def advance_lactate(initial, target, hours, tau):
    if (any(type(x) not in (int, float) or not math.isfinite(x) for x in (initial, target, hours, tau))
            or not .3 <= initial <= 18 or not .3 <= target <= 18 or not 0 <= hours <= 87600
            or not 0 < tau <= 2):
        raise ValueError("invalid lactate segment")
    return target + (initial - target) * math.exp(-hours / tau)


@lru_cache(maxsize=256)
def _trajectory(mechanism_items, baseline_items, duration_items):
    mechanisms, baselines, durations = map(dict, (mechanism_items, baseline_items, duration_items))
    oldest = max(durations.values(), default=0.0)
    start = max(0.0, oldest - LOOKBACK_H)
    onsets = {k: oldest - age for k, age in durations.items()}

    def target_at(t):
        ages = {k: t - onset for k, onset in onsets.items() if onset <= t}
        active = {k: mechanisms[k] for k in ages}
        state = graph.evaluate_general(active, {**baselines, **previous._clocks(ages)}).values
        return state["lactate"], response_tau(state)

    # Before the lookback window the residual from the initial state is below
    # exp(-24/2). Initialise at the local target for very old histories.
    lactate = target_at(start)[0] if start else BASELINE
    cuts = {start, oldest, *(t for t in onsets.values() if start < t < oldest)}
    for ago, step in ((24, 4), (8, 2), (2, .5)):
        t = max(start, oldest - ago)
        end = min(oldest, oldest - (8 if ago == 24 else 2 if ago == 8 else 0))
        while t < end:
            cuts.add(t)
            t = min(end, t + step)
    cuts = sorted(cuts)
    for left, right in zip(cuts, cuts[1:]):
        target, tau = target_at((left + right) / 2)
        lactate = advance_lactate(lactate, target, right - left, tau)
    target, tau = target_at(oldest)
    return lactate, target, tau


def evaluate(mechanisms, baselines, durations):
    # The existing body owns all other histories and validates the inputs.
    old = previous.evaluate(mechanisms, baselines, durations)
    lactate, target, tau = _trajectory(tuple(sorted(mechanisms.items())),
                                      tuple(sorted(baselines.items())), tuple(sorted(durations.items())))
    current = dict(mechanisms)
    if "acute_tubular_injury" in current:
        current["acute_tubular_injury"] *= tubular_at(0, 1, durations["acute_tubular_injury"])
        if current["acute_tubular_injury"] == 0:
            del current["acute_tubular_injury"]
    settings = {**baselines, **previous._clocks(durations),
                **{k: old.values[k] for k in ("history_mass", "history_mcv", "history_mchc", "history_creatinine")}}
    variables = {**previous.VARIABLES, "history_lactate": replace(HISTORY, baseline=lactate),
                 **{k: replace(previous.VARIABLES[k], baseline=v) for k, v in settings.items()}}
    result = compose(current, variables, base.MECHANISMS, RULES)
    return result, {"target": target, "tau_h": tau, "net_rate": (target - lactate) / tau}
