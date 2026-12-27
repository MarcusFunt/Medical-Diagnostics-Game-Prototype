"""One whole-body physiological graph for every fictional clinical case.

Every patient in the game runs through this single graph. A case selects
mechanisms and a severity for each; the graph derives every measurable
quantity from them. Nothing is authored per condition family, so a test that
is irrelevant to a patient's illness still has a value, and an irrelevant test
reads normal rather than absent.

Structure
---------
* A *mechanism* is a named pathophysiological process a case can switch on
  with a severity in (0, 1]. Mechanisms add to *loads*.
* A *load* is the summed severity acting on one process. Several mechanisms
  may load the same process, which is how a smoker with an asthma attack ends
  up more obstructed than either alone.
* A *drive* is a load capped at 1. Drives are what the physiology reads.
* Everything else is derived by exactly one rule, in dependency order, from
  drives and the patient's own set-points.

The couplings are deliberate: renal failure lowers the marrow's drive, a
falling cardiac output lowers renal clearance, dehydration concentrates the
haemoglobin, and the lungs cannot compensate for a metabolic acidosis when
the lungs are the diseased organ.

Status
------
Bounded fictional teaching model. The coefficients are engineering
assumptions chosen so that a simulated encounter is internally consistent and
points in the direction a clinician would expect. They are not clinical
prediction equations, reference intervals, diagnostic criteria, severity
scores or treatment guidance. No part of this is clinically validated, and no
clinical use is claimed or supported.
"""
from __future__ import annotations

from dataclasses import replace
import math
from types import MappingProxyType
from typing import Mapping

from pathology_composition import Component, Effect, Rule, Variable, compose
from renal_pathology_v18 import kinetic_concentration

MODEL = "whole-body/1"

# --------------------------------------------------------------------------
# Loads and drives
# --------------------------------------------------------------------------
# Each entry is a process that mechanisms can load. The physiology reads the
# capped drive, never the raw load, so an unusually heavy combination of
# mechanisms saturates instead of leaving the modelled range.
LOADS = (
    "iron_deficit", "inflammation", "infection", "marrow_suppression",
    "megaloblastic", "cobalamin_deficit", "folate_deficit",
    "haemolysis", "blood_loss", "plasma_expansion",
    "volume_loss", "sodium_loss", "water_retention", "free_water_loss",
    "perfusion_loss", "tubular", "nephron_loss",
    "consolidation", "obstruction", "congestion", "hypoventilation",
    "ketone", "lactate", "insulin_deficit", "bicarbonate_loss", "acid_loss",
    "systolic", "filling",
    "hepatocellular", "cholestasis", "synthetic",
    "cortisol_loss", "aldosterone_loss", "acth_release", "acth_suppression",
    "thyroid_deficit", "thyroid_excess",
    "undernutrition", "alcohol", "tobacco",
)


def _load(name):
    return name + "_load"


def _drive(name):
    return name + "_drive"


def _clamp(value, low, high):
    return low if value < low else high if value > high else value


def _saturate(value, cap):
    """A loss whose effect approaches `cap` instead of growing without limit."""
    return cap * -math.expm1(-value / cap) if value > 0 else 0.0


# --------------------------------------------------------------------------
# Mechanisms
# --------------------------------------------------------------------------
# A mechanism is what a case definition selects. The second element of each
# entry lists the loads it contributes at severity 1. Combinations that always
# travel together in the body travel together here: a consolidating pneumonia
# is a gas-exchange defect *and* an inflammatory response, not two unrelated
# switches a case author has to remember to set.
_MECHANISM_EFFECTS = {
    # Haematology
    "iron_deficiency": {"iron_deficit": 1.0},
    "chronic_inflammation": {"inflammation": 1.0},
    "haemolysis": {"haemolysis": 1.0},
    "marrow_suppression": {"marrow_suppression": 1.0},
    "cobalamin_deficiency": {"megaloblastic": 1.0, "cobalamin_deficit": 1.0},
    "folate_deficiency": {"megaloblastic": 1.0, "folate_deficit": 1.0},
    "acute_blood_loss": {"blood_loss": 1.0},
    "chronic_blood_loss": {"iron_deficit": 0.8, "blood_loss": 0.15},
    # Infection and inflammation
    "systemic_infection": {"infection": 1.0, "inflammation": 0.8, "lactate": 0.35},
    "pneumonic_consolidation": {"consolidation": 1.0, "infection": 0.85, "inflammation": 0.8},
    # Airways and gas exchange
    "airway_obstruction": {"obstruction": 1.0},
    "pulmonary_congestion": {"congestion": 1.0},
    "alveolar_hypoventilation": {"hypoventilation": 1.0},
    # Volume and water
    "volume_depletion": {"volume_loss": 1.0},
    "sodium_depletion": {"sodium_loss": 1.0, "volume_loss": 0.5, "water_retention": 0.45},
    "water_retention": {"water_retention": 1.0, "sodium_loss": 0.3},
    "free_water_loss": {"free_water_loss": 1.0, "volume_loss": 0.3},
    "gastrointestinal_alkali_loss": {"bicarbonate_loss": 1.0, "volume_loss": 0.45,
                                     "sodium_loss": 0.3},
    "gastric_acid_loss": {"acid_loss": 1.0, "volume_loss": 0.5, "sodium_loss": 0.25},
    # Kidney
    "renal_hypoperfusion": {"perfusion_loss": 1.0},
    "acute_tubular_injury": {"tubular": 1.0},
    "chronic_nephropathy": {"nephron_loss": 1.0},
    # Metabolic
    "ketoacidosis": {"ketone": 1.0, "insulin_deficit": 0.9, "volume_loss": 0.45,
                     "free_water_loss": 0.3},
    "lactic_acidosis": {"lactate": 1.0},
    "insulin_deficiency": {"insulin_deficit": 1.0},
    # Heart
    "systolic_dysfunction": {"systolic": 1.0},
    "impaired_filling": {"filling": 1.0},
    # Liver
    "hepatocellular_injury": {"hepatocellular": 1.0},
    "cholestasis": {"cholestasis": 1.0},
    "hepatic_synthetic_failure": {"synthetic": 1.0},
    # Endocrine
    "primary_adrenal_insufficiency": {"cortisol_loss": 1.0, "aldosterone_loss": 1.0,
                                      "acth_release": 1.0, "volume_loss": 0.35,
                                      "water_retention": 0.5},
    "central_adrenal_insufficiency": {"cortisol_loss": 0.85, "acth_suppression": 1.0,
                                      "water_retention": 0.45},
    "hypothyroidism": {"thyroid_deficit": 1.0},
    "thyrotoxicosis": {"thyroid_excess": 1.0},
    # Nutrition
    "protein_energy_undernutrition": {"undernutrition": 1.0, "iron_deficit": 0.25},
    # Historical exposures. The generator converts a written history into
    # these, so the record the patient gives and the numbers the player
    # measures come from the same place.
    "tobacco_exposure": {"tobacco": 1.0, "obstruction": 0.35},
    "alcohol_exposure": {"alcohol": 1.0, "hepatocellular": 0.22},
    "dietary_iron_restriction": {"iron_deficit": 0.45},
    "menstrual_iron_loss": {"iron_deficit": 0.5},
    "pregnancy": {"plasma_expansion": 1.0, "iron_deficit": 0.3},
}
MECHANISMS = MappingProxyType({
    name: Component(tuple(Effect(_load(target), "1", change)
                          for target, change in sorted(effects.items())))
    for name, effects in _MECHANISM_EFFECTS.items()
})

# --------------------------------------------------------------------------
# Individual set-points
# --------------------------------------------------------------------------
# A case generator may override any of these per patient. Two well patients
# differ only here.
BASELINES = {
    "age_years": Variable("a", 18, 95, 45),
    "male": Variable("1", 0, 1, 0),
    "weight_kg": Variable("kg", 35, 200, 72),
    "height_cm": Variable("cm", 140, 210, 172),
    # Three clocks, not one. A mechanism's consequences develop on the
    # timescale of the process it drives, and a patient usually carries
    # processes of different ages at once: a kidney failing for a year and an
    # infection two days old. One clock made the second reset the first.
    "marrow_hours": Variable("h", 0, 87600, 8760),
    "haemolysis_hours": Variable("h", 0, 87600, 336),
    "acute_hours": Variable("h", 0, 87600, 24),
    "marrow_reserve": Variable("1", 0.6, 1.2, 1),
    "baseline_haemoglobin": Variable("g/L", 105, 178, 140),
    "baseline_mcv": Variable("fL", 78, 100, 90),
    "baseline_white_cells": Variable("10^9/L", 3.4, 10.5, 6.4),
    "baseline_platelets": Variable("10^9/L", 140, 420, 252),
    "baseline_ferritin": Variable("ug/L", 15, 260, 95),
    "baseline_transferrin": Variable("g/L", 1.9, 3.6, 2.7),
    "baseline_serum_iron": Variable("umol/L", 12, 28, 20),
    # How briskly this gut delivers iron. With stores empty, the marrow
    # lives on absorption alone, so this decides whether an established
    # deficiency sits at a mild anaemia for years or collapses.
    "iron_absorption_reserve": Variable("1", 0.3, 1.6, 1),
    "baseline_cell_width": Variable("%", 11.5, 14.5, 13),
    "baseline_cobalamin": Variable("pmol/L", 150, 650, 330),
    "baseline_folate": Variable("nmol/L", 8, 45, 22),
    "marrow_turnover": Variable("1", 0.5, 2.2, 1),
    "baseline_clearance": Variable("L/h", 2, 9, 6),
    "baseline_creatinine": Variable("umol/L", 45, 115, 78),
    "baseline_urea_nitrogen": Variable("mg/dL", 7, 20, 13),
    "baseline_urine_output": Variable("mL/kg/h", 0.7, 1.6, 1.1),
    # Individual concentrating ability, which varies between healthy people.
    "concentrating_reserve": Variable("1", 0.65, 1.35, 1),
    "baseline_sodium": Variable("mmol/L", 136, 144, 140),
    "baseline_potassium": Variable("mmol/L", 3.5, 5.0, 4.1),
    "baseline_bicarbonate": Variable("mmol/L", 21, 28, 25),
    "baseline_albumin": Variable("g/L", 34, 50, 42),
    "baseline_globulin": Variable("g/L", 22, 38, 29),
    "baseline_glucose": Variable("mmol/L", 3.9, 6.5, 5.2),
    "baseline_calcium": Variable("mmol/L", 2.15, 2.55, 2.35),
    "baseline_phosphate": Variable("mmol/L", 0.75, 1.45, 1.05),
    "baseline_magnesium": Variable("mmol/L", 0.7, 1.05, 0.85),
    "baseline_alanine_aminotransferase": Variable("U/L", 8, 42, 23),
    "baseline_alkaline_phosphatase": Variable("U/L", 40, 125, 78),
    "baseline_gamma_glutamyl_transferase": Variable("U/L", 8, 60, 26),
    "baseline_bilirubin": Variable("umol/L", 4, 20, 10),
    "baseline_thyrotropin": Variable("mIU/L", 0.5, 4.0, 1.8),
    "baseline_free_thyroxine": Variable("pmol/L", 12, 22, 16),
    "baseline_cortisol": Variable("nmol/L", 220, 580, 400),
    "baseline_corticotropin": Variable("ng/L", 10, 50, 25),
    "baseline_aldosterone": Variable("pmol/L", 100, 600, 300),
    "baseline_natriuretic_peptide": Variable("pg/mL", 8, 70, 28),
    "baseline_cardiac_output": Variable("L/min", 3.6, 7.5, 5.2),
    "baseline_heart_rate": Variable("1/min", 52, 92, 72),
    "baseline_systolic": Variable("mmHg", 95, 165, 122),
    "baseline_diastolic": Variable("mmHg", 55, 100, 76),
    "baseline_respiratory_rate": Variable("1/min", 10, 22, 14),
    "baseline_temperature": Variable("Cel", 36.1, 37.2, 36.7),
}
BASELINE_KEYS = frozenset(BASELINES)

