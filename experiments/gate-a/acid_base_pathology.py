"""Bounded fictional metabolic acid-base composition, not clinical advice.

Two modeled acid-producing pathways can coexist. Serum concentrations,
anion gap and pH share one algebraic state; they are not independent
diagnosis switches. Coefficients except identified reference relations are
illustrative and not fitted to patient data.
"""
from __future__ import annotations

from dataclasses import replace
import math
from typing import Mapping

from pathology_composition import Component, Effect, Rule, Variable, compose
from respiratory_pathology import (reference_saturation, INSPIRED_O2, BAROMETRIC_PRESSURE,
                                    WATER_VAPOR_PRESSURE, RESPIRATORY_QUOTIENT)

KETOTIC = "ketotic_hyperglycaemic_drive"
LACTATE = "independent_lactate_drive"
ALBUMIN_GAP_COEFFICIENT = .25  # mmol/L per g/L relative to 40 g/L (Figge et al.)


def _compensated_pco2(v):
    # Empirical reference relationship for metabolic acidosis, not a medical
    # prediction or therapeutic target. Fade it in near baseline and allow
    # a bounded offset from the reference; cap at the pre-disorder baseline.
    target = 1.5 * v["arterial_bicarbonate"] + 8 + v["compensation_offset"]
    weight = min(1.0, v["acid_burden"] / 4)
    return v["baseline_pco2"] + weight * (min(v["baseline_pco2"], target) - v["baseline_pco2"])


VARIABLES = {
    "ketone_drive": Variable("1", 0, 1, 0),
    "lactate_drive": Variable("1", 0, 1, 0),
    "baseline_glucose": Variable("mmol/L", 4.5, 6.5, 5.2),
    "baseline_beta": Variable("mmol/L", .1, .8, .3),
    "baseline_lactate": Variable("mmol/L", .6, 1.5, 1),
    "secondary_lactate_response": Variable("mmol/L", 0, 3, 1.2),
    "ketone_acid_scale": Variable("1", .65, 1.35, 1.0),
    "lactate_acid_scale": Variable("1", .65, 1.1, .85),
    "other_acid_response": Variable("mmol/L", .3, 2, 1),
    "gap_retention": Variable("1", .55, 1.1, .9),
    "baseline_bicarbonate": Variable("mmol/L", 23, 26, 24),
    "baseline_pco2": Variable("mm[Hg]", 38, 42, 40),
    "compensation_offset": Variable("mm[Hg]", -1.5, 1.5, 0),
    "baseline_oxygen_gradient": Variable("mm[Hg]", 6, 14, 9),
    "baseline_gap": Variable("mmol/L", 8, 12, 10),
    "albumin": Variable("g/L", 26, 45, 40),
    "globulin": Variable("g/L", 24, 32, 28),
    "sodium": Variable("mmol/L", 134, 145, 140),
    "potassium": Variable("mmol/L", 3.5, 5.5, 4.2),
    "baseline_respiratory_rate": Variable("1/min", 14, 19, 17),
    "baseline_heart_rate": Variable("1/min", 62, 85, 75),
    "glucose": Variable("mmol/L", 4.5, 22),
    "beta_hydroxybutyrate": Variable("mmol/L", .1, 6.4),
    "lactate": Variable("mmol/L", .6, 9.1),
    "ketone_acid": Variable("mmol/L", 0, 7.5),
    "lactate_acid": Variable("mmol/L", 0, 8.3),
    "other_acid": Variable("mmol/L", 0, 2),
    "acid_burden": Variable("mmol/L", 0, 18),
    "arterial_bicarbonate": Variable("mmol/L", 5, 26),
    "arterial_pco2": Variable("mm[Hg]", 14, 42),
    "arterial_ph": Variable("1", 7.05, 7.55),
    "serum_total_co2": Variable("mmol/L", 5, 30),
    "target_gap": Variable("mmol/L", 4, 34),
    "chloride": Variable("mmol/L", 90, 130),
    "anion_gap": Variable("mmol/L", 4, 34),
    "corrected_anion_gap": Variable("mmol/L", 4, 40),
    "total_protein": Variable("g/L", 50, 77),
    "alveolar_po2": Variable("mm[Hg]", 95, 135),
    "arterial_po2": Variable("mm[Hg]", 70, 135),
    "arterial_saturation": Variable("%", 85, 100),
    "respiratory_rate": Variable("1/min", 14, 40),
    "heart_rate": Variable("1/min", 62, 125),
}
BASELINE_KEYS = {key for key, spec in VARIABLES.items() if spec.baseline is not None
                 and key not in {"ketone_drive", "lactate_drive"}}
