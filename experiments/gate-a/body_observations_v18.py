"""Investigations, examinations and interview answers read off the whole body.

Every panel here can be ordered for every patient, because every value exists
for every patient. A test that has nothing to do with the illness reads
normal, which is a result the player has to interpret rather than a gap that
tells them which family the case came from.

Reference intervals are illustrative teaching intervals for a fictional
simulator. They are not laboratory-validated ranges, and no clinical use is
claimed or supported.
"""
from __future__ import annotations

import math
from types import MappingProxyType

import body_model_v18 as body

OBSERVATION_SCHEMA = "whole-body-observation/1"

# panel id -> (variable, label, unit, decimals, reference interval)
# The interval is a display string, or a mapping keyed by sex.
_PANELS = {
    "cbc": (
        ("haemoglobin", "Haemoglobin", "g/L", 0, {"female": "120-160", "male": "130-170"}),
        ("mcv", "MCV", "fL", 1, "80-100"),
        ("white_cells", "White cell count", "10^9/L", 1, "4-11"),
        ("neutrophil_count", "Neutrophils", "10^9/L", 1, "2-7.5"),
        ("red_cells", "Red cell count", "10^12/L", 2,
         {"female": "3.8-5.2", "male": "4.3-5.7"}),
        ("haematocrit", "Haematocrit", "%", 1, {"female": "36-46", "male": "40-50"}),
        ("mch", "MCH", "pg", 1, "27-33"),
        ("mchc", "MCHC", "g/L", 0, "320-360"),
        ("platelets", "Platelet count", "10^9/L", 0, "150-400"),
        ("red_cell_distribution_width", "RDW", "%", 1, "11.5-14.5"),
        ("reticulocyte_fraction", "Reticulocytes", "%", 2, "0.5-2.5"),
    ),
    "chemistry": (
        ("sodium", "Sodium", "mmol/L", 0, "135-145"),
        ("potassium", "Potassium", "mmol/L", 2, "3.5-5.1"),
        ("chloride", "Chloride", "mmol/L", 0, "98-107"),
        ("bicarbonate", "Serum total CO2", "mmol/L", 1, "22-29"),
        ("anion_gap", "Anion gap", "mmol/L", 1, "8-16"),
        ("urea", "Urea", "mmol/L", 1, "3.0-7.0"),
        ("creatinine", "Creatinine", "umol/L", 0, {"female": "45-90", "male": "60-110"}),
        ("glucose", "Glucose", "mmol/L", 1, "3.9-7.8"),
        ("albumin", "Albumin", "g/L", 1, "35-50"),
        ("total_protein", "Total protein", "g/L", 1, "60-80"),
        ("corrected_calcium", "Adjusted calcium", "mmol/L", 2, "2.20-2.60"),
        ("phosphate", "Phosphate", "mmol/L", 2, "0.80-1.50"),
        ("magnesium", "Magnesium", "mmol/L", 2, "0.70-1.00"),
    ),
    "abg": (
        ("arterial_ph", "Arterial pH", "1", 3, "7.35-7.45"),
        ("arterial_pco2", "PaCO2", "mmHg", 1, "35-45"),
        ("arterial_po2", "PaO2", "mmHg", 1, "75-100"),
        ("bicarbonate", "Calculated bicarbonate", "mmol/L", 1, "22-26"),
        ("arterial_saturation", "Arterial oxygen saturation", "%", 1, "95-100"),
        ("lactate", "Lactate", "mmol/L", 2, "0.5-1.6"),
    ),
    "iron_studies": (
        ("ferritin", "Ferritin", "ug/L", 1, "15-150"),
        ("serum_iron", "Serum iron", "umol/L", 1, "11-30"),
        ("transferrin", "Transferrin", "g/L", 2, "2.0-3.6"),
        ("total_iron_binding_capacity", "Total iron binding capacity", "umol/L", 1, "45-80"),
        ("transferrin_saturation", "Transferrin saturation", "%", 1, "20-45"),
        ("soluble_transferrin_receptor", "Soluble transferrin receptor", "mg/L", 2, "1.0-3.0"),
    ),
    # A megaloblastic marrow is not a diagnosis. These separate its two causes:
    # methylmalonic acid rises only when cobalamin is the one that is missing.
    "haematinics": (
        ("serum_cobalamin", "Serum vitamin B12", "pmol/L", 0, "150-650"),
        ("serum_folate", "Serum folate", "nmol/L", 1, "7-45"),
        ("methylmalonic_acid", "Methylmalonic acid", "umol/L", 2, "0.08-0.28"),
        ("homocysteine", "Homocysteine", "umol/L", 1, "5-15"),
    ),
    "inflammatory_markers": (
        ("c_reactive_protein", "C-reactive protein", "mg/L", 1, "under 5"),
        ("white_cells", "White cell count", "10^9/L", 1, "4-11"),
    ),
    "liver_enzymes": (
        ("alanine_aminotransferase", "ALT", "U/L", 0, "under 45"),
        ("aspartate_aminotransferase", "AST", "U/L", 0, "under 40"),
        ("alkaline_phosphatase", "ALP", "U/L", 0, "40-130"),
        ("gamma_glutamyl_transferase", "GGT", "U/L", 0, "under 60"),
        ("albumin", "Albumin", "g/L", 1, "35-50"),
    ),
    "bilirubin_fractionation": (
        ("total_bilirubin", "Total bilirubin", "umol/L", 1, "under 21"),
        ("conjugated_bilirubin", "Conjugated bilirubin", "umol/L", 1, "under 7"),
        ("unconjugated_bilirubin", "Unconjugated bilirubin", "umol/L", 1, "under 17"),
    ),
    "haemolysis_markers": (
        ("lactate_dehydrogenase", "Lactate dehydrogenase", "U/L", 0, "120-250"),
        ("haptoglobin", "Haptoglobin", "g/L", 2, "0.30-2.00"),
        ("reticulocyte_fraction", "Reticulocytes", "%", 2, "0.5-2.5"),
        ("unconjugated_bilirubin", "Unconjugated bilirubin", "umol/L", 1, "under 17"),
    ),
    "coagulation": (
        ("prothrombin_ratio", "Prothrombin ratio", "1", 2, "0.9-1.2"),
        ("platelets", "Platelet count", "10^9/L", 0, "150-400"),
    ),
    "thyroid_function": (
        ("thyrotropin", "TSH", "mIU/L", 3, "0.4-4.0"),
        ("free_thyroxine", "Free thyroxine", "pmol/L", 1, "12-22"),
    ),
    "basal_adrenal_markers": (
        ("cortisol", "Morning cortisol", "nmol/L", 0, "Context dependent"),
        ("corticotropin", "ACTH", "ng/L", 0, "7-63"),
        ("aldosterone", "Aldosterone", "pmol/L", 0, "Context dependent"),
        ("renin_activity", "Plasma renin activity", "ug/L/h", 2, "Context dependent"),
    ),
    "natriuretic_peptide": (
        ("natriuretic_peptide", "BNP", "pg/mL", 0, "Context dependent"),
    ),
    "echo_measurements": (
        ("ejection_fraction", "Left ventricular ejection fraction", "%", 0, "over 50"),
        ("filling_ratio_e_over_e_prime", "E/e-prime", "1", 1, "under 9"),
    ),
    "sodium_osmolality": (
        ("sodium", "Sodium", "mmol/L", 0, "135-145"),
        ("potassium", "Potassium", "mmol/L", 2, "3.5-5.1"),
        ("glucose", "Glucose", "mmol/L", 1, "3.9-7.8"),
        ("urea", "Urea", "mmol/L", 1, "3.0-7.0"),
        ("calculated_osmolarity", "Calculated osmolarity", "mOsm/L", 0, "275-295"),
        ("effective_osmolarity", "Effective osmolarity", "mOsm/L", 0, "270-290"),
        ("serum_osmolality", "Measured serum osmolality", "mOsm/kg", 0, "275-295"),
    ),
    "urine_chemistry": (
        ("urine_sodium", "Urine sodium", "mmol/L", 0, "Context dependent"),
        ("urine_osmolality", "Urine osmolality", "mOsm/kg", 0, "Context dependent"),
        ("fractional_sodium_excretion", "Fractional sodium excretion", "%", 2,
         "Context dependent"),
        ("urine_albumin_creatinine", "Urine albumin:creatinine", "mg/mmol", 1, "under 3"),
    ),
    "urinalysis": (
        ("urine_specific_gravity", "Specific gravity", "1", 3, "1.003-1.030"),
        ("urine_glucose", "Glucose", "1", None, "negative"),
        ("urine_ketones", "Ketones", "1", None, "negative"),
        ("urine_protein", "Protein", "1", None, "negative"),
        ("urine_bilirubin", "Bilirubin", "1", None, "negative"),
        ("urine_blood", "Blood", "1", None, "negative"),
    ),
    "ketone_markers": (
        ("ketones", "Beta-hydroxybutyrate", "mmol/L", 2, "under 0.6"),
        ("glucose", "Glucose", "mmol/L", 1, "3.9-7.8"),
        ("bicarbonate", "Serum total CO2", "mmol/L", 1, "22-29"),
    ),
    "respiratory_function": (
        ("peak_flow_ratio", "Peak flow, fraction of predicted", "1", 2, "over 0.80"),
        ("respiratory_rate", "Respiratory rate", "1/min", 0, "12-20"),
        ("pulse_oximetry", "Oxygen saturation by probe", "%", 0, "95-100"),
    ),
}
PANELS = MappingProxyType({name: tuple(entries) for name, entries in _PANELS.items()})
PANEL_IDS = tuple(sorted(PANELS))

