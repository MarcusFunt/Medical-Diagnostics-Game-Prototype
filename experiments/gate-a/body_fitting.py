"""Fit a partial case kernel onto whole-body mechanisms.

A kernel taken from a published case report states measured values, not
mechanism severities: sodium 118 mmol/L, a diagnosis, and a list of what the
report never mentions. This module searches for the mechanism severities and
individual set-points that reproduce the stated values, so the rest of the
patient can be derived instead of invented.

The search is deterministic: a fixed grid, refined a fixed number of times, in
a fixed mechanism order. The same kernel always yields the same patient.

It reports what it could not match. A kernel the body cannot reproduce is a
fact about the model's coverage, and it is returned rather than hidden behind
a value that merely looks plausible.

Bounded fictional teaching model. Fitting a published case's numbers does not
make the resulting patient a clinical reconstruction of that case, and nothing
here is clinically validated.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import math
from types import MappingProxyType
from typing import Mapping

import body_model as body

FITTING = "whole-body-fit/1"

# A target whose value is mostly an individual characteristic can be matched by
# moving that person's own set-point instead of inventing disease. The model
# only does this inside the set-point's declared healthy range.
SETPOINT_FOR = MappingProxyType({
    "haemoglobin": "baseline_haemoglobin",
    "mcv": "baseline_mcv",
    "red_cell_distribution_width": "baseline_cell_width",
    "ferritin": "baseline_ferritin",
    "transferrin": "baseline_transferrin",
    "serum_iron": "baseline_serum_iron",
    "reticulocyte_fraction": "marrow_turnover",
    "white_cells": "baseline_white_cells",
    "platelets": "baseline_platelets",
    "sodium": "baseline_sodium",
    "potassium": "baseline_potassium",
    "bicarbonate": "baseline_bicarbonate",
    "glucose": "baseline_glucose",
    "creatinine": "baseline_creatinine",
    "urea_nitrogen": "baseline_urea_nitrogen",
    "albumin": "baseline_albumin",
    "calcium": "baseline_calcium",
    "phosphate": "baseline_phosphate",
    "magnesium": "baseline_magnesium",
    "alanine_aminotransferase": "baseline_alanine_aminotransferase",
    "alkaline_phosphatase": "baseline_alkaline_phosphatase",
    "gamma_glutamyl_transferase": "baseline_gamma_glutamyl_transferase",
    "total_bilirubin": "baseline_bilirubin",
    "thyrotropin": "baseline_thyrotropin",
    "free_thyroxine": "baseline_free_thyroxine",
    "cortisol": "baseline_cortisol",
    "corticotropin": "baseline_corticotropin",
    "aldosterone": "baseline_aldosterone",
    "natriuretic_peptide": "baseline_natriuretic_peptide",
    "heart_rate": "baseline_heart_rate",
    "systolic_pressure": "baseline_systolic",
    "diastolic_pressure": "baseline_diastolic",
    "respiratory_rate": "baseline_respiratory_rate",
    "temperature": "baseline_temperature",
    "urine_output": "baseline_urine_output",
    "urine_osmolality": "concentrating_reserve",
})

# How closely a value has to be reproduced to count as matched. Laboratory
# measurement of the same sample varies by a few per cent, so demanding more
# than this would be fitting noise.
DEFAULT_TOLERANCE = 0.06
_ABSOLUTE_TOLERANCE = MappingProxyType({
    "arterial_ph": 0.03,
    "sodium": 1.5,
    "potassium": 0.15,
    "chloride": 2.0,
    "bicarbonate": 1.0,
    "anion_gap": 1.5,
    "temperature": 0.2,
    "arterial_saturation": 1.5,
    # Pulse oximetry is accurate to about two points.
    "pulse_oximetry": 2.0,
    "mcv": 1.5,
    "glucose": 0.5,
})


def _finite(value):
    return type(value) in (int, float) and math.isfinite(value)


# A diagnosis the kernel asserts has to stay switched on. Below this the
# mechanism is not meaningfully acting, and the hidden diagnosis would not be
# derivable from the patient the fit produced.
ACTIVE_SEVERITY = 0.05


@dataclass(frozen=True)
class FitResult:
    mechanisms: Mapping[str, float]
    baselines: Mapping[str, float]
    values: Mapping[str, float]
    residuals: Mapping[str, float]
    unmatched: tuple[str, ...]
    iterations: int = 0
    inactive: tuple[str, ...] = ()

    @property
    def matched(self):
        """Matched means the values fit and the asserted diagnosis is present."""
        return not self.unmatched and not self.inactive


def tolerance_for(target):
    return _ABSOLUTE_TOLERANCE.get(target)


def _error(target, wanted, got):
    """Normalised distance from the wanted value, 1.0 being one tolerance."""
    absolute = _ABSOLUTE_TOLERANCE.get(target)
    if absolute is not None:
        return abs(got - wanted) / absolute
    scale = max(abs(wanted), 1e-6) * DEFAULT_TOLERANCE
    return abs(got - wanted) / scale


PARSIMONY = 0.02


def _cost(values, targets, severities=()):
    """Squared tolerance-normalised error, with a small penalty on severity.

    The penalty keeps the fit parsimonious: where a mechanism barely improves
    the match, the patient is left well rather than given a disease.
    """
    return (math.fsum(_error(name, wanted, values[name]) ** 2
                      for name, wanted in sorted(targets.items()))
            + PARSIMONY * math.fsum(sorted(severities)))


def _evaluate(mechanisms, baselines):
    selection = {name: severity for name, severity in mechanisms.items() if severity > 0}
    return body.evaluate(selection, baselines).values


def _mechanism_can_explain(target, wanted, limits, baselines):
    """Whether any candidate mechanism moves this target more than a tolerance."""
    resting = _evaluate({}, baselines)[target]
    if _error(target, wanted, resting) <= 1:
        return False
    for name, limit in sorted(limits.items()):
        moved = _evaluate({name: limit}, baselines)[target]
        if _error(target, resting, moved) > 1:
            return True
    return False


def _solve_setpoint(severities, adjusted, target, wanted, steps=28, limits=None):
    """Move one set-point to its best value for this target; return the error.

    `limits` carries the caller's own bounds for that set-point, which are
    narrower than the model's whenever the source states something about it.
    Ignoring them let the fit answer with a patient the caller had excluded.
    """
    setpoint = SETPOINT_FOR[target]
    spec = body.BASELINES[setpoint]
    low, high = (limits or {}).get(setpoint, (spec.minimum, spec.maximum))
    for _ in range(steps):
        middle = (low + high) / 2
        adjusted[setpoint] = middle
        if _evaluate(severities, adjusted)[target] < wanted:
            low = middle
        else:
            high = middle
    best, error = (low + high) / 2, None
    for candidate in (low, high, (low + high) / 2):
        adjusted[setpoint] = candidate
        probe = _error(target, wanted, _evaluate(severities, adjusted)[target])
        if error is None or probe < error:
            best, error = candidate, probe
    adjusted[setpoint] = best
    return error


def fit(targets, candidates, baselines=None, *, required=(), adjustable=(),
        rounds=6, grid=9, cycles=3):
    """Search for the patient that reproduces `targets`.

    `targets` maps an observable name to the value the kernel states.
    `candidates` is the mechanisms the diagnosis allows, either as a sequence
    of names or as a mapping from name to an upper bound on severity.
    `baselines` fixes individual set-points that are already known, such as a
    reported weight; the fit leaves those alone.
    `required` names mechanisms the asserted diagnosis depends on. They are
    held above a floor so the diagnosis stays switched on, and any that the fit
    could not keep active is reported.
    `adjustable` names set-points the source does not state and the fit may
    search alongside severity, `elapsed_hours` above all: how long the
    mechanisms have been acting at their current severity decides how far their
    consequences have developed, and a case report very often does not say. It
    may be a mapping from name to (low, high) where the source constrains one
    without stating it, such as a history that makes a deficit chronic even
    though no date is given. Searching a duration without such a bound lets the
    fit explain an abnormal value by making the illness recent, which can
    contradict the history, so bound it where the history says anything at all.
    """
    if (not isinstance(targets, Mapping) or not targets
            or any(name not in body.DERIVED or not _finite(value)
                   for name, value in targets.items())):
        raise ValueError("invalid fit targets")
    if isinstance(candidates, Mapping):
        limits = dict(candidates)
    else:
        limits = {name: 1.0 for name in candidates}
    if (not limits or any(name not in body.MECHANISMS or not _finite(limit) or not 0 < limit <= 1
                          for name, limit in limits.items())):
        raise ValueError("invalid fit candidates")
    if any(name not in limits for name in required):
        raise ValueError("a required mechanism is not a candidate")
    fixed = dict(baselines or {})
    unknown = (set(fixed) | set(adjustable)) - body.BASELINE_KEYS
    if unknown:
        raise ValueError("unknown baseline: " + ", ".join(sorted(unknown)))
    searched = tuple(sorted(set(adjustable)))
    searched_bounds = {}
    for name in searched:
        fixed.pop(name, None)
        spec = body.BASELINES[name]
        low, high = spec.minimum, spec.maximum
        if isinstance(adjustable, Mapping) and adjustable[name] is not None:
            low, high = adjustable[name]
            if (not _finite(low) or not _finite(high) or low > high
                    or low < spec.minimum or high > spec.maximum):
                raise ValueError("invalid adjustable bounds: " + name)
        searched_bounds[name] = (low, high)

    order = tuple(sorted(limits)) + searched
    severities = {name: (ACTIVE_SEVERITY if name in required else 0.0)
                  for name in order if name in limits}
    adjusted = dict(fixed)
    iterations = 0

    for name in searched:
        low, high = searched_bounds[name]
        adjusted[name] = min(high, max(low, adjusted.get(name, body.BASELINES[name].baseline)))

    # A value a healthy person could have is a person, not a disease. Before
    # any mechanism is considered, see whether one of this patient's own
    # set-points accounts for the value completely, and keep it only if so.
    #
    # This never pre-empts the diagnosis. Where a candidate mechanism can move
    # the value materially, the illness is given the chance to explain it, and
    # the set-point only absorbs what is left over in stage two. Otherwise an
    # iron deficiency anaemia would be fitted as a person with small red cells.
    for target in sorted(targets):
        if SETPOINT_FOR.get(target) in (None, *fixed):
            continue
        if _mechanism_can_explain(target, targets[target], limits, adjusted):
            continue
        restore = adjusted.get(SETPOINT_FOR[target])
        iterations += 31
        if _solve_setpoint(severities, adjusted, target, targets[target],
                           limits=searched_bounds) > 1:
            if restore is None:
                adjusted.pop(SETPOINT_FOR[target], None)
            else:
                adjusted[SETPOINT_FOR[target]] = restore
    best = _cost(_evaluate(severities, adjusted), targets, severities.values())

    # Stage one: coordinate descent over mechanism severity. Each mechanism is
    # scanned on a grid, then the grid is narrowed around the best point.
    # Stage two then absorbs the remainder into set-points, and the pair is
    # repeated: until a set-point has taken up what it can, a target it will
    # absorb would otherwise pull the mechanisms away from the true answer.
    bounds = {name: (ACTIVE_SEVERITY if name in required else 0.0, limits[name])
              for name in limits}
    del best
    bounds.update(searched_bounds)
    def read(name):
        return severities[name] if name in limits else adjusted[name]

    def write(name, value):
        if name in limits:
            severities[name] = value
        else:
            adjusted[name] = value

    for cycle in range(cycles):
      span = dict(bounds)
      best = _cost(_evaluate(severities, adjusted), targets, severities.values())
      for _ in range(rounds):
        improved = False
        for name in order:
            low, high = span[name]
            floor, ceiling = bounds[name]
            current = read(name)
            step = (high - low) / (grid - 1)
            for index in range(grid):
                trial = low + index * step
                if trial == current:
                    continue
                write(name, trial)
                iterations += 1
                cost = _cost(_evaluate(severities, adjusted), targets, severities.values())
                if cost < best - 1e-12:
                    best, current, improved = cost, trial, True
            write(name, current)
            width = max(step, (ceiling - floor) / 64)
            span[name] = (max(floor, current - width), min(ceiling, current + width))
        if not improved:
            break

      # Stage two: move the patient's own set-points, within their healthy
      # range, to absorb what the disease could not explain.
      values = _evaluate(severities, adjusted)
      for target in sorted(targets):
        setpoint = SETPOINT_FOR.get(target)
        if setpoint is None or setpoint in fixed or setpoint in searched:
            continue
        wanted = targets[target]
        if _error(target, wanted, values[target]) <= 1:
            continue
        iterations += 31
        _solve_setpoint(severities, adjusted, target, wanted, limits=searched_bounds)
        values = _evaluate(severities, adjusted)

    values = _evaluate(severities, adjusted)
    residuals = {name: round(values[name] - wanted, 6) for name, wanted in targets.items()}
    unmatched = tuple(sorted(name for name, wanted in targets.items()
                             if _error(name, wanted, values[name]) > 1))
    inactive = tuple(sorted(name for name in required
                            if severities.get(name, 0.0) < ACTIVE_SEVERITY))
    return FitResult(MappingProxyType({n: round(s, 4) for n, s in sorted(severities.items()) if s > 0}),
                     MappingProxyType({k: round(v, 6) for k, v in sorted(adjusted.items())}),
                     MappingProxyType(dict(values)),
                     MappingProxyType(residuals), unmatched, iterations, inactive)
