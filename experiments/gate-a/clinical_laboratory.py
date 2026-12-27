"""Versioned, fictional laboratory panels projected from a patient snapshot."""
from __future__ import annotations

import math
from contracts.platform_v1 import canonical_sha256
import patient_state
import whole_body_cases as whole_body
import measurement_uncertainty as noise
import hepatic_evidence
import water_balance_evidence
import adrenal_evidence
import clinical_family_registry as extensions
from clinical_shared_panels import CBC, FERRITIN

CBC_METHOD = "authored-cbc/1"
CBC_SCHEMA = "clinical-cbc-acquisition/1"
LAB_SCHEMA = "clinical-lab-acquisition/2"
VARIED_LAB_SCHEMA = "clinical-lab-acquisition/3"
MEASURED_PRACTICE_VERSION = "mixed-practice/2"
EXPANDED_PRACTICE_VERSION = "mixed-practice/3"
COMPREHENSIVE_PRACTICE_VERSION = "mixed-practice/4"
TEN_FAMILY_PRACTICE_VERSION = "mixed-practice/5"
JUDGMENT_PRACTICE_VERSION = "mixed-practice/6"
SHARED_PRACTICE_VERSION = "mixed-practice/7"
ELEVEN_FAMILY_PRACTICE_VERSION = "mixed-practice/8"
THIRTEEN_FAMILY_PRACTICE_VERSION = "mixed-practice/9"
OVERLAP_PRACTICE_VERSION = "mixed-practice/10"
FOCUSED_JUDGMENT_VERSIONS = (
    "focused-judgment/adrenal/1", "focused-judgment/thyroid/1", "focused-judgment/nutrition/1",
)
VARIATION_PRACTICE_VERSIONS = (*FOCUSED_JUDGMENT_VERSIONS,MEASURED_PRACTICE_VERSION, EXPANDED_PRACTICE_VERSION, COMPREHENSIVE_PRACTICE_VERSION,TEN_FAMILY_PRACTICE_VERSION,JUDGMENT_PRACTICE_VERSION,SHARED_PRACTICE_VERSION,ELEVEN_FAMILY_PRACTICE_VERSION,THIRTEEN_FAMILY_PRACTICE_VERSION,OVERLAP_PRACTICE_VERSION)
METHODS = {"cbc": "authored-cbc/2", "chemistry": "authored-chemistry/1", "abg": "authored-abg/1"}
URINE_METHOD = "authored-urinalysis/1"
ACID_BASE_METHODS = {"chemistry": "authored-acid-base-chemistry/1",
                     "beta_hydroxybutyrate": "authored-blood-bhb/1", "lactate": "authored-blood-lactate/1"}
CARDIAC_METHODS = {"bnp":"authored-bnp/1"}
CARDIORENAL_METHODS={**CARDIAC_METHODS,"renal_function":"authored-renal-function/1"}
WATER_BALANCE_METHODS={"sodium_osmolality":"authored-sodium-osmolality/1",
                       "urine_osmolality_sodium":"authored-spot-urine-osmolality-sodium/1"}
ADRENAL_METHODS={**WATER_BALANCE_METHODS,"basal_adrenal_markers":"authored-basal-adrenal-markers/1"}
HEPATIC_METHODS = {"liver_enzymes":"authored-liver-enzymes/1",
                   "bilirubin_fractionation":"authored-bilirubin-fractionation/1"}
COMPOSED_METHODS = {"iron_studies": "authored-iron-studies/1", "ferritin": "authored-ferritin/1",
                    "crp": "authored-crp/1", "soluble_transferrin_receptor": "authored-sTFR/1"}
HAEMOGLOBIN_REFERENCE = {"female": ("120–160", 120), "male": ("130–170", 130)}

