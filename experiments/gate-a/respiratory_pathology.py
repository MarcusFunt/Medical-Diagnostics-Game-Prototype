"""Bounded respiratory gas exchange composition for fictional teaching.
Reference-condition equations and illustrative normalized drives; this is
not a calibrated patient model, ventilation simulator or treatment model.
"""
from __future__ import annotations

from dataclasses import replace
import math
from typing import Mapping

from pathology_composition import Component, Effect, Rule, Variable, compose

INFECTION = "infectious_gas_exchange_impairment"
OBSTRUCTION = "airway_obstruction"
INSPIRED_O2 = .21
BAROMETRIC_PRESSURE = 760.0
WATER_VAPOR_PRESSURE = 47.0
RESPIRATORY_QUOTIENT = .8


def reference_saturation(po2):
    """Severinghaus (1979) standard reference curve, no pH/temp correction."""
    if type(po2) not in (int, float) or not 0 < po2 <= 760:
        raise ValueError("invalid reference oxygen tension")
    numerator = po2**3 + 150 * po2
    return 100 * numerator / (numerator + 23400)


VARIABLES = {
    "infectious_drive": Variable("1", 0, 1, 0),
    "obstruction_drive": Variable("1", 0, 1, 0),
    "baseline_pco2": Variable("mm[Hg]", 35, 45, 40),
    "baseline_gradient": Variable("mm[Hg]", 5, 14, 9),
    "baseline_bicarbonate": Variable("mmol/L", 22.5, 25.5, 24),
    "baseline_respiratory_rate": Variable("1/min", 14, 20, 17),
    "baseline_heart_rate": Variable("1/min", 60, 90, 75),
    "mismatch_gain": Variable("1", .55, 1.15, 1),
    "drive_gain": Variable("1", .55, 1.15, 1),
    "reserve": Variable("1", .65, 1.35, 1),
    "mismatch_index": Variable("1", 0, 1),
    "aa_gradient": Variable("mm[Hg]", 5, 50),
    "effective_ventilation_ratio": Variable("1", .75, 1.6),
    "arterial_pco2": Variable("mm[Hg]", 20, 60),
    "alveolar_po2": Variable("mm[Hg]", 75, 125),
    "arterial_po2": Variable("mm[Hg]", 35, 125),
    "arterial_saturation": Variable("%", 60, 100),
    "arterial_bicarbonate": Variable("mmol/L", 19, 29),
    "arterial_ph": Variable("1", 7.1, 7.8),
    "serum_total_co2": Variable("mmol/L", 19, 31),
    "respiratory_rate": Variable("1/min", 14, 42),
    "heart_rate": Variable("1/min", 60, 150),
}
BASELINE_KEYS = {key for key, spec in VARIABLES.items() if spec.baseline is not None
                 and key not in {"infectious_drive", "obstruction_drive"}}