COMPONENTS = {
    KETOTIC: Component((Effect("ketone_drive", "1", 1),)),
    LACTATE: Component((Effect("lactate_drive", "1", 1),)),
}
RULES = (
    Rule("glucose", ("baseline_glucose", "ketone_drive", "lactate_drive"), "mmol/L",
         lambda v: v["baseline_glucose"] + 12 * v["ketone_drive"] + 3 * v["lactate_drive"]),
    Rule("beta_hydroxybutyrate", ("baseline_beta", "ketone_drive"), "mmol/L",
         lambda v: v["baseline_beta"] + 5.5 * v["ketone_drive"]),
    # Ketotic stress can also contribute to lactate. High lactate alone is
    # not proof of separate hypoperfusion or a second etiology.
    Rule("lactate", ("baseline_lactate", "lactate_drive", "ketone_drive", "secondary_lactate_response"), "mmol/L",
         lambda v: v["baseline_lactate"] + 4.5 * v["lactate_drive"] +
         v["secondary_lactate_response"] * v["ketone_drive"]),
    Rule("ketone_acid", ("beta_hydroxybutyrate", "baseline_beta", "ketone_acid_scale"), "mmol/L",
         lambda v: max(0, v["beta_hydroxybutyrate"] - v["baseline_beta"]) * v["ketone_acid_scale"]),
    Rule("lactate_acid", ("lactate", "baseline_lactate", "lactate_acid_scale"), "mmol/L",
         lambda v: max(0, v["lactate"] - v["baseline_lactate"]) * v["lactate_acid_scale"]),
    Rule("other_acid", ("ketone_drive", "lactate_drive", "other_acid_response"), "mmol/L",
         lambda v: (1 - (1 - v["ketone_drive"]) * (1 - v["lactate_drive"])) * v["other_acid_response"]),
    Rule("acid_burden", ("ketone_acid", "lactate_acid", "other_acid"), "mmol/L",
         lambda v: math.fsum((v["ketone_acid"], v["lactate_acid"], v["other_acid"]))),
    Rule("arterial_bicarbonate", ("baseline_bicarbonate", "acid_burden"), "mmol/L",
         lambda v: v["baseline_bicarbonate"] - v["acid_burden"]),
    Rule("arterial_pco2", ("baseline_pco2", "arterial_bicarbonate", "acid_burden", "compensation_offset"),
         "mm[Hg]", _compensated_pco2),
    Rule("arterial_ph", ("arterial_bicarbonate", "arterial_pco2"), "1",
         lambda v: 6.1 + math.log10(v["arterial_bicarbonate"] / (.03 * v["arterial_pco2"]))),
    Rule("serum_total_co2", ("arterial_bicarbonate", "arterial_pco2"), "mmol/L",
         lambda v: v["arterial_bicarbonate"] + .03 * v["arterial_pco2"]),
    # Variable background albumin and retained unmeasured-ion proxy. This
    # is not an ion-speciation model. Chloride is the balancing observation.
    Rule("target_gap", ("baseline_gap", "albumin", "gap_retention", "acid_burden"), "mmol/L",
         lambda v: v["baseline_gap"] + ALBUMIN_GAP_COEFFICIENT * (v["albumin"] - 40)
         + v["gap_retention"] * v["acid_burden"]),
    Rule("chloride", ("sodium", "serum_total_co2", "target_gap"), "mmol/L",
         lambda v: v["sodium"] - v["serum_total_co2"] - v["target_gap"]),
    Rule("anion_gap", ("sodium", "chloride", "serum_total_co2"), "mmol/L",
         lambda v: v["sodium"] - v["chloride"] - v["serum_total_co2"]),
    Rule("corrected_anion_gap", ("anion_gap", "albumin"), "mmol/L",
         lambda v: v["anion_gap"] + ALBUMIN_GAP_COEFFICIENT * (40 - v["albumin"])),
    Rule("total_protein", ("albumin", "globulin"), "g/L", lambda v: v["albumin"] + v["globulin"]),
    # Reference room-air oxygenation; no asserted tissue hypoxia from lactate.
    Rule("alveolar_po2", ("arterial_pco2",), "mm[Hg]",
         lambda v: INSPIRED_O2 * (BAROMETRIC_PRESSURE - WATER_VAPOR_PRESSURE) -
         v["arterial_pco2"] / RESPIRATORY_QUOTIENT),
    Rule("arterial_po2", ("alveolar_po2", "baseline_oxygen_gradient"), "mm[Hg]",
         lambda v: v["alveolar_po2"] - v["baseline_oxygen_gradient"]),
    Rule("arterial_saturation", ("arterial_po2",), "%", lambda v: reference_saturation(v["arterial_po2"])),
    Rule("respiratory_rate", ("baseline_respiratory_rate", "acid_burden"), "1/min",
         lambda v: v["baseline_respiratory_rate"] + .95 * v["acid_burden"]),
    Rule("heart_rate", ("baseline_heart_rate", "acid_burden"), "1/min",
         lambda v: v["baseline_heart_rate"] + 1.15 * v["acid_burden"]),
)