# Teaching intervals are illustrative. They are not laboratory-validated ranges.
CHEMISTRY = (
    ("sodium", "Sodium", "mmol/L", "135–145"),
    ("potassium", "Potassium", "mmol/L", "3.5–5.1"),
    ("chloride", "Chloride", "mmol/L", "98–107"),
    ("serum_total_co2", "Serum total CO₂", "mmol/L", "22–29"),
    ("albumin", "Albumin", "g/L", "35–50"),
    ("total_protein", "Total protein", "g/L", "60–80"),
    ("glucose", "Glucose", "mmol/L", "3.9–7.8"),
    ("creatinine", "Creatinine", "µmol/L", {"female": "45–90", "male": "60–110"}),
    ("urea_nitrogen", "Blood urea nitrogen", "mg/dL", "7–20"),
)
ABG = (
    ("arterial_ph", "Arterial pH", "1", "7.35–7.45"),
    ("arterial_pco2", "PaCO₂", "mmHg", "35–45"),
    ("arterial_po2", "PaO₂", "mmHg", "75–100"),
    ("arterial_bicarbonate", "Calculated bicarbonate", "mmol/L", "22–26"),
    ("arterial_saturation", "Arterial oxygen saturation", "%", "95–100"),
)
PANELS = {"cbc": CBC, "chemistry": CHEMISTRY, "abg": ABG}
CARDIAC_PANELS = {"bnp":(("bnp","BNP","pg/mL","Illustrative; context dependent"),)}
CARDIORENAL_RENAL=tuple(spec for spec in CHEMISTRY if spec[0] in {"potassium","serum_total_co2","creatinine","urea_nitrogen"})
CARDIORENAL_PANELS={**CARDIAC_PANELS,"renal_function":CARDIORENAL_RENAL}
WATER_BALANCE_PANELS={
    "sodium_osmolality":(("sodium","Sodium","mmol/L","135-145 (illustrative)"),
        ("potassium","Potassium","mmol/L","3.5-5.1 (illustrative)"),
        ("chloride","Chloride","mmol/L","98-107 (illustrative)"),
        ("glucose","Glucose","mmol/L","Context dependent"),
        ("urea","Urea","mmol/L","3-7 (illustrative)"),
        ("creatinine","Creatinine","µmol/L","Context dependent"),
        ("calculated_osmolarity","Calculated osmolarity","mOsm/L","2*Na + glucose + urea"),
        ("effective_osmolarity","Calculated effective osmolarity","mOsm/L","2*Na + glucose"),
        ("serum_osmolality","Simulated measured serum osmolality","mOsm/kg","Illustrative proxy")),
    "urine_osmolality_sodium":(("urine_sodium","Urine sodium","mmol/L","Context dependent spot sample"),
        ("urine_osmolality","Urine osmolality","mOsm/kg","Context dependent spot sample")),
}
ADRENAL_PANELS={**WATER_BALANCE_PANELS,"basal_adrenal_markers":(
        ("cortisol","Cortisol","nmol/L","Unstimulated fictional marker; time and assay dependent"),
        ("acth","ACTH","pg/mL","Unstimulated fictional marker; assay dependent"))}
HEPATIC_PANELS={
    "liver_enzymes":(("alt","ALT","U/L","ULN 40 (illustrative)"),("ast","AST","U/L","ULN 40 (illustrative)"),
                     ("alp","Alkaline phosphatase","U/L","ULN 120 (illustrative)"),("ggt","GGT","U/L","ULN 48 (illustrative)"),
                     ("liver_r_ratio","ALT/ALP R ratio","1","Calculated from ALT/40 and ALP/120")),
    "bilirubin_fractionation":(("total_bilirubin","Total bilirubin","µmol/L","ULN 17 (illustrative)"),
                               ("direct_bilirubin","Direct bilirubin","µmol/L","Context dependent"),
                               ("indirect_bilirubin","Indirect bilirubin","µmol/L","Calculated component"))}
