"""Fictional whole-body case population: one patient, one body, no authored values.

A case is drawn from the diagnosis catalogue and turned into a `PatientSpec`.
Every number and every finding the player can reach is then derived from that
one body, so a symptom cannot contradict a blood test. Nothing here is a
prevalence claim and nothing here is a real patient.
"""
import hashlib

import body_model_v18 as body
import body_spec_v18 as spec
import whole_body_catalogue_v18 as catalogue
import whole_body_evidence_v18 as evidence

VERSION = "adult-whole-body-v18"
HORIZON_MS = 21600000
AGE_RANGE = (18, 90)
HOUR_MS = 3600000


def _draw(seed, key, low, high):
    digest = hashlib.sha256(f"{VERSION}:{seed}:{key}".encode("ascii")).digest()[:8]
    return round(low + (high - low) * int.from_bytes(digest, "big") / 2 ** 64, 6)


# What one well person differs from another by. Every untouched value used to
# come back as the model's own default, so a thyrotropin of exactly 1.8 appeared
# in 480 of 520 generated cases and a white-cell count of exactly 6.4 in all of
# them: a free clue that the thyroid and the marrow were not the answer. Each
# entry is (lowest, usual, highest) and is drawn per patient, by sex where sex
# changes the interval. Every interval sits inside the variable's own bounds,
# which the model enforces, and the draw is triangular, so a patient near the
# edge of a reference range is uncommon rather than one in three.
_SET_POINTS = {
    "baseline_haemoglobin": {"female": (116.0, 134.0, 152.0),
                             "male": (132.0, 149.0, 174.0)},
    "baseline_mcv": (82.0, 90.0, 98.0),
    "baseline_cell_width": (11.6, 13.0, 14.3),
    "baseline_platelets": (165.0, 252.0, 390.0),
    "baseline_white_cells": (3.9, 6.4, 10.0),
    "baseline_sodium": (137.0, 140.0, 143.0),
    "baseline_potassium": (3.6, 4.1, 4.9),
    "baseline_bicarbonate": (22.0, 25.0, 27.5),
    "baseline_creatinine": {"female": (46.0, 66.0, 90.0),
                            "male": (62.0, 85.0, 114.0)},
    "baseline_clearance": (4.2, 6.0, 8.6),
    "baseline_urea_nitrogen": (8.0, 13.0, 19.0),
    "baseline_glucose": (4.0, 5.2, 6.3),
    "baseline_calcium": (2.18, 2.35, 2.52),
    "baseline_phosphate": (0.8, 1.05, 1.4),
    "baseline_magnesium": (0.72, 0.85, 1.02),
    "baseline_albumin": (36.0, 42.0, 49.0),
    "baseline_globulin": (23.0, 29.0, 37.0),
    "baseline_bilirubin": (5.0, 10.0, 19.0),
    "baseline_alanine_aminotransferase": {"female": (9.0, 20.0, 33.0),
                                          "male": (11.0, 26.0, 41.0)},
    "baseline_alkaline_phosphatase": (45.0, 78.0, 120.0),
    "baseline_gamma_glutamyl_transferase": {"female": (9.0, 22.0, 42.0),
                                            "male": (11.0, 30.0, 58.0)},
    "baseline_thyrotropin": (0.7, 1.8, 3.7),
    "baseline_free_thyroxine": (12.5, 16.0, 21.0),
    "baseline_ferritin": {"female": (18.0, 60.0, 150.0),
                          "male": (32.0, 120.0, 250.0)},
    "baseline_serum_iron": {"female": (12.5, 18.0, 26.0),
                            "male": (13.0, 21.0, 27.5)},
    "baseline_transferrin": (2.1, 2.7, 3.4),
    "baseline_cobalamin": (170.0, 330.0, 620.0),
    "baseline_folate": (9.0, 22.0, 43.0),
    "baseline_cortisol": (240.0, 400.0, 560.0),
    "baseline_corticotropin": (12.0, 25.0, 47.0),
    "baseline_aldosterone": (130.0, 300.0, 560.0),
    "baseline_natriuretic_peptide": (9.0, 28.0, 66.0),
    "baseline_heart_rate": (54.0, 72.0, 90.0),
    "baseline_systolic": (99.0, 122.0, 158.0),
    "baseline_diastolic": (58.0, 76.0, 97.0),
    "baseline_respiratory_rate": (11.0, 14.0, 18.0),
    "baseline_temperature": (36.2, 36.7, 37.1),
    "baseline_urine_output": (0.75, 1.1, 1.55),
    "baseline_cardiac_output": (3.9, 5.2, 7.2),
    "marrow_reserve": (0.72, 1.0, 1.18),
    "marrow_turnover": (0.7, 1.0, 1.5),
    "iron_absorption_reserve": (0.55, 1.0, 1.45),
    "concentrating_reserve": (0.75, 1.0, 1.3),
}


