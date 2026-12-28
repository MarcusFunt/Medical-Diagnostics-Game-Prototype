"""Versioned shared state for the bounded, fictional clinical cases.

The authored trajectory preserves the v1 teaching values. It is not a
validated physiological engine or a mapping to Pulse.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from types import MappingProxyType

from contracts.platform_v1 import canonical_sha256
import anaemia_pathology
import whole_body_cases as whole_body
import anaemia_population
import acute_pathology
import metabolic_population
import multisystem_population
import respiratory_population
import respiratory_pathology
import acid_base_population
import acid_base_pathology
import renal_population
import renal_pathology
import cardiac_population
import cardiac_pathology
import hepatic_population
import hepatic_pathology
import cardiorenal_population
import water_balance_population
import water_balance_pathology
import adrenal_population
import adrenal_pathology
import clinical_family_registry as extensions

SCHEMA = "shared-patient/1"
MODEL = "adult-dyspnoea-v1"
LAB_MODEL = "adult-dyspnoea-v2"
MULTIMODAL_MODEL = "adult-acute-v3"
COMPOSED_MODEL = "adult-pathology-v4"
VARIED_MODEL = "adult-pathology-v5"
METABOLIC_MODEL = "adult-metabolic-v6"
MULTISYSTEM_MODEL = "adult-multisystem-v7"
RESPIRATORY_MODEL = "adult-respiratory-v8"
ACID_BASE_MODEL = "adult-acid-base-v9"
RENAL_MODEL = "adult-renal-v10"
CARDIAC_MODEL = "adult-cardiac-v11"
HEPATIC_MODEL = "adult-hepatic-v12"
CARDIORENAL_MODEL = "adult-cardiorenal-v13"
WATER_BALANCE_MODEL = "adult-water-balance-v14"
ADRENAL_MODEL = "adult-adrenal-v15"
THYROID_MODEL = extensions.THYROID.version
NUTRITION_MODEL = extensions.NUTRITION.version
WHOLE_BODY_MODEL = whole_body.VERSION
WHOLE_BODY_V2_MODEL = whole_body.VERSION_V2
WHOLE_BODY_V3_MODEL = whole_body.VERSION_V3
WHOLE_BODY_V4_MODEL = whole_body.VERSION_V4
WHOLE_BODY_V5_MODEL = whole_body.VERSION_V5
WHOLE_BODY_V6_MODEL = whole_body.VERSION_V6
WHOLE_BODY_V7_MODEL = whole_body.VERSION_V7
WHOLE_BODY_V8_MODEL = whole_body.VERSION_V8
WHOLE_BODY_V9_MODEL = whole_body.VERSION_V9
WHOLE_BODY_V10_MODEL = whole_body.VERSION_V10
WHOLE_BODY_V11_MODEL = whole_body.VERSION_V11
WHOLE_BODY_MODELS = whole_body.VERSIONS
# Retired versions are tombstones. They cannot author or restore encounters.
# The separate thyroid version is unaffected.
RETIRED_MODELS = frozenset({WHOLE_BODY_MODEL})
# A case whose patient is stored with the save is verified against those stored
# values rather than recomputed, so a later correction to the physiology cannot
# block an encounter that is already under way.
STORED_VALUE_MODELS = frozenset({WHOLE_BODY_V2_MODEL, WHOLE_BODY_V3_MODEL, WHOLE_BODY_V4_MODEL, WHOLE_BODY_V5_MODEL, WHOLE_BODY_V6_MODEL, WHOLE_BODY_V7_MODEL, WHOLE_BODY_V8_MODEL, WHOLE_BODY_V9_MODEL, WHOLE_BODY_V10_MODEL, WHOLE_BODY_V11_MODEL})
COMPOSED_MODELS = {COMPOSED_MODEL, VARIED_MODEL}
ANAEMIA_MODELS = {*COMPOSED_MODELS, MULTISYSTEM_MODEL}
ACUTE_MODELS = {MULTIMODAL_MODEL, METABOLIC_MODEL, MULTISYSTEM_MODEL}
# Immutable version-specific capabilities. New global labels must never
# implicitly add an investigation/exam to an already published case contract.
@dataclass(frozen=True)
class CaseCapabilities:
    investigations: tuple[str, ...]
    managed_panels: frozenset[str]
    examinations: tuple[str, ...]
    requires_shared_patient: bool
    waveform_ecg: bool
    modality_gaps: bool
    written_reports: frozenset[str] = frozenset()

    def __post_init__(self):
        if (len(set(self.investigations)) != len(self.investigations)
                or len(set(self.examinations)) != len(self.examinations)
                or not self.managed_panels.issubset(self.investigations)
                or not self.written_reports.issubset(self.investigations)
                or self.written_reports & self.managed_panels
                or self.waveform_ecg and ("ecg" not in self.investigations or not self.requires_shared_patient)):
            raise ValueError("invalid case capability contract")


_BASE_EXAMS = ("general", "respiratory", "cardiovascular", "pallor", "abdomen")
_BASE_INVESTIGATIONS = ("cbc", "ferritin", "chest_xray", "crp", "ecg")
_CHEM_INVESTIGATIONS = ("cbc", "chemistry", "abg", "ferritin", "chest_xray", "crp", "ecg")
_URINE_INVESTIGATIONS = _CHEM_INVESTIGATIONS + ("urinalysis",)
_IRON_INVESTIGATIONS = ("cbc", "chemistry", "abg", "ferritin", "iron_studies",
                        "soluble_transferrin_receptor", "chest_xray", "crp", "ecg", "urinalysis")
_CHEM_PANELS = frozenset(("cbc", "chemistry", "abg"))
_URINE_PANELS = _CHEM_PANELS | {"urinalysis"}
_IRON_PANELS = _URINE_PANELS | {"ferritin", "iron_studies", "soluble_transferrin_receptor", "crp"}


def _legacy_capability(investigations, panels, shared=True, waveform=True):
    return CaseCapabilities(investigations, frozenset(panels), _BASE_EXAMS, shared, waveform, waveform)


CASE_CAPABILITIES = MappingProxyType({
    WHOLE_BODY_V11_MODEL: CaseCapabilities(tuple(whole_body.panels_for(whole_body.VERSION_V11)),
        frozenset(whole_body.panels_for(whole_body.VERSION_V11)), whole_body.EXAMS, True, False, True),
    WHOLE_BODY_V10_MODEL: CaseCapabilities(tuple(whole_body.panels_for(whole_body.VERSION_V10)),
        frozenset(whole_body.panels_for(whole_body.VERSION_V10)), whole_body.EXAMS, True, False, True),
    WHOLE_BODY_V9_MODEL: CaseCapabilities(tuple(whole_body.panels_for(whole_body.VERSION_V9)),
        frozenset(whole_body.panels_for(whole_body.VERSION_V9)), whole_body.EXAMS, True, False, True),
    WHOLE_BODY_V8_MODEL: CaseCapabilities(tuple(whole_body.panels_for(whole_body.VERSION_V8)),
        frozenset(whole_body.panels_for(whole_body.VERSION_V8)), whole_body.EXAMS, True, False, True),
    WHOLE_BODY_V7_MODEL: CaseCapabilities(tuple(whole_body.panels_for(whole_body.VERSION_V7)),
        frozenset(whole_body.panels_for(whole_body.VERSION_V7)), whole_body.EXAMS, True, False, True),
    WHOLE_BODY_V6_MODEL: CaseCapabilities(tuple(whole_body.panels_for(whole_body.VERSION_V6)),
        frozenset(whole_body.panels_for(whole_body.VERSION_V6)), whole_body.EXAMS, True, False, True),
    WHOLE_BODY_V5_MODEL: CaseCapabilities(tuple(whole_body.panels_for(whole_body.VERSION_V5)),
        frozenset(whole_body.panels_for(whole_body.VERSION_V5)), whole_body.EXAMS, True, False, True),
    WHOLE_BODY_V2_MODEL: CaseCapabilities(tuple(whole_body.PANEL_MAP), frozenset(whole_body.PANEL_MAP), whole_body.EXAMS, True, False, True),
    WHOLE_BODY_V4_MODEL: CaseCapabilities(tuple(whole_body.PANEL_MAP), frozenset(whole_body.PANEL_MAP), whole_body.EXAMS, True, False, True),
    WHOLE_BODY_V3_MODEL: CaseCapabilities(tuple(whole_body.PANEL_MAP), frozenset(whole_body.PANEL_MAP), whole_body.EXAMS, True, False, True),
    MODEL: _legacy_capability(_BASE_INVESTIGATIONS, {"cbc"}, shared=False, waveform=False),
    LAB_MODEL: _legacy_capability(_CHEM_INVESTIGATIONS, _CHEM_PANELS, waveform=False),
    MULTIMODAL_MODEL: _legacy_capability(_URINE_INVESTIGATIONS, _URINE_PANELS),
    COMPOSED_MODEL: _legacy_capability(_IRON_INVESTIGATIONS, _IRON_PANELS),
    VARIED_MODEL: _legacy_capability(_IRON_INVESTIGATIONS, _IRON_PANELS),
    METABOLIC_MODEL: _legacy_capability(_URINE_INVESTIGATIONS, _URINE_PANELS),
    MULTISYSTEM_MODEL: _legacy_capability(_IRON_INVESTIGATIONS, _IRON_PANELS),
    RESPIRATORY_MODEL: _legacy_capability(("cbc", "chemistry", "abg", "chest_xray", "crp", "ecg", "urinalysis"),
                                          _URINE_PANELS | {"crp"}),
    ACID_BASE_MODEL: _legacy_capability(("cbc", "chemistry", "abg", "chest_xray", "crp", "ecg",
                                        "beta_hydroxybutyrate", "lactate"),
                                        _CHEM_PANELS | {"beta_hydroxybutyrate", "lactate"}),
    RENAL_MODEL: CaseCapabilities(("cbc","chemistry","prior_creatinine","urine_sediment"),
                                  frozenset(("cbc","chemistry")),("general","cardiovascular"),
                                  True,False,True,frozenset(("prior_creatinine","urine_sediment"))),
    CARDIAC_MODEL: CaseCapabilities(("bnp","echo_measurements","chest_xray"),
                                    frozenset(("bnp",)),("general","respiratory","cardiovascular"),
                                    True,False,True,frozenset(("echo_measurements","chest_xray"))),
    HEPATIC_MODEL: CaseCapabilities(("liver_enzymes","bilirubin_fractionation"),
                                    frozenset(("liver_enzymes","bilirubin_fractionation")),("general","abdomen"),
                                    True,False,True),
    CARDIORENAL_MODEL: CaseCapabilities(("bnp","echo_measurements","chest_xray","renal_function","prior_creatinine","urine_sediment"),
                                    frozenset(("bnp","renal_function")),("general","respiratory","cardiovascular"),
                                    True,False,True,frozenset(("echo_measurements","chest_xray","prior_creatinine","urine_sediment"))),
    WATER_BALANCE_MODEL: CaseCapabilities(("sodium_osmolality","urine_osmolality_sodium"),
                                    frozenset(("sodium_osmolality","urine_osmolality_sodium")),("general",),True,False,True),
    ADRENAL_MODEL: CaseCapabilities(("sodium_osmolality","urine_osmolality_sodium","basal_adrenal_markers"),
                                    frozenset(("sodium_osmolality","urine_osmolality_sodium","basal_adrenal_markers")),("general","abdomen"),True,False,True),
    **{version:CaseCapabilities(tuple(family.clinical.PANELS),frozenset(family.clinical.PANELS),family.exams,True,False,True) for version,family in extensions.FAMILIES.items()},
})
SIGNAL_MODELS = frozenset(version for version, capability in CASE_CAPABILITIES.items() if capability.waveform_ecg)
SUPPORTED_MODELS = frozenset(CASE_CAPABILITIES)


def case_capabilities(version):
    if type(version) is not str or version not in CASE_CAPABILITIES:
        raise ValueError("unsupported case capability contract")
    return CASE_CAPABILITIES[version]
OWNER = "authored-case/1"
MAX_TIME_MS = 2**31 - 1

# Units describe the authored values. Categories have no numeric unit.
UNITS = {
    "state.temperature": "Cel", "state.respiratory_rate": "1/min",
    "state.oxygen_saturation": "%", "state.heart_rate": "1/min",
    "state.systolic_pressure": "mm[Hg]", "state.diastolic_pressure": "mm[Hg]",
    "state.haemoglobin": "g/L", "state.mcv": "fL",
    "state.white_cells": "10*9/L", "state.ferritin": "ug/L",
    "state.crp": "mg/L", "state.iron_stores": None,
    "state.iron_availability": None, "state.inflammation": None, "state.airway_wheeze": None, "state.radiographic_opacity": None,
    "state.focal_lung_finding": None, "state.pallor": None, "state.rhythm": None,
    "state.red_cells": "10*12/L", "state.haematocrit": "%", "state.mch": "pg",
    "state.mchc": "g/L", "state.platelets": "10*9/L",
    "state.sodium": "mmol/L", "state.potassium": "mmol/L", "state.chloride": "mmol/L",
    "state.serum_total_co2": "mmol/L", "state.albumin": "g/L", "state.total_protein": "g/L",
    "state.beta_hydroxybutyrate": "mmol/L", "state.lactate": "mmol/L",
    "state.anion_gap": "mmol/L", "state.corrected_anion_gap": "mmol/L",
    "state.glucose": "mmol/L", "state.creatinine": "umol/L", "state.urea_nitrogen": "mg/dL",
    "state.arterial_ph": "1", "state.arterial_pco2": "mm[Hg]", "state.arterial_po2": "mm[Hg]",
    "state.arterial_bicarbonate": "mmol/L", "state.arterial_saturation": "%",
    "state.urine_specific_gravity": "1", "state.urine_ph": "1",
    "state.renal_glucose_threshold": "mmol/L", "state.volume_status": None,
    "state.urine_glucose": None, "state.urine_ketones": None, "state.urine_blood": None,
    "state.urine_protein": None, "state.urine_leukocytes": None, "state.urine_nitrite": None,
    "state.serum_iron": "umol/L", "state.transferrin": "g/L",
    "state.transferrin_saturation": "%", "state.soluble_transferrin_receptor": "mg/L",
    "state.urine_flow_proxy": "mL/kg/h", "state.dry_mucosa": None, "state.granular_casts": None,
    "state.tubular_cells": None, "state.prior_creatinine": "umol/L", "state.prior_creatinine_age_days": "d",
    "state.ventricular_edv":"mL", "state.ventricular_esv":"mL", "state.stroke_volume":"mL",
    "state.ejection_fraction":"%", "state.cardiac_output":"L/min", "state.bnp":"pg/mL",
    "state.basal_crackles":None, "state.peripheral_oedema":None, "state.radiographic_congestion":None,
    "state.filling_clue":None,
    "state.alt":"U/L", "state.ast":"U/L", "state.alp":"U/L", "state.ggt":"U/L", "state.liver_r_ratio":"1",
    "state.total_bilirubin":"umol/L", "state.direct_bilirubin":"umol/L", "state.indirect_bilirubin":"umol/L",
    "state.scleral_icterus":None, "state.ruq_tenderness":None,
    "state.urea":"mmol/L","state.calculated_osmolarity":"mOsm/L","state.effective_osmolarity":"mOsm/L",
    "state.serum_osmolality":"mOsm/kg","state.urine_osmolality":"mOsm/kg","state.urine_sodium":"mmol/L",
    "state.slowed_responses":None,"state.abdominal_tenderness":None,
    "state.cortisol":"nmol/L","state.acth":"pg/mL",
}
if any(k in UNITS and UNITS[k]!=unit for k,unit in extensions.STATE_UNITS.items()):raise ValueError("marker extension state unit collides with legacy contract")
UNITS.update(extensions.STATE_UNITS)
UNITS.update(whole_body.STATE_UNITS)
CATEGORIES = {
    "state.dry_mucosa": {"present","absent"},
    "state.basal_crackles":{"present","absent"}, "state.peripheral_oedema":{"present","absent"},
    "state.radiographic_congestion":{"present","absent"}, "state.filling_clue":{"present","absent"},
    "state.scleral_icterus":{"present","absent"}, "state.ruq_tenderness":{"present","absent"},
    "state.slowed_responses":{"present","absent"},"state.abdominal_tenderness":{"present","absent"},
    "state.granular_casts": {"not_seen","few","several"},
    "state.tubular_cells": {"not_seen","few","several"},
    "state.iron_stores": {"reduced", "adequate"},
    "state.iron_availability": {"reduced", "adequate"},
    "state.inflammation": {"present", "absent"},
    "state.airway_wheeze": {"present", "absent"}, "state.radiographic_opacity": {"present", "absent"},
    "state.focal_lung_finding": {"right_base", "none"},
    "state.pallor": {"present", "absent"},
    "state.rhythm": {"regular_sinus"},
    "state.urine_glucose": {"negative", "1+", "2+", "3+"},
    "state.urine_ketones": {"negative"}, "state.urine_blood": {"negative"},
    "state.urine_protein": {"negative"}, "state.urine_leukocytes": {"negative"},
    "state.urine_nitrite": {"negative"},
    "state.volume_status": {"normal", "depleted"},
}
if any(k in CATEGORIES and CATEGORIES[k]!=values for k,values in extensions.STATE_CATEGORIES.items()):raise ValueError("marker extension category collides with legacy contract")
CATEGORIES.update(extensions.STATE_CATEGORIES)


def _age_range(version):
    """A family may serve a wider age range than the original authored cases."""
    family = extensions.family_for(version) if type(version) is str else None
    return family.age_range if family else (30, 68)


def _check_model(model, time_ms):
    if (not isinstance(model, dict) or not isinstance(model.get("version"), str)
            or model["version"] not in SUPPORTED_MODELS
            or type(time_ms) is not int or not 0 <= time_ms <= MAX_TIME_MS
            or type(model.get("seed")) is not int or not 0 <= model["seed"] <= MAX_TIME_MS
            or type(model.get("age")) is not int
            or not _age_range(model["version"])[0] <= model["age"] <= _age_range(model["version"])[1]
            or model.get("sex") not in {"female", "male"}
            or type(model.get("infection")) is not bool
            or type(model.get("iron_deficiency")) is not bool
            or type(model.get("variation")) is not int or not 0 <= model["variation"] < 5):
        raise ValueError("invalid shared patient input")
    if model["version"] in WHOLE_BODY_MODELS:
        if model != whole_body.profile(model["seed"], model["version"]):
            raise ValueError("invalid pinned whole-body patient")
        return
    family=extensions.family_for(model["version"])
    if family:
        expected=family.population.profile(model["seed"])
        selection=expected["pathologies"]
        if (model["infection"] or model["iron_deficiency"]
                or any(not multisystem_population.pinned_equal(model.get(k),expected[k])
                       for k in ("phenotype","pathologies","age","sex","variation"))
                or any(type(model.get(k)) is not bool or model[k]!=(k in selection) for k in family.condition_ids)):
            raise ValueError("invalid pinned marker-family phenotype")
    if model["version"] in ACUTE_MODELS and any(
            type(model.get(key)) is not bool for key in ("volume_depletion", "hyperglycemia")):
        raise ValueError("invalid renal and metabolic input")
    if model["version"] == ADRENAL_MODEL:
        expected=adrenal_population.profile(model["seed"])
        selection=expected["pathologies"]
        if (model["infection"] or model["iron_deficiency"]
                or any(not multisystem_population.pinned_equal(model.get(k),expected[k])
                       for k in ("phenotype","pathologies","age","sex","variation"))
                or any(type(model.get(k)) is not bool or model[k]!=(k in selection)
                       for k in (adrenal_pathology.PRIMARY,adrenal_pathology.CENTRAL,adrenal_pathology.SOLUTE_LOSS))):
            raise ValueError("invalid pinned adrenal phenotype")
    if model["version"] == WATER_BALANCE_MODEL:
        expected=water_balance_population.profile(model["seed"])
        selection=expected["pathologies"]
        if (model["infection"] or model["iron_deficiency"]
                or any(not multisystem_population.pinned_equal(model.get(k),expected[k])
                       for k in ("phenotype","pathologies","age","sex","variation"))
                or any(type(model.get(k)) is not bool or model[k]!=(k in selection)
                       for k in (water_balance_pathology.SOLUTE_LOSS,water_balance_pathology.WATER_RETENTION))):
            raise ValueError("invalid pinned water-balance phenotype")
    if model["version"] == CARDIORENAL_MODEL:
        expected=cardiorenal_population.profile(model["seed"])
        selection=expected["pathologies"]
        flags={"heart_failure":True,"cardiac_associated_renal_impairment":True,
               "acute_tubular_injury":renal_pathology.TUBULAR_INJURY in selection,
               **{k:k in selection for k in (cardiac_pathology.SYSTOLIC,cardiac_pathology.FILLING)}}
        if (model["infection"] or model["iron_deficiency"]
                or any(not multisystem_population.pinned_equal(model.get(k),expected[k])
                       for k in ("phenotype","pathologies","age","sex","variation"))
                or any(type(model.get(k)) is not bool or model[k]!=v for k,v in flags.items())):
            raise ValueError("invalid pinned cardiorenal phenotype")
    if model["version"] == HEPATIC_MODEL:
        expected=hepatic_population.profile(model["seed"])
        selection=expected["pathologies"]
        if (model["infection"] or model["iron_deficiency"]
                or any(not multisystem_population.pinned_equal(model.get(k),expected[k])
                       for k in ("phenotype","pathologies","age","sex","variation"))
                or any(type(model.get(k)) is not bool or model[k]!=(k in selection)
                       for k in (hepatic_pathology.CELLULAR,hepatic_pathology.EXCRETION))):
            raise ValueError("invalid pinned hepatobiliary phenotype")
    if model["version"] == CARDIAC_MODEL:
        expected=cardiac_population.profile(model["seed"])
        selection=expected["pathologies"]
        if (model["infection"] or model["iron_deficiency"]
                or any(not multisystem_population.pinned_equal(model.get(k),expected[k])
                       for k in ("phenotype","pathologies","age","sex","variation"))
                or any(type(model.get(k)) is not bool or model[k]!=(k in selection)
                       for k in (cardiac_pathology.SYSTOLIC,cardiac_pathology.FILLING))):
            raise ValueError("invalid pinned cardiac phenotype")
    if model["version"] == RENAL_MODEL:
        expected = renal_population.profile(model["seed"])
        selection = expected["pathologies"]
        if (model["infection"] or model["iron_deficiency"]
                or not multisystem_population.pinned_equal(model.get("phenotype"),expected["phenotype"])
                or not multisystem_population.pinned_equal(model.get("pathologies"),selection)
                or any(not multisystem_population.pinned_equal(model.get(k),expected[k])
                       for k in ("age","sex","variation"))
                or type(model.get("volume_depletion")) is not bool
                or model["volume_depletion"] != (renal_pathology.HYPOPERFUSION in selection)
                or type(model.get("acute_tubular_injury")) is not bool
                or model["acute_tubular_injury"] != (renal_pathology.TUBULAR_INJURY in selection)):
            raise ValueError("invalid pinned renal phenotype")
    if model["version"] == ACID_BASE_MODEL:
        expected = acid_base_population.profile(model["seed"])
        selection = expected["pathologies"]
        if (model["infection"] or model["iron_deficiency"]
                or type(model.get("ketotic_acidosis")) is not bool
                or model["ketotic_acidosis"] != (acid_base_pathology.KETOTIC in selection)
                or not multisystem_population.pinned_equal(model.get("lactate_component"), expected["lactate_component"])
                or not multisystem_population.pinned_equal(model.get("phenotype"), expected["phenotype"])
                or not multisystem_population.pinned_equal(model.get("pathologies"), selection)
                or any(not multisystem_population.pinned_equal(model.get(key), expected[key])
                       for key in ("age", "sex", "variation"))):
            raise ValueError("invalid pinned acid-base phenotype")
    if model["version"] == RESPIRATORY_MODEL:
        expected = respiratory_population.profile(model["seed"])
        selection = expected["pathologies"]
        if (model["iron_deficiency"] or type(model.get("asthma")) is not bool
                or model["infection"] != (respiratory_pathology.INFECTION in selection)
                or model["asthma"] != (respiratory_pathology.OBSTRUCTION in selection)
                or not multisystem_population.pinned_equal(model.get("phenotype"), expected["phenotype"])
                or not multisystem_population.pinned_equal(model.get("pathologies"), selection)
                or any(not multisystem_population.pinned_equal(model.get(key), expected[key])
                       for key in ("age", "sex", "variation"))):
            raise ValueError("invalid pinned respiratory phenotype")
    if model["version"] == MULTISYSTEM_MODEL:
        expected = multisystem_population.profile(model["seed"])
        selection = expected["pathologies"]
        if (model["infection"] or
                not multisystem_population.pinned_equal(model.get("phenotype"), expected["phenotype"])
                or not multisystem_population.pinned_equal(model.get("pathologies"), selection)
                or any(not multisystem_population.pinned_equal(model.get(key), expected[key])
                       for key in ("age", "sex", "variation"))
                or any(type(model.get(key)) is not bool or model[key] != (pathway in selection)
                       for key, pathway in (("iron_deficiency", anaemia_pathology.IRON),
                                            ("anemia_of_inflammation", anaemia_pathology.INFLAMMATION),
                                            ("volume_depletion", acute_pathology.VOLUME),
                                            ("hyperglycemia", acute_pathology.GLUCOSE)))):
            raise ValueError("invalid pinned multisystem phenotype")
    if model["version"] == METABOLIC_MODEL:
        expected = metabolic_population.profile(model["seed"])
        phenotype = model.get("phenotype")
        selection = model.get("pathologies")
        if (model["infection"] or model["iron_deficiency"]
                or not isinstance(selection, dict) or selection != expected["pathologies"]
                or not isinstance(phenotype, dict) or phenotype != expected["phenotype"]
                or any(type(phenotype[key]) is not type(value)
                       for key, value in expected["phenotype"].items())
                or any(type(selection[key]) is not type(value)
                       for key, value in expected["pathologies"].items())
                or any(model[key] != expected[key] for key in ("age", "sex", "variation"))
                or model["volume_depletion"] != (acute_pathology.VOLUME in selection)
                or model["hyperglycemia"] != (acute_pathology.GLUCOSE in selection)):
            raise ValueError("invalid pinned metabolic phenotype")
    if model["version"] in COMPOSED_MODELS:
        selection = model.get("pathologies")
        anaemia_pathology.evaluate(selection)
        if (type(model.get("anemia_of_inflammation")) is not bool
                or model["iron_deficiency"] != (anaemia_pathology.IRON in selection)
                or model["anemia_of_inflammation"] != (anaemia_pathology.INFLAMMATION in selection)
                or model["infection"] or model.get("volume_depletion", False)
                or model.get("hyperglycemia", False)):
            raise ValueError("inconsistent composed pathology input")
        if model["version"] == VARIED_MODEL:
            demographic = anaemia_population.demographics(model["seed"])
            if (model["age"] != demographic["age"] or model["sex"] != demographic["sex"]
                    or model["variation"] != (model["seed"] // 3) % 5):
                raise ValueError("invalid pinned varied demographics")
            expected = anaemia_population.profile(model["seed"], model["sex"])
            phenotype = model.get("phenotype")
            if (not isinstance(phenotype, dict) or phenotype != expected["phenotype"]
                    or selection != expected["pathologies"]
                    or any(type(phenotype[key]) is not type(value)
                           for key, value in expected["phenotype"].items())):
                raise ValueError("invalid pinned varied phenotype")


def _composed_values(model, time_ms):
    # Reuse the unchanged v3 normal physiology for systems outside this model.
    baseline = {**model, "version": MULTIMODAL_MODEL, "infection": False,
                "iron_deficiency": False, "volume_depletion": False, "hyperglycemia": False}
    values = values_at(baseline, time_ms)
    observations = (anaemia_population.observations(model["pathologies"], model["phenotype"], model["sex"])
                    if model["version"] == VARIED_MODEL else
                    anaemia_pathology.observations(model["pathologies"], model["sex"], model["variation"]))
    for name, value in observations.items():
        key = "state." + name
        values[key] = {"value": value, "unit": UNITS[key], "owner": OWNER, "status": "known"}
    return values


def _metabolic_values(model, time_ms):
    # The normal v3 baseline supplies only unrelated systems and fixed baseline
    # blood-cell quantities. The acute composition is the sole source of
    # the subsequent volume, circulation, chemistry and urine changes.
    baseline = {**model, "version": MULTIMODAL_MODEL, "infection": False,
                "iron_deficiency": False, "volume_depletion": False, "hyperglycemia": False}
    values = values_at(baseline, 0)
    composition, observed = metabolic_population.trajectory(model, time_ms)
    blood = {name[6:]: record["value"] for name, record in values.items()}
    concentration = metabolic_population.concentrations(blood, composition.values["fluid_deficit"])
    for name, value in {**observed, **concentration}.items():
        key = "state." + name
        values[key] = {"value": value, "unit": UNITS[key], "owner": OWNER, "status": "known"}
    return values


def _multisystem_values(model, time_ms):
    baseline = {**model, "version": MULTIMODAL_MODEL, "infection": False,
                "iron_deficiency": False, "volume_depletion": False, "hyperglycemia": False}
    values = values_at(baseline, 0)
    normal = {name[6:]: record["value"] for name, record in values.items()}
    for name, value in multisystem_population.observations(model, time_ms, normal).items():
        key = "state." + name
        values[key] = {"value": value, "unit": UNITS[key], "owner": OWNER, "status": "known"}
    return values


def _respiratory_values(model, time_ms):
    baseline = {**model, "version": MULTIMODAL_MODEL, "infection": False,
                "iron_deficiency": False, "volume_depletion": False, "hyperglycemia": False}
    values = values_at(baseline, 0)
    for name, value in respiratory_population.trajectory(model, time_ms).items():
        key = "state." + name
        values[key] = {"value": value, "unit": UNITS[key], "owner": OWNER, "status": "known"}
    return values


def _acid_base_values(model, time_ms):
    baseline = {**model, "version": MULTIMODAL_MODEL, "infection": False,
                "iron_deficiency": False, "volume_depletion": False, "hyperglycemia": False}
    values = values_at(baseline, 0)
    # This slice does not model urine ketone chemistry, fluid status or renal
    # glucose handling. Do not retain false normal categorical observations.
    values = {key: record for key, record in values.items() if not key.startswith("state.urine_")
              and key not in ("state.volume_status", "state.renal_glucose_threshold")}
    for name, value in acid_base_population.trajectory(model, time_ms).items():
        key = "state." + name
        values[key] = {"value": value, "unit": UNITS[key], "owner": OWNER, "status": "known"}
    return values


def _renal_values(model,time_ms):
    observed=renal_population.trajectory(model,time_ms)
    # Private instantaneous flow proxy, not a released timed observation.
    observed["urine_flow_proxy"]=observed.pop("urine_output")
    phenotype=model["phenotype"]
    observed.update(dry_mucosa="present" if phenotype["dry_mucosa"] else "absent",
                    granular_casts=phenotype["granular_casts"],tubular_cells=phenotype["tubular_cells"])
    previous=renal_population.prior_creatinine(model)
    if previous is not None:
        observed.update(prior_creatinine=previous["value"],prior_creatinine_age_days=previous["days_before"])
    return {"state."+k:{"value":v,"unit":UNITS["state."+k],"owner":OWNER,"status":"known"}
            for k,v in observed.items()}


def _cardiac_values(model,time_ms):
    observed=cardiac_population.trajectory(model,time_ms)
    q=model["phenotype"]
    observed.update({k:"present" if q[source] else "absent" for k,source in (
        ("basal_crackles","crackles"),("peripheral_oedema","oedema_exam"),
        ("radiographic_congestion","radiographic_congestion"),("filling_clue","filling_clue"))})
    return {"state."+k:{"value":v,"unit":UNITS["state."+k],"owner":OWNER,"status":"known"}
            for k,v in observed.items()}


def _hepatic_values(model,time_ms):
    observed=hepatic_population.trajectory(model,time_ms)
    q=model["phenotype"]
    observed.update(scleral_icterus="present" if q["scleral_icterus_exam"] else "absent",
                    ruq_tenderness="present" if q["ruq_tenderness_exam"] else "absent")
    return {"state."+k:{"value":v,"unit":UNITS["state."+k],"owner":OWNER,"status":"known"}
            for k,v in observed.items()}


def _cardiorenal_values(model,time_ms):
    observed=cardiorenal_population.trajectory(model,time_ms)
    observed["urine_flow_proxy"]=observed.pop("urine_output")
    q=model["phenotype"]
    observed.update({k:"present" if q[source] else "absent" for k,source in (
        ("basal_crackles","crackles"),("peripheral_oedema","oedema_exam"),
        ("radiographic_congestion","radiographic_congestion"),("filling_clue","filling_clue"))})
    observed.update(granular_casts=q["granular_casts"],tubular_cells=q["tubular_cells"])
    previous=cardiorenal_population.prior_creatinine(model)
    if previous is not None:
        observed.update(prior_creatinine=previous["value"],prior_creatinine_age_days=previous["days_before"])
    return {"state."+k:{"value":v,"unit":UNITS["state."+k],"owner":OWNER,"status":"known"}
            for k,v in observed.items()}


def _water_balance_values(model,time_ms):
    observed=water_balance_population.trajectory(model,time_ms)
    q=model["phenotype"]
    observed.update(dry_mucosa="present" if q["dry_mucosa"] else "absent",
                    slowed_responses="present" if q["slowed_responses"] else "absent")
    return {"state."+k:{"value":v,"unit":UNITS["state."+k],"owner":OWNER,"status":"known"}
            for k,v in observed.items()}


def _adrenal_values(model,time_ms):
    observed=adrenal_population.trajectory(model,time_ms)
    q=model["phenotype"]
    observed.update({k:"present" if q[k] else "absent" for k in ("dry_mucosa","slowed_responses","abdominal_tenderness")})
    return {"state."+k:{"value":v,"unit":UNITS["state."+k],"owner":OWNER,"status":"known"}
            for k,v in observed.items()}


def values_at(model, time_ms):
    """Evaluate the pinned authored trajectory at an encounter time."""
    _check_model(model, time_ms)
    if model["version"] in WHOLE_BODY_MODELS:
        return whole_body.state_values(model, time_ms, OWNER)
    family=extensions.family_for(model["version"])
    if family:
        observed=family.population.trajectory(model,time_ms)
        # A family whose findings come from the body reports its own categories
        # in the trajectory; the rest carry a pinned present/absent phenotype.
        observed.update({k:"present" if model["phenotype"][k] else "absent"
                         for k in family.qualitative if k not in observed})
        return {"state."+k:{"value":v,"unit":UNITS["state."+k],"owner":OWNER,"status":"known"} for k,v in observed.items()}
    if model["version"] == ADRENAL_MODEL:
        return _adrenal_values(model,time_ms)
    if model["version"] == WATER_BALANCE_MODEL:
        return _water_balance_values(model,time_ms)
    if model["version"] == CARDIORENAL_MODEL:
        return _cardiorenal_values(model,time_ms)
    if model["version"] == HEPATIC_MODEL:
        return _hepatic_values(model,time_ms)
    if model["version"] == CARDIAC_MODEL:
        return _cardiac_values(model,time_ms)
    if model["version"] == RENAL_MODEL:
        return _renal_values(model,time_ms)
    if model["version"] == ACID_BASE_MODEL:
        return _acid_base_values(model, time_ms)
    if model["version"] == RESPIRATORY_MODEL:
        return _respiratory_values(model, time_ms)
    if model["version"] == MULTISYSTEM_MODEL:
        return _multisystem_values(model, time_ms)
    if model["version"] == METABOLIC_MODEL:
        return _metabolic_values(model, time_ms)
    if model["version"] in COMPOSED_MODELS:
        return _composed_values(model, time_ms)
    infection, iron, v = model["infection"], model["iron_deficiency"], model["variation"]
    step = min(time_ms // 7200000, 3) if infection else 0
    raw = {
        "state.temperature": round(38.1 + v * .15 + step * .1, 1) if infection else round(36.7 + v * .05, 1),
        "state.respiratory_rate": 23 + v + step if infection else 17 + v % 2,
        "state.oxygen_saturation": max(90, 95 - v // 2 - step) if infection else 98,
        "state.heart_rate": 98 + 2 * v + 3 * int(iron) + step * 2 if infection else 94 + v * 2,
        "state.systolic_pressure": 118 if infection else 122,
        "state.diastolic_pressure": 72 if infection else 76,
        "state.haemoglobin": 91 + 2 * v if iron else 139 + 2 * v,
        "state.mcv": 72 + v if iron else 87 + v,
        "state.ferritin": 7 + v if iron else 96 + 5 * v,
        "state.white_cells": round(12.1 + .6 * v, 1) if infection else round(6.1 + .2 * v, 1),
        "state.crp": 78 + 8 * v if infection else 3 + v,
        "state.iron_stores": "reduced" if iron else "adequate",
        "state.iron_availability": "reduced" if iron else "adequate",
        "state.inflammation": "present" if infection else "absent",
        "state.focal_lung_finding": "right_base" if infection else "none",
        "state.pallor": "present" if iron else "absent",
        "state.rhythm": "regular_sinus",
    }
    if model["version"] in {LAB_MODEL, MULTIMODAL_MODEL}:
        # Bounded illustrative relationships for these three case patterns.
        # The red-cell indices are derived from the same haemoglobin, count and
        # volume. They are not independent disease switches.
        red_cells = round((4.1 if iron else 4.65 if model["sex"] == "male" else 4.45) + .03 * v, 2)
        hb, mcv = raw["state.haemoglobin"], raw["state.mcv"]
        haematocrit = red_cells * mcv / 10
        # An acute respiratory pattern is coupled to the same respiratory
        # trajectory. Saturation is an idealized proxy without device noise.
        pco2 = round(35 - .5 * v - .5 * step, 1) if infection else round(40 + .2 * v, 1)
        bicarbonate = round(24 - .2 * (40 - pco2), 1) if infection else round(24 + .1 * v, 1)
        saturation = raw["state.oxygen_saturation"] - 1
        po2 = round(26.8 * (saturation / (100 - saturation)) ** (1 / 2.7), 1)
        albumin = round(42 - (3 + .3 * v if infection else .2 * v), 1)
        raw.update({
            "state.red_cells": red_cells,
            "state.haematocrit": round(haematocrit, 1),
            "state.mch": round(hb / red_cells, 1),
            "state.mchc": round(hb * 100 / haematocrit, 1),
            "state.platelets": (420 if iron else 335 if infection else 245) + 7 * v + (25 if iron and infection else 0),
            "state.sodium": round(140 - (.5 * v if infection else .2 * v), 1),
            "state.potassium": round(4.1 + .05 * v, 2),
            "state.chloride": round(103 - .2 * v if infection else 102 + .2 * v, 1),
            "state.serum_total_co2": round(bicarbonate + .03 * pco2, 1),
            "state.albumin": albumin,
            "state.total_protein": round(albumin + 27 + .5 * v, 1),
            "state.glucose": round(5 + .12 * v + (.3 if infection else 0), 2),
            "state.creatinine": (75 if model["sex"] == "male" else 62) + 2 * v + (2 if infection else 0),
            "state.urea_nitrogen": round(12.6 + .5 * v + (1 if infection else 0), 1),
            "state.arterial_ph": round(6.1 + math.log10(bicarbonate / (.03 * pco2)), 3),
            "state.arterial_pco2": pco2, "state.arterial_po2": po2,
            "state.arterial_bicarbonate": bicarbonate, "state.arterial_saturation": saturation,
        })
        if model["version"] == MULTIMODAL_MODEL:
            depleted, hyper = model["volume_depletion"], model["hyperglycemia"]
            if depleted:
                raw.update({
                    "state.heart_rate": 105 + 2 * v,
                    "state.systolic_pressure": 102 + v,
                    "state.diastolic_pressure": 64 + v,
                    "state.creatinine": raw["state.creatinine"] + 38 + 3 * v,
                    "state.urea_nitrogen": round(27 + 1.5 * v, 1),
                })
            if hyper:
                raw["state.glucose"] = round(15 + .7 * v, 1)
            glucose_threshold = 10.0
            glucose_excess = raw["state.glucose"] - glucose_threshold
            urine_glucose = ("negative" if glucose_excess < 0 else "1+" if glucose_excess < 3
                             else "2+" if glucose_excess < 7 else "3+")
            # A bounded, non-ketotic teaching model. Specific gravity also
            # reflects dissolved glucose, so it is not a pure hydration measure.
            raw.update({
                "state.urine_specific_gravity": round(1.012 + (.012 if depleted else 0)
                                                       + (.005 if hyper else 0) + .0002 * v, 3),
                "state.urine_ph": round(5.5 + .2 * v, 1),
                "state.renal_glucose_threshold": glucose_threshold,
                "state.volume_status": "depleted" if depleted else "normal",
                "state.urine_glucose": urine_glucose,
                "state.urine_ketones": "negative", "state.urine_blood": "negative",
                "state.urine_protein": "negative", "state.urine_leukocytes": "negative",
                "state.urine_nitrite": "negative",
            })
    return {key: {"value": value, "unit": UNITS[key], "owner": OWNER, "status": "known"}
            for key, value in raw.items()}


def knowledge_for(model):
    """Author the patient's reports separately from biological measurements."""
    _check_model(model, 0)
    if model["version"] in WHOLE_BODY_MODELS:
        return whole_body.knowledge(whole_body.state_values(model, 0, OWNER), OWNER, model)
    family=extensions.family_for(model["version"])
    if family:
        baseline={**model,"version":MULTIMODAL_MODEL,"age":min(68,max(30,model["age"])),
                  "infection":False,"iron_deficiency":False,"volume_depletion":False,"hyperglycemia":False}
        reports=knowledge_for(baseline);unknown=reports["unknown"]["text"]
        authored=family.population.symptom_report(model)
        result={topic:{**fact,"text":authored.get(topic,unknown),"certainty":"approximate" if topic in authored else "unknown"} for topic,fact in reports.items()}
        for topic,text in authored.items():
            if topic not in result:result[topic]={"text":text,"source":"patient_report","kind":"experience","certainty":"approximate"}
        return result
    if model["version"] in (WATER_BALANCE_MODEL,ADRENAL_MODEL):
        baseline={**model,"version":MULTIMODAL_MODEL,"infection":False,"iron_deficiency":False,
                  "volume_depletion":False,"hyperglycemia":False}
        reports=knowledge_for(baseline)
        unknown=reports["unknown"]["text"]
        authored=(adrenal_population if model["version"] == ADRENAL_MODEL else water_balance_population).symptom_report(model)
        result={topic:{**fact,"text":authored.get(topic,unknown),
                       "certainty":"approximate" if topic in authored else "unknown"}
                for topic,fact in reports.items()}
        for topic,text in authored.items():
            if topic not in result:
                result[topic]={"text":text,"source":"patient_report","kind":"experience","certainty":"approximate"}
        return result
    if model["version"] == CARDIORENAL_MODEL:
        baseline={**model,"version":MULTIMODAL_MODEL,"infection":False,"iron_deficiency":False,
                  "volume_depletion":False,"hyperglycemia":False}
        reports=knowledge_for(baseline)
        unknown=reports["unknown"]["text"]
        authored=cardiorenal_population.symptom_report(model)
        return {topic:{**fact,"text":authored.get(topic,unknown),
                       "certainty":"approximate" if topic in authored else "unknown"}
                for topic,fact in reports.items()}
    if model["version"] == HEPATIC_MODEL:
        baseline={**model,"version":MULTIMODAL_MODEL,"infection":False,"iron_deficiency":False,
                  "volume_depletion":False,"hyperglycemia":False}
        reports=knowledge_for(baseline)
        unknown=reports["unknown"]["text"]
        authored=hepatic_population.symptom_report(model)
        result={topic:{**fact,"text":authored.get(topic,unknown),
                       "certainty":"approximate" if topic in authored else "unknown"}
                for topic,fact in reports.items()}
        for topic,text in authored.items():
            if topic not in result:
                result[topic]={"text":text,"source":"patient_report","kind":"experience","certainty":"approximate"}
        return result
    if model["version"] == CARDIAC_MODEL:
        baseline={**model,"version":MULTIMODAL_MODEL,"infection":False,"iron_deficiency":False,
                  "volume_depletion":False,"hyperglycemia":False}
        reports=knowledge_for(baseline)
        unknown=reports["unknown"]["text"]
        authored=cardiac_population.symptom_report(model)
        return {topic:{**fact,"text":authored.get(topic,unknown),
                       "certainty":"approximate" if topic in authored else "unknown"}
                for topic,fact in reports.items()}
    if model["version"] == RENAL_MODEL:
        baseline={**model,"version":MULTIMODAL_MODEL,"infection":False,"iron_deficiency":False,
                  "volume_depletion":False,"hyperglycemia":False}
        reports=knowledge_for(baseline)
        unknown=reports["unknown"]["text"]
        authored=renal_population.symptom_report(model)
        return {topic:{**fact,"text":authored.get(topic,unknown),
                       "certainty":"approximate" if topic in authored else "unknown"}
                for topic,fact in reports.items()}
    if model["version"] == ACID_BASE_MODEL:
        baseline = {**model, "version": MULTIMODAL_MODEL, "infection": False,
                    "iron_deficiency": False, "volume_depletion": False, "hyperglycemia": False}
        reports = knowledge_for(baseline)
        for topic, text in acid_base_population.symptom_report(model).items():
            reports[topic] = {**reports[topic], "text": text}
        return reports
    if model["version"] == RESPIRATORY_MODEL:
        baseline = {**model, "version": MULTIMODAL_MODEL, "infection": False,
                    "iron_deficiency": False, "volume_depletion": False, "hyperglycemia": False}
        reports = knowledge_for(baseline)
        for topic, text in respiratory_population.symptom_report(model).items():
            reports[topic] = {**reports[topic], "text": text}
        return reports
    if model["version"] == MULTISYSTEM_MODEL:
        return _multisystem_knowledge(model)
    if model["version"] in COMPOSED_MODELS:
        return _composed_knowledge(model)
    infection, iron = model["infection"], model["iron_deficiency"]
    reports = {
        "blood_loss": ("My periods have been heavier than usual. I haven't noticed blood in my stools."
                       if model["sex"] == "female" and iron else
                       "I haven't noticed blood in my stools or urine, or other unusual bleeding."),
        "diet": "I eat a mixed diet. I haven't made a major change recently.",
        "sputum": "I bring up a little yellowish phlegm." if infection else "I haven't been coughing anything up.",
        "cough": "I've had a cough for about four days." if infection else "I haven't had a persistent cough.",
        "fever": "I've felt feverish and shivery for the last few days." if infection else "I haven't felt feverish or shivery.",
        "chest_pain": "It sometimes hurts on one side when I take a deep breath." if infection else "I haven't had chest pain.",
        "breath": ("I've become more short of breath over the last four days."
                   if infection else "I've been getting out of breath on stairs for several weeks."),
        "fatigue": ("I've felt unusually tired for several weeks, even before this visit."
                    if iron else "I've felt tired since this illness started."),
        "medication": "I don't take regular prescription medicines or iron supplements.",
        "smoking": "I don't smoke or vape.",
        "history": "I haven't been diagnosed with asthma or heart disease.",
        "exposure": "I haven't travelled recently and don't know of anyone sick around me.",
        "onset": ("The breathing problem got worse about four days ago. The tiredness had been there for weeks."
                  if infection and iron else "It started about four days ago."
                  if infection else "It has gradually built up over several weeks."),
        "presenting": ("I've been short of breath and tired. The breathing got worse over the last few days."
                       if infection and iron else "I've been coughing and feeling short of breath for a few days."
                       if infection else "I've been tired and getting short of breath when I walk upstairs."),
        "unknown": "I'm not sure about that.",
    }
    if model["version"] in ACUTE_MODELS:
        depleted, hyper = model["volume_depletion"], model["hyperglycemia"]
        reports.update({
            "thirst": "I've been much thirstier than usual." if depleted or hyper else "My thirst has been usual.",
            "urination": ("I've been passing urine much more often, including at night." if hyper else
                          "I've been passing less urine than usual." if depleted else
                          "I haven't noticed a change in how often I pass urine."),
            "fluid_intake": ("I've had trouble keeping up with fluids over the last few days."
                             if depleted else "I've been drinking my usual amount."),
        })
        if depleted or hyper:
            reports["presenting"] = ("I've been very thirsty and light-headed, and I haven't been drinking enough."
                                     if depleted and not hyper else
                                     "I've been very thirsty and passing urine frequently.")
            reports["onset"] = "It has been getting worse over the last few days."
            reports["fatigue"] = "I've felt unusually tired over the last few days."
            reports["breath"] = "I haven't noticed unusual breathlessness."
        else:
            reports.update({"thirst": "My thirst has been usual.",
                            "urination": "I haven't noticed a change in how often I pass urine.",
                            "fluid_intake": "I've been drinking my usual amount."})
    approximate = {"cough", "fever", "breath", "fatigue", "onset", "presenting"}
    history = {"blood_loss", "diet", "medication", "smoking", "history", "exposure"}
    approximate.update({"thirst", "urination", "fluid_intake"})
    return {topic: {"text": text, "source": "patient_report",
                    "kind": "recollection" if topic in history else "experience",
                    "certainty": "unknown" if topic == "unknown" else "approximate" if topic in approximate else "known"}
            for topic, text in reports.items()}


