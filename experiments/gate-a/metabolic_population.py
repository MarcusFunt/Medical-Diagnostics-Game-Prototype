"""Seeded adult-metabolic-v6 teaching profiles and bounded trajectories.

No clinical calibration is claimed. Time is a six-hour illustrative
exposure interval rather than a prediction of untreated disease kinetics.
"""
from __future__ import annotations

import hashlib
import acute_pathology as mechanism

HORIZON_MS = 21600000
PLASMA_FRACTION_LOSS = .16


def _draw(seed, name, minimum, maximum):
    fraction = int.from_bytes(hashlib.sha256(
        f"adult-metabolic-v6:{seed}:{name}".encode("ascii")).digest()[:8], "big") / 2**64
    return round(minimum + (maximum - minimum) * fraction, 6)


def profile(seed):
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("invalid metabolic seed")
    draw = lambda name, low, high: _draw(seed, name, low, high)
    sex = "female" if draw("sex", 0, 1) < .5 else "male"
    age = int(draw("age", 30, 68.999999))
    pattern = seed % 3
    selection = {}
    if pattern in (0, 2):
        selection[mechanism.VOLUME] = draw("intake_deficit", .55, .86)
    if pattern in (1, 2):
        selection[mechanism.GLUCOSE] = draw("glycaemic_drive", .50, .96)
    phenotype = {
        "heart_rate": draw("baseline_pulse", 65, 85),
        "systolic_pressure": draw("baseline_systolic", 110, 136),
        "diastolic_pressure": draw("baseline_diastolic", 65, 84),
        "creatinine": draw("baseline_creatinine", 55 if sex == "female" else 70, 83 if sex == "female" else 95),
        "urea_nitrogen": draw("baseline_urea", 10, 16),
        "urea_response": draw("urea_response", 12, 38),
        "glucose": draw("baseline_glucose", 4.5, 6.2),
        "urine_specific_gravity": draw("baseline_sg", 1.008, 1.016),
    }
    return {"sex": sex, "age": age, "variation": int(draw("variation", 0, 4.999999)),
            "pathologies": selection, "phenotype": phenotype}


def trajectory(profile, time_ms):
    if type(time_ms) is not int or not 0 <= time_ms <= 2**31 - 1:
        raise ValueError("invalid metabolic trajectory time")
    progress = min(time_ms, HORIZON_MS) / HORIZON_MS
    selection = dict(profile["pathologies"])
    if mechanism.VOLUME in selection:
        selection[mechanism.VOLUME] = min(1.0, selection[mechanism.VOLUME] + .14 * progress)
    # Glycaemic drive is held constant. Its secondary loss develops with exposure.
    exposure = .60 + .40 * progress
    baseline = profile["phenotype"]
    composition = mechanism.evaluate(selection, baseline_glucose=baseline["glucose"],
                                     osmotic_exposure=exposure, urea_response=baseline["urea_response"])
    observed = mechanism.observations(selection, baseline, osmotic_exposure=exposure,
                                     urea_response=baseline["urea_response"])
    return composition, observed


def concentrations(baseline, deficit):
    """Illustrative plasma-volume shift at fixed red cell amount and MCV.

    Different blood and plasma concentrations use their own compartment
    denominators. The normalized deficit is NOT a measured plasma volume.
    """
    if type(deficit) not in (int, float) or not 0 <= deficit <= 1:
        raise ValueError("invalid concentration deficit")
    p = PLASMA_FRACTION_LOSS * deficit
    mcv = baseline["mcv"]
    hct0 = baseline["red_cells"] * mcv / 1000
    if not 0 < hct0 < 1:
        raise ValueError("invalid baseline red-cell fraction")
    blood_factor = 1 / (hct0 + (1 - hct0) * (1 - p))
    plasma_factor = 1 / (1 - p)
    hb = round(baseline["haemoglobin"] * blood_factor)
    cells = round(baseline["red_cells"] * blood_factor, 2)
    hct = round(cells * mcv / 10, 1)
    return {
        "haemoglobin": hb, "red_cells": cells, "mcv": mcv,
        "haematocrit": hct, "mch": round(hb / cells, 1),
        "mchc": round(hb * 100 / hct, 1),
        "white_cells": round(baseline["white_cells"] * blood_factor, 1),
        "platelets": round(baseline["platelets"] * blood_factor),
        "albumin": round(baseline["albumin"] * plasma_factor, 1),
        "total_protein": round(baseline["total_protein"] * plasma_factor, 1),
    }
