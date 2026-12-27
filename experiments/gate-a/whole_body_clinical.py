"""The whole-body case family as the game serves it: panels, examinations, interview, grading.

Panel identifiers are prefixed so that this family owns every panel it serves.
An existing family already owns `cbc`, `ferritin` and `thyroid_function`, and
those remain theirs; a whole-body case answers from `wb_cbc` and the rest,
under the same display labels a player already knows.

Nothing here authors a value. Every number, finding and symptom is read off one
evaluation of the body, which is why an examination cannot disagree with a
blood test and the patient cannot deny something their measurements show.
"""
from types import MappingProxyType

import body_observations_v18 as observations
import whole_body_catalogue_v18 as catalogue
import whole_body_evidence_v18 as evidence
import whole_body_population as population
from marker_rubric import MarkerRubric

PREFIX = "wb_"
RUBRIC = "adult-whole-body-rubric-v1"
DIAGNOSES = dict(catalogue.ALL_DIAGNOSES)

# How long each investigation takes to come back. A fast panel is a cheap
# question only in minutes, not in judgement; the cost of asking is the
# gamification step and is deliberately not modelled here.
DELAYS = {
    "cbc": 900000, "chemistry": 1800000, "abg": 600000, "iron_studies": 3600000,
    "inflammatory_markers": 1800000, "liver_enzymes": 1800000,
    "bilirubin_fractionation": 1800000, "haemolysis_markers": 3600000,
    "coagulation": 1800000, "thyroid_function": 7200000, "haematinics": 7200000,
    "basal_adrenal_markers": 7200000, "natriuretic_peptide": 3600000,
    "echo_measurements": 7200000, "sodium_osmolality": 1800000,
    "urine_chemistry": 3600000, "urinalysis": 900000, "ketone_markers": 900000,
    "respiratory_function": 1800000,
}

LABELS = {
    "cbc": "Full blood count", "chemistry": "Chemistry", "abg": "Arterial blood gas",
    "iron_studies": "Iron studies", "inflammatory_markers": "Inflammatory markers",
    "liver_enzymes": "Liver enzymes", "bilirubin_fractionation": "Bilirubin fractionation",
    "haemolysis_markers": "Haemolysis markers", "coagulation": "Coagulation screen",
    "thyroid_function": "Thyroid function", "haematinics": "Vitamin B12, folate and metabolites",
    "basal_adrenal_markers": "Basal adrenal markers", "natriuretic_peptide": "Natriuretic peptide",
    "echo_measurements": "Echocardiogram measurements",
    "sodium_osmolality": "Sodium and osmolality", "urine_chemistry": "Urine chemistry",
    "urinalysis": "Urinalysis", "ketone_markers": "Ketones and glucose",
    "respiratory_function": "Respiratory function",
}

_TYPOGRAPHY = {"umol/L": "µmol/L", "ug/L": "µg/L", "10*9/L": "×10⁹/L", "10*12/L": "10¹²/L"}


def _display_unit(unit):
    return _TYPOGRAPHY.get(unit, unit)


# --------------------------------------------------------------------------
# What the body publishes, under the names the shared patient stores
# --------------------------------------------------------------------------
STATE_KEYS = {}        # shared-patient key -> body observable
CATEGORY_KEYS = {}     # shared-patient key -> body categorical code
DECIMALS = {}          # shared-patient key -> displayed decimal places
UNITS = {}
MEASURES = {}
PANELS = {}
METHODS = {}
NOTES = {}
QUALITATIVE_PANELS = {}

for _panel, _rows in observations.PANELS.items():
    _id = PREFIX + _panel
    _numeric = []
    _qualitative = []
    for _code, _label, _unit, _places, _reference in _rows:
        _key = PREFIX + _code
        if _code in observations._CATEGORICAL:
            CATEGORY_KEYS[_key] = _code
            UNITS[_key] = None
            _qualitative.append((_key, _label))
            continue
        STATE_KEYS[_key] = _code
        DECIMALS[_key] = _places
        UNITS[_key] = _unit
        _numeric.append((_key, _label, _display_unit(_unit),
                         dict(_reference) if isinstance(_reference, dict) else _reference))
    MEASURES[_id] = tuple(_numeric)
    if _qualitative:
        QUALITATIVE_PANELS[_id] = tuple(_qualitative)
    PANELS[_id] = {"label": LABELS[_panel], "delay_ms": DELAYS[_panel]}
    METHODS[_id] = "whole-body-" + _panel.replace("_", "-") + "/1"
    NOTES[_id] = ("Derived from one whole-body state, not authored per panel. "
                  "Fictional values with illustrative adult reference intervals.")