# Categorical urine findings, derived from the same state as everything else.
_CATEGORICAL = ("urine_glucose", "urine_ketones", "urine_protein", "urine_bilirubin",
                "urine_blood")

VITALS = (
    ("heart_rate", "Heart rate", "1/min", 0),
    ("systolic_pressure", "Systolic blood pressure", "mmHg", 0),
    ("diastolic_pressure", "Diastolic blood pressure", "mmHg", 0),
    ("respiratory_rate", "Respiratory rate", "1/min", 0),
    ("temperature", "Temperature", "Cel", 1),
    ("pulse_oximetry", "Oxygen saturation", "%", 0),
)


def _dipstick(amount, cuts):
    """Bounded illustrative dipstick bins; zero never reads positive."""
    if amount <= 0:
        return "negative"
    for label, cut in cuts:
        if amount < cut:
            return label
    return "3+"


def categorical(values):
    """Urine dipstick findings derived from the whole-body state."""
    return {
        "urine_glucose": _dipstick(values["glucose_excess"],
                                  (("trace", 1.0), ("1+", 4.0), ("2+", 9.0))),
        "urine_ketones": _dipstick(max(0.0, values["ketones"] - 0.6),
                                   (("trace", 0.6), ("1+", 2.0), ("2+", 5.0))),
        "urine_protein": _dipstick(max(0.0, values["urine_albumin_creatinine"] - 3),
                                   (("trace", 10.0), ("1+", 50.0), ("2+", 150.0))),
        "urine_bilirubin": _dipstick(max(0.0, values["conjugated_bilirubin"] - 8),
                                     (("trace", 6.0), ("1+", 25.0), ("2+", 70.0))),
        "urine_blood": _dipstick(max(0.0, values["fractional_sodium_excretion"] - 2)
                                 * min(1.0, values["tubular_drive"] * 2),
                                 (("trace", 0.5), ("1+", 1.5), ("2+", 3.0))),
    }