def _composed_knowledge(model):
    baseline = {**model, "version": MULTIMODAL_MODEL, "infection": False,
                "iron_deficiency": False, "volume_depletion": False, "hyperglycemia": False}
    reports = knowledge_for(baseline)
    iron, inflamed = model["iron_deficiency"], model["anemia_of_inflammation"]
    updates = {
        "presenting": "I've been tired and getting out of breath on stairs.",
        "fatigue": "I've been unusually tired for several weeks.",
        "breath": "I get out of breath when I climb stairs. I'm comfortable at rest.",
        "onset": "It has built up gradually over several weeks.",
        "blood_loss": ("My periods have been heavier than usual. I haven't noticed blood in my stools."
                       if iron and model["sex"] == "female" else
                       "I haven't noticed blood in my stools or urine, or other unusual bleeding."),
        "history": ("I've had painful, stiff joints for several months, especially in the mornings."
                    if inflamed else "I haven't had persistent joint pain or morning stiffness."),
    }
    if model["version"] == VARIED_MODEL:
        phenotype = model["phenotype"]
        updates["history"] = ("I've had painful, stiff joints for several months, especially in the mornings."
                              if phenotype["joint_history"] else "I haven't had persistent joint pain or morning stiffness.")
        updates["blood_loss"] = ("My periods have been heavier than usual. I haven't noticed blood in my stools."
                                 if phenotype["heavy_periods"] else
                                 "I haven't noticed blood in my stools or urine, or other unusual bleeding.")
    for topic, text in updates.items():
        reports[topic] = {"text": text, "source": "patient_report",
                          "kind": "recollection" if topic in ("blood_loss", "history") else "experience",
                          "certainty": "approximate" if topic not in ("blood_loss", "history") else "known"}
    return reports