ACID_BASE_CHEMISTRY = CHEMISTRY + (
    ("anion_gap", "Anion gap", "mmol/L", "8-12 (illustrative)"),
    ("corrected_anion_gap", "Albumin-adjusted anion gap", "mmol/L", "8-12 (illustrative)"),
)
ACID_BASE_PANELS = {
    "beta_hydroxybutyrate": (("beta_hydroxybutyrate", "Beta-hydroxybutyrate", "mmol/L", "0-0.6 (illustrative)"),),
    "lactate": (("lactate", "Lactate", "mmol/L", "0.5-2.0 (illustrative)"),),
}
URINALYSIS = (
    ("urine_specific_gravity", "Specific gravity", "1", "1.005–1.030"),
    ("urine_ph", "Urine pH", "1", "4.5–8.0"),
)
# Separate from the general panels so older model versions keep their contract.
COMPOSED_PANELS = {
    "ferritin": FERRITIN,
    "crp": (("crp", "CRP", "mg/L", "0–5"),),
    "iron_studies": (
        ("ferritin", "Ferritin", "µg/L", "15–150"),
        ("serum_iron", "Serum iron", "µmol/L", "10–30"),
        ("transferrin", "Transferrin", "g/L", "2.0–3.6"),
        ("transferrin_saturation", "Transferrin saturation", "%", "20–45"),
    ),
    "soluble_transferrin_receptor": (
        ("soluble_transferrin_receptor", "Soluble transferrin receptor", "mg/L", "0.8–2.2"),
    ),
}
URINE_QUALITATIVE = (
    ("urine_glucose", "Glucose"), ("urine_ketones", "Ketones"),
    ("urine_blood", "Blood"), ("urine_protein", "Protein"),
    ("urine_leukocytes", "Leukocyte esterase"), ("urine_nitrite", "Nitrite"),
)


def managed(panel, model_version):
    capability = patient_state.CASE_CAPABILITIES.get(model_version) if type(model_version) is str else None
    return capability is not None and type(panel) is str and panel in capability.managed_panels


def specifications(panel, model_version):
    if model_version in patient_state.WHOLE_BODY_MODELS:
        return tuple((key, label, unit, reference) for key, label, unit, _, reference
                     in whole_body.panel_entries(panel))
    family=extensions.family_for(model_version)
    if family:return family.clinical.MEASURES[panel]
    if model_version == patient_state.ADRENAL_MODEL:
        return ADRENAL_PANELS[panel]
    if model_version == patient_state.WATER_BALANCE_MODEL:
        return WATER_BALANCE_PANELS[panel]
    if model_version == patient_state.CARDIORENAL_MODEL:
        return CARDIORENAL_PANELS[panel]
    if model_version == patient_state.HEPATIC_MODEL:
        return HEPATIC_PANELS[panel]
    if model_version == patient_state.CARDIAC_MODEL:
        return CARDIAC_PANELS[panel]
    if model_version == patient_state.ACID_BASE_MODEL:
        if panel == "chemistry":
            return ACID_BASE_CHEMISTRY
        if panel in ACID_BASE_PANELS:
            return ACID_BASE_PANELS[panel]
    return CBC[:3] if model_version == patient_state.MODEL else (
        URINALYSIS if panel == "urinalysis" else COMPOSED_PANELS[panel] if panel in COMPOSED_PANELS
        else PANELS[panel])