def set_points(seed, sex):
    """The normal values of this particular person.

    Derived from the seed rather than stored with the case, so that an
    encounter saved before these existed still rebuilds to the same case; a
    stored save keeps its own measured values and verifies them by hash.
    """
    if sex not in ("female", "male"):
        raise ValueError("invalid sex for set-points")
    drawn = {}
    for key, interval in sorted(_SET_POINTS.items()):
        low, usual, high = interval[sex] if isinstance(interval, dict) else interval
        share = (_draw(seed, "set-point:" + key, 0.0, 1.0)
                 + _draw(seed, "set-point-b:" + key, 0.0, 1.0)) / 2
        value = (usual - (0.5 - share) / 0.5 * (usual - low) if share < 0.5
                 else usual + (share - 0.5) / 0.5 * (high - usual))
        drawn[key] = round(value, 6)
    return drawn


def condition_for(seed):
    return catalogue.CONDITIONS[seed % len(catalogue.CONDITIONS)]


def profile(seed):
    """One patient, settled before play: body first, then the life around it."""
    if type(seed) is not int or not 0 <= seed <= 2 ** 31 - 1:
        raise ValueError("invalid whole-body seed")
    condition = condition_for(seed)
    draw = lambda key, low, high: _draw(seed, key, low, high)

    women_only = bool(set(condition.exposures) & catalogue.WOMEN_ONLY)
    sex = "female" if women_only or draw("sex", 0, 1) < 0.5 else "male"
    oldest = 58 if "menstrual_blood_loss" in condition.exposures else AGE_RANGE[1]
    age = int(draw("age", AGE_RANGE[0], oldest + 0.999999))
    height = round(draw("height", 152.0, 174.0) if sex == "female" else draw("height", 164.0, 189.0), 1)
    weight = round(draw("weight", 46.0, 108.0), 1)

    severities = {name: draw("severity:" + name, low, high)
                  for name, (low, high) in sorted(condition.mechanisms.items())}
    durations = {name: round(draw("duration:" + name, low, high), 3)
                 for name, (low, high) in sorted(condition.durations.items())}
    exposures = {name: round(draw("exposure:" + name, low, high), 6)
                 for name, (low, high) in sorted(condition.exposures.items())}
    # An exposure drawn to nothing is an exposure the patient does not have,
    # and a history that states it anyway would be a history the body does not
    # know about.
    exposures = {name: value for name, value in exposures.items() if value > 0.01}
    if sex == "male":
        exposures = {name: value for name, value in exposures.items()
                     if name not in catalogue.WOMEN_ONLY}
    if "menstrual_blood_loss" in exposures and age > 58:
        exposures.pop("menstrual_blood_loss")

    phenotype = {"condition": condition.condition_id, "height_cm": height, "weight_kg": weight,
                 "durations": durations, "exposures": exposures,
                 "encounter_hours": round(draw("encounter", 0.0, 6.0), 3)}
    severities = _provable_severities(seed, condition, severities, phenotype, sex, age)
    phenotype["history"] = _history(condition, phenotype, sex, age, severities)
    return {"age": age, "sex": sex, "variation": int(draw("variation", 0, 4.999999)),
            "pathologies": severities, "phenotype": phenotype}


