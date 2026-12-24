"""Replay-stable synthetic laboratory acquisition noise.

This is an opt-in fictional teaching protocol, not an instrument accuracy
model or clinical validation. No latent patient state is modified.
"""
from __future__ import annotations

from dataclasses import dataclass
import math

from contracts.platform_v1 import canonical_sha256
import patient_state
from respiratory_pathology import reference_saturation
from acid_base_pathology import ALBUMIN_GAP_COEFFICIENT
from hepatic_pathology import ALT_ULN,ALP_ULN

PROTOCOL = "fictional-lab-variation/1"
MODELS = frozenset((patient_state.VARIED_MODEL, patient_state.METABOLIC_MODEL,
                   patient_state.MULTISYSTEM_MODEL, patient_state.RESPIRATORY_MODEL,
                   patient_state.ACID_BASE_MODEL, patient_state.RENAL_MODEL,
                   patient_state.CARDIAC_MODEL,patient_state.HEPATIC_MODEL,patient_state.CARDIORENAL_MODEL,patient_state.WATER_BALANCE_MODEL,patient_state.ADRENAL_MODEL,patient_state.THYROID_MODEL,patient_state.NUTRITION_MODEL))
PANELS = frozenset(("cbc", "chemistry", "abg", "ferritin", "iron_studies", "crp",
                   "soluble_transferrin_receptor", "lactate", "beta_hydroxybutyrate",
                   "bnp","liver_enzymes","bilirubin_fractionation","renal_function","sodium_osmolality","urine_osmolality_sodium","basal_adrenal_markers","thyroid_function","nutritional_vitamin_markers","nutritional_functional_markers"))

# (bias relative, repeat relative, bias absolute, repeat absolute, decimals).
# Deliberately modest illustrative choices, not manufacturer specifications.
# Separate bias domain is shared for the same analyte across eligible panels.
RULES = {
    "haemoglobin": (.006, .014, 0, .1, 0),
    "red_cells": (.005, .012, 0, .004, 2),
    "mcv": (.005, .009, 0, .04, 1),
    "white_cells": (.015, .034, 0, .02, 1),
    "platelets": (.012, .038, 0, 1, 0),
    "sodium": (0, 0, .4, .8, 1),
    "potassium": (.006, .015, 0, .025, 2),
    "chloride": (0, 0, .4, .8, 1),
    "serum_total_co2": (.008, .02, .10, .25, 1),
    "albumin": (.008, .015, 0, .15, 1),
    "total_protein": (.008, .015, 0, .15, 1),
    "glucose": (.008, .025, 0, .03, 2),
    "creatinine": (.012, .025, 0, .25, 1),
    "urea_nitrogen": (.012, .025, 0, .12, 1),
    "arterial_ph": (0, 0, .002, .004, 3),
    "arterial_pco2": (.008, .018, 0, .12, 1),
    "arterial_po2": (.009, .02, 0, .15, 1),
    "ferritin": (.015, .04, 0, .15, 1),
    "serum_iron": (.015, .035, 0, .08, 1),
    "transferrin": (.01, .025, 0, .01, 2),
    "crp": (.015, .035, 0, .06, 1),
    "soluble_transferrin_receptor": (.015, .035, 0, .01, 2),
    "lactate": (.012, .03, 0, .02, 2),
    "beta_hydroxybutyrate": (.015, .035, 0, .02, 2),
    "bnp":(.02,.04,.2,.5,1),
    "alt":(.015,.03,0,.2,0),
    "ast":(.015,.03,0,.2,0),
    "alp":(.012,.025,0,.2,0),
    "ggt":(.015,.035,0,.2,0),
    "total_bilirubin":(.01,.02,.05,.1,1),
    "direct_bilirubin":(.015,.03,.03,.05,1),
    "urea":(.012,.025,0,.04,1),
    "serum_osmolality":(0,0,.6,.9,1),
    "urine_sodium":(.02,.05,.2,.5,1),
    "urine_osmolality":(.012,.03,1,2,0),
    "cortisol":(.02,.04,.5,1.0,1),"acth":(.02,.05,.1,.3,1),
    # New /9 cases only. Relative amplitudes are authored and not assay specs.
    "tsh":(.012,.035,0,0,3),"free_t4":(.012,.025,0,.03,2),"free_t3":(.015,.035,0,.02,2),
    "serum_b12":(.015,.035,0,.2,1),"serum_folate":(.015,.035,0,.02,1),
    "mma":(.015,.04,0,.002,3),"homocysteine":(.012,.035,0,.03,1),
}
DERIVED = frozenset(("haematocrit", "mch", "mchc", "arterial_bicarbonate",
                     "arterial_saturation", "anion_gap", "corrected_anion_gap",
                     "transferrin_saturation","liver_r_ratio","indirect_bilirubin","calculated_osmolarity","effective_osmolarity"))


@dataclass(frozen=True)
class AcquisitionKey:
    playthrough_id: str
    case_version_id: str
    order_id: str
    source_ms: int

    def validate(self):
        if (any(type(value) is not str or not value or len(value) > 1024
                for value in (self.playthrough_id, self.case_version_id, self.order_id))
                or type(self.source_ms) is not int or not 0 <= self.source_ms < 2**53):
            raise ValueError("invalid fictional measurement identity")


def _unit(payload):
    # First 52 hash bits can be represented exactly as a binary float.
    return 2 * int(canonical_sha256(payload)[:13], 16) / (2**52 - 1) - 1


