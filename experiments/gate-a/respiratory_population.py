"""Pinned varied respiratory profiles for the next fictional case family.

Selection and coefficients are pedagogical, not population probability estimates.
A bounded six-hour untreated illustrative course is not a forecast of disease.
"""
from __future__ import annotations

import hashlib
import respiratory_pathology as mechanism

HORIZON_MS = 21600000


def _draw(seed, attempt, key, low, high):
    material = f"adult-respiratory-v8:{seed}:{attempt}:{key}".encode("ascii")
    fraction = int.from_bytes(hashlib.sha256(material).digest()[:8], "big") / 2**64
    return round(low + (high - low) * fraction, 6)


def profile(seed):
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("invalid respiratory seed")
    demographic = {"age": int(_draw(seed, 0, "age", 30, 68.999999)),
                   "sex": "female" if _draw(seed, 0, "sex", 0, 1) < .5 else "male",
                   "variation": int(_draw(seed, 0, "variation", 0, 4.999999))}
    pattern = seed % 3
    for attempt in range(128):
        draw = lambda key, low, high: _draw(seed, attempt, key, low, high)
        selection = {}
        if pattern in (0, 2):
            selection[mechanism.INFECTION] = draw("infection", .28, .85)
        if pattern in (1, 2):
            selection[mechanism.OBSTRUCTION] = draw("obstruction", .26, .86)
        infectious = selection.get(mechanism.INFECTION, 0)
        obstructive = selection.get(mechanism.OBSTRUCTION, 0)
        baseline = {
            "baseline_pco2": draw("pco2", 37, 43),
            "baseline_gradient": draw("gradient", 6, 13),
            "baseline_bicarbonate": draw("bicarbonate", 23, 25),
            "baseline_respiratory_rate": draw("rr", 14, 19),
            "baseline_heart_rate": draw("pulse", 63, 85),
            "mismatch_gain": draw("mismatch", .55, 1.15),
            "drive_gain": draw("drive", .55, 1.15),
            "reserve": draw("reserve", .65, 1.35),
        }
        phenotype = {
            "gas_baseline": baseline,
            "infection_progression": draw("infection_progression", .03, .12),
            "obstruction_progression": draw("obstruction_progression", -.04, .10),
            "baseline_temperature": draw("temperature", 36.5, 37.1),
            "temperature_response": draw("temperature_response", .60, 1.7),
            "baseline_crp": draw("crp", .4, 8),
            "crp_response": draw("crp_response", 2, 90),
            "baseline_white_cells": draw("white_cells", 4.5, 9.5),
            "white_cell_response": draw("white_cell_response", .8, 5.5),
            "obstruction_white_cell_response": draw("obstruction_white_cell_response", .3, 2),
            "prior_wheeze": draw("prior_wheeze", 0, 1) < (.75 if obstructive else .13),
            "current_wheeze": draw("current_wheeze", 0, 1) < (.68 + .18 * obstructive if obstructive else .18 + .15 * infectious),
            "reported_fever": draw("reported_fever", 0, 1) < (.2 + .65 * infectious if infectious else .1),
            "productive": draw("productive", 0, 1) < (.55 + .15 * infectious if infectious else .2),
            "pleuritic": draw("pleuritic", 0, 1) < (.30 + .35 * infectious if infectious else .13),
            # Separate examination and radiograph, not perfect proxies for
            # latent cause. The bounded asthma-only branch has no opacity.
            "focal_exam": bool(infectious) and draw("focal_exam", 0, 1) < .65 + .2 * infectious,
            "radiographic_opacity": bool(infectious) and draw("radiograph", 0, 1) < .76 + .16 * infectious,
            "onset_days": int(draw("onset_days", 2, 6.999999)),
        }
        candidate = {**demographic, "pathologies": selection, "phenotype": phenotype}
        # Explicit margin inside the intended non-extreme fictional slice;
        # no post-hoc clamping of gas values. Rejected draw is reproducible.
        checks = [trajectory(candidate, time_ms) for time_ms in (0, HORIZON_MS // 2, HORIZON_MS)]
        if all(s["arterial_po2"] >= 64 and 7.32 <= s["arterial_ph"] <= 7.53
               and s["arterial_pco2"] <= 49 for s in checks):
            return candidate
    raise ValueError("no valid respiratory teaching phenotype")


def trajectory(model, time_ms):
    if type(time_ms) is not int or not 0 <= time_ms <= 2**31 - 1:
        raise ValueError("invalid respiratory trajectory time")
    progress = min(time_ms, HORIZON_MS) / HORIZON_MS
    phenotype = model["phenotype"]
    selection = dict(model["pathologies"])
    if mechanism.INFECTION in selection:
        selection[mechanism.INFECTION] += progress * phenotype["infection_progression"]
    if mechanism.OBSTRUCTION in selection:
        selection[mechanism.OBSTRUCTION] += progress * phenotype["obstruction_progression"]
    values = mechanism.observations(selection, phenotype["gas_baseline"])
    infectious = selection.get(mechanism.INFECTION, 0)
    obstructive = selection.get(mechanism.OBSTRUCTION, 0)
    values.update({
        "temperature": round(phenotype["baseline_temperature"] + infectious * phenotype["temperature_response"], 1),
        "crp": round(phenotype["baseline_crp"] + infectious * phenotype["crp_response"], 1),
        "white_cells": round(phenotype["baseline_white_cells"] + infectious * phenotype["white_cell_response"]
                             + obstructive * phenotype["obstruction_white_cell_response"], 1),
        "inflammation": "present" if infectious else "absent",
        "focal_lung_finding": "right_base" if phenotype["focal_exam"] else "none",
        "radiographic_opacity": "present" if phenotype["radiographic_opacity"] else "absent",
        "airway_wheeze": "present" if phenotype["current_wheeze"] else "absent",
    })
    return values


def symptom_report(model):
    p = model["phenotype"]
    return {
        "cough": "I've had a cough for a few days.",
        "sputum": "I cough up a little yellowish phlegm." if p["productive"] else "It's mostly a dry cough.",
        "fever": "I've felt feverish and shivery." if p["reported_fever"] else "I haven't felt feverish.",
        "chest_pain": "It sometimes hurts on one side when I take a deep breath." if p["pleuritic"]
                      else "I haven't noticed pain on breathing.",
        "breath": ("I've been short of breath and I can hear a wheezing sound in my chest." if p["current_wheeze"]
                   else "I'm more breathless than usual, without a whistling sound that I've noticed."),
        "history": ("I've had spells of wheezing and chest tightness before this illness. I haven't been told what caused them."
                    if p["prior_wheeze"] else "I haven't had spells like this before."),
        "presenting": "I've been short of breath and coughing, and it has been interfering with my usual activities.",
        "onset": f"It got worse over the last {p['onset_days']} days.",
        "fatigue": "I've been more tired since this started.",
    }