def _multisystem_knowledge(model):
    # Keep one coherent report: chronic symptoms predate the acute change.
    chronic = _composed_knowledge({**model, "version": VARIED_MODEL,
                                  "phenotype": model["phenotype"]["chronic"]})
    acute = knowledge_for({**model, "version": MULTIMODAL_MODEL, "infection": False,
                           "iron_deficiency": False})
    for topic in ("thirst", "urination", "fluid_intake"):
        chronic[topic] = acute[topic]
    chronic["presenting"]["text"] += " " + acute["presenting"]["text"]
    chronic["onset"]["text"] = ("The tiredness and trouble with stairs have built up over several weeks. "
                                  "The thirst and other symptoms got worse over the last few days.")
    return chronic


def snapshot(model, play_id, case_version_id, time_ms, revision):
    if (not isinstance(play_id, str) or not play_id or not isinstance(case_version_id, str)
            or not case_version_id or type(revision) is not int or revision < 0):
        raise ValueError("invalid shared patient binding")
    values = values_at(model, time_ms)
    body = {
        "schema": SCHEMA, "model_version": model["version"], "owner": OWNER,
        "playthrough_id": play_id, "case_version_id": case_version_id,
        "clinical_time_ms": time_ms, "revision": revision, "seed": model["seed"],
        "profile": {"age": model["age"], "sex": model["sex"]},
        "conditions": {"pneumonia": model["infection"], "iron_deficiency_anemia": model["iron_deficiency"]},
        "values": values, "knowledge": (whole_body.knowledge(values, OWNER, model) if model["version"] in WHOLE_BODY_MODELS else knowledge_for(model)),
    }
    family=extensions.family_for(model["version"])
    if family:body["conditions"].update({k:model[k] for k in family.condition_ids})
    if model["version"] in ACUTE_MODELS:
        body["conditions"].update({"volume_depletion": model["volume_depletion"],
                                   "hyperglycemia": model["hyperglycemia"]})
    if model["version"] in ANAEMIA_MODELS:
        body["conditions"]["anemia_of_inflammation"] = model["anemia_of_inflammation"]
    if model["version"] == RESPIRATORY_MODEL:
        body["conditions"]["asthma"] = model["asthma"]
    if model["version"] == ADRENAL_MODEL:
        body["conditions"].update({k:model[k] for k in (adrenal_pathology.PRIMARY,adrenal_pathology.CENTRAL,adrenal_pathology.SOLUTE_LOSS)})
    if model["version"] == WATER_BALANCE_MODEL:
        body["conditions"].update({k:model[k] for k in (water_balance_pathology.SOLUTE_LOSS,water_balance_pathology.WATER_RETENTION)})
    if model["version"] == CARDIORENAL_MODEL:
        body["conditions"].update({k:model[k] for k in ("heart_failure","cardiac_associated_renal_impairment",
                    "acute_tubular_injury",cardiac_pathology.SYSTOLIC,cardiac_pathology.FILLING)})
    if model["version"] == HEPATIC_MODEL:
        body["conditions"].update({k:model[k] for k in (hepatic_pathology.CELLULAR,hepatic_pathology.EXCRETION)})
    if model["version"] == CARDIAC_MODEL:
        body["conditions"].update({k:model[k] for k in (cardiac_pathology.SYSTOLIC,cardiac_pathology.FILLING)})
    if model["version"] == RENAL_MODEL:
        body["conditions"].update({"volume_depletion":model["volume_depletion"],
                                   "acute_tubular_injury":model["acute_tubular_injury"]})
    if model["version"] == ACID_BASE_MODEL:
        body["conditions"].update({"ketotic_acidosis": model["ketotic_acidosis"],
                                   "lactate_associated_acidosis": model["lactate_component"]})
    return {**body, "sha256": canonical_sha256(body)}