def _neutrophil_count(values):
    return values["white_cells"] * values["neutrophil_fraction"]


_COMPUTED = MappingProxyType({
    "neutrophil_count": _neutrophil_count,
})


def quantity(values, name):
    if name in _COMPUTED:
        return _COMPUTED[name](values)
    return values[name]


# --------------------------------------------------------------------------
# Where a finding comes from
# --------------------------------------------------------------------------
# A complete set of numbers is not a complete patient. For an invented patient
# every finding is the model's own and saying so costs nothing, but a case
# replayed from a real report documents only some of them, and the model's
# value for the rest is a guess about a person nobody measured. `reported`
# names what the source actually states; everything else is marked simulated,
# so a game can replay the evidence and withhold the guesses, and a reader can
# never mistake one for the other.
REPORTED = "reported"
SIMULATED = "simulated"


def _source(code, reported):
    if reported is None:
        return SIMULATED
    return REPORTED if code in reported else SIMULATED


def panel(values, panel_id, sex, reported=None):
    """One ordered investigation, for any patient, whatever their illness.

    `reported` is the set of codes a real source documents. Give it only for a
    replayed case; leave it out for a patient the generator invented, where
    every value is the model's own by construction.
    """
    if panel_id not in PANELS:
        raise ValueError("unknown panel: " + str(panel_id))
    if sex not in ("female", "male"):
        raise ValueError("invalid sex")
    if reported is not None and not all(isinstance(code, str) for code in reported):
        raise ValueError("invalid reported codes")
    categories = categorical(values) if panel_id == "urinalysis" else {}
    results = []
    for name, label, unit, decimals, reference in PANELS[panel_id]:
        interval = reference[sex] if isinstance(reference, dict) else reference
        if name in _CATEGORICAL:
            results.append({"code": name, "label": label, "unit": unit,
                            "category": categories[name], "value": None,
                            "reference_interval": interval,
                            "source": _source(name, reported)})
            continue
        value = quantity(values, name)
        if not math.isfinite(value):
            raise ValueError("non-finite observation: " + name)
        results.append({"code": name, "label": label, "unit": unit,
                        "value": round(value, decimals) if decimals else round(value),
                        "category": None, "reference_interval": interval,
                        "source": _source(name, reported)})
    return tuple(results)


