"""Evidence roles for whole-body cases, read from observation codes.

The per-family graders matched on display labels and panel shapes, so a renamed
panel or a unit spelled with a different micro sign silently earned nothing: a
correct citation of an alanine aminotransferase of 575 counted for nothing at
all. Here every released measurement carries its observation code, and a role
is decided from the code and the number alone. A panel can be relabelled,
reordered or respelled without changing what a player's evidence is worth.

Roles are synthetic teaching gates, not clinical decision thresholds.
"""
import math
from types import MappingProxyType

import body_observations_v18 as observations
import whole_body_catalogue_v18 as catalogue

# code -> (role when below, low cut) and (role when above, high cut).
# A cut is an illustrative teaching gate just outside the reference interval
# published with the panel.
LOW = {
    "haemoglobin": ("low_haemoglobin", {"female": 120.0, "male": 130.0}),
    "mcv": ("low_mcv", 80.0),
    "ferritin": ("low_ferritin", 15.0),
    "transferrin_saturation": ("low_transferrin_saturation", 16.0),
    "serum_iron": ("low_serum_iron", 11.0),
    "serum_cobalamin": ("low_cobalamin", 150.0),
    "serum_folate": ("low_folate", 7.0),
    "haptoglobin": ("low_haptoglobin", 0.3),
    "platelets": ("low_platelets", 150.0),
    "white_cells": ("low_white_cells", 4.0),
    "bicarbonate": ("low_bicarbonate", 22.0),
    "arterial_ph": ("acidaemia", 7.35),
    "sodium": ("low_sodium", 135.0),
    "albumin": ("low_albumin", 34.0),
    "ejection_fraction": ("low_ejection_fraction", 50.0),
    "peak_flow_ratio": ("low_peak_flow", 0.7),
    "arterial_po2": ("low_arterial_oxygen", 75.0),
    "free_thyroxine": ("low_free_thyroxine", 12.0),
    "thyrotropin": ("low_thyrotropin", 0.4),
    "cortisol": ("low_cortisol", 140.0),
    "urine_sodium": ("low_urine_sodium", 20.0),
    "glucose": ("low_glucose", 3.9),
    "chloride": ("low_chloride", 98.0),
    "reticulocyte_fraction": ("low_reticulocytes", 0.5),
}
HIGH = {
    "mcv": ("high_mcv", 100.0),
    "red_cell_distribution_width": ("high_cell_width", 15.0),
    "reticulocyte_fraction": ("high_reticulocytes", 2.5),
    "soluble_transferrin_receptor": ("high_transferrin_receptor", 3.0),
    "total_iron_binding_capacity": ("high_binding_capacity", 80.0),
    "c_reactive_protein": ("high_c_reactive_protein", 10.0),
    "white_cells": ("high_white_cells", 11.0),
    "neutrophil_count": ("high_neutrophils", 7.5),
    "methylmalonic_acid": ("high_methylmalonic_acid", 0.28),
    "homocysteine": ("high_homocysteine", 15.0),
    "unconjugated_bilirubin": ("high_unconjugated_bilirubin", 17.0),
    "total_bilirubin": ("high_bilirubin", 21.0),
    "conjugated_bilirubin": ("high_conjugated_bilirubin", 7.0),
    "lactate_dehydrogenase": ("high_lactate_dehydrogenase", 250.0),
    "creatinine": ("high_creatinine", {"female": 90.0, "male": 110.0}),
    "urea": ("high_urea", 7.1),
    "potassium": ("high_potassium", 5.1),
    "anion_gap": ("high_anion_gap", 18.0),
    "chloride": ("high_chloride", 107.0),
    "ketones": ("high_ketones", 3.0),
    "lactate": ("high_lactate", 4.0),
    "glucose": ("high_glucose", 11.0),
    "thyrotropin": ("high_thyrotropin", 4.5),
    "free_thyroxine": ("high_free_thyroxine", 22.0),
    "corticotropin": ("high_corticotropin", 12.0),
    "renin_activity": ("high_renin", 3.0),
    "alanine_aminotransferase": ("high_alanine_aminotransferase", 42.0),
    "aspartate_aminotransferase": ("high_aspartate_aminotransferase", 40.0),
    "alkaline_phosphatase": ("high_alkaline_phosphatase", 120.0),
    "gamma_glutamyl_transferase": ("high_gamma_glutamyl_transferase", 60.0),
    "prothrombin_ratio": ("high_prothrombin_ratio", 1.2),
    "natriuretic_peptide": ("high_natriuretic_peptide", 125.0),
    "arterial_pco2": ("high_carbon_dioxide", 45.0),
    "urine_osmolality": ("high_urine_osmolality", 500.0),
    "bicarbonate": ("high_bicarbonate", 29.0),
    "arterial_ph": ("alkalaemia", 7.45),
}
POSITIVE_CATEGORIES = frozenset(("trace", "1+", "2+", "3+"))
CATEGORY_ROLES = MappingProxyType({"urine_ketones": "urine_ketones_positive",
                                   "urine_glucose": "urine_glucose_positive",
                                   "urine_protein": "urine_protein_positive",
                                   "urine_bilirubin": "urine_bilirubin_positive",
                                   "urine_blood": "urine_blood_positive"})