for _code, _label, _unit, _places in observations.VITALS:
    _key = PREFIX + _code
    STATE_KEYS[_key] = _code
    DECIMALS[_key] = _places
    UNITS[_key] = _unit

# Observables a panel used to report and no longer does. They stay in the
# shared patient so that an encounter saved before the change still opens: a
# stored save is verified against the keys it holds.
for _code, _unit, _places in (("urea_nitrogen", "mg/dL", 1),):
    _key = PREFIX + _code
    STATE_KEYS[_key] = _code
    DECIMALS[_key] = _places
    UNITS[_key] = _unit

# Findings the examination and the interview read, which no panel reports.
import body_model_v18 as _body

for _code in (*_body.SYMPTOM_KEYS,
              "plasma_volume_ratio", "circulating_volume_ratio",
              "capillary_refill", "postural_drop", "jugular_pressure",
              "oedema_score", "consolidation_drive", "congestion_drive", "obstruction_drive",
              "cholestasis_drive", "vibration_sense", "uraemic_acid_load"):
    _key = PREFIX + _code
    STATE_KEYS[_key] = _code
    DECIMALS[_key] = 3
    UNITS[_key] = "1"

STATE_KEYS = MappingProxyType(STATE_KEYS)
CATEGORY_KEYS = MappingProxyType(CATEGORY_KEYS)
DECIMALS = MappingProxyType(DECIMALS)
UNITS = MappingProxyType(UNITS)
MEASURES = MappingProxyType(MEASURES)
PANELS = MappingProxyType(PANELS)
METHODS = MappingProxyType(METHODS)
NOTES = MappingProxyType(NOTES)
QUALITATIVE_PANELS = MappingProxyType(QUALITATIVE_PANELS)
CATEGORIES = MappingProxyType({key: frozenset(("negative", "trace", "1+", "2+", "3+"))
                               for key in CATEGORY_KEYS})
CODED_PANELS = frozenset(PANELS)
EXAMS = observations.EXAMINATION_REGIONS
EXAM_LABELS = {"neurological": "Neurological examination"}


def category_of(state, code):
    return observations.categorical(state)[code]


def rounded(state, key):
    """The displayed value, rounded once, here, so every reader agrees."""
    places = DECIMALS[key]
    value = observations.quantity(state, STATE_KEYS[key])
    return round(value, places) if places else round(value)


# --------------------------------------------------------------------------
# What the game asks for
# --------------------------------------------------------------------------
def _value(values, key):
    import patient_state as patient

    record = values.get("state." + key)
    if (not isinstance(record, dict) or record.get("status") != "known"
            or record.get("owner") != patient.OWNER
            or record.get("unit") != patient.UNITS["state." + key]):
        raise ValueError("unavailable whole-body observation")
    return record["value"]


def _state(values):
    """The body's own names again, from the stored shared patient."""
    return {code: _value(values, key) for key, code in STATE_KEYS.items()}


def vitals(values):
    return {"temperature_c": _value(values, PREFIX + "temperature"),
            "respiratory_rate": _value(values, PREFIX + "respiratory_rate"),
            "spo2_percent": _value(values, PREFIX + "pulse_oximetry"),
            "heart_rate": _value(values, PREFIX + "heart_rate"),
            "blood_pressure": (str(_value(values, PREFIX + "systolic_pressure")) + "/"
                               + str(_value(values, PREFIX + "diastolic_pressure")))}


def examine(values, exam_id):
    if exam_id not in EXAMS:
        raise ValueError("unavailable whole-body examination")
    findings = observations.examination(_state(values), exam_id)
    lines = [observations.finding_line(name, finding) for name, finding in findings.items()]
    lines.append("Examination findings are derived from the same body state as the "
                 "investigations, so they cannot contradict a released result.")
    body = {"findings": lines}
    if exam_id == "general":
        body["vitals"] = vitals(values)
    return body, []


