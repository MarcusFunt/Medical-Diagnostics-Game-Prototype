"""Version 5: deterministic, heterogeneous fictional anaemia physiology.

The bounded parameter ranges are pedagogical stress cases, not estimates of
the prevalence or joint distribution of patient observations. The underlying
iron and inflammation interaction is shared with the pinned v4 mechanism.
"""
from __future__ import annotations

import hashlib

import anaemia_pathology as mechanism


def _draw(seed, attempt, name, minimum, maximum):
    # Domain-separated draws avoid correlation from a shared severity index
    # and are stable across interpreter versions and request order.
    material = f"adult-pathology-v5:{seed}:{attempt}:{name}".encode("ascii")
    fraction = int.from_bytes(hashlib.sha256(material).digest()[:8], "big") / 2**64
    return round(minimum + (maximum - minimum) * fraction, 6)


def demographics(seed):
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("invalid varied demographic seed")
    return {"age": int(_draw(seed, 0, "age", 30, 68.999999)),
            "sex": "female" if _draw(seed, 0, "sex", 0, 1) < .5 else "male"}


def observations(selection, phenotype, sex):
    v = mechanism.evaluate(selection).values
    stores, inflammation, available, drive = (v[key] for key in
                                              ("iron_stores", "inflammation", "available_iron", "marrow_drive"))
    depleted = 1 - stores
    hb = round(phenotype["baseline_hb"] - 85 * (1 - drive))
    mcv = round(phenotype["baseline_mcv"] - 14 * depleted - 3 * inflammation, 1)
    red_cells = round(hb * 1000 / (phenotype["baseline_mchc"] * mcv), 2)
    haematocrit = round(red_cells * mcv / 10, 1)
    serum_iron = round(phenotype["baseline_iron"] * available, 1)
    transferrin = round(phenotype["baseline_transferrin"] + .80 * depleted - .55 * inflammation, 2)
    saturation = round(100 * serum_iron / (25.1 * transferrin), 1)
    # This receptor depends on both iron demand and available marrow drive;
    # neither its baseline nor the ferritin response is fixed across profiles.
    stfr = round(phenotype["baseline_stfr"] + 2.2 * depleted * drive, 2)
    return {
        "haemoglobin": hb, "mcv": mcv, "red_cells": red_cells,
        "haematocrit": haematocrit, "mch": round(hb / red_cells, 1),
        "mchc": round(hb * 100 / haematocrit, 1),
        "ferritin": round(7 + phenotype["ferritin_store_scale"] * stores
                          + phenotype["ferritin_inflammation_scale"] * inflammation, 1),
        "serum_iron": serum_iron, "transferrin": transferrin,
        "transferrin_saturation": saturation, "soluble_transferrin_receptor": stfr,
        "crp": round(phenotype["baseline_crp"] + phenotype["crp_response"] * inflammation, 1),
        "white_cells": round(phenotype["baseline_white_cells"] + 1.5 * inflammation, 1),
        "platelets": round(phenotype["baseline_platelets"] + 70 * depleted + 35 * inflammation),
        "heart_rate": round(phenotype["baseline_pulse"] + (phenotype["baseline_hb"] - hb) * .28
                            + 4 * inflammation),
        "iron_stores": "reduced" if stores < .5 else "adequate",
        "iron_availability": "reduced" if available < .8 else "adequate",
        "inflammation": "present" if inflammation > 0 else "absent",
        "pallor": "present" if hb < (120 if sex == "female" else 130) else "absent",
    }


def profile(seed, sex):
    """Choose one stable phenotype from the explicitly anaemic teaching slice.

    Selection uses independent draws with bounded rejection rather than
    clamping haemoglobin or changing a diagnosis after generation. This does
    not represent random sampling from a clinical population.
    """
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1 or sex not in ("female", "male"):
        raise ValueError("invalid varied anaemia seed or sex")
    pattern = seed % 3
    age = demographics(seed)["age"]
    for attempt in range(128):
        draw = lambda name, low, high: _draw(seed, attempt, name, low, high)
        selection = {}
        if pattern in (0, 2):
            selection[mechanism.IRON] = draw("iron_severity", .52, .97)
        if pattern in (1, 2):
            selection[mechanism.INFLAMMATION] = draw("inflammation_severity", .45, .96)
        low_hb, high_hb = (127, 151) if sex == "female" else (137, 161)
        phenotype = {
            "baseline_hb": draw("hb", low_hb, high_hb),
            "baseline_mcv": draw("mcv", 83, 96),
            "baseline_mchc": draw("mchc", 325, 355),
            "baseline_iron": draw("iron", 11, 25),
            "baseline_transferrin": draw("transferrin", 2.2, 3.3),
            "ferritin_store_scale": draw("ferritin_stores", 70, 130),
            "ferritin_inflammation_scale": draw("ferritin_response", 40, 120),
            "baseline_stfr": draw("stfr", .8, 2.6),
            "baseline_crp": draw("crp", .6, 6.2),
            "crp_response": draw("crp_response", 3, 50),
            "baseline_white_cells": draw("white_cells", 4.8, 8.5),
            "baseline_platelets": draw("platelets", 200, 320),
            "baseline_pulse": draw("pulse", 63, 85),
            "joint_history": draw("joint_history", 0, 1) < (.62 if mechanism.INFLAMMATION in selection else .17),
            "heavy_periods": (sex == "female" and age < 50 and
                              draw("heavy_periods", 0, 1) < (.55 if mechanism.IRON in selection else .10)),
        }
        hb = observations(selection, phenotype, sex)["haemoglobin"]
        if 60 < hb < (120 if sex == "female" else 130):
            return {"pathologies": selection, "phenotype": phenotype}
    raise ValueError("no valid anaemic teaching phenotype for seed")