# --------------------------------------------------------------------------
# Derived quantities
# --------------------------------------------------------------------------
DERIVED = {
    # Body composition and circulating volume
    "total_body_water": Variable("L", 10, 130),
    "extracellular_water": Variable("L", 4, 60),
    "blood_volume": Variable("L", 1.5, 14),
    "isotonic_deficit": Variable("L", 0, 12),
    "free_water_balance": Variable("L", -14, 14),
    "haemorrhage_volume": Variable("L", 0, 5),
    "blood_loss_fraction": Variable("1", 0, 0.45),
    "plasma_refill": Variable("1", 0, 1),
    "anaemia_progress": Variable("1", 0, 1),
    "haemolysis_progress": Variable("1", 0, 1),
    "plasma_volume_ratio": Variable("1", 0.5, 1.45),
    "volume_deficit_fraction": Variable("1", 0, 1),
    "circulating_volume_ratio": Variable("1", 0.35, 1.45),
    "dilution_factor": Variable("1", 0.5, 1.5),
    # Iron and the marrow
    "iron_stores": Variable("1", 0, 1),
    "iron_supply_fraction": Variable("1", 0.02, 1.05),
    "iron_availability": Variable("1", 0.02, 1.05),
    "erythropoietin_drive": Variable("1", 0.3, 1.6),
    "marrow_output": Variable("1", 0.03, 1.3),
    "red_cell_mass_ratio": Variable("1", 0.04, 1.2),
    # Full blood count
    "haemoglobin": Variable("g/L", 10, 225),
    "mcv": Variable("fL", 58, 128),
    "red_cells": Variable("10^12/L", 0.15, 15.6),
    "haematocrit": Variable("%", 1.0, 200),
    "mch": Variable("pg", 14.4, 51.3),
    "mchc": Variable("g/L", 250, 400),
    "white_cells": Variable("10^9/L", 0.8, 45),
    "neutrophil_fraction": Variable("1", 0.2, 0.95),
    "platelets": Variable("10^9/L", 10, 950),
    "reticulocyte_fraction": Variable("%", 0.1, 28),
    "ferritin": Variable("ug/L", 2, 2000),
    "serum_iron": Variable("umol/L", 0.5, 45),
    "transferrin": Variable("g/L", 1.1, 4.6),
    "total_iron_binding_capacity": Variable("umol/L", 28, 116),
    "transferrin_saturation": Variable("%", 1, 95),
    "red_cell_distribution_width": Variable("%", 10.5, 26),
    "soluble_transferrin_receptor": Variable("mg/L", 0.8, 9),
    "c_reactive_protein": Variable("mg/L", 0.2, 420),
    # Heart and circulation
    "contractility": Variable("1", 0.3, 1.05),
    "filling_capacity": Variable("1", 0.4, 1.05),
    "stroke_volume_ratio": Variable("1", 0.2, 1.3),
    "oxygen_demand": Variable("1", 0.7, 2.4),
    "heart_rate": Variable("1/min", 35, 190),
    "cardiac_output": Variable("L/min", 1.2, 14),
    "filling_pressure_ratio": Variable("1", 0.6, 5.5),
    "natriuretic_peptide": Variable("pg/mL", 4, 4200),
    "ejection_fraction": Variable("%", 12, 75),
    "filling_ratio_e_over_e_prime": Variable("1", 4, 28),
    "systolic_pressure": Variable("mmHg", 58, 230),
    "diastolic_pressure": Variable("mmHg", 30, 135),
    "mean_arterial_pressure": Variable("mmHg", 40, 165),
    "baseline_mean_pressure": Variable("mmHg", 68, 121),
    "perfusion_pressure_ratio": Variable("1", 0.4, 1.3),
    "postural_drop": Variable("mmHg", 0, 45),
    # Kidney
    "chronic_clearance": Variable("L/h", 0.3, 9),
    "renal_perfusion_factor": Variable("1", 0.15, 1.2),
    "acute_clearance_fraction": Variable("1", 0.05, 1.05),
    "effective_clearance": Variable("L/h", 0.05, 9),
    "steady_creatinine": Variable("umol/L", 45, 1400),
    "creatinine": Variable("umol/L", 30, 1600),
    "urea_clearance_fraction": Variable("1", 0.03, 1.05),
    "urea_production_ratio": Variable("1", 0.3, 2.6),
    "steady_urea_nitrogen": Variable("mg/dL", 4, 260),
    "urea_nitrogen": Variable("mg/dL", 2, 300),
    "urea": Variable("mmol/L", 0.7, 107),
    "retention_progress": Variable("1", 0, 1),
    "urine_output": Variable("mL/kg/h", 0.02, 4.5),
    "sodium_avidity": Variable("1", 0, 1),
    "urine_sodium": Variable("mmol/L", 1, 180),
    "urine_osmolality": Variable("mOsm/kg", 40, 1300),
    "urine_specific_gravity": Variable("1", 1.0, 1.06),
    "fractional_sodium_excretion": Variable("%", 0.02, 12),
    "urine_albumin_creatinine": Variable("mg/mmol", 0.2, 600),
    # Electrolytes, tonicity and glucose
    "glucose": Variable("mmol/L", 1.5, 50),
    "glucose_excess": Variable("mmol/L", 0, 45),
    "tonicity_sodium": Variable("mmol/L", 100, 185),
    "calculated_osmolarity": Variable("mOsm/L", 200, 400),
    "effective_osmolarity": Variable("mOsm/L", 195, 390),
    "serum_osmolality": Variable("mOsm/kg", 200, 400),
    "sodium": Variable("mmol/L", 98, 185),
    "potassium": Variable("mmol/L", 1.8, 8.5),
    "acidosis_shift": Variable("1", -1.2, 1.6),
    "albumin": Variable("g/L", 10, 60),
    "globulin": Variable("g/L", 15, 60),
    "total_protein": Variable("g/L", 30, 115),
    "calcium": Variable("mmol/L", 1.3, 3.3),
    "corrected_calcium": Variable("mmol/L", 1.3, 3.4),
    "phosphate": Variable("mmol/L", 0.2, 4.2),
    "magnesium": Variable("mmol/L", 0.3, 2.2),
    # Acid-base and gas exchange
    "uraemic_acid_load": Variable("1", 0, 1),
    "ketones": Variable("mmol/L", 0.02, 15),
    "lactate": Variable("mmol/L", 0.3, 18),
    "unmeasured_anions": Variable("mmol/L", 4, 45),
    "bicarbonate": Variable("mmol/L", 4, 48),
    "chloride": Variable("mmol/L", 4, 180),
    "anion_gap": Variable("mmol/L", 2, 46),
    "shunt_fraction": Variable("1", 0.01, 0.6),
    "hypoxic_drive": Variable("1", 0, 1),
    "ventilatory_capacity": Variable("1", 0.1, 1.05),
    "arterial_pco2": Variable("mmHg", 12, 110),
    "respiratory_fatigue": Variable("1", 0, 1),
    "arterial_ph": Variable("1", 6.1, 8.3),
    "alveolar_po2": Variable("mmHg", 20, 150),
    "alveolar_arterial_gradient": Variable("mmHg", 4, 130),
    "arterial_po2": Variable("mmHg", 25, 135),
    "p50": Variable("mmHg", 18, 38),
    "arterial_saturation": Variable("%", 40, 100),
    "pulse_oximetry": Variable("%", 40, 100),
    "oxygen_delivery_ratio": Variable("1", 0.1, 2),
    "respiratory_rate": Variable("1/min", 7, 46),
    "peak_flow_ratio": Variable("1", 0.2, 1.1),
    # Liver
    "hepatic_function": Variable("1", 0.15, 1.05),
    "alanine_aminotransferase": Variable("U/L", 5, 3200),
    "aspartate_aminotransferase": Variable("U/L", 5, 3600),
    "alkaline_phosphatase": Variable("U/L", 25, 1100),
    "gamma_glutamyl_transferase": Variable("U/L", 5, 1400),
    "conjugated_bilirubin": Variable("umol/L", 0.5, 400),
    "unconjugated_bilirubin": Variable("umol/L", 1, 260),
    "total_bilirubin": Variable("umol/L", 2, 620),
    "prothrombin_ratio": Variable("1", 0.85, 7),
    "lactate_dehydrogenase": Variable("U/L", 90, 3000),
    "haptoglobin": Variable("g/L", 0.01, 3),
    # Endocrine
    "free_thyroxine": Variable("pmol/L", 0.8, 80),
    "thyrotropin": Variable("mIU/L", 0.003, 140),
    "cortisol": Variable("nmol/L", 15, 1100),
    "corticotropin": Variable("ng/L", 2, 1400),
    "aldosterone": Variable("pmol/L", 20, 1800),
    "renin_activity": Variable("ug/L/h", 0.1, 35),
    # Temperature and whole-body signs
    "temperature": Variable("Cel", 34.2, 41.8),
    "oedema_score": Variable("1", 0, 1),
    "jugular_pressure": Variable("cmH2O", 1, 22),
    "capillary_refill": Variable("s", 1, 7),
    "body_mass_index": Variable("kg/m2", 10, 70),
    # Symptom intensities, 0 to 1, read by the interview and presentation
    "symptom_dyspnoea": Variable("1", 0, 1),
    "symptom_fatigue": Variable("1", 0, 1),
    "symptom_chest_pain": Variable("1", 0, 1),
    "symptom_cough": Variable("1", 0, 1),
    "symptom_sputum": Variable("1", 0, 1),
    "symptom_fever": Variable("1", 0, 1),
    "symptom_thirst": Variable("1", 0, 1),
    "symptom_polyuria": Variable("1", 0, 1),
    "symptom_nausea": Variable("1", 0, 1),
    "symptom_confusion": Variable("1", 0, 1),
    "symptom_dizziness": Variable("1", 0, 1),
    "symptom_palpitations": Variable("1", 0, 1),
    "symptom_itch": Variable("1", 0, 1),
    "symptom_paraesthesia": Variable("1", 0, 1),
    "serum_cobalamin": Variable("pmol/L", 15, 900),
    "serum_folate": Variable("nmol/L", 0.5, 60),
    "methylmalonic_acid": Variable("umol/L", 0.03, 25),
    "homocysteine": Variable("umol/L", 3, 160),
    "clearance_ratio": Variable("1", 0.01, 2.0),
    "vibration_sense": Variable("1", 0, 1),
    "symptom_jaundice": Variable("1", 0, 1),
    "symptom_dark_urine": Variable("1", 0, 1),
    "symptom_pale_stool": Variable("1", 0, 1),
    "symptom_swelling": Variable("1", 0, 1),
    "symptom_salt_craving": Variable("1", 0, 1),
    "symptom_weight_loss": Variable("1", 0, 1),
    "symptom_cold_intolerance": Variable("1", 0, 1),
    "symptom_heat_intolerance": Variable("1", 0, 1),
    "symptom_pallor": Variable("1", 0, 1),
    "symptom_abdominal_pain": Variable("1", 0, 1),
}