def reported_values(values, sex, reported=None):
    """Every code the panels report, rounded exactly as the report rounds it.

    A value is provable only as the player can read it, so a haemoglobin of
    119.6 that a report rounds to 120 is not a low haemoglobin.
    """
    found = {}
    for panel_id in PANELS:
        for result in panel(values, panel_id, sex, reported):
            found[result["code"]] = (result["category"] if result["value"] is None
                                     else result["value"])
    return found


def vitals(values, reported=None):
    return tuple({"code": code, "label": label, "unit": unit,
                  "value": round(values[code], decimals) if decimals else round(values[code]),
                  "source": _source(code, reported)}
                 for code, label, unit, decimals in VITALS)


# --------------------------------------------------------------------------
# Examination
# --------------------------------------------------------------------------
# Findings are graded from the same state, so an examination can never
# disagree with a laboratory result.
def _grade(intensity, labels):
    for label, cut in labels:
        if intensity < cut:
            return label
    return labels[-1][0]


def examination(values, region):
    """Bounded examination findings for one body region."""
    if region == "general":
        return {
            "appearance": _grade(max(values["symptom_fatigue"], values["symptom_fever"],
                                     values["symptom_nausea"], values["symptom_dyspnoea"],
                                     values["symptom_confusion"], values["symptom_dizziness"]),
                                 (("comfortable", 0.25), ("tired but settled", 0.6),
                                  ("visibly unwell", 1.01))),
            "pallor": _grade(values["symptom_pallor"],
                             (("absent", 0.2), ("mild", 0.55), ("marked", 1.01))),
            "jaundice": _grade(values["symptom_jaundice"],
                               (("absent", 0.15), ("scleral only", 0.5), ("marked", 1.01))),
            "hydration": _grade(max(0.0, 1 - values["circulating_volume_ratio"]) * 3,
                                (("normal", 0.25), ("dry mucosae", 0.6),
                                 ("poor skin turgor and dry mucosae", 1.01))),
            "capillary_refill_seconds": round(values["capillary_refill"], 1),
        }
    if region == "cardiovascular":
        return {
            "heart_rate": round(values["heart_rate"]),
            "blood_pressure": str(round(values["systolic_pressure"])) + "/"
                              + str(round(values["diastolic_pressure"])),
            "postural_drop_mmhg": round(values["postural_drop"]),
            "jugular_venous_pressure_cm": round(values["jugular_pressure"], 1),
            "peripheral_oedema": _grade(values["oedema_score"],
                                        (("absent", 0.15), ("ankle", 0.5), ("to the knee", 1.01))),
        }
    if region == "respiratory":
        return {
            "respiratory_rate": round(values["respiratory_rate"]),
            "oxygen_saturation": round(values["pulse_oximetry"]),
            "work_of_breathing": _grade(values["symptom_dyspnoea"],
                                        (("normal", 0.2), ("mildly increased", 0.55),
                                         ("laboured", 1.01))),
            "air_entry": _grade(values["consolidation_drive"],
                                (("equal", 0.2), ("reduced in one zone", 0.6),
                                 ("bronchial breathing in one zone", 1.01))),
            # Which sound it is separates a wheeze from crackles at the
            # bedside, so the finding names it rather than only its extent.
            "added_sounds": _added_sounds(values),
        }
    if region == "abdomen":
        return {
            "tenderness": _grade(values["symptom_abdominal_pain"],
                                 (("none", 0.2), ("mild", 0.55), ("marked", 1.01))),
            "liver_edge": _grade(max(values["cholestasis_drive"], values["congestion_drive"]),
                                 (("not palpable", 0.3), ("palpable", 1.01))),
            "scratch_marks": _grade(values["symptom_itch"],
                                    (("absent", 0.3), ("present", 1.01))),
        }
    if region == "neurological":
        return {
            "orientation": _grade(values["symptom_confusion"],
                                  (("fully oriented", 0.2), ("slow to answer", 0.55),
                                   ("disoriented in time and place", 1.01))),
            # Posterior column signs separate a cobalamin deficiency from a
            # folate deficiency at the bedside, before any blood is taken.
            "vibration_sense": _grade(1 - values["vibration_sense"],
                                      (("intact to the ankle", 0.25),
                                       ("reduced at the toes", 0.6),
                                       ("absent to the knee", 1.01))),
            "gait": _grade(max(1 - values["vibration_sense"], values["symptom_dizziness"] * 0.6),
                           (("steady", 0.3), ("unsteady with eyes closed", 0.65),
                            ("broad based and unsteady", 1.01))),
        }
    raise ValueError("unknown examination region: " + str(region))