def measure(values, sex, annotate=True, *, panel="cbc", model_version=patient_state.LAB_MODEL):
    if model_version in patient_state.WHOLE_BODY_MODELS:
        if sex not in HAEMOGLOBIN_REFERENCE or not managed(panel, model_version):
            raise ValueError("unavailable whole-body panel")
        return whole_body.measure(values, sex, panel, patient_state.OWNER, annotate)
    if sex not in HAEMOGLOBIN_REFERENCE or not managed(panel, model_version):
        raise ValueError("unavailable laboratory panel")
    specs = specifications(panel, model_version)
    family = extensions.family_for(model_version)
    # A family may publish the observation code beside each measurement, so
    # that grading can read the code rather than guess from a display label.
    coded = bool(family) and panel in family.coded_panels
    measurements = []
    for key, name, unit, reference in specs:
        record = values.get("state." + key)
        expected_unit = patient_state.UNITS["state." + key]
        if (not isinstance(record, dict) or record.get("status") != "known"
                or record.get("unit") != expected_unit or record.get("owner") != patient_state.OWNER
                or type(record.get("value")) not in (int, float)
                or not math.isfinite(record["value"]) or record["value"] < 0):
            raise ValueError("unavailable CBC input" if panel == "cbc" else "unavailable laboratory input")
        if key == "haemoglobin":
            reference = HAEMOGLOBIN_REFERENCE[sex][0]
        elif isinstance(reference, dict):
            reference = reference[sex]
        measurement = {"name": name, "value": record["value"], "unit": unit,
                       "reference": reference}
        if coded:
            measurement["code"] = key[len(family.clinical.PREFIX):]
        measurements.append(measurement)
    result = {"measurements": measurements}
    if coded and panel in family.qualitative_panels:
        qualitative = []
        for key, name in family.qualitative_panels[panel]:
            record = values.get("state." + key)
            if (not isinstance(record, dict) or record.get("status") != "known"
                    or record.get("owner") != patient_state.OWNER
                    or record.get("unit") is not None
                    or record.get("value") not in patient_state.CATEGORIES["state." + key]):
                raise ValueError("unavailable qualitative input")
            qualitative.append({"name": name, "value": record["value"], "reference": "negative",
                                "code": key[len(family.clinical.PREFIX):]})
        result["qualitative"] = qualitative
    if panel == "urinalysis":
        qualitative = []
        for key, name in URINE_QUALITATIVE:
            record = values.get("state." + key)
            if (not isinstance(record, dict) or record.get("status") != "known"
                    or record.get("owner") != patient_state.OWNER or record.get("unit") is not None
                    or record.get("value") not in patient_state.CATEGORIES["state." + key]):
                raise ValueError("unavailable urine input")
            qualitative.append({"name": name, "value": record["value"], "reference": "negative"})
        result["qualitative"] = qualitative
    if annotate:
        if model_version == patient_state.MODEL:
            result["notes"] = ["This fictional teaching panel includes haemoglobin, MCV and white cell count only."]
        else:
            result["notes"] = ["Fictional simulated measurements and illustrative adult reference intervals."]
            if family:result["notes"].append(family.clinical.NOTES[panel])
            if panel == "basal_adrenal_markers":
                result["notes"].append("Paired authored basal markers; no time-of-day, assay calibration or stimulation response modeled. Not a clinical diagnostic test.")
            if panel == "sodium_osmolality":
                result["notes"].append("Calculated osmolarity (mOsm/L) includes urea; calculated effective osmolarity excludes it. The separate authored measured-osmolality proxy (mOsm/kg) is not analyzer-calibrated.")
            if panel == "urine_osmolality_sodium":
                result["notes"].append("Spot urine concentrations, not timed excretion. Interpret alongside a temporally compatible serum panel; this fictional result cannot establish an endocrine diagnosis.")
            if panel == "renal_function":
                result["notes"].append("Scoped fictional renal function panel; no calibrated eGFR, full chemistry or measured timed urine output.")
            if panel == "liver_enzymes":
                result["notes"].append("R ratio uses the displayed ALT and ALP and fixed illustrative upper reference limits of 40 and 120 U/L. It describes a biochemical pattern, not a cause.")
            if panel == "bilirubin_fractionation":
                result["notes"].append("Direct and indirect bilirubin sum to the released total. No synthetic liver-function or anatomical obstruction assessment is implied.")
            if panel == "bnp":
                result["notes"].append("BNP is a nonspecific authored wall-stress marker; no clinical threshold is validated here.")
            if panel == "abg":
                result["notes"].append("Bicarbonate and oxygenation are modeled approximations.")
            if model_version == patient_state.ACID_BASE_MODEL and panel == "chemistry":
                result["notes"].append("Anion gap is calculated from released sodium, chloride and serum total CO2; albumin adjustment is illustrative.")
    return result


