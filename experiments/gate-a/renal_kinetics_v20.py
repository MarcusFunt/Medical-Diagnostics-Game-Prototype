"""Constant-volume creatinine mass balance for the v20 teaching graph.

Concentration is in umol/L, production in umol/h, clearance in L/h,
volume in L and time in h. Clearance is an assumed model input. It is not
an estimate of measured GFR or a clinical eGFR calculation.
"""
import math

from pathology_composition import Rule


def concentration(initial, production, clearance, volume, hours):
    values = (initial, production, clearance, volume, hours)
    if (any(type(x) not in (int, float) or not math.isfinite(x) or x < 0 for x in values)
            or volume <= 0):
        raise ValueError("invalid creatinine mass-balance inputs")
    if hours == 0:
        return initial
    if clearance == 0:
        result = initial + production * hours / volume
    else:
        fraction = -math.expm1(-clearance * hours / volume)
        result = initial + (production / clearance - initial) * fraction
    if not math.isfinite(result) or result < 0:
        raise ValueError("invalid creatinine mass-balance result")
    return result


def _creatinine(v):
    initial = v["steady_creatinine"]
    production = initial * v["chronic_clearance"] * (1 - 0.25 * v["undernutrition_drive"])
    # Total body water is a volume proxy. The old graph multiplied that
    # already water-based volume by 0.6 a second time.
    result = concentration(initial, production, v["effective_clearance"],
                           v["total_body_water"], v["acute_hours"])
    return min(1600, max(30, result))


CREATININE_RULE = Rule("creatinine", ("steady_creatinine", "chronic_clearance",
                      "effective_clearance", "total_body_water", "acute_hours",
                      "undernutrition_drive"), "umol/L", _creatinine)
