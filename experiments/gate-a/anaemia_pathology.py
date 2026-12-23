"""Illustrative chronic anaemia model built from reusable pathology components.

The coefficients define a bounded teaching model. They are not clinical
prediction equations. The underlying cause of inflammation is unspecified.
"""
from __future__ import annotations

from pathology_composition import Component, Effect, Rule, Variable, compose

IRON = "absolute_iron_deficiency"
INFLAMMATION = "chronic_inflammation"

VARIABLES = {
    "iron_stores": Variable("1", 0, 1, 1),
    "inflammation": Variable("1", 0, 1, 0),
    "available_iron": Variable("1", 0, 1),
    "marrow_drive": Variable("1", 0, 1),
}
COMPONENTS = {
    IRON: Component((Effect("iron_stores", "1", -1),)),
    INFLAMMATION: Component((Effect("inflammation", "1", 1),)),
}
RULES = (
    Rule("available_iron", ("iron_stores", "inflammation"), "1",
         lambda v: v["iron_stores"] * (1 - 0.65 * v["inflammation"])),
    Rule("marrow_drive", ("available_iron", "inflammation"), "1",
         lambda v: 1 - 0.50 * (1 - v["available_iron"]) - 0.16 * v["inflammation"]),
)


def profile(seed):
    """Three starter profiles, with reproducible severity variation."""
    variation = (seed // 3) % 5
    pattern = seed % 3
    return {**({IRON: round(0.84 + 0.03 * variation, 2)} if pattern in (0, 2) else {}),
            **({INFLAMMATION: round(0.68 + 0.05 * variation, 2)} if pattern in (1, 2) else {})}


def evaluate(selection):
    return compose(selection, VARIABLES, COMPONENTS, RULES)


def observations(selection, sex, variation):
    """Project the chronic equilibrium into a consistent set of measurements."""
    if sex not in ("female", "male") or type(variation) is not int or not 0 <= variation < 5:
        raise ValueError("invalid anaemia profile")
    v = evaluate(selection).values
    stores, inflammation, available, drive = (v[k] for k in (
        "iron_stores", "inflammation", "available_iron", "marrow_drive"))
    baseline_hb = (139 if sex == "female" else 146) + variation
    hb = round(baseline_hb - 85 * (1 - drive))
    mcv = round(89 + 0.7 * variation - 14 * (1 - stores) - 3 * inflammation, 1)
    red_cells = round(hb * 10 / (3.3 * mcv), 2)
    haematocrit = round(red_cells * mcv / 10, 1)
    iron = round(18 * available, 1)
    transferrin = round(2.7 + 0.8 * (1 - stores) - 0.55 * inflammation, 2)
    # Approximate conversion from transferrin g/L to binding capacity µmol/L.
    saturation = round(100 * iron / (25.1 * transferrin), 1)
    return {
        "haemoglobin": hb, "mcv": mcv, "red_cells": red_cells,
        "haematocrit": haematocrit, "mch": round(hb / red_cells, 1),
        "mchc": round(hb * 100 / haematocrit, 1),
        "ferritin": round(10 + 85 * stores + 70 * inflammation, 1),
        "serum_iron": iron, "transferrin": transferrin,
        "transferrin_saturation": saturation,
        "soluble_transferrin_receptor": round(1.3 + 2.0 * (1 - stores), 2),
        "crp": round(2 + 40 * inflammation, 1),
        "white_cells": round(6.5 + 1.5 * inflammation + 0.15 * variation, 1),
        "platelets": round(250 + 70 * (1 - stores) + 35 * inflammation + 3 * variation),
        "heart_rate": round(74 + (baseline_hb - hb) * 0.28 + 4 * inflammation + variation * 0.5),
        "iron_stores": "reduced" if stores < 0.5 else "adequate",
        "iron_availability": "reduced" if available < 0.8 else "adequate",
        "inflammation": "present" if inflammation > 0 else "absent",
        "pallor": "present" if hb < (120 if sex == "female" else 130) else "absent",
    }
