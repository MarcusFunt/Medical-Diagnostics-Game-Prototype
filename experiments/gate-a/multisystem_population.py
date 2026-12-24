"""Versioned combined chronic/acute physiology for fictional teaching.
No clinical calibration. The concentration model assumes fixed quantities
over the six-hour illustrative interval; it is not a physiological forecast.
"""
from __future__ import annotations

import hashlib
import anaemia_population
import anaemia_pathology as anaemia
import acute_pathology as acute
import metabolic_population as metabolic


def _matching_acute(seed, sex, pattern):
    # Domain separate the latent acute draw from the chronic profile. Preserve
    # sex-specific creatinine baseline without creating a second demographic.
    digest = hashlib.sha256(f"adult-multisystem-v7:{seed}:acute".encode("ascii")).digest()
    base = int.from_bytes(digest[:8], "big") % (2**29)
    for offset in range(128):
        candidate = metabolic.profile(3 * (base + offset) + pattern)
        if candidate["sex"] == sex:
            return candidate
    raise ValueError("no matching acute teaching phenotype")


def profile(seed):
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("invalid multisystem seed")
    demographic = anaemia_population.demographics(seed)
    chronic = anaemia_population.profile(seed, demographic["sex"])
    acute_profile = _matching_acute(seed, demographic["sex"], 0 if seed % 6 < 3 else 1)
    return {**demographic, "variation": acute_profile["variation"],
            "pathologies": {**chronic["pathologies"], **acute_profile["pathologies"]},
            "phenotype": {"chronic": chronic["phenotype"], "acute": acute_profile["phenotype"]}}


def pinned_equal(actual, expected):
    """Exact nested value and type equality; bool is not interchangeable with int."""
    if type(actual) is not type(expected):
        return False
    if isinstance(expected, dict):
        return actual.keys() == expected.keys() and all(
            pinned_equal(actual[key], value) for key, value in expected.items())
    return actual == expected


def observations(model, time_ms, normal):
    chronic_selection = {k: v for k, v in model["pathologies"].items()
                         if k in (anaemia.IRON, anaemia.INFLAMMATION)}
    acute_selection = {k: v for k, v in model["pathologies"].items()
                       if k in (acute.VOLUME, acute.GLUCOSE)}
    chronic = anaemia_population.observations(chronic_selection, model["phenotype"]["chronic"], model["sex"])
    acute_profile = {"pathologies": acute_selection, "phenotype": model["phenotype"]["acute"]}
    composition, acute_values = metabolic.trajectory(acute_profile, time_ms)
    deficit = composition.values["fluid_deficit"]

    # Chronic marrow state supplies baseline RBCs and Hb. One acute plasma
    # volume projection changes their concentration, not RBC/Hb production.
    concentration = metabolic.concentrations({**normal, **chronic}, deficit)
    plasma_factor = 1 / (1 - metabolic.PLASMA_FRACTION_LOSS * deficit)
    # Fixed mass approximation for these serum analytes during this brief
    # modeled interval. Actual binding, distribution and inflammation kinetics
    # are not modeled; no clinical correction factor is implied.
    serum = {name: round(chronic[name] * plasma_factor, decimals) for name, decimals in
             (("ferritin", 1), ("serum_iron", 1), ("transferrin", 2),
              ("soluble_transferrin_receptor", 2), ("crp", 1))}
    serum["transferrin_saturation"] = round(100 * serum["serum_iron"] / (25.1 * serum["transferrin"]), 1)
    concentration["pallor"] = ("present" if concentration["haemoglobin"] <
                                (120 if model["sex"] == "female" else 130) else "absent")
    # Use chronic compensation as the sole starting pulse (not the otherwise
    # independent acute sample's normal pulse), then exactly one deficit term.
    acute_values["heart_rate"] = round(chronic["heart_rate"] + composition.values["pulse_delta"])
    return {**chronic, **acute_values, **concentration, **serum}