def evidence_roles(body, sex, panel="cbc", *, model_version=None):
    if model_version in patient_state.WHOLE_BODY_MODELS:
        if panel not in whole_body.panels_for(model_version):
            raise ValueError("unknown whole-body evidence panel")
        return sorted(whole_body.roles_for([{"kind": "investigation", "body": body}], sex))
    """Derive evidence roles from released values without asserting a diagnosis."""
    family=extensions.family_for_panel(panel)
    if family:return sorted(family.evidence.evidence_roles([{"kind":"investigation","source_ms":0,"label":family.clinical.PANELS[panel]["label"],"body":body}],sex))
    if panel == "basal_adrenal_markers":
        return sorted(adrenal_evidence.evidence_roles([{"kind":"investigation","source_ms":0,"label":adrenal_evidence.HORMONE_LABEL,"body":body}]))
    if panel in WATER_BALANCE_PANELS:
        return sorted(water_balance_evidence.evidence_roles([{"kind":"investigation","source_ms":0,"label":water_balance_evidence.PANELS[panel]["label"],"body":body}]))
    if panel == "renal_function":
        entries=body["measurements"]
        expected={name:unit for _,name,unit,_ in CARDIORENAL_RENAL}
        if (len(entries)!=len(expected) or {e["name"]:e["unit"] for e in entries}!=expected
                or any(type(e["value"]) not in (int,float) or not 0<=e["value"]<=1e6
                       or not math.isfinite(e["value"]) for e in entries)):
            raise ValueError("invalid scoped renal function measurement")
        results={e["name"]:e["value"] for e in entries}
        return (["raised_creatinine"] if results["Creatinine"]>(90 if sex=="female" else 110) else [])+(
                ["raised_urea_nitrogen"] if results["Blood urea nitrogen"]>20 else [])
    if panel in HEPATIC_PANELS:
        return sorted(hepatic_evidence.evidence_roles([{"kind":"investigation",
                     "label":hepatic_evidence.PANELS[panel]["label"],"body":body}]))
    if panel == "bnp":
        entries=body["measurements"]
        if (len(entries)!=1 or entries[0]["name"]!="BNP" or entries[0]["unit"]!="pg/mL"):
            raise ValueError("invalid BNP measurement")
        return ["raised_bnp"] if entries[0]["value"]>100 else []
    if panel in COMPOSED_PANELS:
        results = {m["name"]: m for m in body["measurements"]}
        roles = []
        expected = {"Ferritin": "µg/L", "CRP": "mg/L", "Transferrin saturation": "%",
                    "Soluble transferrin receptor": "mg/L"}
        if any(m["unit"] != expected[name] for name, m in results.items() if name in expected):
            raise ValueError("invalid iron study units")
        if "Ferritin" in results and results["Ferritin"]["value"] < 30:
            roles.append("low_ferritin")
        if "Transferrin saturation" in results and results["Transferrin saturation"]["value"] < 20:
            roles.append("low_transferrin_saturation")
        if "CRP" in results and results["CRP"]["value"] > 5:
            roles.append("raised_crp")
        if ("Soluble transferrin receptor" in results
                and results["Soluble transferrin receptor"]["value"] > 2.2):
            roles.append("raised_soluble_transferrin_receptor")
        return roles
    if panel == "chemistry":
        results = {m["name"]: m for m in body["measurements"]}
        roles = []
        if results["Glucose"]["unit"] != "mmol/L" or results["Creatinine"]["unit"] != "µmol/L":
            raise ValueError("invalid chemistry units")
        if results["Glucose"]["value"] > 7.8:
            roles.append("high_glucose")
        if results["Creatinine"]["value"] > (90 if sex == "female" else 110):
            roles.append("raised_creatinine")
        if results["Blood urea nitrogen"]["value"] > 20:
            roles.append("raised_urea_nitrogen")
        return roles
    if panel == "urinalysis":
        glucose = next(m for m in body["qualitative"] if m["name"] == "Glucose")
        return ["glycosuria"] if glucose["value"] in {"1+", "2+", "3+"} else []
    # Low haemoglobin is nonspecific and does not establish its cause.
    if panel != "cbc":
        return []
    haemoglobin = next(m for m in body["measurements"] if m["name"] == "Haemoglobin")
    if haemoglobin["unit"] != "g/L":
        raise ValueError("invalid haemoglobin unit")
    return ["low_haemoglobin"] if haemoglobin["value"] < HAEMOGLOBIN_REFERENCE[sex][1] else []