def _cut(limit, sex):
    return limit[sex] if isinstance(limit, dict) else limit


def released_values(items):
    """Every released measurement, by observation code.

    A measurement without a code is ignored rather than guessed at, so an
    unexpected panel can never contribute a role by accident.
    """
    found = {}
    for item in items:
        if not isinstance(item, dict) or item.get("kind") != "investigation":
            continue
        source = item.get("source_ms")
        body = item.get("body")
        if type(source) is not int or not 0 <= source <= 2 ** 31 - 1 or not isinstance(body, dict):
            continue
        for row in (body.get("measurements") or []):
            if not isinstance(row, dict):
                continue
            code = row.get("code")
            value = row.get("value")
            if (type(code) is not str or not code or type(value) not in (int, float)
                    or not math.isfinite(value)):
                continue
            found.setdefault(code, []).append((source, float(value)))
        for row in (body.get("qualitative") or []):
            if not isinstance(row, dict):
                continue
            code = row.get("code")
            if type(code) is str and code and isinstance(row.get("value"), str):
                found.setdefault(code, []).append((source, row["value"]))
    return found


def _reading_roles(reading, code, sex):
    if isinstance(reading, str):
        role = CATEGORY_ROLES.get(code)
        return {role} if role is not None and reading in POSITIVE_CATEGORIES else set()
    roles = set()
    if code in LOW and reading < _cut(LOW[code][1], sex):
        roles.add(LOW[code][0])
    if code in HIGH and reading > _cut(HIGH[code][1], sex):
        roles.add(HIGH[code][0])
    return roles


def _derived_roles(roles, codes):
    """Findings that are a pattern across values rather than one value.

    Derived here, once, so that grading and the generator's own check read the
    same rules: a case the generator thought unprovable was escalated to its
    maximum severity every time, because this derivation lived in one of them
    and not the other.
    """
    found = set(roles)
    # A normal anion gap beside a low bicarbonate is the finding, not either
    # number alone, so it is derived rather than gated on one code.
    if "low_bicarbonate" in found and "high_anion_gap" not in found and "anion_gap" in codes:
        found.add("normal_gap_acidosis")
    if "low_bicarbonate" in found and "high_anion_gap" in found:
        found.add("raised_gap_acidosis")
    return found


def evidence_roles(items, sex):
    if sex not in {"female", "male"}:
        raise ValueError("invalid fictional reference context")
    found = released_values(items)
    roles = set()
    for code, readings in found.items():
        for _, value in readings:
            roles |= _reading_roles(value, code, sex)
    return _derived_roles(roles, set(found))


def _any(*roles):
    return frozenset(roles)