def evaluate(selection, baseline=None):
    if baseline is None:
        baseline = {}
    if (not isinstance(baseline, Mapping) or any(key not in BASELINE_KEYS for key in baseline)
            or any(value is None for value in baseline.values())):
        raise ValueError("invalid acid-base baseline")
    variables = {**VARIABLES, **{key: replace(VARIABLES[key], baseline=value) for key,value in baseline.items()}}
    return compose(selection, variables, COMPONENTS, RULES)


def observations(selection, baseline=None):
    """One consistent rounded report, no independent instrument noise."""
    v = evaluate(selection, baseline).values
    pco2, po2 = round(v["arterial_pco2"], 1), round(v["arterial_po2"], 1)
    bicarbonate = round(v["arterial_bicarbonate"], 1)
    total = round(bicarbonate + .03 * pco2, 1)
    sodium, chloride, albumin = (round(v[key], 1) for key in ("sodium", "chloride", "albumin"))
    gap = round(sodium - chloride - total, 1)
    saturation = round(reference_saturation(po2), 1)
    return {"glucose": round(v["glucose"], 2), "beta_hydroxybutyrate": round(v["beta_hydroxybutyrate"], 2),
            "lactate": round(v["lactate"], 2), "sodium": sodium, "chloride": chloride,
            "potassium": round(v["potassium"], 2), "albumin": albumin,
            "total_protein": round(v["total_protein"], 1),
            "arterial_pco2": pco2, "arterial_po2": po2, "arterial_bicarbonate": bicarbonate,
            "arterial_ph": round(6.1 + math.log10(bicarbonate / (.03 * pco2)), 3),
            "serum_total_co2": total, "anion_gap": gap,
            "corrected_anion_gap": round(gap + ALBUMIN_GAP_COEFFICIENT * (40 - albumin), 1),
            "arterial_saturation": saturation, "oxygen_saturation": round(saturation),
            "respiratory_rate": round(v["respiratory_rate"]), "heart_rate": round(v["heart_rate"])}
