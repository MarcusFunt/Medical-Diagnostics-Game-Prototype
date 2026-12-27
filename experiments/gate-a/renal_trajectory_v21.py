"""Piecewise renal mass balance for fictional trajectories, in hours and litres.

The onset and recovery constants are engineering assumptions. They are not
validated injury kinetics. A segment can restore perfusion immediately while
tubular impairment resolves gradually. Volume is held constant.
"""
from dataclasses import dataclass
import math
from renal_kinetics_v20 import concentration

INJURY_TAU_H = 18.0
RECOVERY_TAU_H = 72.0


def _number(x, low, high):
    return type(x) in (int, float) and math.isfinite(x) and low <= x <= high


@dataclass(frozen=True)
class RenalSegment:
    hours: float
    clearance_without_tubules: float  # L/h, includes perfusion and chronic loss
    tubular_target: float           # fraction, 0 to 1
    production: float               # umol/h

    def __post_init__(self):
        if not (_number(self.hours, 0, 87600)
                and _number(self.clearance_without_tubules, 0, 20)
                and _number(self.tubular_target, 0, 1)
                and _number(self.production, 0, 100000)):
            raise ValueError("invalid renal segment")


def tubular_at(initial, target, hours):
    if not (_number(initial, 0, 1) and _number(target, 0, 1)
            and _number(hours, 0, 87600)):
        raise ValueError("invalid tubular trajectory")
    tau = INJURY_TAU_H if target > initial else RECOVERY_TAU_H
    return target + (initial - target) * math.exp(-hours / tau)


def advance(initial, volume, tubular, segment, max_step=1.0):
    """Midpoint clearance and exact constant-clearance mass balance per step."""
    if not (_number(initial, 0, 100000) and _number(volume, 0.01, 200)
            and _number(tubular, 0, 1) and isinstance(segment, RenalSegment)
            and _number(max_step, 0.01, 168)):
        raise ValueError("invalid renal state")
    elapsed = 0.0
    c, t = float(initial), float(tubular)
    while elapsed < segment.hours:
        # Larger steps after the tubular transient has settled.
        limit = 1.0 if elapsed < 72 else 6.0 if elapsed < 360 else max_step
        step = min(max_step, limit, segment.hours - elapsed)
        midpoint = tubular_at(t, segment.tubular_target, step / 2)
        clearance = segment.clearance_without_tubules * (1 - 0.68 * midpoint)
        c = concentration(c, segment.production, clearance, volume, step)
        t = tubular_at(t, segment.tubular_target, step)
        elapsed += step
    return c, t


def simulate(initial, volume, segments, max_step=1.0):
    c, tubular = initial, 0.0
    for segment in segments:
        c, tubular = advance(c, volume, tubular, segment, max_step)
    return c, tubular
