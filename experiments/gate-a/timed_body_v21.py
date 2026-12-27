"""Version 21 bounded histories for ongoing fictional mechanisms.

Each mechanism has its own onset. Marrow and cell indices integrate the
successive combined targets, so overlapping causes do not share an age.
Renal perfusion changes at onset and tubular impairment develops more slowly.
The rates remain engineering assumptions. This is not a treatment model.
"""
from dataclasses import replace
import math

import body_model_v18 as base
import timed_iron_v20 as previous
from pathology_composition import Rule, Variable, compose
from renal_trajectory_v21 import RenalSegment, advance, tubular_at, INJURY_TAU_H

VERSION = "whole-body-histories/1"
MARROW_TAU_H = 504.0
# Rounded exploratory fit to the Cacoub cohort, conditional on the assumed
# healthy baseline and severity scale. It has no independent validation.
FERRITIN_STORE_EXPONENT = 0.5
HISTORY = {
    "history_mass": Variable("1", 0.04, 1.2, 1),
    "history_mcv": Variable("fL", 40, 140, 90),
    "history_mchc": Variable("g/L", 230, 420, 338),
    "history_creatinine": Variable("umol/L", 0, 100000, 78),
}
VARIABLES = {**base.VARIABLES, **HISTORY}
REPLACEMENTS = (
    Rule("red_cell_mass_ratio", ("history_mass", "haemolysis_drive", "haemolysis_progress",
                               "blood_loss_fraction"), "1",
         lambda v: min(1.2, max(0.04, v["history_mass"] - 0.46 * v["haemolysis_drive"]
                               * v["haemolysis_progress"] - v["blood_loss_fraction"]))),
    Rule("mcv", ("history_mcv", "alcohol_drive", "thyroid_deficit_drive"), "fL",
         lambda v: min(128, max(58, v["history_mcv"] + 4.5 * v["alcohol_drive"]
                               + 1.5 * v["thyroid_deficit_drive"]))),
    Rule("mchc", ("history_mchc",), "g/L", lambda v: min(400, max(250, v["history_mchc"]))),
    Rule("creatinine", ("history_creatinine",), "umol/L",
         lambda v: min(1600, max(30, v["history_creatinine"]))),
    Rule("ferritin", ("baseline_ferritin", "iron_stores", "inflammation_drive",
                      "infection_drive", "hepatocellular_drive"), "ug/L",
         lambda v: min(2000, max(2, v["baseline_ferritin"]
             * (0.02 + 0.98 * v["iron_stores"] ** FERRITIN_STORE_EXPONENT)
             * (1 + 4.5 * v["inflammation_drive"] + 1.5 * v["infection_drive"]
                + 1.2 * v["hepatocellular_drive"])))),
)
_TARGETS = {r.target for r in REPLACEMENTS}
RULES = tuple(r for r in previous.GENERAL_RULES if r.target not in _TARGETS) + REPLACEMENTS


def _toward(value, target, hours, tau=MARROW_TAU_H):
    return target + (value - target) * math.exp(-hours / tau)


def _clocks(ages):
    clocks = {k: 0.0 for k in ("marrow_hours", "haemolysis_hours", "acute_hours")}
    for mechanism, age in ages.items():
        for clock in base.clocks_of(mechanism):
            clocks[clock] = max(clocks[clock], age)
    return clocks


def evaluate(mechanisms, baselines, durations):
    if (not isinstance(mechanisms, dict) or not isinstance(durations, dict)
            or set(mechanisms) != set(durations) or not isinstance(baselines, dict)
            or set(baselines) - base.BASELINE_KEYS
            or any(type(t) not in (int, float) or not math.isfinite(t)
                   or not 0 <= t <= 87600 for t in durations.values())):
        raise ValueError("invalid timed body inputs")
    # Validate all names and severities before constructing the event history.
    previous.evaluate_general(mechanisms, baselines)
    healthy = previous.evaluate_general({}, baselines).values
    mass, mcv, mchc = 1.0, healthy["baseline_mcv"], 338.0
    creatinine = healthy["baseline_creatinine"]
    volume = healthy["total_body_water"]
    oldest = max(durations.values(), default=0.0)
    onsets = sorted({0.0, oldest, *(oldest - t for t in durations.values())})
    tubular = 0.0
    for start, end in zip(onsets, onsets[1:]):
        dt = end - start
        ages = {k: start - (oldest - t) for k, t in durations.items()
                if oldest - t <= start}
        active = {k: mechanisms[k] for k in ages}
        settings = {**baselines, **_clocks(ages)}
        snapshot = previous.evaluate_general(active, settings).values
        # Current combined marrow targets are held over each onset interval.
        # Relative to the same person's healthy marrow output.
        target = min(1.2, max(0.04, 1 + snapshot["marrow_output"] - healthy["marrow_output"]))
        mass = _toward(mass, target, dt)
        mcv_target = (healthy["baseline_mcv"] - 20 * (1 - snapshot["iron_stores"])
                      + 11 * snapshot["megaloblastic_drive"] - 2.5 * snapshot["inflammation_drive"])
        mchc_target = 338 - 32 * (1 - snapshot["iron_stores"]) + 6 * snapshot["megaloblastic_drive"]
        mcv = _toward(mcv, mcv_target, dt)
        mchc = _toward(mchc, mchc_target, dt)
        # Tubular injury develops over time. Remove its immediate graph effect
        # from clearance and integrate it as an independent state.
        no_tubules = {k: v for k, v in active.items() if k != "acute_tubular_injury"}
        renal = previous.evaluate_general(no_tubules, settings).values
        production = healthy["baseline_creatinine"] * healthy["baseline_clearance"] * (
            1 - 0.25 * renal["undernutrition_drive"])
        segment = RenalSegment(dt, renal["effective_clearance"], snapshot["tubular_drive"], production)
        creatinine, tubular = advance(creatinine, volume, tubular, segment, max_step=24)
    # A mechanism at age zero has an immediate effect on static observations.
    current = dict(mechanisms)
    if "acute_tubular_injury" in current:
        current["acute_tubular_injury"] *= tubular_at(0, 1, durations["acute_tubular_injury"])
        if current["acute_tubular_injury"] == 0:
            del current["acute_tubular_injury"]
    settings = {**baselines, **_clocks(durations)}
    settings.update(history_mass=mass, history_mcv=min(140, max(40, mcv)),
                    history_mchc=min(420, max(230, mchc)), history_creatinine=creatinine)
    variables = {**VARIABLES, **{k: replace(VARIABLES[k], baseline=v) for k, v in settings.items()}}
    return compose(current, variables, base.MECHANISMS, RULES)