VARIABLES = MappingProxyType({
    **BASELINES,
    **{_load(name): Variable("1", 0, 6, 0) for name in LOADS},
    **{_drive(name): Variable("1", 0, 1) for name in LOADS},
    **DERIVED,
})

_DRIVE_RULES = tuple(
    Rule(_drive(name), (_load(name),), "1",
         (lambda key: (lambda v: min(1.0, v[key])))(_load(name)))
    for name in LOADS
)


def _r(target, inputs, unit, evaluate):
    return Rule(target, inputs, unit, evaluate)


_PHYSIOLOGY_RULES = (
    # ---- Body composition ------------------------------------------------
    _r("body_mass_index", ("weight_kg", "height_cm"), "kg/m2",
       lambda v: _clamp(v["weight_kg"] / (v["height_cm"] / 100) ** 2, 10, 70)),
    _r("total_body_water", ("weight_kg", "male", "age_years"), "L",
       lambda v: _clamp(v["weight_kg"] * (0.50 + 0.06 * v["male"] - 0.0012 * (v["age_years"] - 40)),
                        10, 130)),
    _r("extracellular_water", ("total_body_water",), "L",
       lambda v: _clamp(0.4 * v["total_body_water"], 4, 60)),
    _r("blood_volume", ("weight_kg", "male"), "L",
       lambda v: _clamp(v["weight_kg"] * (0.065 + 0.005 * v["male"]), 1.5, 14)),
    # ---- Volume state ----------------------------------------------------
    # Isotonic loss empties the extracellular space; free water moves tonicity.
    _r("isotonic_deficit", ("extracellular_water", "volume_loss_drive", "sodium_loss_drive"), "L",
       lambda v: _clamp(v["extracellular_water"]
                        * (0.26 * v["volume_loss_drive"] + 0.12 * v["sodium_loss_drive"]), 0, 12)),
    _r("free_water_balance", ("total_body_water", "water_retention_drive", "free_water_loss_drive"), "L",
       lambda v: _clamp(v["total_body_water"]
                        * (0.20 * v["water_retention_drive"] - 0.085 * v["free_water_loss_drive"]),
                        -14, 14)),
    _r("haemorrhage_volume", ("blood_volume", "blood_loss_drive"), "L",
       lambda v: _clamp(0.32 * v["blood_volume"] * v["blood_loss_drive"], 0, 5)),
    # Plasma refills after a bleed, which is why the haemoglobin falls late.
    # The fraction of the circulating volume shed. Cells and plasma leave
    # together, so the haemoglobin does not move at first; plasma is then
    # replaced and the cell deficit is what remains.
    _r("blood_loss_fraction", ("haemorrhage_volume", "blood_volume"), "1",
       lambda v: _clamp(v["haemorrhage_volume"] / v["blood_volume"], 0, 0.45)),
    _r("plasma_refill", ("acute_hours",), "1",
       lambda v: _clamp(-math.expm1(-v["acute_hours"] / 10), 0, 1)),
    _r("volume_deficit_fraction", ("isotonic_deficit", "extracellular_water"), "1",
       lambda v: _clamp(v["isotonic_deficit"] / v["extracellular_water"], 0, 1)),
    # Two different facts, and one variable used to stand for both. What the
    # circulation feels is the whole extracellular deficit. What a blood count
    # measures is the plasma that is left, and the interstitium keeps refilling it,
    # so the blood concentrates far less than the deficit itself and the effect
    # saturates: a dry patient is tachycardic and slow to refill long before the
    # haemoglobin has moved much. A bleed takes plasma directly, so its term is
    # not buffered on either side.
    _r("circulating_volume_ratio",
       ("extracellular_water", "volume_deficit_fraction", "blood_loss_fraction",
        "free_water_balance", "plasma_refill", "plasma_expansion_drive"), "1",
       lambda v: _clamp(1
                        - 1.33 * v["volume_deficit_fraction"]
                        - v["blood_loss_fraction"] * (1 - v["plasma_refill"])
                        + 0.55 * v["free_water_balance"] / v["extracellular_water"]
                        + 0.18 * v["plasma_expansion_drive"], 0.35, 1.45)),
    _r("plasma_volume_ratio",
       ("extracellular_water", "volume_deficit_fraction", "blood_loss_fraction",
        "free_water_balance", "plasma_refill", "plasma_expansion_drive"), "1",
       lambda v: _clamp(1
                        - _saturate(0.55 * v["volume_deficit_fraction"]
                                    - 0.55 * min(0.0, v["free_water_balance"])
                                    / v["extracellular_water"], 0.22)
                        - v["blood_loss_fraction"] * (1 - v["plasma_refill"])
                        + 0.55 * max(0.0, v["free_water_balance"]) / v["extracellular_water"]
                        + 0.18 * v["plasma_expansion_drive"], 0.5, 1.45)),
    _r("dilution_factor", ("plasma_volume_ratio",), "1",
       lambda v: _clamp(v["plasma_volume_ratio"], 0.5, 1.5)),
    # ---- Iron and the marrow --------------------------------------------
    _r("iron_stores", ("iron_deficit_drive",), "1",
       lambda v: _clamp(1 - v["iron_deficit_drive"], 0, 1)),
    # Stores and supply are different facts. Ferritin reports the stores; the
    # marrow lives on what reaches it, which once the stores are empty is
    # whatever the gut absorbs against the ongoing loss. This is why an empty
    # ferritin sits beside a haemoglobin of 109 for years in one patient and
    # beside 40 in another.
    # What the marrow would get with the stores completely empty: absorption
    # against the ongoing loss, and nothing else.
    _r("iron_supply_fraction", ("iron_absorption_reserve",), "1",
       lambda v: _clamp(0.315 * v["iron_absorption_reserve"] - 0.075, 0.02, 1.05)),
    _r("iron_availability", ("iron_stores", "iron_supply_fraction", "inflammation_drive"), "1",
       lambda v: _clamp((v["iron_stores"] + (1 - v["iron_stores"]) * v["iron_supply_fraction"])
                        * (1 - 0.6 * v["inflammation_drive"]), 0.02, 1.05)),
    # Failing kidneys make less erythropoietin; a low haemoglobin asks for more.
    # The surviving kidney keeps making erythropoietin until a good deal of it
    # has gone, which is why mild chronic kidney disease is not anaemic and
    # advanced disease is. Taken as a straight line from the first nephron lost,
    # a creatinine of 100 came with a haemoglobin of 121.
    _r("erythropoietin_drive", ("nephron_loss_drive", "tubular_drive"), "1",
       lambda v: _clamp((1 - 0.38 * _clamp((v["nephron_loss_drive"] - 0.22) / 0.78, 0, 1) ** 1.5)
                        * (1 - 0.1 * v["tubular_drive"]), 0.3, 1.6)),
    _r("marrow_output",
       ("marrow_reserve", "iron_availability", "inflammation_drive", "marrow_suppression_drive",
        "megaloblastic_drive", "erythropoietin_drive", "undernutrition_drive", "thyroid_deficit_drive"), "1",
       lambda v: _clamp(v["marrow_reserve"]
                        * (1 - 0.93 * (1 - v["iron_availability"]) ** 2.6)
                        * (1 - 0.16 * v["inflammation_drive"])
                        * (1 - 0.62 * v["marrow_suppression_drive"])
                        * (1 - 0.42 * v["megaloblastic_drive"])
                        * (1 - 0.12 * v["undernutrition_drive"])
                        * (1 - 0.08 * v["thyroid_deficit_drive"])
                        * v["erythropoietin_drive"], 0.03, 1.3)),
    # A hypoproliferative anaemia takes weeks to appear, haemolysis days, and a
    # bleed shows only once plasma has refilled. Pneumonia on day one does not
    # come with the anaemia of chronic disease.
    _r("anaemia_progress", ("marrow_hours",), "1",
       lambda v: _clamp(-math.expm1(-v["marrow_hours"] / 504), 0, 1)),
    _r("haemolysis_progress", ("haemolysis_hours",), "1",
       lambda v: _clamp(-math.expm1(-v["haemolysis_hours"] / 168), 0, 1)),
    _r("red_cell_mass_ratio",
       ("marrow_output", "haemolysis_drive", "haemolysis_progress", "blood_loss_fraction",
        "anaemia_progress"), "1",
       lambda v: _clamp(1 - (1 - v["marrow_output"]) * v["anaemia_progress"]
                        - 0.46 * v["haemolysis_drive"] * v["haemolysis_progress"]
                        - v["blood_loss_fraction"], 0.04, 1.2)),
    # ---- Full blood count ------------------------------------------------
    # Concentration, not mass: dehydration raises it and water retention lowers it.
    _r("haemoglobin", ("baseline_haemoglobin", "red_cell_mass_ratio", "dilution_factor"), "g/L",
       lambda v: _clamp(v["baseline_haemoglobin"] * v["red_cell_mass_ratio"] / v["dilution_factor"],
                        10, 225)),
    _r("mcv", ("baseline_mcv", "iron_stores", "megaloblastic_drive", "alcohol_drive",
               "inflammation_drive", "thyroid_deficit_drive", "anaemia_progress"), "fL",
       lambda v: _clamp(v["baseline_mcv"]
                        + (- 20 * (1 - v["iron_stores"]) + 11 * v["megaloblastic_drive"]
                           - 2.5 * v["inflammation_drive"]) * v["anaemia_progress"]
                        + 4.5 * v["alcohol_drive"] + 1.5 * v["thyroid_deficit_drive"], 58, 128)),
    _r("red_cells", ("haemoglobin", "mcv", "mchc"), "10^12/L",
       lambda v: _clamp(v["haemoglobin"] * 100 / (v["mchc"] * v["mcv"] / 10), 0.15, 15.6)),
    _r("mchc", ("iron_stores", "megaloblastic_drive", "anaemia_progress"), "g/L",
       lambda v: _clamp(338 + (- 32 * (1 - v["iron_stores"]) + 6 * v["megaloblastic_drive"])
                        * v["anaemia_progress"], 250, 400)),
    _r("haematocrit", ("red_cells", "mcv"), "%",
       lambda v: _clamp(v["red_cells"] * v["mcv"] / 10, 1.0, 200)),
    _r("mch", ("haemoglobin", "red_cells"), "pg",
       lambda v: _clamp(v["haemoglobin"] / v["red_cells"], 14.4, 51.3)),
    _r("white_cells", ("baseline_white_cells", "infection_drive", "inflammation_drive",
                       "marrow_suppression_drive", "cortisol_loss_drive"), "10^9/L",
       lambda v: _clamp(v["baseline_white_cells"]
                        * (1 + 1.8 * v["infection_drive"] + 0.22 * v["inflammation_drive"]
                           - 0.55 * v["marrow_suppression_drive"] - 0.12 * v["cortisol_loss_drive"]),
                        0.8, 45)),
    _r("neutrophil_fraction", ("infection_drive", "inflammation_drive", "cortisol_loss_drive"), "1",
       lambda v: _clamp(0.60 + 0.22 * v["infection_drive"] + 0.06 * v["inflammation_drive"]
                        - 0.12 * v["cortisol_loss_drive"], 0.2, 0.95)),
    _r("platelets", ("baseline_platelets", "iron_stores", "inflammation_drive", "synthetic_drive",
                     "marrow_suppression_drive", "infection_drive"), "10^9/L",
       lambda v: _clamp(v["baseline_platelets"]
                        * (1 + 0.30 * (1 - v["iron_stores"]) + 0.26 * v["inflammation_drive"]
                           - 0.45 * v["synthetic_drive"] - 0.6 * v["marrow_suppression_drive"]
                           - 0.15 * v["infection_drive"]), 10, 950)),
    _r("reticulocyte_fraction",
       ("haemolysis_drive", "blood_loss_drive", "plasma_refill", "iron_availability",
        "marrow_suppression_drive", "megaloblastic_drive", "marrow_turnover"), "%",
       lambda v: _clamp(v["marrow_turnover"]
                        * (1.0 + 9 * v["haemolysis_drive"] + 6 * v["blood_loss_drive"] * v["plasma_refill"])
                        * (0.3 + 0.7 * v["iron_availability"])
                        * (1 - 0.8 * v["marrow_suppression_drive"])
                        * (1 - 0.6 * v["megaloblastic_drive"]), 0.1, 28)),
    _r("ferritin", ("baseline_ferritin", "iron_stores", "inflammation_drive", "hepatocellular_drive",
                    "infection_drive"), "ug/L",
       lambda v: _clamp(v["baseline_ferritin"] * (0.02 + 0.98 * v["iron_stores"] ** 2.5)
                        * (1 + 4.5 * v["inflammation_drive"] + 1.5 * v["infection_drive"]
                           + 1.2 * v["hepatocellular_drive"]), 2, 2000)),
    _r("serum_iron", ("baseline_serum_iron", "iron_availability", "inflammation_drive",
                      "infection_drive"), "umol/L",
       lambda v: _clamp(v["baseline_serum_iron"] * v["iron_availability"]
                        * (1 - 0.35 * v["inflammation_drive"])
                        * (1 - 0.3 * v["infection_drive"]), 0.5, 45)),
    _r("transferrin", ("baseline_transferrin", "iron_stores", "inflammation_drive",
                       "undernutrition_drive", "synthetic_drive"), "g/L",
       lambda v: _clamp(v["baseline_transferrin"] + 0.95 * (1 - v["iron_stores"])
                        - 0.6 * v["inflammation_drive"] - 0.5 * v["undernutrition_drive"]
                        - 0.5 * v["synthetic_drive"], 1.1, 4.6)),
    # Transferrin in g/L converted to an approximate binding capacity.
    _r("total_iron_binding_capacity", ("transferrin",), "umol/L",
       lambda v: _clamp(25.1 * v["transferrin"], 28, 116)),
    _r("transferrin_saturation", ("serum_iron", "total_iron_binding_capacity"), "%",
       lambda v: _clamp(100 * v["serum_iron"] / v["total_iron_binding_capacity"], 1, 95)),
    # A population of cells of mixed age and size: iron deficiency and a
    # megaloblastic process both widen it, and a transfused or mixed picture
    # widens it further than either alone.
    _r("red_cell_distribution_width",
       ("baseline_cell_width", "iron_stores", "megaloblastic_drive", "haemolysis_drive",
        "reticulocyte_fraction", "anaemia_progress"), "%",
       lambda v: _clamp(v["baseline_cell_width"]
                        + (3.0 * (1 - v["iron_stores"]) + 3.5 * v["megaloblastic_drive"]
                           + 6 * (1 - v["iron_stores"]) * v["megaloblastic_drive"])
                        * v["anaemia_progress"]
                        + 0.9 * v["haemolysis_drive"]
                        + 0.12 * max(0.0, v["reticulocyte_fraction"] - 2.5), 10.5, 26)),
    _r("soluble_transferrin_receptor", ("iron_stores", "haemolysis_drive", "marrow_output"), "mg/L",
       lambda v: _clamp(1.3 + 2.4 * (1 - v["iron_stores"]) + 0.9 * v["haemolysis_drive"]
                        - 0.3 * max(0.0, 1 - v["marrow_output"]), 0.8, 9)),
    _r("c_reactive_protein", ("inflammation_drive", "infection_drive", "consolidation_drive",
                              "synthetic_drive"), "mg/L",
       lambda v: _clamp((1.5 + 55 * v["inflammation_drive"] + 140 * v["infection_drive"]
                         + 40 * v["consolidation_drive"]) * (1 - 0.5 * v["synthetic_drive"]),
                        0.2, 420)),
    _r("calculated_osmolarity", ("sodium", "glucose", "urea"), "mOsm/L",
       lambda v: _clamp(2 * v["sodium"] + v["glucose"] + v["urea"], 200, 400)),
    _r("effective_osmolarity", ("sodium", "glucose"), "mOsm/L",
       lambda v: _clamp(2 * v["sodium"] + v["glucose"], 195, 390)),
    _r("serum_osmolality", ("calculated_osmolarity", "ketones", "lactate"), "mOsm/kg",
       lambda v: _clamp(v["calculated_osmolarity"] + 2 + 0.3 * v["ketones"] + 0.2 * v["lactate"],
                        200, 400)),
    _r("lactate_dehydrogenase", ("haemolysis_drive", "hepatocellular_drive", "consolidation_drive"), "U/L",
       lambda v: _clamp(180 * (1 + 4.5 * v["haemolysis_drive"] + 1.8 * v["hepatocellular_drive"]
                               + 0.5 * v["consolidation_drive"]), 90, 3000)),
    _r("haptoglobin", ("haemolysis_drive", "inflammation_drive", "synthetic_drive"), "g/L",
       lambda v: _clamp(1.3 * (1 - 0.97 * v["haemolysis_drive"]) * (1 + 0.5 * v["inflammation_drive"])
                        * (1 - 0.5 * v["synthetic_drive"]), 0.01, 3)),
    # ---- Heart and circulation ------------------------------------------
    _r("contractility", ("systolic_drive", "thyroid_deficit_drive", "cortisol_loss_drive"), "1",
       lambda v: _clamp((1 - 0.62 * v["systolic_drive"]) * (1 - 0.12 * v["thyroid_deficit_drive"])
                        * (1 - 0.1 * v["cortisol_loss_drive"]), 0.3, 1.05)),
    _r("filling_capacity", ("filling_drive",), "1",
       lambda v: _clamp(1 - 0.55 * v["filling_drive"], 0.4, 1.05)),
    _r("stroke_volume_ratio", ("contractility", "filling_capacity", "circulating_volume_ratio"), "1",
       lambda v: _clamp(v["contractility"] * v["filling_capacity"]
                        * _clamp(v["circulating_volume_ratio"], 0.7, 1.12), 0.2, 1.3)),
    # Anything that raises tissue oxygen demand, or lowers what the blood can
    # carry, asks the heart for more beats.
    _r("oxygen_demand", ("haemoglobin", "baseline_haemoglobin", "temperature", "baseline_temperature",
                         "thyroid_excess_drive", "thyroid_deficit_drive", "infection_drive"), "1",
       lambda v: _clamp(1
                        + 0.80 * max(0.0, 1 - v["haemoglobin"] / v["baseline_haemoglobin"])
                        + 0.09 * max(0.0, v["temperature"] - v["baseline_temperature"])
                        + 0.35 * v["thyroid_excess_drive"] - 0.26 * v["thyroid_deficit_drive"]
                        + 0.12 * v["infection_drive"], 0.7, 2.4)),
    _r("heart_rate", ("baseline_heart_rate", "oxygen_demand", "stroke_volume_ratio",
                      "volume_loss_drive", "blood_loss_drive", "hypoxic_drive", "acidosis_shift",
                      "obstruction_drive", "thyroid_excess_drive"), "1/min",
       lambda v: _clamp(v["baseline_heart_rate"]
                        * (1 + 0.72 * (v["oxygen_demand"] - 1)
                           + 0.45 * max(0.0, 1 - v["stroke_volume_ratio"])
                           + 0.18 * v["volume_loss_drive"] + 0.22 * v["blood_loss_drive"]
                           + 0.19 * v["hypoxic_drive"] + 0.08 * max(0.0, v["acidosis_shift"])
                           + 0.2 * v["obstruction_drive"]
                           + 0.32 * v["thyroid_excess_drive"]),
                        35, 190)),
    _r("cardiac_output", ("baseline_cardiac_output", "stroke_volume_ratio", "heart_rate",
                          "baseline_heart_rate"), "L/min",
       lambda v: _clamp(v["baseline_cardiac_output"] * v["stroke_volume_ratio"]
                        * v["heart_rate"] / v["baseline_heart_rate"], 1.2, 14)),
    _r("filling_pressure_ratio", ("systolic_drive", "filling_drive", "congestion_drive",
                                  "circulating_volume_ratio"), "1",
       lambda v: _clamp(1 + 1.7 * v["systolic_drive"] + 1.5 * v["filling_drive"]
                        + 1.1 * v["congestion_drive"]
                        + 1.4 * max(0.0, v["circulating_volume_ratio"] - 1.05)
                        - 0.6 * max(0.0, 0.95 - v["circulating_volume_ratio"]), 0.6, 5.5)),
    _r("natriuretic_peptide", ("baseline_natriuretic_peptide", "filling_pressure_ratio",
                               "age_years", "nephron_loss_drive"), "pg/mL",
       lambda v: _clamp(v["baseline_natriuretic_peptide"]
                        * (1 + 9.5 * max(0.0, v["filling_pressure_ratio"] - 1))
                        * (1 + 0.012 * max(0, v["age_years"] - 50))
                        * (1 + 0.8 * v["nephron_loss_drive"]), 4, 4200)),
    _r("ejection_fraction", ("contractility",), "%",
       lambda v: _clamp(10 + 52 * v["contractility"], 12, 75)),
    _r("filling_ratio_e_over_e_prime", ("filling_drive", "systolic_drive", "filling_pressure_ratio"), "1",
       lambda v: _clamp(7 + 9 * v["filling_drive"] + 3 * v["systolic_drive"]
                        + 2.5 * max(0.0, v["filling_pressure_ratio"] - 1), 4, 28)),
    _r("systolic_pressure", ("baseline_systolic", "stroke_volume_ratio", "volume_loss_drive",
                             "blood_loss_drive", "cortisol_loss_drive", "infection_drive"), "mmHg",
       lambda v: _clamp(v["baseline_systolic"]
                        * (1 - 0.30 * max(0.0, 1 - v["stroke_volume_ratio"])
                           - 0.14 * v["volume_loss_drive"] - 0.13 * v["blood_loss_drive"]
                           - 0.12 * v["cortisol_loss_drive"] - 0.20 * v["infection_drive"]), 58, 230)),
    _r("diastolic_pressure", ("baseline_diastolic", "volume_loss_drive", "blood_loss_drive",
                              "cortisol_loss_drive", "infection_drive", "systolic_pressure"), "mmHg",
       lambda v: _clamp(min(v["baseline_diastolic"]
                            * (1 - 0.16 * v["volume_loss_drive"] - 0.15 * v["blood_loss_drive"]
                               - 0.13 * v["cortisol_loss_drive"] - 0.26 * v["infection_drive"]),
                            v["systolic_pressure"] - 18), 30, 135)),
    _r("mean_arterial_pressure", ("systolic_pressure", "diastolic_pressure"), "mmHg",
       lambda v: _clamp((v["systolic_pressure"] + 2 * v["diastolic_pressure"]) / 3, 40, 165)),
    _r("postural_drop", ("volume_loss_drive", "blood_loss_drive", "cortisol_loss_drive",
                         "plasma_refill"), "mmHg",
       lambda v: _clamp(26 * v["volume_loss_drive"]
                        + 24 * v["blood_loss_drive"] * (1 - 0.4 * v["plasma_refill"])
                        + 18 * v["cortisol_loss_drive"], 0, 45)),
    _r("capillary_refill", ("circulating_volume_ratio", "cardiac_output",
                            "baseline_cardiac_output"), "s",
       lambda v: _clamp(1.6 + 4 * max(0.0, 0.95 - v["circulating_volume_ratio"])
                        + 1.6 * max(0.0, 1 - v["cardiac_output"] / v["baseline_cardiac_output"]), 1, 7)),
    _r("jugular_pressure", ("filling_pressure_ratio",), "cmH2O",
       lambda v: _clamp(3 + 4.5 * (v["filling_pressure_ratio"] - 1), 1, 22)),
    # ---- Kidney ----------------------------------------------------------
    # Chronic nephron loss is already at steady state; acute insults then
    # accumulate on top of it over the illness.
    _r("chronic_clearance", ("baseline_clearance", "nephron_loss_drive"), "L/h",
       lambda v: _clamp(v["baseline_clearance"] * (1 - 0.78 * v["nephron_loss_drive"]), 0.3, 9)),
    _r("baseline_mean_pressure", ("baseline_systolic", "baseline_diastolic"), "mmHg",
       lambda v: _clamp((v["baseline_systolic"] + 2 * v["baseline_diastolic"]) / 3, 68, 121)),
    _r("perfusion_pressure_ratio", ("mean_arterial_pressure", "baseline_mean_pressure"), "1",
       lambda v: _clamp(v["mean_arterial_pressure"] / v["baseline_mean_pressure"], 0.4, 1.3)),
    _r("renal_perfusion_factor", ("cardiac_output", "baseline_cardiac_output", "perfusion_loss_drive",
                                  "perfusion_pressure_ratio"), "1",
       lambda v: _clamp(_clamp(v["cardiac_output"] / v["baseline_cardiac_output"], 0.3, 1.0)
                        * (1 - 0.5 * v["perfusion_loss_drive"])
                        * _clamp(v["perfusion_pressure_ratio"], 0.55, 1.0), 0.15, 1.2)),
    _r("acute_clearance_fraction", ("renal_perfusion_factor", "tubular_drive"), "1",
       lambda v: _clamp(_clamp(v["renal_perfusion_factor"], 0.2, 1.05) * (1 - 0.68 * v["tubular_drive"]),
                        0.05, 1.05)),
    _r("effective_clearance", ("chronic_clearance", "acute_clearance_fraction"), "L/h",
       lambda v: _clamp(v["chronic_clearance"] * v["acute_clearance_fraction"], 0.05, 9)),
    _r("steady_creatinine", ("baseline_creatinine", "baseline_clearance", "chronic_clearance"), "umol/L",
       lambda v: _clamp(v["baseline_creatinine"] * v["baseline_clearance"] / v["chronic_clearance"],
                        45, 1400)),
    _r("creatinine", ("steady_creatinine", "chronic_clearance", "effective_clearance",
                      "total_body_water", "acute_hours", "undernutrition_drive"), "umol/L",
       lambda v: _clamp(kinetic_concentration(
           v["steady_creatinine"],
           v["steady_creatinine"] * v["chronic_clearance"] * (1 - 0.25 * v["undernutrition_drive"]),
           v["effective_clearance"], 0.6 * v["total_body_water"], v["acute_hours"]), 30, 1600)),
    # Urea is handled separately: it is reabsorbed when the kidney is dry and
    # produced faster after a bleed, so the ratio to creatinine carries
    # information without being pathognomonic.
    _r("urea_clearance_fraction", ("acute_clearance_fraction", "perfusion_loss_drive",
                                   "volume_loss_drive"), "1",
       lambda v: _clamp(v["acute_clearance_fraction"]
                        * (1 - 0.3 * v["perfusion_loss_drive"] - 0.2 * v["volume_loss_drive"]),
                        0.03, 1.05)),
    _r("urea_production_ratio", ("blood_loss_drive", "infection_drive", "synthetic_drive",
                                 "undernutrition_drive", "cortisol_loss_drive"), "1",
       lambda v: _clamp(1 + 0.55 * v["blood_loss_drive"] + 0.3 * v["infection_drive"]
                        - 0.55 * v["synthetic_drive"] - 0.3 * v["undernutrition_drive"]
                        - 0.1 * v["cortisol_loss_drive"], 0.3, 2.6)),
    _r("steady_urea_nitrogen", ("baseline_urea_nitrogen", "baseline_clearance", "chronic_clearance"),
       "mg/dL",
       lambda v: _clamp(v["baseline_urea_nitrogen"] * v["baseline_clearance"] / v["chronic_clearance"],
                        4, 260)),
    _r("urea_nitrogen", ("steady_urea_nitrogen", "chronic_clearance", "urea_clearance_fraction",
                         "urea_production_ratio", "total_body_water", "acute_hours"), "mg/dL",
       lambda v: _clamp(kinetic_concentration(
           10 * v["steady_urea_nitrogen"],
           10 * v["steady_urea_nitrogen"] * v["chronic_clearance"] * v["urea_production_ratio"],
           max(0.05, v["chronic_clearance"] * v["urea_clearance_fraction"]),
           0.9 * v["total_body_water"], v["acute_hours"]) / 10, 2, 300)),
    _r("urea", ("urea_nitrogen",), "mmol/L",
       lambda v: _clamp(v["urea_nitrogen"] * 0.357, 0.7, 107)),
    _r("retention_progress", ("acute_hours",), "1",
       lambda v: _clamp(-math.expm1(-v["acute_hours"] / 12), 0, 1)),
    _r("urine_output", ("baseline_urine_output", "perfusion_loss_drive", "tubular_drive",
                        "nephron_loss_drive", "free_water_loss_drive", "glucose_excess",
                        "water_retention_drive"), "mL/kg/h",
       lambda v: _clamp(v["baseline_urine_output"]
                        * (1 - 0.6 * v["perfusion_loss_drive"]) * (1 - 0.42 * v["tubular_drive"])
                        * (1 - 0.2 * v["nephron_loss_drive"]) * (1 - 0.25 * v["water_retention_drive"])
                        * (1 + 1.6 * v["free_water_loss_drive"] + 0.07 * v["glucose_excess"]),
                        0.02, 4.5)),
    # A dry kidney holds sodium back; an injured one cannot.
    _r("sodium_avidity", ("perfusion_loss_drive", "volume_loss_drive", "tubular_drive",
                          "aldosterone_loss_drive", "nephron_loss_drive"), "1",
       lambda v: _clamp((0.22 + 0.80 * max(v["perfusion_loss_drive"], v["volume_loss_drive"]))
                        * (1 - 0.85 * v["tubular_drive"]) * (1 - 0.9 * v["aldosterone_loss_drive"])
                        * (1 - 0.35 * v["nephron_loss_drive"]), 0, 1)),
    # Vasopressin raises the urine sodium only in a patient whose circulation is
    # full. A dry patient holds on to salt however much water they are retaining,
    # which is the finding that separates the two kinds of hyponatraemia.
    _r("urine_sodium", ("sodium_avidity", "water_retention_drive", "volume_loss_drive",
                        "tubular_drive"), "mmol/L",
       lambda v: _clamp(85 * (1 - 0.95 * v["sodium_avidity"])
                        * (1 + 0.5 * max(0.0, v["water_retention_drive"]
                                         - v["volume_loss_drive"]))
                        + 30 * v["tubular_drive"], 1, 180)),
    _r("urine_osmolality", ("water_retention_drive", "free_water_loss_drive", "tubular_drive",
                            "nephron_loss_drive", "volume_loss_drive", "glucose_excess",
                            "concentrating_reserve"), "mOsm/kg",
       lambda v: _clamp((420 * v["concentrating_reserve"]
                         + 400 * v["water_retention_drive"] + 260 * v["volume_loss_drive"]
                         - 330 * v["free_water_loss_drive"])
                        * (1 - 0.45 * v["tubular_drive"]) * (1 - 0.3 * v["nephron_loss_drive"])
                        + 9 * v["glucose_excess"], 40, 1300)),
    _r("urine_specific_gravity", ("urine_osmolality", "glucose_excess"), "1",
       lambda v: _clamp(1 + v["urine_osmolality"] * 3.3e-5 + 0.0004 * v["glucose_excess"], 1.0, 1.06)),
    _r("fractional_sodium_excretion", ("sodium_avidity", "tubular_drive", "nephron_loss_drive"), "%",
       lambda v: _clamp(0.9 * (1 - 0.95 * v["sodium_avidity"]) + 3.2 * v["tubular_drive"]
                        + 1.2 * v["nephron_loss_drive"], 0.02, 12)),
    _r("urine_albumin_creatinine", ("nephron_loss_drive", "tubular_drive", "filling_pressure_ratio"),
       "mg/mmol",
       lambda v: _clamp(0.8 + 120 * v["nephron_loss_drive"] + 25 * v["tubular_drive"]
                        + 4 * max(0.0, v["filling_pressure_ratio"] - 1), 0.2, 600)),
    # ---- Glucose, tonicity and electrolytes -----------------------------
    _r("glucose", ("baseline_glucose", "insulin_deficit_drive", "cortisol_loss_drive",
                   "infection_drive", "undernutrition_drive"), "mmol/L",
       lambda v: _clamp(v["baseline_glucose"] + 32 * v["insulin_deficit_drive"]
                        - 1.4 * v["cortisol_loss_drive"] + 1.1 * v["infection_drive"]
                        - 0.8 * v["undernutrition_drive"], 1.5, 50)),
    _r("glucose_excess", ("glucose",), "mmol/L", lambda v: max(0.0, v["glucose"] - 10)),
    # Water first, then the dilutional effect of glucose on the measurement.
    _r("tonicity_sodium", ("baseline_sodium", "total_body_water", "free_water_balance",
                           "sodium_loss_drive", "aldosterone_loss_drive", "water_retention_drive"),
       "mmol/L",
       lambda v: _clamp(v["baseline_sodium"]
                        * v["total_body_water"] / max(1.0, v["total_body_water"] + v["free_water_balance"])
                        - 9 * v["sodium_loss_drive"] * (1 + 0.5 * v["water_retention_drive"])
                        - 8 * v["aldosterone_loss_drive"], 100, 185)),
    _r("sodium", ("tonicity_sodium", "glucose_excess", "glucose", "baseline_glucose"), "mmol/L",
       lambda v: _clamp(v["tonicity_sodium"] - 0.3 * max(0.0, v["glucose"] - 5.6), 98, 185)),
    _r("acidosis_shift", ("bicarbonate", "baseline_bicarbonate"), "1",
       lambda v: _clamp((v["baseline_bicarbonate"] - v["bicarbonate"]) / 8, -1.2, 1.6)),
    _r("potassium", ("baseline_potassium", "chronic_clearance", "baseline_clearance",
                     "acute_clearance_fraction", "retention_progress", "acidosis_shift",
                     "aldosterone_loss_drive", "insulin_deficit_drive", "acid_loss_drive",
                     "bicarbonate_loss_drive", "haemolysis_drive"), "mmol/L",
       lambda v: _clamp(v["baseline_potassium"]
                        + 1.5 * (1 - v["chronic_clearance"] * v["acute_clearance_fraction"]
                                 / v["baseline_clearance"]) * v["retention_progress"]
                        + 0.45 * max(0.0, v["acidosis_shift"])
                        + 1.1 * v["aldosterone_loss_drive"]
                        + 0.5 * v["insulin_deficit_drive"]
                        + 0.25 * v["haemolysis_drive"]
                        - 0.9 * v["acid_loss_drive"] - 0.5 * v["bicarbonate_loss_drive"],
                        1.8, 8.5)),
    _r("albumin", ("baseline_albumin", "synthetic_drive", "undernutrition_drive",
                   "inflammation_drive", "dilution_factor"), "g/L",
       lambda v: _clamp(v["baseline_albumin"] * (1 - 0.38 * v["synthetic_drive"])
                        * (1 - 0.42 * v["undernutrition_drive"])
                        * (1 - 0.16 * v["inflammation_drive"]) / v["dilution_factor"], 10, 60)),
    _r("globulin", ("baseline_globulin", "inflammation_drive", "synthetic_drive", "dilution_factor"),
       "g/L",
       lambda v: _clamp(v["baseline_globulin"] * (1 + 0.22 * v["inflammation_drive"]
                                                  + 0.25 * v["synthetic_drive"]) / v["dilution_factor"],
                        15, 60)),
    _r("total_protein", ("albumin", "globulin"), "g/L",
       lambda v: _clamp(v["albumin"] + v["globulin"], 30, 115)),
    _r("calcium", ("baseline_calcium", "albumin", "baseline_albumin", "nephron_loss_drive"), "mmol/L",
       lambda v: _clamp(v["baseline_calcium"] + 0.02 * (v["albumin"] - v["baseline_albumin"])
                        - 0.25 * v["nephron_loss_drive"], 1.3, 3.3)),
    _r("corrected_calcium", ("calcium", "albumin"), "mmol/L",
       lambda v: _clamp(v["calcium"] + 0.02 * (40 - v["albumin"]), 1.3, 3.4)),
    _r("phosphate", ("baseline_phosphate", "nephron_loss_drive", "tubular_drive",
                     "undernutrition_drive", "insulin_deficit_drive"), "mmol/L",
       lambda v: _clamp(v["baseline_phosphate"] * (1 + 1.3 * v["nephron_loss_drive"]
                                                   + 0.5 * v["tubular_drive"]
                                                   + 0.3 * v["insulin_deficit_drive"]
                                                   - 0.3 * v["undernutrition_drive"]), 0.2, 4.2)),
    _r("magnesium", ("baseline_magnesium", "undernutrition_drive", "alcohol_drive",
                     "bicarbonate_loss_drive", "nephron_loss_drive"), "mmol/L",
       lambda v: _clamp(v["baseline_magnesium"] * (1 - 0.25 * v["undernutrition_drive"]
                                                   - 0.2 * v["alcohol_drive"]
                                                   - 0.15 * v["bicarbonate_loss_drive"]
                                                   + 0.3 * v["nephron_loss_drive"]), 0.3, 2.2)),
    # ---- Acid-base -------------------------------------------------------
    _r("uraemic_acid_load", ("nephron_loss_drive", "tubular_drive", "chronic_clearance",
                             "baseline_clearance"), "1",
       lambda v: _clamp(0.8 * max(v["nephron_loss_drive"], v["tubular_drive"])
                        * (1 - v["chronic_clearance"] / v["baseline_clearance"] * 0.4), 0, 1)),
    _r("ketones", ("ketone_drive", "insulin_deficit_drive", "undernutrition_drive"), "mmol/L",
       lambda v: _clamp(0.08 + 9 * v["ketone_drive"] + 0.4 * v["insulin_deficit_drive"]
                        + 0.6 * v["undernutrition_drive"], 0.02, 15)),
    # Perfusion failure is read from stroke volume and circulating volume, not
    # from cardiac output, which the heart rate (and so the acidosis) feeds.
    _r("lactate", ("lactate_drive", "stroke_volume_ratio", "circulating_volume_ratio", "infection_drive",
                   "hepatocellular_drive"), "mmol/L",
       lambda v: _clamp(0.9 + 8 * v["lactate_drive"]
                        + 3.2 * max(0.0, 1 - v["stroke_volume_ratio"])
                        + 1.5 * max(0.0, 0.92 - v["circulating_volume_ratio"])
                        + 0.6 * v["infection_drive"] + 0.8 * v["hepatocellular_drive"], 0.3, 18)),
    _r("unmeasured_anions", ("ketones", "lactate", "uraemic_acid_load", "albumin"), "mmol/L",
       lambda v: _clamp(5 + 1.85 * max(0.0, v["ketones"] - 0.3) + 1.3 * max(0.0, v["lactate"] - 1.0)
                        + 7 * v["uraemic_acid_load"] + 0.17 * v["albumin"], 4, 45)),
    _r("bicarbonate", ("baseline_bicarbonate", "ketones", "lactate", "uraemic_acid_load",
                       "bicarbonate_loss_drive", "acid_loss_drive", "aldosterone_loss_drive",
                       "retention_progress"), "mmol/L",
       lambda v: _clamp(v["baseline_bicarbonate"]
                        - (1.9 * max(0.0, v["ketones"] - 0.3) + 1.35 * max(0.0, v["lactate"] - 1.0)
                           + 8 * v["uraemic_acid_load"]) * (0.4 + 0.6 * v["retention_progress"])
                        - 10.5 * v["bicarbonate_loss_drive"] - 2.5 * v["aldosterone_loss_drive"]
                        + 13 * v["acid_loss_drive"], 4, 48)),
    # Chloride is derived last so that the measured gap is always consistent
    # with the acids actually present.
    _r("chloride", ("sodium", "bicarbonate", "unmeasured_anions"), "mmol/L",
       lambda v: _clamp(v["sodium"] - v["bicarbonate"] - v["unmeasured_anions"], 4, 180)),
    _r("anion_gap", ("sodium", "chloride", "bicarbonate"), "mmol/L",
       lambda v: _clamp(v["sodium"] - v["chloride"] - v["bicarbonate"], 2, 46)),
    # ---- Gas exchange ----------------------------------------------------
    _r("shunt_fraction", ("consolidation_drive", "congestion_drive", "obstruction_drive"), "1",
       lambda v: _clamp(0.02 + 0.26 * v["consolidation_drive"] + 0.22 * v["congestion_drive"]
                        + 0.1 * v["obstruction_drive"], 0.01, 0.6)),
    _r("hypoxic_drive", ("shunt_fraction", "obstruction_drive"), "1",
       lambda v: _clamp(3.2 * (v["shunt_fraction"] - 0.05) + 0.6 * v["obstruction_drive"], 0, 1)),
    # Lungs that are themselves diseased cannot buy off a metabolic acidosis.
    _r("ventilatory_capacity", ("hypoventilation_drive", "obstruction_drive", "consolidation_drive",
                                "undernutrition_drive"), "1",
       lambda v: _clamp((1 - 0.8 * v["hypoventilation_drive"]) * (1 - 0.45 * v["obstruction_drive"])
                        * (1 - 0.2 * v["consolidation_drive"]) * (1 - 0.1 * v["undernutrition_drive"]),
                        0.1, 1.05)),
    # An obstructed patient breathes harder and blows carbon dioxide off; only
    # when the work of breathing outruns what the muscles can keep up does it
    # start to rise. That is why a mild attack is hypocapnic, a normal carbon
    # dioxide in a severe attack is the ominous finding, and a high one marks a
    # life-threatening attack. Wasted muscles tire sooner.
    _r("respiratory_fatigue", ("obstruction_drive", "undernutrition_drive"), "1",
       lambda v: _clamp((v["obstruction_drive"] - 0.80 + 0.1 * v["undernutrition_drive"]) / 0.2,
                        0, 1)),
    _r("arterial_pco2", ("bicarbonate", "baseline_bicarbonate", "ventilatory_capacity",
                         "hypoventilation_drive", "obstruction_drive", "hypoxic_drive",
                         "infection_drive", "respiratory_fatigue"), "mmHg",
       lambda v: _clamp(40
                        + 1.15 * (v["bicarbonate"] - v["baseline_bicarbonate"]) * v["ventilatory_capacity"]
                        - (8 * v["hypoxic_drive"] + 3 * v["infection_drive"]) * v["ventilatory_capacity"]
                        + 26 * v["hypoventilation_drive"]
                        - 2.5 * v["obstruction_drive"] * (1 - v["respiratory_fatigue"])
                        + 16 * v["obstruction_drive"] * v["respiratory_fatigue"], 12, 110)),
    _r("arterial_ph", ("bicarbonate", "arterial_pco2"), "1",
       lambda v: _clamp(6.1 + math.log10(v["bicarbonate"] / (0.0301 * v["arterial_pco2"])), 6.1, 8.3)),
    _r("alveolar_po2", ("arterial_pco2",), "mmHg",
       lambda v: _clamp(149.7 - v["arterial_pco2"] / 0.8, 20, 150)),
    _r("alveolar_arterial_gradient",
       ("age_years", "shunt_fraction", "obstruction_drive", "respiratory_fatigue"), "mmHg",
       lambda v: _clamp(v["age_years"] / 4 + 4 + 175 * max(0.0, v["shunt_fraction"] - 0.03)
                        + 25 * v["obstruction_drive"]
                        * (1 - 0.6 * v["respiratory_fatigue"]), 4, 130)),
    _r("arterial_po2", ("alveolar_po2", "alveolar_arterial_gradient"), "mmHg",
       lambda v: _clamp(v["alveolar_po2"] - v["alveolar_arterial_gradient"], 25, 135)),
    _r("p50", ("arterial_ph", "temperature"), "mmHg",
       lambda v: _clamp(26.8 * (1 + 1.1 * (7.4 - v["arterial_ph"]) + 0.02 * (v["temperature"] - 37)),
                        18, 38)),
    _r("arterial_saturation", ("arterial_po2", "p50"), "%",
       lambda v: _clamp(100 / (1 + (v["p50"] / v["arterial_po2"]) ** 2.7), 40, 100)),
    # The bedside probe and the arterial sample measure the same quantity by
    # different methods. A probe reads a little high, which is why a well
    # patient's recorded saturation is 99 or 100 and their arterial sample is 97.
    _r("pulse_oximetry", ("arterial_saturation",), "%",
       lambda v: _clamp(v["arterial_saturation"] + 2.6 - 0.02 * (100 - v["arterial_saturation"]),
                        40, 100)),
    _r("oxygen_delivery_ratio", ("haemoglobin", "baseline_haemoglobin", "arterial_saturation",
                                 "cardiac_output", "baseline_cardiac_output"), "1",
       lambda v: _clamp(v["haemoglobin"] / v["baseline_haemoglobin"] * v["arterial_saturation"] / 97
                        * v["cardiac_output"] / v["baseline_cardiac_output"], 0.1, 2)),
    _r("respiratory_rate", ("baseline_respiratory_rate", "hypoxic_drive", "acidosis_shift",
                            "temperature", "baseline_temperature", "ventilatory_capacity",
                            "congestion_drive", "obstruction_drive",
                            "hypoventilation_drive", "respiratory_fatigue"), "1/min",
       lambda v: _clamp(v["baseline_respiratory_rate"]
                        + (11 * v["hypoxic_drive"] + 9 * max(0.0, v["acidosis_shift"])
                           + 1.8 * max(0.0, v["temperature"] - v["baseline_temperature"])
                           + 4 * v["congestion_drive"]
                           + 7 * v["obstruction_drive"]) * (0.5 + 0.5 * v["ventilatory_capacity"])
                        - 6.5 * v["hypoventilation_drive"]
                        - 9 * v["respiratory_fatigue"] * v["obstruction_drive"],
                        7, 46)),
    _r("peak_flow_ratio", ("obstruction_drive", "age_years"), "1",
       lambda v: _clamp((1 - 0.62 * v["obstruction_drive"]) * (1 - 0.001 * max(0, v["age_years"] - 40)),
                        0.2, 1.1)),
    # ---- Liver -----------------------------------------------------------
    _r("hepatic_function", ("hepatocellular_drive", "synthetic_drive", "cholestasis_drive"), "1",
       lambda v: _clamp((1 - 0.5 * v["hepatocellular_drive"]) * (1 - 0.6 * v["synthetic_drive"])
                        * (1 - 0.15 * v["cholestasis_drive"]), 0.15, 1.05)),
    _r("alanine_aminotransferase", ("baseline_alanine_aminotransferase", "hepatocellular_drive",
                                    "cholestasis_drive", "congestion_drive"), "U/L",
       lambda v: _clamp(v["baseline_alanine_aminotransferase"]
                        * (1 + 30 * v["hepatocellular_drive"] + 2.5 * v["cholestasis_drive"]
                           + 1.5 * v["congestion_drive"]), 5, 3200)),
    _r("aspartate_aminotransferase", ("alanine_aminotransferase", "alcohol_drive",
                                      "haemolysis_drive"), "U/L",
       lambda v: _clamp(v["alanine_aminotransferase"] * (0.9 + 1.2 * v["alcohol_drive"])
                        + 40 * v["haemolysis_drive"], 5, 3600)),
    _r("alkaline_phosphatase", ("baseline_alkaline_phosphatase", "cholestasis_drive",
                                "hepatocellular_drive"), "U/L",
       lambda v: _clamp(v["baseline_alkaline_phosphatase"]
                        * (1 + 3.4 * v["cholestasis_drive"] + 0.4 * v["hepatocellular_drive"]),
                        25, 1100)),
    _r("gamma_glutamyl_transferase", ("baseline_gamma_glutamyl_transferase", "cholestasis_drive",
                                      "alcohol_drive", "hepatocellular_drive"), "U/L",
       lambda v: _clamp(v["baseline_gamma_glutamyl_transferase"]
                        * (1 + 5 * v["cholestasis_drive"] + 2.6 * v["alcohol_drive"]
                           + 0.8 * v["hepatocellular_drive"]), 5, 1400)),
    _r("conjugated_bilirubin", ("baseline_bilirubin", "cholestasis_drive", "hepatocellular_drive"),
       "umol/L",
       lambda v: _clamp(0.3 * v["baseline_bilirubin"]
                        * (1 + 22 * v["cholestasis_drive"] + 6 * v["hepatocellular_drive"]),
                        0.5, 400)),
    _r("unconjugated_bilirubin", ("baseline_bilirubin", "haemolysis_drive", "hepatic_function"),
       "umol/L",
       lambda v: _clamp(0.7 * v["baseline_bilirubin"] * (1 + 7 * v["haemolysis_drive"])
                        / max(0.2, v["hepatic_function"]), 1, 260)),
    _r("total_bilirubin", ("conjugated_bilirubin", "unconjugated_bilirubin"), "umol/L",
       lambda v: _clamp(v["conjugated_bilirubin"] + v["unconjugated_bilirubin"], 2, 620)),
    _r("prothrombin_ratio", ("synthetic_drive", "hepatocellular_drive", "undernutrition_drive"), "1",
       lambda v: _clamp(1 + 1.9 * v["synthetic_drive"] + 0.4 * v["hepatocellular_drive"]
                        + 0.15 * v["undernutrition_drive"], 0.85, 7)),
    # ---- Endocrine -------------------------------------------------------
    _r("free_thyroxine", ("baseline_free_thyroxine", "thyroid_deficit_drive", "thyroid_excess_drive"),
       "pmol/L",
       lambda v: _clamp(v["baseline_free_thyroxine"] * (1 - 0.78 * v["thyroid_deficit_drive"])
                        * (1 + 1.9 * v["thyroid_excess_drive"]), 0.8, 80)),
    # Pituitary feedback is log-linear against free thyroxine.
    _r("thyrotropin", ("baseline_thyrotropin", "thyroid_deficit_drive", "thyroid_excess_drive"),
       "mIU/L",
       lambda v: _clamp(v["baseline_thyrotropin"] * 10 ** (1.9 * v["thyroid_deficit_drive"]
                                                           - 2.6 * v["thyroid_excess_drive"]),
                        0.003, 140)),
    _r("cortisol", ("baseline_cortisol", "cortisol_loss_drive", "infection_drive"), "nmol/L",
       lambda v: _clamp(v["baseline_cortisol"] * (1 - 0.88 * v["cortisol_loss_drive"])
                        * (1 + 0.6 * v["infection_drive"]), 15, 1100)),
    _r("corticotropin", ("baseline_corticotropin", "acth_release_drive", "acth_suppression_drive",
                         "infection_drive"), "ng/L",
       lambda v: _clamp(v["baseline_corticotropin"] * (1 + 17 * v["acth_release_drive"])
                        * (1 - 0.85 * v["acth_suppression_drive"])
                        * (1 + 0.5 * v["infection_drive"]), 2, 1400)),
    _r("aldosterone", ("baseline_aldosterone", "aldosterone_loss_drive", "volume_loss_drive",
                       "potassium", "baseline_potassium"), "pmol/L",
       lambda v: _clamp(v["baseline_aldosterone"] * (1 - 0.93 * v["aldosterone_loss_drive"])
                        * (1 + 0.9 * v["volume_loss_drive"]
                           + 0.3 * max(0.0, v["potassium"] - v["baseline_potassium"])), 20, 1800)),
    _r("renin_activity", ("aldosterone_loss_drive", "volume_loss_drive", "sodium_avidity",
                          "nephron_loss_drive"), "ug/L/h",
       lambda v: _clamp(1.0 * (1 + 9 * v["aldosterone_loss_drive"] + 3 * v["volume_loss_drive"]
                               + 1.5 * v["sodium_avidity"]) * (1 - 0.3 * v["nephron_loss_drive"]),
                        0.1, 35)),
    # ---- Temperature and whole-body signs --------------------------------
    _r("temperature", ("baseline_temperature", "infection_drive", "inflammation_drive",
                       "thyroid_deficit_drive", "thyroid_excess_drive"), "Cel",
       lambda v: _clamp(v["baseline_temperature"] + 2.4 * v["infection_drive"]
                        + 0.35 * v["inflammation_drive"] - 0.6 * v["thyroid_deficit_drive"]
                        + 0.5 * v["thyroid_excess_drive"], 34.2, 41.8)),
    _r("oedema_score", ("filling_pressure_ratio", "albumin", "water_retention_drive",
                        "nephron_loss_drive"), "1",
       lambda v: _clamp(0.42 * max(0.0, v["filling_pressure_ratio"] - 1.2)
                        + 0.9 * max(0.0, (32 - v["albumin"]) / 22)
                        + 0.25 * v["water_retention_drive"] + 0.2 * v["nephron_loss_drive"], 0, 1)),
    # ---- Symptoms --------------------------------------------------------
    # The interview and the presenting complaint read these, so a patient
    # never has to be told in advance which questions they can answer.
    _r("symptom_dyspnoea", ("oxygen_delivery_ratio", "congestion_drive", "obstruction_drive",
                            "consolidation_drive", "acidosis_shift", "arterial_saturation"), "1",
       lambda v: _clamp(1.1 * max(0.0, 1 - v["oxygen_delivery_ratio"])
                        + 0.55 * v["congestion_drive"] + 0.6 * v["obstruction_drive"]
                        + 0.45 * v["consolidation_drive"] + 0.3 * max(0.0, v["acidosis_shift"])
                        + 0.04 * max(0.0, 94 - v["arterial_saturation"]), 0, 1)),
    _r("symptom_fatigue", ("haemoglobin", "baseline_haemoglobin", "uraemic_acid_load",
                           "cortisol_loss_drive", "thyroid_deficit_drive", "undernutrition_drive",
                           "sodium", "inflammation_drive"), "1",
       lambda v: _clamp(1.4 * max(0.0, 1 - v["haemoglobin"] / v["baseline_haemoglobin"])
                        + 0.5 * v["uraemic_acid_load"] + 0.55 * v["cortisol_loss_drive"]
                        + 0.5 * v["thyroid_deficit_drive"] + 0.4 * v["undernutrition_drive"]
                        + 0.3 * v["inflammation_drive"]
                        + 0.05 * max(0.0, 132 - v["sodium"]), 0, 1)),
    _r("symptom_chest_pain", ("consolidation_drive", "congestion_drive", "oxygen_delivery_ratio"), "1",
       lambda v: _clamp(0.6 * v["consolidation_drive"] + 0.25 * v["congestion_drive"]
                        + 0.4 * max(0.0, 0.75 - v["oxygen_delivery_ratio"]), 0, 1)),
    _r("symptom_cough", ("consolidation_drive", "congestion_drive", "obstruction_drive",
                         "tobacco_drive"), "1",
       lambda v: _clamp(0.85 * v["consolidation_drive"] + 0.5 * v["congestion_drive"]
                        + 0.55 * v["obstruction_drive"] + 0.35 * v["tobacco_drive"], 0, 1)),
    _r("symptom_sputum", ("consolidation_drive", "infection_drive", "tobacco_drive",
                          "congestion_drive"), "1",
       lambda v: _clamp(0.8 * v["consolidation_drive"] + 0.3 * v["infection_drive"]
                        + 0.3 * v["tobacco_drive"] + 0.2 * v["congestion_drive"], 0, 1)),
    _r("symptom_fever", ("temperature", "baseline_temperature", "infection_drive"), "1",
       lambda v: _clamp(1.3 * max(0.0, v["temperature"] - v["baseline_temperature"] - 0.2)
                        + 0.3 * v["infection_drive"], 0, 1)),
    _r("symptom_thirst", ("volume_loss_drive", "tonicity_sodium", "glucose_excess",
                          "free_water_loss_drive"), "1",
       lambda v: _clamp(0.8 * v["volume_loss_drive"] + 0.06 * max(0.0, v["tonicity_sodium"] - 143)
                        + 0.08 * v["glucose_excess"] + 0.6 * v["free_water_loss_drive"], 0, 1)),
    _r("symptom_polyuria", ("glucose_excess", "free_water_loss_drive", "urine_output",
                            "baseline_urine_output"), "1",
       lambda v: _clamp(0.1 * v["glucose_excess"] + 0.75 * v["free_water_loss_drive"]
                        + 0.8 * max(0.0, v["urine_output"] / v["baseline_urine_output"] - 1.15), 0, 1)),
    _r("symptom_nausea", ("uraemic_acid_load", "ketones", "cortisol_loss_drive", "sodium",
                          "hepatocellular_drive", "cholestasis_drive", "infection_drive"), "1",
       lambda v: _clamp(0.8 * v["uraemic_acid_load"] + 0.07 * max(0.0, v["ketones"] - 1)
                        + 0.6 * v["cortisol_loss_drive"] + 0.05 * max(0.0, 130 - v["sodium"])
                        + 0.5 * v["hepatocellular_drive"] + 0.35 * v["cholestasis_drive"]
                        + 0.3 * v["infection_drive"], 0, 1)),
    _r("symptom_confusion", ("sodium", "uraemic_acid_load", "arterial_saturation", "glucose",
                             "arterial_pco2", "infection_drive", "age_years"), "1",
       lambda v: _clamp(0.07 * max(0.0, 128 - v["sodium"]) + 0.05 * max(0.0, v["sodium"] - 155)
                        + 0.5 * v["uraemic_acid_load"]
                        + 0.05 * max(0.0, 90 - v["arterial_saturation"])
                        + 0.25 * max(0.0, 3.5 - v["glucose"])
                        + 0.03 * max(0.0, v["arterial_pco2"] - 55)
                        + 0.25 * v["infection_drive"] * (0.5 + 0.01 * max(0, v["age_years"] - 60)),
                        0, 1)),
    _r("symptom_dizziness", ("postural_drop", "haemoglobin", "baseline_haemoglobin", "glucose"), "1",
       lambda v: _clamp(0.035 * v["postural_drop"]
                        + 0.9 * max(0.0, 1 - v["haemoglobin"] / v["baseline_haemoglobin"] - 0.1)
                        + 0.3 * max(0.0, 3.5 - v["glucose"]), 0, 1)),
    _r("symptom_palpitations", ("heart_rate", "baseline_heart_rate", "thyroid_excess_drive",
                                "potassium"), "1",
       lambda v: _clamp(0.02 * max(0.0, v["heart_rate"] - v["baseline_heart_rate"] - 15)
                        + 0.5 * v["thyroid_excess_drive"]
                        + 0.2 * max(0.0, v["potassium"] - 6), 0, 1)),
    # Both deficiencies raise homocysteine; only the cobalamin arm raises
    # methylmalonic acid, which is how the two are separated when the blood
    # film and the red cell size look the same.
    _r("serum_cobalamin", ("baseline_cobalamin", "cobalamin_deficit_drive"), "pmol/L",
       lambda v: _clamp(v["baseline_cobalamin"] * (1 - 0.88 * v["cobalamin_deficit_drive"]),
                        15, 900)),
    _r("serum_folate", ("baseline_folate", "folate_deficit_drive", "alcohol_drive",
                        "undernutrition_drive"), "nmol/L",
       lambda v: _clamp(v["baseline_folate"] * (1 - 0.93 * v["folate_deficit_drive"])
                        * (1 - 0.3 * v["alcohol_drive"]) * (1 - 0.25 * v["undernutrition_drive"]),
                        0.5, 60)),
    _r("methylmalonic_acid", ("cobalamin_deficit_drive", "clearance_ratio"), "umol/L",
       lambda v: _clamp(0.15 * (1 + 14 * v["cobalamin_deficit_drive"] ** 1.4)
                        * (1 + 1.4 * max(0.0, 1 - v["clearance_ratio"])), 0.03, 25)),
    _r("homocysteine", ("cobalamin_deficit_drive", "folate_deficit_drive",
                        "clearance_ratio"), "umol/L",
       lambda v: _clamp(8.5 * (1 + 2.6 * v["cobalamin_deficit_drive"]
                               + 2.2 * v["folate_deficit_drive"])
                        * (1 + 0.9 * max(0.0, 1 - v["clearance_ratio"])), 3, 160)),
    _r("clearance_ratio", ("effective_clearance", "baseline_clearance"), "1",
       lambda v: _clamp(v["effective_clearance"] / v["baseline_clearance"], 0.01, 2.0)),
    # Subacute combined degeneration of the cord: a cobalamin deficiency harms
    # the posterior columns, a folate deficiency does not.
    _r("symptom_paraesthesia", ("cobalamin_deficit_drive", "anaemia_progress"), "1",
       lambda v: _clamp(v["cobalamin_deficit_drive"] * (0.25 + 0.75 * v["anaemia_progress"]),
                        0, 1)),
    _r("vibration_sense", ("cobalamin_deficit_drive", "anaemia_progress"), "1",
       lambda v: _clamp(1 - 0.9 * v["cobalamin_deficit_drive"] * v["anaemia_progress"], 0, 1)),
    _r("symptom_itch", ("cholestasis_drive", "uraemic_acid_load"), "1",
       lambda v: _clamp(0.9 * v["cholestasis_drive"] + 0.4 * v["uraemic_acid_load"], 0, 1)),
    _r("symptom_jaundice", ("total_bilirubin",), "1",
       lambda v: _clamp((v["total_bilirubin"] - 35) / 60, 0, 1)),
    _r("symptom_dark_urine", ("conjugated_bilirubin", "urine_osmolality", "haemolysis_drive"), "1",
       lambda v: _clamp((v["conjugated_bilirubin"] - 12) / 45
                        + 0.0008 * max(0.0, v["urine_osmolality"] - 700)
                        + 0.3 * v["haemolysis_drive"], 0, 1)),
    _r("symptom_pale_stool", ("cholestasis_drive", "conjugated_bilirubin"), "1",
       lambda v: _clamp(1.1 * v["cholestasis_drive"] * min(1.0, v["conjugated_bilirubin"] / 30), 0, 1)),
    _r("symptom_swelling", ("oedema_score",), "1", lambda v: _clamp(v["oedema_score"], 0, 1)),
    _r("symptom_salt_craving", ("aldosterone_loss_drive", "sodium"), "1",
       lambda v: _clamp(0.9 * v["aldosterone_loss_drive"] + 0.04 * max(0.0, 134 - v["sodium"]), 0, 1)),
    _r("symptom_weight_loss", ("undernutrition_drive", "thyroid_excess_drive", "cortisol_loss_drive",
                               "insulin_deficit_drive", "inflammation_drive"), "1",
       lambda v: _clamp(0.9 * v["undernutrition_drive"] + 0.6 * v["thyroid_excess_drive"]
                        + 0.5 * v["cortisol_loss_drive"] + 0.4 * v["insulin_deficit_drive"]
                        + 0.25 * v["inflammation_drive"], 0, 1)),
    _r("symptom_cold_intolerance", ("thyroid_deficit_drive", "haemoglobin", "baseline_haemoglobin"), "1",
       lambda v: _clamp(0.85 * v["thyroid_deficit_drive"]
                        + 0.5 * max(0.0, 1 - v["haemoglobin"] / v["baseline_haemoglobin"] - 0.15), 0, 1)),
    _r("symptom_heat_intolerance", ("thyroid_excess_drive",), "1",
       lambda v: _clamp(0.9 * v["thyroid_excess_drive"], 0, 1)),
    _r("symptom_pallor", ("haemoglobin", "baseline_haemoglobin", "circulating_volume_ratio"), "1",
       lambda v: _clamp(2.6 * max(0.0, 1 - v["haemoglobin"] / v["baseline_haemoglobin"] - 0.08)
                        + 0.3 * max(0.0, 0.9 - v["circulating_volume_ratio"]), 0, 1)),
    _r("symptom_abdominal_pain", ("cholestasis_drive", "hepatocellular_drive", "ketone_drive",
                                  "cortisol_loss_drive", "infection_drive"), "1",
       lambda v: _clamp(0.7 * v["cholestasis_drive"] + 0.45 * v["hepatocellular_drive"]
                        + 0.5 * v["ketone_drive"] + 0.4 * v["cortisol_loss_drive"]
                        + 0.2 * v["infection_drive"], 0, 1)),
)

