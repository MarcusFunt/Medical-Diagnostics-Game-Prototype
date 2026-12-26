"""Fictional whole-body case population: one patient, one body, no authored values.

A case is drawn from the diagnosis catalogue and turned into a `PatientSpec`.
Every number and every finding the player can reach is then derived from that
one body, so a symptom cannot contradict a blood test. Nothing here is a
prevalence claim and nothing here is a real patient.
"""
import hashlib

import body_model as body
import body_spec as spec
import whole_body_catalogue as catalogue

VERSION = "adult-whole-body-v18"
HORIZON_MS = 21600000
AGE_RANGE = (18, 90)
HOUR_MS = 3600000


def _draw(seed, key, low, high):
    digest = hashlib.sha256(f"{VERSION}:{seed}:{key}".encode("ascii")).digest()[:8]
    return round(low + (high - low) * int.from_bytes(digest, "big") / 2 ** 64, 6)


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
    phenotype["history"] = _history(condition, phenotype, sex, age, severities)
    return {"age": age, "sex": sex, "variation": int(draw("variation", 0, 4.999999)),
            "pathologies": severities, "phenotype": phenotype}


def patient_spec(model, time_ms=0):
    """The contract the body model is evaluated through."""
    phenotype = model["phenotype"]
    elapsed = phenotype["encounter_hours"] + max(0, int(time_ms)) / HOUR_MS
    durations = {name: min(spec.MAX_HOURS, hours + elapsed)
                 for name, hours in phenotype["durations"].items()}
    constitution = spec.Constitution(age_years=int(model["age"]), sex=model["sex"],
                                     height_cm=float(phenotype["height_cm"]),
                                     weight_kg=float(phenotype["weight_kg"]))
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