def offsets(key, panel, analyte):
    """Return bounded dimensionless bias and repeat draws in independent domains."""
    if not isinstance(key, AcquisitionKey) or type(panel) is not str or panel not in PANELS or (
            type(analyte) is not str or analyte not in RULES):
        raise ValueError("unsupported fictional measurement")
    key.validate()
    common = [PROTOCOL, key.playthrough_id, key.case_version_id, analyte]
    return (_unit([*common, "encounter-bias"]),
            _unit([*common, "acquisition-repeat", key.order_id, key.source_ms, panel]))


def _primitive(key, panel, analyte, value):
    br, rr, ba, ra, places = RULES[analyte]
    bias, repeat = offsets(key, panel, analyte)
    # Nonnegative reporting floor for small concentrations; remains an
    # illustrative measurement, not a detection limit or censoring model.
    return round(max(0, value + bias * (value * br + ba) + repeat * (value * rr + ra)), places)


def measure(ideal, panel, model_version, key):
    """Return a new measurement body; never mutate the input or patient state.

    Input is a trusted ideal managed panel for a newly opted-in contract.
    Panel schema, order, identity and units are verified. No missing or
    qualitative result is turned into a numeric measurement.
    """
    import clinical_laboratory as lab
    if (type(panel) is not str or panel not in PANELS or type(model_version) is not str
            or model_version not in MODELS or not lab.managed(panel, model_version)
            or not isinstance(key, AcquisitionKey)):
        raise ValueError("unsupported fictional measurement panel")
    key.validate()
    specs = lab.specifications(panel, model_version)
    if (not isinstance(ideal, dict) or set(ideal) - {"measurements", "notes"}
            or not isinstance(ideal.get("measurements"), list)
            or len(ideal["measurements"]) != len(specs)
            or not isinstance(ideal.get("notes", []), list)
            or any(type(n) is not str for n in ideal.get("notes", []))):
        raise ValueError("invalid ideal laboratory panel")
    values = {}
    for entry, (analyte, name, unit, reference) in zip(ideal["measurements"], specs):
        valid_refs = list(reference.values()) if isinstance(reference, dict) else (
            list(v[0] for v in lab.HAEMOGLOBIN_REFERENCE.values()) if analyte == "haemoglobin" else [reference])
        if (not isinstance(entry, dict) or set(entry) != {"name", "unit", "reference", "value"}
                or entry["name"] != name or entry["unit"] != unit
                or entry["reference"] not in valid_refs):
            raise ValueError("invalid ideal measurement schema")
        value = entry["value"]
        lower = -1000 if analyte in ("anion_gap", "corrected_anion_gap") else 0
        # The cap is a numerical guard for this bounded fictional model,
        # not a clinical acceptability threshold.
        if (type(value) not in (int, float) or not lower <= value <= 1e6
                or not math.isfinite(value) or analyte not in RULES and analyte not in DERIVED):
            raise ValueError("invalid ideal measurement value")
        if analyte in RULES:
            values[analyte] = _primitive(key, panel, analyte, value)
    if panel == "cbc":
        hb, rbc, mcv = (values[n] for n in ("haemoglobin", "red_cells", "mcv"))
        hct = round(rbc * mcv / 10, 1)
        if min(hb, rbc, mcv, hct) <= 0:
            raise ValueError("invalid fictional CBC primitive")
        values.update(haematocrit=hct, mch=round(hb/rbc, 1), mchc=round(hb*100/hct, 1))
    elif panel == "abg":
        ph, co2, o2 = (values[n] for n in ("arterial_ph", "arterial_pco2", "arterial_po2"))
        if not (0 < ph < 14 and 0 < co2 <= 760 and 0 < o2 <= 760):
            raise ValueError("invalid fictional blood-gas primitive")
        values.update(arterial_bicarbonate=round(.03*co2*10**(ph-6.1), 1),
                      arterial_saturation=round(reference_saturation(o2), 1))
    elif panel == "chemistry":
        if values["total_protein"] < values["albumin"]:
            raise ValueError("invalid fictional protein measurements")
        if any(s[0] == "anion_gap" for s in specs):
            gap = round(values["sodium"] - values["chloride"] - values["serum_total_co2"], 1)
            values.update(anion_gap=gap, corrected_anion_gap=round(
                gap + ALBUMIN_GAP_COEFFICIENT*(40-values["albumin"]), 1))
    elif panel == "sodium_osmolality":
        values["effective_osmolarity"]=round(2*values["sodium"]+values["glucose"],1)
        values["calculated_osmolarity"]=round(2*values["sodium"]+values["glucose"]+values["urea"],1)
    elif panel == "liver_enzymes":
        if values["alp"]<=0:
            raise ValueError("invalid fictional alkaline phosphatase")
        values["liver_r_ratio"]=round((values["alt"]/ALT_ULN)/(values["alp"]/ALP_ULN),2)
    elif panel == "bilirubin_fractionation":
        if values["direct_bilirubin"]>values["total_bilirubin"]:
            raise ValueError("invalid fictional bilirubin fractions")
        values["indirect_bilirubin"]=round(values["total_bilirubin"]-values["direct_bilirubin"],1)
    elif panel == "iron_studies":
        if values["transferrin"] <= 0:
            raise ValueError("invalid fictional transferrin")
        saturation = round(100*values["serum_iron"]/(25.1*values["transferrin"]), 1)
        if not 0 <= saturation <= 100:
            raise ValueError("invalid fictional iron saturation")
        values["transferrin_saturation"] = saturation
    result = {"measurements": [{**m, "value": values[spec[0]]}
                               for m, spec in zip(ideal["measurements"], specs)],
              "notes": [*ideal.get("notes", []),
                        "Fictional bounded instrument variation; not calibrated analyzer performance."]}
    return result