ESCALATION_STEPS = 5


def _provable_severities(seed, condition, severities, phenotype, sex, age):
    """Raise the defining mechanisms until the player can be shown the answer.

    Patients have their own normal values, so the same illness at the same
    severity is provable in one person and not in another: a man whose
    haemoglobin runs 174 can lose 30 g/L to a chronic illness and still be
    inside the laboratory's range. The severity is drawn first, from the seed,
    and raised toward the top of the catalogue's range only while the case
    cannot be proved, so a mild presentation survives wherever it is fair.
    """
    model = {"seed": seed, "age": age, "sex": sex,
             "pathologies": severities, "phenotype": phenotype}
    defining = tuple(name for name in condition.defining if name in severities)
    for step in range(ESCALATION_STEPS + 1):
        if step:
            model = dict(model, pathologies={
                name: (round(min(condition.mechanisms[name][1],
                                 severities[name]
                                 + (condition.mechanisms[name][1] - severities[name])
                                 * step / ESCALATION_STEPS), 6)
                       if name in defining else value)
                for name, value in severities.items()})
        if not evidence.unmet_pathways(condition.condition_id, values(model), sex):
            break
    return model["pathologies"]


def patient_spec(model, time_ms=0):
    """The contract the body model is evaluated through."""
    phenotype = model["phenotype"]
    elapsed = phenotype["encounter_hours"] + max(0, int(time_ms)) / HOUR_MS
    durations = {name: min(spec.MAX_HOURS, hours + elapsed)
                 for name, hours in phenotype["durations"].items()}
    constitution = spec.Constitution(age_years=int(model["age"]), sex=model["sex"],
                                     height_cm=float(phenotype["height_cm"]),
                                     weight_kg=float(phenotype["weight_kg"]),
                                     baselines=set_points(int(model["seed"]), model["sex"]))
    disease = spec.DiseaseLoad({name: float(value) for name, value in model["pathologies"].items()},
                               elapsed_hours=min(spec.MAX_HOURS, max(0.1, elapsed)),
                               durations=durations)
    return spec.PatientSpec(constitution, disease,
                            {name: float(value) for name, value in phenotype["exposures"].items()})


def values(model, time_ms=0):
    patient = patient_spec(model, time_ms)
    return body.evaluate(spec.mechanisms_for(patient), spec.baselines_for(patient)).values


def trajectory(model, time_ms):
    """Every observable the game can reach, from one evaluation of the body."""
    if type(time_ms) is not int or not 0 <= time_ms <= 2 ** 31 - 1:
        raise ValueError("invalid whole-body time")
    import whole_body_clinical as clinical

    state = values(model, time_ms)
    observed = {}
    for key in clinical.STATE_KEYS:
        observed[key] = clinical.rounded(state, key)
    for key, code in clinical.CATEGORY_KEYS.items():
        observed[key] = clinical.category_of(state, code)
    return observed


# How the complaint is written on the presentation card, as a department would
# triage it. The patient's own words for the same thing are their answer to the
# first question.
_COMPLAINTS = {
    "breath": "shortness of breath", "fatigue": "tiredness", "chest_pain": "chest pain",
    "cough": "cough", "sputum": "productive cough", "fever": "fever",
    "thirst": "thirst", "urination": "passing water often", "nausea": "nausea",
    "confusion": "confusion", "dizziness": "dizziness", "palpitations": "palpitations",
    "itch": "itching", "numbness": "pins and needles in the feet",
    "jaundice": "yellow eyes", "dark_urine": "dark urine", "pale_stool": "pale stools",
    "swelling": "ankle swelling", "salt_craving": "craving salt",
    "weight_change": "weight loss", "cold_intolerance": "feeling the cold",
    "heat_intolerance": "feeling too hot", "abdominal_discomfort": "abdominal pain",
}