def measurement_protocol(case, panel):
    """Select only from the authority's accepted private case, never user parameters."""
    if (case.get("practice_version") in VARIATION_PRACTICE_VERSIONS
            and panel in noise.PANELS and managed(panel, case["clinical_model"]["version"])):
        return noise.PROTOCOL
    return None


def panel_method(version, panel, legacy=False):
    """The laboratory method a case version publishes for one panel.

    Release and restoration must name the same method, so both read it here
    rather than each deriving it for themselves.
    """
    family = extensions.family_for(version)
    return (whole_body.method_for(version) + ":" + panel if version in patient_state.WHOLE_BODY_MODELS
            else family.clinical.METHODS[panel] if family
            else CBC_METHOD if legacy
            else URINE_METHOD if panel == "urinalysis"
            else ACID_BASE_METHODS[panel] if version == patient_state.ACID_BASE_MODEL and panel in ACID_BASE_METHODS
            else ADRENAL_METHODS[panel] if version == patient_state.ADRENAL_MODEL and panel in ADRENAL_METHODS
            else WATER_BALANCE_METHODS[panel] if version == patient_state.WATER_BALANCE_MODEL and panel in WATER_BALANCE_METHODS
            else CARDIORENAL_METHODS[panel] if version == patient_state.CARDIORENAL_MODEL and panel in CARDIORENAL_METHODS
            else HEPATIC_METHODS[panel] if version == patient_state.HEPATIC_MODEL and panel in HEPATIC_METHODS
            else CARDIAC_METHODS[panel] if version == patient_state.CARDIAC_MODEL and panel in CARDIAC_METHODS
            else COMPOSED_METHODS[panel] if panel in COMPOSED_METHODS else METHODS[panel])


def capture(patient, order_id, panel="cbc", *, protocol=None):
    """Bind the result to the exact accepted patient snapshot and order."""
    version = patient["model_version"]
    if (patient["schema"] != patient_state.SCHEMA or not isinstance(order_id, str) or not order_id
            or patient["sha256"] != canonical_sha256({k: v for k, v in patient.items() if k != "sha256"})
            or not managed(panel, version)):
        raise ValueError("invalid laboratory acquisition")
    body = measure(patient["values"], patient["profile"]["sex"], panel=panel, model_version=version)
    legacy = version == patient_state.MODEL
    expected_protocol = noise.PROTOCOL if (
        any(patient["case_version_id"].endswith(":" + practice) for practice in VARIATION_PRACTICE_VERSIONS)
        and panel in noise.PANELS and version in noise.MODELS) else None
    if protocol != expected_protocol:
        raise ValueError("laboratory measurement protocol mismatch")
    if protocol is not None:
        body = noise.measure(body, panel, version, noise.AcquisitionKey(
            patient["playthrough_id"], patient["case_version_id"], order_id, patient["clinical_time_ms"]))
    identity = {
        "schema": CBC_SCHEMA if legacy else LAB_SCHEMA,
        "method": panel_method(version, panel, legacy),
        "playthrough_id": patient["playthrough_id"], "case_version_id": patient["case_version_id"],
        "order_id": order_id, "source_ms": patient["clinical_time_ms"], "source_revision": patient["revision"],
        "patient_snapshot_sha256": patient["sha256"], "body_sha256": canonical_sha256(body),
    }
    if protocol is not None:
        identity.update(schema=VARIED_LAB_SCHEMA, method=protocol + ":" + panel,
                        measurement_protocol=protocol)
    if legacy:
        identity["acquisition_id"] = "cbc-" + canonical_sha256({
            key: identity[key] for key in ("playthrough_id", "case_version_id", "order_id")
        })[:24]
    else:
        identity["panel_id"] = panel
        identity["model_version"] = version
        identity["acquisition_id"] = "lab-" + canonical_sha256({
            key: identity[key] for key in ("playthrough_id", "case_version_id", "order_id", "panel_id")
        })[:24]
    return {"body": body, "acquisition": {**identity, "sha256": canonical_sha256(identity)}}


