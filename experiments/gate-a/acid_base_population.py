"""Pinned fictional acid-base profiles for a bounded diagnostic teaching slice.

Latent independent pathways and an observable lactate contribution are
different concepts. Profile labels must not ask the learner to infer a
separate etiology that the generated observations do not establish.
"""
from __future__ import annotations

import hashlib
import acid_base_pathology as mechanism

HORIZON_MS = 21600000
# A model-specific observable contribution boundary, not a clinical criterion.
LACTATE_CONTRIBUTION_MARKER = 3.0


def _draw(seed, attempt, key, low, high):
    material = f"adult-acid-base-v9:{seed}:{attempt}:{key}".encode("ascii")
    fraction = int.from_bytes(hashlib.sha256(material).digest()[:8], "big") / 2**64
    return round(low + (high - low) * fraction, 6)


def profile(seed):
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1:
        raise ValueError("invalid acid-base seed")
    demographic = {"age": int(_draw(seed, 0, "age", 30, 68.999999)),
                   "sex": "female" if _draw(seed, 0, "sex", 0, 1) < .5 else "male",
                   "variation": int(_draw(seed, 0, "variation", 0, 4.999999))}
    pattern = seed % 3
    for attempt in range(128):
        draw = lambda key, low, high: _draw(seed, attempt, key, low, high)
        selection = {}
        if pattern in (0, 2):
            selection[mechanism.KETOTIC] = draw("ketotic", .60, .90)
        if pattern in (1, 2):
            selection[mechanism.LACTATE] = draw("lactate_drive", .67, .92)
        ketotic = mechanism.KETOTIC in selection
        baseline = {key: draw("baseline:"+key, mechanism.VARIABLES[key].minimum, mechanism.VARIABLES[key].maximum)
                    for key in sorted(mechanism.BASELINE_KEYS)}
        phenotype = {
            "baseline": baseline,
            "ketotic_progression": draw("ketotic_progression", .02, .09),
            "lactate_progression": draw("lactate_progression", .02, .06),
            "known_diabetes": draw("known_diabetes",0,1) < (.58 if ketotic else .20),
            "nauseated": draw("nauseated",0,1) < (.68 if ketotic else .46),
            "thirsty": draw("thirsty",0,1) < (.82 if ketotic else .25),
            "frequent_urine": draw("frequent_urine",0,1) < (.75 if ketotic else .12),
            "reduced_intake": draw("reduced_intake",0,1) < .48,
            "onset_days": int(draw("onset_days", 1, 4.999999)),
        }
        candidate = {**demographic, "pathologies": selection, "phenotype": phenotype}
        checks = [trajectory(candidate, time_ms) for time_ms in (0, HORIZON_MS//2, HORIZON_MS)]
        if not all(11.5 <= s["arterial_bicarbonate"] <= 19.8 and 7.22 <= s["arterial_ph"] <= 7.34
                   and s["arterial_pco2"] >= 18.5 for s in checks):
            continue
        if ketotic and not all(s["beta_hydroxybutyrate"] >= 3 and s["glucose"] >= 11 for s in checks):
            continue
        # The marker label is based on the visible level, not on whether
        # the separate lactate drive exists. Avoid crossing it during the
        # teaching interval so an earlier valid sample remains interpretable.
        contributes = checks[0]["lactate"] >= LACTATE_CONTRIBUTION_MARKER
        if any((s["lactate"] >= LACTATE_CONTRIBUTION_MARKER) != contributes for s in checks):
            continue
        if mechanism.LACTATE in selection and not contributes:
            continue
        return {**candidate, "lactate_component": contributes}
    raise ValueError("no valid acid-base teaching phenotype")


def trajectory(model, time_ms):
    if type(time_ms) is not int or not 0 <= time_ms <= 2**31 - 1:
        raise ValueError("invalid acid-base trajectory time")
    progress = min(time_ms, HORIZON_MS) / HORIZON_MS
    p = model["phenotype"]
    selection = dict(model["pathologies"])
    if mechanism.KETOTIC in selection:
        selection[mechanism.KETOTIC] += progress * p["ketotic_progression"]
    if mechanism.LACTATE in selection:
        selection[mechanism.LACTATE] += progress * p["lactate_progression"]
    return mechanism.observations(selection, p["baseline"])


def symptom_report(model):
    p = model["phenotype"]
    nausea = " I've felt nauseous." if p["nauseated"] else " I haven't felt sick to my stomach."
    duration = "the past day" if p["onset_days"] == 1 else f"the last {p['onset_days']} days"
    return {
        "presenting": "I've been very tired and I've noticed breathing harder than usual." + nausea,
        "onset": "It has got worse over " + duration + ".",
        "breath": "I've noticed breathing faster and harder, even when I sit still.",
        "fatigue": "I've been unusually tired since this started.",
        "history": ("I've been told I have diabetes, but I don't know which type." if p["known_diabetes"]
                    else "I haven't previously been told I have diabetes."),
        "thirst": "I've noticed being more thirsty than usual." if p["thirsty"] else "My thirst has been usual.",
        "urination": "I've been passing urine much more often." if p["frequent_urine"]
                     else "I haven't noticed a change in how often I pass urine.",
        "fluid_intake": ("I've had trouble keeping up with fluids since I felt unwell." if p["reduced_intake"]
                         else "I've been drinking my usual amount."),
        "diet": ("I haven't eaten as much as usual while feeling unwell." if p["reduced_intake"]
                 else "I have been eating as usual."),
    }