# What a correct answer has to be able to point at. Each entry is a list of
# requirements; a requirement is met by any role in its set.
PATHWAYS = {
    "iron_deficiency_anaemia": (
        ("a low ferritin or an iron-deficient iron study",
         _any("low_ferritin", "low_transferrin_saturation", "high_transferrin_receptor")),
        ("a low or small-celled haemoglobin", _any("low_haemoglobin", "low_mcv")),
    ),
    "iron_deficiency_from_gut_loss": (
        ("a low ferritin or an iron-deficient iron study",
         _any("low_ferritin", "low_transferrin_saturation", "high_transferrin_receptor")),
        ("a low or small-celled haemoglobin", _any("low_haemoglobin", "low_mcv")),
    ),
    "anaemia_of_inflammation": (
        ("a raised inflammatory marker", _any("high_c_reactive_protein")),
        ("a low haemoglobin with iron stores that are not empty",
         _any("low_haemoglobin")),
    ),
    "cobalamin_deficiency": (
        ("a low B12 or a raised methylmalonic acid",
         _any("low_cobalamin", "high_methylmalonic_acid")),
        ("a large-celled or low haemoglobin", _any("high_mcv", "low_haemoglobin")),
    ),
    "folate_deficiency": (
        ("a low folate", _any("low_folate")),
        ("a large-celled or low haemoglobin", _any("high_mcv", "low_haemoglobin")),
    ),
    "haemolytic_anaemia": (
        ("evidence of red cell destruction",
         _any("high_unconjugated_bilirubin", "low_haptoglobin", "high_lactate_dehydrogenase")),
        ("a marrow that is responding or a low haemoglobin",
         _any("high_reticulocytes", "low_haemoglobin")),
    ),
    "acute_blood_loss_anaemia": (
        ("a low haemoglobin or a haemoglobin falling with refill",
         _any("low_haemoglobin", "high_reticulocytes")),
    ),
    "community_acquired_pneumonia": (
        ("a raised inflammatory marker or white cell count",
         _any("high_c_reactive_protein", "high_white_cells", "high_neutrophils")),
        ("impaired oxygenation", _any("low_arterial_oxygen")),
    ),
    "acute_asthma": (
        ("airflow limitation", _any("low_peak_flow")),
    ),
    "diabetic_ketoacidosis": (
        ("ketones in blood or urine", _any("high_ketones", "urine_ketones_positive")),
        ("a raised anion gap acidosis", _any("raised_gap_acidosis", "high_anion_gap")),
        ("a raised glucose", _any("high_glucose", "urine_glucose_positive")),
    ),
    "acute_kidney_injury": (
        ("a raised creatinine or urea", _any("high_creatinine", "high_urea")),
    ),
    "chronic_kidney_disease": (
        ("a raised creatinine or urea", _any("high_creatinine", "high_urea")),
        ("a consequence of long-standing failure",
         _any("low_haemoglobin", "high_potassium", "low_bicarbonate")),
    ),
    "hypothyroidism": (
        ("a raised thyrotropin", _any("high_thyrotropin")),
        ("a low free thyroxine", _any("low_free_thyroxine")),
    ),
    "thyrotoxicosis": (
        ("a suppressed thyrotropin", _any("low_thyrotropin")),
        ("a raised free thyroxine", _any("high_free_thyroxine")),
    ),
    "primary_adrenal_insufficiency": (
        ("a cortisol that is not high, with the pituitary driving it",
         _any("low_cortisol", "high_corticotropin")),
        ("the salt loss or renin response with it",
         _any("high_renin", "low_sodium", "high_potassium")),
    ),
    "systolic_heart_failure": (
        ("a raised natriuretic peptide", _any("high_natriuretic_peptide")),
        ("a reduced ejection fraction", _any("low_ejection_fraction")),
    ),
    "acute_hepatitis": (
        ("a raised transaminase",
         _any("high_alanine_aminotransferase", "high_aspartate_aminotransferase")),
    ),
    "biliary_obstruction": (
        ("a raised alkaline phosphatase or gamma glutamyl transferase",
         _any("high_alkaline_phosphatase", "high_gamma_glutamyl_transferase")),
        ("a raised conjugated bilirubin",
         _any("high_conjugated_bilirubin", "high_bilirubin", "urine_bilirubin_positive")),
    ),
    "water_retention_hyponatraemia": (
        ("a low sodium", _any("low_sodium")),
        ("urine that is not maximally dilute",
         _any("high_urine_osmolality", "low_urine_sodium")),
    ),
    "sodium_depletion": (
        ("a low sodium", _any("low_sodium")),
        ("renal sodium conservation or a raised urea",
         _any("low_urine_sodium", "high_urea", "high_creatinine")),
    ),
    "gastrointestinal_alkali_loss": (
        ("a low bicarbonate with a normal anion gap", _any("normal_gap_acidosis")),
    ),
    "gastric_acid_loss": (
        ("a raised bicarbonate", _any("high_bicarbonate")),
        ("the low chloride or alkalaemia with it", _any("low_chloride", "alkalaemia")),
    ),
    "lactic_acidosis": (
        ("a raised lactate", _any("high_lactate")),
        ("a raised anion gap acidosis", _any("raised_gap_acidosis", "high_anion_gap")),
    ),
    "marrow_suppression": (
        ("a marrow that is not answering, or another cell line affected",
         _any("low_reticulocytes", "low_platelets", "low_white_cells")),
        ("a low haemoglobin", _any("low_haemoglobin")),
    ),
    "protein_energy_undernutrition": (
        ("a low albumin", _any("low_albumin")),
    ),
    "alveolar_hypoventilation": (
        ("retained carbon dioxide", _any("high_carbon_dioxide")),
        ("the acidaemia or hypoxaemia with it", _any("acidaemia", "low_arterial_oxygen")),
    ),
    catalogue.UNRESOLVED: (
        ("any released abnormality at all",
         frozenset({role for role, _ in LOW.values()} | {role for role, _ in HIGH.values()}
                   | set(CATEGORY_ROLES.values()))),
    ),
}

if set(PATHWAYS) != set(catalogue.ALL_DIAGNOSES):
    raise ValueError("every diagnosis needs an evidence pathway")

PATHWAYS = MappingProxyType(PATHWAYS)


def roles_from_state(values, sex):
    """The roles this patient's own state would earn if every panel were run.

    Grading reads `evidence_roles`, from what was actually released. The
    generator reads this, from the body itself, to refuse a case the player
    could not be shown the answer to: a man whose own haemoglobin runs 174 and
    who loses 30 g/L to a chronic illness is genuinely anaemic for him and
    genuinely normal by the laboratory's range. Both read the same cuts, so the
    two cannot drift apart.
    """
    if sex not in {"female", "male"}:
        raise ValueError("invalid fictional reference context")
    found = observations.reported_values(values, sex)
    roles = set()
    for code, reading in found.items():
        roles |= _reading_roles(reading, code, sex)
    return _derived_roles(roles, set(found))


def unmet_pathways(condition_id, values, sex):
    """Which parts of a diagnosis this state could not show."""
    roles = roles_from_state(values, sex)
    return tuple(description for description, required in PATHWAYS[condition_id]
                 if not roles & set(required))
