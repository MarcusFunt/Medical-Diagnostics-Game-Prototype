"""Bounded two-phase filtration adaptation for reference comparisons.

This is a fictional aggregate model of adaptation after a step in filtration.
It is not a model of acute tubular injury or a patient-level prediction.
"""
from dataclasses import dataclass
import math

from renal_kinetics_v20 import concentration


@dataclass(frozen=True)
class FiltrationAdaptation:
    initial_fraction: float
    final_fraction: float
    fast_share: float
    fast_tau_h: float
    slow_tau_h: float

    def __post_init__(self):
        values = (self.initial_fraction, self.final_fraction, self.fast_share,
                  self.fast_tau_h, self.slow_tau_h)
        if (any(type(x) not in (int, float) or not math.isfinite(x) for x in values)
                or not 0 <= self.initial_fraction <= self.final_fraction <= 1
                or not 0 <= self.fast_share <= 1
                or not 0 < self.fast_tau_h <= self.slow_tau_h):
            raise ValueError("invalid filtration adaptation")

    def fraction(self, hours):
        if type(hours) not in (int, float) or not math.isfinite(hours) or not 0 <= hours <= 87600:
            raise ValueError("invalid adaptation time")
        change = self.final_fraction - self.initial_fraction
        return (self.initial_fraction + change * self.fast_share * -math.expm1(-hours / self.fast_tau_h)
                + change * (1 - self.fast_share) * -math.expm1(-hours / self.slow_tau_h))

    def concentrations(self, times, initial, production, baseline_clearance, volume, step_h=3):
        """Integrate creatinine amount at ordered times with midpoint clearance."""
        if (not isinstance(times, (list, tuple))
                or any(type(t) not in (int, float) or not math.isfinite(t) or not 0 <= t <= 87600 for t in times)
                or list(times) != sorted(times)
                or type(step_h) not in (int, float) or not math.isfinite(step_h) or not 0 < step_h <= 24
                or type(baseline_clearance) not in (int, float) or not math.isfinite(baseline_clearance)
                or not 0 < baseline_clearance <= 20):
            raise ValueError("invalid adaptation integration")
        t, c, result = 0.0, initial, []
        for when in times:
            while t < when:
                dt = min(step_h if t < 168 else 24, when - t)
                clearance = baseline_clearance * self.fraction(t + dt / 2)
                c = concentration(c, production, clearance, volume, dt)
                t += dt
            result.append(c)
        return result