def chief_complaint(model):
    """What the patient says first, written as the complaint on the card.

    The card used to read "Feeling unwell, cause not yet established" for every
    patient, including one who volunteers breathlessness, a cough and a fever
    the moment they are asked.
    """
    import body_observations as observations

    complaints = observations.presenting_complaints(values(model))
    if not complaints:
        return "Feeling unwell, nothing specific volunteered"
    spoken = [_COMPLAINTS[topic] for topic in complaints]
    return (", ".join(spoken[:-1]) + " and " + spoken[-1] if len(spoken) > 1
            else spoken[0]).capitalize()


def symptom_report(model):
    """Everything the patient can say, from the body and from its own history."""
    import whole_body_clinical as clinical

    return clinical.symptom_report(model)


# --------------------------------------------------------------------------
# The life around the body
# --------------------------------------------------------------------------
# The body answers the questions that are about the body. These are the rest,
# and every one of them is derived from the same specification the numbers come
# from, so the patient cannot describe a life their measurements deny.
def _duration_words(hours):
    if hours < 48:
        return "about %d hours" % max(1, round(hours))
    if hours < 21 * 24:
        return "about %d days" % round(hours / 24)
    if hours < 18 * 730:
        return "about %d months" % max(1, round(hours / 730))
    return "about %d years" % max(1, round(hours / 8760))


def _history(condition, phenotype, sex, age, severities):
    exposures = phenotype["exposures"]
    durations = phenotype["durations"]
    longest = max(durations.values()) if durations else 24.0
    answers = {}

    pack_years = exposures.get("pack_years", 0.0)
    if pack_years >= 1:
        answers["smoking"] = ("I have smoked for years, around %d pack years' worth."
                              % round(pack_years))
    else:
        answers["smoking"] = "I have never smoked."

    units = exposures.get("alcohol_units_per_week", 0.0)
    if units >= 15:
        answers["exposure"] = ("I drink most days, around %d units a week." % round(units))
    elif units >= 1:
        answers["exposure"] = "I drink a little at weekends, nothing heavy."

    established = [name for name in ("established_kidney_disease", "established_heart_failure",
                                     "established_liver_disease", "established_diabetes",
                                     "established_airflow_obstruction")
                   if exposures.get(name, 0.0) > 0.5]
    if established and "history" not in condition.narrative:
        plain = {"established_kidney_disease": "kidney trouble",
                 "established_heart_failure": "heart failure",
                 "established_liver_disease": "liver trouble",
                 "established_diabetes": "diabetes",
                 "established_airflow_obstruction": "long-standing chest trouble"}
        answers["history"] = ("I have been told I have "
                              + " and ".join(plain[name] for name in established) + ".")

    if exposures.get("menstrual_blood_loss", 0.0) > 0.5:
        answers["blood_loss"] = "My periods are heavy and have been for years."
    elif sex == "female" and age < 52:
        answers["blood_loss"] = "My periods are about as they have always been."
    else:
        answers["blood_loss"] = "I have not noticed any bleeding."

    if exposures.get("dietary_iron_restriction", 0.0) > 0.3:
        answers["diet"] = "My diet is poor and has been for a long time."
    else:
        answers["diet"] = "I eat a fairly ordinary mixed diet."

    answers["fluid_intake"] = "I drink about as much as I usually do."
    answers["medication"] = "I am not taking any regular medicines."
    answers.setdefault("history", "Nothing of note, and nobody in the family that I know of.")
    answers.setdefault("exposure", "No recent travel, and nothing unusual at work or at home.")
    answers["onset"] = ("This has been coming on for " + _duration_words(longest) + ".")

    # The condition's own words win: they describe what this diagnosis does to
    # a life, and they were written against the same mechanisms.
    answers.update(condition.narrative)
    return answers