def synchronize(play):
    model = play["_private_case"]["clinical_model"]
    play["shared_patient"] = snapshot(model, play["playthrough_id"], play["case_version_id"],
                                      play["elapsed_ms"], play["revision"])


def stores_values(version):
    """Whether this case keeps its patient's values with the save."""
    family = extensions.family_for(version)
    return version in STORED_VALUE_MODELS or (family is not None and family.stored_values)


def validate(play):
    model = play["_private_case"]["clinical_model"]
    if stores_values(model["version"]):
        _validate_stored(play, model)
        return
    expected = snapshot(model, play["playthrough_id"], play["case_version_id"],
                        play["elapsed_ms"], play["revision"])
    if play["shared_patient"] != expected:
        raise ValueError("invalid shared patient continuation")


def _validate_stored(play, model):
    """Verify a saved patient against the values stored with it.

    Recomputing the patient on load and demanding an exact match makes every
    saved game a hostage to the physiological model: a three per cent change to
    one quantity turned a finished encounter into `restore_blocked`. A patient
    whose values are stored is verified against those values instead. The
    binding (who, which case, which moment, which revision) must still match
    exactly, and the stored values must still be a complete, well formed,
    correctly owned patient, so a tampered save is refused as before. What is
    no longer required is that today's model would produce yesterday's numbers.
    """
    patient = play["shared_patient"]
    expected = snapshot(model, play["playthrough_id"], play["case_version_id"],
                        play["elapsed_ms"], play["revision"])
    binding = ("schema", "model_version", "owner", "playthrough_id", "case_version_id",
               "clinical_time_ms", "revision", "seed", "profile", "conditions")
    if (not isinstance(patient, dict)
            or any(patient.get(key) != expected[key] for key in binding)
            or set(patient) != set(expected)
            or patient.get("sha256") != canonical_sha256(
                {k: v for k, v in patient.items() if k != "sha256"})):
        raise ValueError("invalid shared patient continuation")
    values = patient["values"]
    if not isinstance(values, dict) or set(values) != set(expected["values"]):
        raise ValueError("invalid shared patient continuation")
    for key, record in values.items():
        unit = UNITS[key]
        if (not isinstance(record, dict) or record.get("owner") != OWNER
                or record.get("status") != "known" or record.get("unit") != unit
                or (record.get("value") not in CATEGORIES[key] if unit is None
                    else type(record.get("value")) not in (int, float)
                    or not math.isfinite(record["value"]))):
            raise ValueError("invalid shared patient continuation")
    if (not isinstance(patient["knowledge"], dict)
            or set(patient["knowledge"]) != set(expected["knowledge"])):
        raise ValueError("invalid shared patient continuation")


def values_for(model, time_ms, patient=None):
    if patient is None:
        return values_at(model, time_ms)
    if (patient["schema"] != SCHEMA or patient["model_version"] != model["version"]
            or patient["clinical_time_ms"] != time_ms):
        raise ValueError("shared patient time or version mismatch")
    return patient["values"]


def legacy_values(values):
    """Project shared values into the existing clinical UI's field names."""
    def value(key):
        record = values["state." + key]
        if record["status"] != "known" or record["unit"] != UNITS["state." + key]:
            raise ValueError("unavailable shared patient value")
        return record["value"]
    return {
        "temperature_c": value("temperature"), "respiratory_rate": value("respiratory_rate"),
        "spo2_percent": value("oxygen_saturation"), "heart_rate": value("heart_rate"),
        "blood_pressure": f'{value("systolic_pressure")}/{value("diastolic_pressure")}',
        "haemoglobin": value("haemoglobin"), "mcv": value("mcv"), "ferritin": value("ferritin"),
        "white_cells": value("white_cells"), "crp": value("crp"),
        "focal_opacity": value("focal_lung_finding") != "none",
    }
