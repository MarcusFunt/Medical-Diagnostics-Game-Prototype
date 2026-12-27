"""Unit-explicit calculated quantities over the frozen v21 body.

These are teaching calculations, not independently measured results. They do
not feed back into v21 physiology or replace clinical measurements.
"""
import math
from types import MappingProxyType

from pathology_composition import Composition, Variable
import timed_body_v21

VERSION = "whole-body-quantities/1"
VARIABLES = MappingProxyType({
    "calc_body_surface_area": Variable("m2", .4, 4),
    "calc_arterial_oxygen_content": Variable("mL/dL", 0, 40),
    "calc_oxygen_delivery": Variable("mL/min", 0, 6000),
    "calc_oxygen_delivery_index": Variable("mL/min/m2", 0, 6000),
    "calc_cardiac_index": Variable("L/min/m2", 0, 30),
    "calc_stroke_volume": Variable("mL", 0, 400),
    "calc_corrected_anion_gap": Variable("mmol/L", -20, 80),
    "calc_creatinine_clearance_proxy": Variable("mL/min", 0, 200),
    "calc_creatinine_change_from_baseline": Variable("umol/L", -2000, 2000),
    "calc_creatinine_net_accumulation": Variable("umol/h", -100000, 100000),
    "calc_bun_creatinine_ratio": Variable("1", 0, 1000),
    "calc_absolute_reticulocytes": Variable("10^9/L", 0, 5000),
    "calc_corrected_reticulocytes": Variable("%", 0, 125),
    "calc_reticulocyte_production_index": Variable("1", 0, 125),
})

# Entries have the same shape as the existing whole-body panel entries.
PANELS = {
    "oxygen_transport": (
        ("calc_body_surface_area", "Body surface area (Mosteller)", "m2", 2, "Calculated"),
        ("calc_arterial_oxygen_content", "Arterial oxygen content (calculated)", "mL/dL", 2, "Calculated"),
        ("calc_oxygen_delivery", "Oxygen delivery (calculated)", "mL/min", 0, "Calculated"),
        ("calc_oxygen_delivery_index", "Oxygen delivery index (calculated)", "mL/min/m2", 0, "Calculated"),
        ("calc_cardiac_index", "Cardiac index (calculated)", "L/min/m2", 2, "Calculated"),
        ("calc_stroke_volume", "Stroke volume (calculated)", "mL", 1, "Calculated"),
    ),
    "renal_calculations": (
        ("calc_creatinine_clearance_proxy", "Model clearance proxy", "mL/min", 1, "Model estimate, not measured GFR"),
        ("calc_creatinine_change_from_baseline", "Creatinine change from baseline", "umol/L", 1, "Model baseline"),
        ("calc_creatinine_net_accumulation", "Net creatinine accumulation", "umol/h", 1, "Model mass balance"),
        ("calc_bun_creatinine_ratio", "BUN/creatinine ratio (conventional units)", "1", 1, "Calculated"),
    ),
    "acid_base_calculations": (
        ("calc_corrected_anion_gap", "Albumin-adjusted anion gap", "mmol/L", 1, "Calculated, without potassium"),
    ),
    "reticulocyte_calculations": (
        ("calc_absolute_reticulocytes", "Absolute reticulocytes (calculated)", "10^9/L", 1, "Calculated"),
        ("calc_corrected_reticulocytes", "Corrected reticulocytes", "%", 2, "Assumed reference haematocrit 45%"),
        ("calc_reticulocyte_production_index", "Reticulocyte production index", "1", 2, "Approximate maturation correction"),
    ),
}


def project(values):
    """Calculate from one v21 state. Units are those in the pinned v21 graph."""
    v = values
    area = math.sqrt(v["height_cm"] * v["weight_kg"] / 3600)
    content = 1.34 * (v["haemoglobin"] / 10) * (v["arterial_saturation"] / 100) + .003 * v["arterial_po2"]
    delivery = v["cardiac_output"] * 10 * content
    production = v["baseline_creatinine"] * v["baseline_clearance"] * (1 - .25 * v["undernutrition_drive"])
    corrected_retic = v["reticulocyte_fraction"] * v["haematocrit"] / 45
    # Teaching approximation interpolating 1 at Hct 45% to 2.5 at 15%.
    maturation = min(3, max(1, 1 + (45 - v["haematocrit"]) / 20))
    result = {
        "calc_body_surface_area": area,
        "calc_arterial_oxygen_content": content,
        "calc_oxygen_delivery": delivery,
        "calc_oxygen_delivery_index": delivery / area,
        "calc_cardiac_index": v["cardiac_output"] / area,
        "calc_stroke_volume": 1000 * v["cardiac_output"] / v["heart_rate"],
        "calc_corrected_anion_gap": v["anion_gap"] + .25 * (40 - v["albumin"]),
        "calc_creatinine_clearance_proxy": v["effective_clearance"] * 1000 / 60,
        "calc_creatinine_change_from_baseline": v["creatinine"] - v["baseline_creatinine"],
        "calc_creatinine_net_accumulation": production - v["effective_clearance"] * v["creatinine"],
        "calc_bun_creatinine_ratio": v["urea_nitrogen"] / (v["creatinine"] / 88.4),
        "calc_absolute_reticulocytes": v["red_cells"] * v["reticulocyte_fraction"] * 10,
        "calc_corrected_reticulocytes": corrected_retic,
        "calc_reticulocyte_production_index": corrected_retic / maturation,
    }
    for key, x in result.items():
        spec = VARIABLES[key]
        if not math.isfinite(x) or not spec.minimum <= x <= spec.maximum:
            raise ValueError("calculated quantity outside bounds: " + key)
    return MappingProxyType(result)


def evaluate(mechanisms, baselines, durations):
    state = timed_body_v21.evaluate(mechanisms, baselines, durations)
    return Composition(MappingProxyType({**state.values, **project(state.values)}), state.contributions)