def _added_sounds(values):
    """The added sound heard over the chest, named for what it is."""
    congestion, obstruction = values["congestion_drive"], values["obstruction_drive"]
    extent = _grade(max(congestion, obstruction),
                    (("none", 0.2), ("scattered", 0.55), ("widespread", 1.01)))
    if extent == "none":
        return "none"
    sound = ("expiratory wheeze" if obstruction > congestion else "fine inspiratory crackles")
    return extent + " " + sound


# How each finding is written out: a display label, and the unit of a measured
# one. Without these the game showed its own internal names, such as
# "Postural drop mmhg" and "Capillary refill seconds: 1.6".
FINDING_LABELS = MappingProxyType({
    "appearance": ("General appearance", None),
    "pallor": ("Pallor", None),
    "jaundice": ("Jaundice", None),
    "hydration": ("Hydration", None),
    "capillary_refill_seconds": ("Capillary refill", "s"),
    "heart_rate": ("Heart rate", "beats/min"),
    "blood_pressure": ("Blood pressure", "mmHg"),
    "postural_drop_mmhg": ("Postural systolic drop", "mmHg"),
    "jugular_venous_pressure_cm": ("Jugular venous pressure", "cm"),
    "peripheral_oedema": ("Peripheral oedema", None),
    "respiratory_rate": ("Respiratory rate", "breaths/min"),
    "oxygen_saturation": ("Oxygen saturation", "%"),
    "work_of_breathing": ("Work of breathing", None),
    "air_entry": ("Air entry", None),
    "added_sounds": ("Added sounds", None),
    "tenderness": ("Abdominal tenderness", None),
    "liver_edge": ("Liver edge", None),
    "scratch_marks": ("Scratch marks", None),
    "orientation": ("Orientation", None),
    "vibration_sense": ("Vibration sense", None),
    "gait": ("Gait", None),
})