def public_acquisition(acquisition):
    return {key: acquisition[key] for key in ("acquisition_id", "source_ms", "source_revision", "method")}


def _validate_stored_capture(play, order_id, order, captured, acquisition, revision):
    """Verify a released result against itself, not against today's model.

    Re-measuring the patient on load and demanding the same numbers made every
    released result depend on the physiological model never changing again.
    A result whose patient is stored with the save is verified through its own
    chain instead: the body hashes to the digest inside the acquisition, the
    acquisition hashes to its own signature, and every binding field still
    names this play, this case version, this order and this panel. A released
    value therefore cannot be altered after the fact, but a later correction to
    the model no longer invalidates an encounter that is already under way.
    """
    panel = order["test_id"]
    version = play["_private_case"]["clinical_model"]["version"]
    expected_id = "lab-" + canonical_sha256({
        "playthrough_id": play["playthrough_id"], "case_version_id": play["case_version_id"],
        "order_id": order_id, "panel_id": panel})[:24]
    bindings = {"schema": LAB_SCHEMA, "method": panel_method(version, panel),
                "playthrough_id": play["playthrough_id"],
                "case_version_id": play["case_version_id"], "order_id": order_id,
                "source_ms": order["capture_at_ms"], "source_revision": revision,
                "panel_id": panel, "model_version": version, "acquisition_id": expected_id}
    if (set(captured) != {"body", "acquisition", "supports"}
            or not isinstance(acquisition, dict)
            or any(acquisition.get(key) != value for key, value in bindings.items())
            or set(acquisition) != set(bindings) | {"patient_snapshot_sha256", "body_sha256", "sha256"}
            or acquisition["body_sha256"] != canonical_sha256(captured["body"])
            or acquisition["sha256"] != canonical_sha256(
                {k: v for k, v in acquisition.items() if k != "sha256"})):
        raise ValueError("invalid laboratory capture binding")
    return public_acquisition(acquisition)


def validate_capture(play, order_id, order):
    captured = order["capture"]
    acquisition = captured["acquisition"]
    revision = acquisition["source_revision"]
    if type(revision) is not int or not 0 <= revision <= play["revision"]:
        raise ValueError("invalid laboratory source revision")
    model = play["_private_case"]["clinical_model"]
    if patient_state.stores_values(model["version"]):
        return _validate_stored_capture(play, order_id, order, captured, acquisition, revision)
    source = patient_state.snapshot(model, play["playthrough_id"], play["case_version_id"],
                                    order["capture_at_ms"], revision)
    expected = capture(source, order_id, order["test_id"],
                       protocol=measurement_protocol(play["_private_case"], order["test_id"]))
    if (set(captured) != {"body", "acquisition", "supports"}
            or captured["body"] != expected["body"] or acquisition != expected["acquisition"]):
        raise ValueError("invalid laboratory capture binding")
    return public_acquisition(acquisition)