RULES = _DRIVE_RULES + _PHYSIOLOGY_RULES

# Which clock each process runs on. A mechanism's consequences develop on the
# timescale of the process it drives, so a mechanism inherits the clocks of the
# loads it contributes to.
MARROW_LOADS = frozenset(("iron_deficit", "inflammation", "marrow_suppression", "megaloblastic",
                          "cobalamin_deficit", "folate_deficit",
                          "nephron_loss", "undernutrition", "thyroid_deficit"))
HAEMOLYSIS_LOADS = frozenset(("haemolysis",))
CLOCKS = ("marrow_hours", "haemolysis_hours", "acute_hours")


def clocks_of(mechanism):
    """The clocks a mechanism's own duration should set."""
    if mechanism not in MECHANISMS:
        raise ValueError("unknown mechanism: " + str(mechanism))
    loads = {effect.target[:-5] for effect in MECHANISMS[mechanism].effects}
    clocks = set()
    if loads & MARROW_LOADS:
        clocks.add("marrow_hours")
    if loads & HAEMOLYSIS_LOADS:
        clocks.add("haemolysis_hours")
    if loads - MARROW_LOADS - HAEMOLYSIS_LOADS:
        clocks.add("acute_hours")
    return frozenset(clocks)


OBSERVABLE_KEYS = tuple(sorted(DERIVED))
SYMPTOM_KEYS = tuple(sorted(name for name in DERIVED if name.startswith("symptom_")))


def evaluate(mechanisms, baselines=None):
    """Run one patient through the whole graph.

    `mechanisms` maps a mechanism id to a severity in (0, 1]. `baselines`
    overrides individual set-points by name. Unknown names fail closed.
    """
    if baselines is None:
        baselines = {}
    if not isinstance(baselines, Mapping):
        raise ValueError("invalid baseline mapping")
    unknown = set(baselines) - BASELINE_KEYS
    if unknown:
        raise ValueError("unknown baseline: " + ", ".join(sorted(unknown)))
    variables = {**VARIABLES,
                 **{key: replace(VARIABLES[key], baseline=value) for key, value in baselines.items()}}
    return compose(mechanisms, variables, MECHANISMS, RULES)