def finding_line(name, finding):
    """One written examination finding, as a clinician would record it."""
    label, unit = FINDING_LABELS.get(name, (str(name).replace("_", " ").capitalize(), None))
    return label + ": " + str(finding) + (" " + unit if unit else "")


EXAMINATION_REGIONS = ("general", "cardiovascular", "respiratory", "abdomen", "neurological")


# --------------------------------------------------------------------------
# What the patient reports
# --------------------------------------------------------------------------
# Each interview topic resolves against the body, so no patient has to be told
# in advance which questions they are able to answer. The game turns these into
# the patient's own words; the model only says whether the experience is there
# and how strong it is.
SYMPTOM_TOPICS = MappingProxyType({
    "breath": "symptom_dyspnoea",
    "fatigue": "symptom_fatigue",
    "chest_pain": "symptom_chest_pain",
    "cough": "symptom_cough",
    "sputum": "symptom_sputum",
    "fever": "symptom_fever",
    "thirst": "symptom_thirst",
    "urination": "symptom_polyuria",
    "nausea": "symptom_nausea",
    "confusion": "symptom_confusion",
    "dizziness": "symptom_dizziness",
    "palpitations": "symptom_palpitations",
    "itch": "symptom_itch",
    "numbness": "symptom_paraesthesia",
    "jaundice": "symptom_jaundice",
    "dark_urine": "symptom_dark_urine",
    "pale_stool": "symptom_pale_stool",
    "swelling": "symptom_swelling",
    "salt_craving": "symptom_salt_craving",
    "weight_change": "symptom_weight_loss",
    "cold_intolerance": "symptom_cold_intolerance",
    "heat_intolerance": "symptom_heat_intolerance",
    "abdominal_discomfort": "symptom_abdominal_pain",
})
TOPIC_IDS = tuple(sorted(SYMPTOM_TOPICS))

_INTENSITY = (("absent", 0.12), ("slight", 0.35), ("moderate", 0.65), ("severe", 1.01))


def symptom_report(values, topic, reported=None):
    """How strongly the patient experiences one thing, if at all.

    For a replayed case a topic the source does not mention comes back marked
    simulated. An undocumented topic is unknown, not a denial, so a game may
    show it as undocumented rather than put a confident "no" in the patient's
    mouth.
    """
    if topic not in SYMPTOM_TOPICS:
        raise ValueError("unknown symptom topic: " + str(topic))
    intensity = values[SYMPTOM_TOPICS[topic]]
    return {"topic": topic, "intensity": round(intensity, 3),
            "present": intensity >= 0.12, "grade": _grade(intensity, _INTENSITY),
            "source": _source(topic, reported)}


def symptom_reports(values, reported=None):
    return {topic: symptom_report(values, topic, reported) for topic in TOPIC_IDS}


def presenting_complaints(values, limit=3):
    """The things the patient volunteers, strongest first.

    Ordering is by intensity then topic id, so it never depends on dictionary
    order or on which mechanisms a case happened to select.
    """
    ranked = sorted(((values[variable], topic) for topic, variable in SYMPTOM_TOPICS.items()),
                    key=lambda pair: (-pair[0], pair[1]))
    return tuple(topic for intensity, topic in ranked if intensity >= 0.25)[:limit]