COMPONENTS = {
    INFECTION: Component((Effect("infectious_drive", "1", 1),)),
    OBSTRUCTION: Component((Effect("obstruction_drive", "1", 1),)),
}
RULES = (
    # A bounded, overlapping mismatch proxy, not a measured shunt or V/Q.
    Rule("mismatch_index", ("infectious_drive", "obstruction_drive"), "1",
         lambda v: 1 - (1 - .75 * v["infectious_drive"]) * (1 - .55 * v["obstruction_drive"])),
    Rule("aa_gradient", ("baseline_gradient", "mismatch_gain", "mismatch_index"), "mm[Hg]",
         lambda v: v["baseline_gradient"] + 30 * v["mismatch_gain"] * v["mismatch_index"]),
    # Drive and reserve are independently drawn in the eventual case adapter.
    # Quadratic obstruction limitation may offset increasing effort.
    Rule("effective_ventilation_ratio", ("infectious_drive", "obstruction_drive", "drive_gain", "reserve"), "1",
         lambda v: 1 + v["drive_gain"] * (.35 * v["infectious_drive"] + .25 * v["obstruction_drive"])
         - .22 * v["obstruction_drive"]**2 / v["reserve"]),
    Rule("arterial_pco2", ("baseline_pco2", "effective_ventilation_ratio"), "mm[Hg]",
         lambda v: v["baseline_pco2"] / v["effective_ventilation_ratio"]),
    # Simplified alveolar gas equation, room air at reference pressure.
    Rule("alveolar_po2", ("arterial_pco2",), "mm[Hg]",
         lambda v: INSPIRED_O2 * (BAROMETRIC_PRESSURE - WATER_VAPOR_PRESSURE)
         - v["arterial_pco2"] / RESPIRATORY_QUOTIENT),
    Rule("arterial_po2", ("alveolar_po2", "aa_gradient"), "mm[Hg]",
         lambda v: v["alveolar_po2"] - v["aa_gradient"]),
    Rule("arterial_saturation", ("arterial_po2",), "%", lambda v: reference_saturation(v["arterial_po2"])),
    # Only a small acute buffering proxy. No chronic renal compensation.
    Rule("arterial_bicarbonate", ("baseline_bicarbonate", "baseline_pco2", "arterial_pco2"), "mmol/L",
         lambda v: v["baseline_bicarbonate"] + .1 * (v["arterial_pco2"] - v["baseline_pco2"])),
    Rule("arterial_ph", ("arterial_bicarbonate", "arterial_pco2"), "1",
         lambda v: 6.1 + math.log10(v["arterial_bicarbonate"] / (.03 * v["arterial_pco2"]))),
    Rule("serum_total_co2", ("arterial_bicarbonate", "arterial_pco2"), "mmol/L",
         lambda v: v["arterial_bicarbonate"] + .03 * v["arterial_pco2"]),
    # Respiratory effort is not identical to effective alveolar ventilation.
    Rule("respiratory_rate", ("baseline_respiratory_rate", "infectious_drive", "obstruction_drive", "arterial_saturation"), "1/min",
         lambda v: v["baseline_respiratory_rate"] + 7 * v["infectious_drive"] + 8 * v["obstruction_drive"]
         + .18 * max(0, 98 - v["arterial_saturation"])),
    Rule("heart_rate", ("baseline_heart_rate", "infectious_drive", "obstruction_drive", "arterial_saturation"), "1/min",
         lambda v: v["baseline_heart_rate"] + 8 * v["infectious_drive"] + 6 * v["obstruction_drive"]
         + .6 * max(0, 98 - v["arterial_saturation"])),
)


def evaluate(selection, baseline=None):
    if baseline is None:
        baseline = {}
    if not isinstance(baseline, Mapping) or any(key not in BASELINE_KEYS for key in baseline):
        raise ValueError("invalid respiratory baseline")
    variables = {**VARIABLES, **{key: replace(VARIABLES[key], baseline=value) for key, value in baseline.items()}}
    # None means rule-derived in the generic engine; it is not a valid override.
    if any(value is None for value in baseline.values()):
        raise ValueError("invalid respiratory baseline")
    return compose(selection, variables, COMPONENTS, RULES)


def observations(selection, baseline=None):
    """One coherent rounded panel, with no independent measurement error."""
    v = evaluate(selection, baseline).values
    pco2 = round(v["arterial_pco2"], 1)
    po2 = round(v["arterial_po2"], 1)
    bicarbonate = round(v["arterial_bicarbonate"], 1)
    saturation = round(reference_saturation(po2), 1)
    return {
        "arterial_pco2": pco2, "arterial_po2": po2, "arterial_bicarbonate": bicarbonate,
        "arterial_ph": round(6.1 + math.log10(bicarbonate / (.03 * pco2)), 3),
        "serum_total_co2": round(bicarbonate + .03 * pco2, 1),
        "arterial_saturation": saturation, "oxygen_saturation": round(saturation),
        "respiratory_rate": round(v["respiratory_rate"]), "heart_rate": round(v["heart_rate"]),
    }