def diagnoses(model):
    return [model["phenotype"]["condition"]]


def symptom_report(model):
    """Answers for every interview topic, from the body and from its history."""
    state = population.values(model)
    answers = dict(model["phenotype"]["history"])
    for topic, reading in observations.symptom_reports(state).items():
        answers[topic] = _spoken(topic, reading)
    complaints = observations.presenting_complaints(state)
    answers["presenting"] = ("I have been " + " and ".join(_PHRASES[topic] for topic in complaints)
                             + "." if complaints else "I just have not felt right.")
    answers["unknown"] = "I am not sure what you mean, sorry."
    return answers


_PHRASES = {
    "breath": "getting short of breath", "fatigue": "very tired", "chest_pain": "having chest pain",
    "cough": "coughing", "sputum": "bringing up phlegm", "fever": "feverish",
    "thirst": "very thirsty", "urination": "passing a lot of water", "nausea": "feeling sick",
    "confusion": "muddled", "dizziness": "dizzy", "palpitations": "aware of my heart racing",
    "itch": "itchy all over", "numbness": "getting pins and needles in my feet",
    "jaundice": "noticing my eyes look yellow", "dark_urine": "passing dark urine",
    "pale_stool": "passing pale stools", "swelling": "swollen around the ankles",
    "salt_craving": "craving salty food", "weight_change": "losing weight",
    "cold_intolerance": "feeling the cold", "heat_intolerance": "feeling too hot",
    "abdominal_discomfort": "getting pain in my tummy",
}
_STRENGTH = {"slight": " a little", "moderate": " quite a bit", "severe": " a great deal"}


def _spoken(topic, reading):
    phrase = _PHRASES[topic]
    if not reading["present"]:
        return "No, I have not been " + phrase + "."
    return "Yes, I have been " + phrase + _STRENGTH.get(reading["grade"], "") + "."


def knowledge_topic(answers, topic):
    return topic, answers.get(topic, answers["unknown"]), []


def report(model, values, panel, annotate, *, measured_body=None):
    import clinical_laboratory as lab

    if panel not in PANELS:
        raise ValueError("unavailable whole-body investigation")
    body = (lab.measure(values, model["sex"], annotate=annotate, panel=panel,
                        model_version=model["version"])
            if measured_body is None else measured_body)
    roles = evidence.evidence_roles([{"kind": "investigation", "label": PANELS[panel]["label"],
                                     "body": body, "source_ms": 0}], model["sex"])
    supports = [name for name, checks in evidence.PATHWAYS.items()
                if all(roles & required for _, required in checks)]
    return body, supports


MARKER_RUBRIC = MarkerRubric(RUBRIC, evidence.PATHWAYS,
                             frozenset({catalogue.UNRESOLVED}), frozenset(PANELS))

SOURCES = [
    {"title": "Whole-body model design notes", "url": "https://github.com/MarcusFunt/"
     "Medical-Diagnostics-Game-Prototype/blob/main/docs/platform/WHOLE-BODY-MODEL.md"},
]


def grade(play, submission, catalog):
    model = play["_private_case"]["clinical_model"]
    truth = set(diagnoses(model))
    condition = catalogue.BY_ID[model["phenotype"]["condition"]]
    explanation = [
        "This patient was generated from one body: " + condition.label.lower()
        + ", driven by " + ", ".join(sorted(condition.mechanisms)) + ".",
        "Every result, finding and answer came from that one state, so an irrelevant "
        "investigation reads normal rather than being absent, and no test is a free clue.",
        "Fictional case. The model is internally consistent; it is not clinically validated.",
    ]
    return MARKER_RUBRIC.grade(
        play, submission, catalog, truth,
        lambda items: evidence.evidence_roles(items, model["sex"]), explanation,
        {"scope": "Fictional case only; written reasoning is recorded, not automatically assessed.",
         "cause": "No treatment, imaging, histology or microbiology is modelled.",
         "interpretation": "Evidence gates are synthetic teaching constraints, not clinical thresholds."},
        SOURCES)
