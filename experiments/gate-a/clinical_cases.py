"""Bounded fictional teaching cases. Every public observation derives from one case model.

This is an illustrative, versioned simulation. It has not been clinically validated.
No real patient data, radiograph pixels or waveform assets are represented here.
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import textwrap
import interview_scope

import patient_state
import whole_body_cases as whole_body
import anaemia_pathology as anaemia
import anaemia_population
import acute_pathology
import metabolic_population
import multisystem_population
import respiratory_population
import respiratory_pathology
import acid_base_population
import acid_base_pathology
import clinical_laboratory as laboratory
import measurement_uncertainty as measurement_noise
import clinical_ecg
import renal_population
import renal_pathology
import renal_clinical
import cardiac_population
import cardiac_pathology
import cardiac_clinical
import hepatic_population
import hepatic_pathology
import hepatic_clinical
import cardiorenal_clinical
import cardiorenal_population
import water_balance_population
import water_balance_pathology
import water_balance_clinical
import adrenal_population
import adrenal_pathology
import adrenal_clinical
import clinical_family_registry as extensions
from contracts.clinical_dialogue_topics import topic_vocabulary

MODEL_VERSION = patient_state.MULTIMODAL_MODEL
RUBRIC_VERSION = "adult-dyspnoea-rubric-v1"
LEGACY_REVISED_RUBRIC = "adult-dyspnoea-rubric/2"
ACUTE_RUBRIC = "adult-acute-rubric-v3"
COMPOSED_RUBRIC = "adult-anaemia-composition-rubric/2"
METABOLIC_RUBRIC = "adult-metabolic-rubric/1"
MULTISYSTEM_RUBRIC = "adult-multisystem-rubric/1"
RESPIRATORY_RUBRIC = "adult-respiratory-rubric/1"
ACID_BASE_RUBRIC = "adult-acid-base-rubric/1"
RENAL_RUBRIC = renal_clinical.RUBRIC
CARDIAC_RUBRIC = cardiac_clinical.RUBRIC
HEPATIC_RUBRIC = hepatic_clinical.RUBRIC
CARDIORENAL_RUBRIC = cardiorenal_clinical.RUBRIC
WATER_BALANCE_RUBRIC = water_balance_clinical.RUBRIC
ADRENAL_RUBRIC = adrenal_clinical.RUBRIC
PRACTICE_VERSION = "mixed-practice/1"
MEASURED_PRACTICE_VERSION = laboratory.MEASURED_PRACTICE_VERSION
EXPANDED_PRACTICE_VERSION = laboratory.EXPANDED_PRACTICE_VERSION
COMPREHENSIVE_PRACTICE_VERSION = laboratory.COMPREHENSIVE_PRACTICE_VERSION
TEN_FAMILY_PRACTICE_VERSION = laboratory.TEN_FAMILY_PRACTICE_VERSION
JUDGMENT_PRACTICE_VERSION = laboratory.JUDGMENT_PRACTICE_VERSION
SHARED_PRACTICE_VERSION = laboratory.SHARED_PRACTICE_VERSION
ELEVEN_FAMILY_PRACTICE_VERSION = laboratory.ELEVEN_FAMILY_PRACTICE_VERSION
THIRTEEN_FAMILY_PRACTICE_VERSION = laboratory.THIRTEEN_FAMILY_PRACTICE_VERSION
OVERLAP_PRACTICE_VERSION = laboratory.OVERLAP_PRACTICE_VERSION
SHARED_MENU_PRACTICE_VERSIONS = (SHARED_PRACTICE_VERSION,ELEVEN_FAMILY_PRACTICE_VERSION,THIRTEEN_FAMILY_PRACTICE_VERSION,OVERLAP_PRACTICE_VERSION)
FOCUSED_JUDGMENT_FAMILIES = {
    "focused-judgment/adrenal/1": patient_state.ADRENAL_MODEL,
    "focused-judgment/thyroid/1": patient_state.THYROID_MODEL,
    "focused-judgment/nutrition/1": patient_state.NUTRITION_MODEL,
}
assert tuple(FOCUSED_JUDGMENT_FAMILIES)==laboratory.FOCUSED_JUDGMENT_VERSIONS
DEFERRAL_PRACTICE_VERSIONS = (JUDGMENT_PRACTICE_VERSION,*SHARED_MENU_PRACTICE_VERSIONS,*FOCUSED_JUDGMENT_FAMILIES)
DEFER = "unresolved_assessment"
DEFER_LABEL = "Defer specific diagnosis: evidence insufficient"
DEFERRAL_RUBRIC = "mixed-judgment-deferral/1"
PRACTICE_VERSIONS = (*FOCUSED_JUDGMENT_FAMILIES,PRACTICE_VERSION, MEASURED_PRACTICE_VERSION, EXPANDED_PRACTICE_VERSION, COMPREHENSIVE_PRACTICE_VERSION,TEN_FAMILY_PRACTICE_VERSION,JUDGMENT_PRACTICE_VERSION,SHARED_PRACTICE_VERSION,ELEVEN_FAMILY_PRACTICE_VERSION,THIRTEEN_FAMILY_PRACTICE_VERSION,OVERLAP_PRACTICE_VERSION)
PRACTICE_FAMILIES = (patient_state.VARIED_MODEL, patient_state.METABOLIC_MODEL,
                     patient_state.MULTISYSTEM_MODEL, patient_state.RESPIRATORY_MODEL, patient_state.ACID_BASE_MODEL)
EXPANDED_PRACTICE_FAMILIES = (*PRACTICE_FAMILIES, patient_state.RENAL_MODEL)
COMPREHENSIVE_PRACTICE_FAMILIES = (*EXPANDED_PRACTICE_FAMILIES,patient_state.CARDIAC_MODEL,patient_state.HEPATIC_MODEL,patient_state.CARDIORENAL_MODEL)
TEN_FAMILY_PRACTICE_FAMILIES = (*COMPREHENSIVE_PRACTICE_FAMILIES,patient_state.WATER_BALANCE_MODEL)
ELEVEN_FAMILY_PRACTICE_FAMILIES = (*TEN_FAMILY_PRACTICE_FAMILIES,patient_state.ADRENAL_MODEL)
THIRTEEN_FAMILY_PRACTICE_FAMILIES = (*ELEVEN_FAMILY_PRACTICE_FAMILIES,patient_state.THYROID_MODEL,patient_state.NUTRITION_MODEL)
OVERLAP_PRACTICE_FAMILIES = (patient_state.METABOLIC_MODEL,patient_state.MULTISYSTEM_MODEL,patient_state.ACID_BASE_MODEL,
                             patient_state.WATER_BALANCE_MODEL,patient_state.ADRENAL_MODEL,patient_state.THYROID_MODEL,patient_state.NUTRITION_MODEL)
SOURCES = [
    {"title": "NICE NG250, pneumonia diagnosis and management",
     "url": "https://www.nice.org.uk/guidance/NG250/chapter/recommendations"},
    {"title": "British Society of Gastroenterology, iron deficiency anaemia in adults",
     "url": "https://gut.bmj.com/content/70/11/2030"},
    {"title": "NICE NG148, acute kidney injury",
     "url": "https://www.nice.org.uk/guidance/ng148/chapter/Recommendations"},
    {"title": "MedlinePlus, urinalysis",
     "url": "https://medlineplus.gov/urinalysis.html"},
    {"title": "MedlinePlus, glucose in urine",
     "url": "https://medlineplus.gov/lab-tests/glucose-in-urine-test/"},
]
DIAGNOSES = {
    "pneumonia": "Community-acquired pneumonia",
    "iron_deficiency_anemia": "Iron deficiency anaemia",
    "anemia_of_inflammation": "Anaemia of inflammation",
    "viral_respiratory_infection": "Viral respiratory infection",
    "asthma": "Asthma",
    "heart_failure": "Heart failure",
    "anemia_unspecified": "Anaemia, cause unspecified",
    "volume_depletion": "Volume depletion with renal hypoperfusion",
    "hyperglycemia": "Hyperglycaemia",
}
ACID_BASE_DIAGNOSES = {
    "ketotic_acidosis": "Ketotic hyperglycaemic metabolic acidosis (DKA pattern)",
    "lactate_associated_acidosis": "Lactate-associated acid contribution",
    "metabolic_acidosis_unspecified": "Metabolic acidosis, contributor unspecified",
}


if set(extensions.DIAGNOSES)&(set(DIAGNOSES)|set(ACID_BASE_DIAGNOSES)|set(renal_clinical.DIAGNOSES)|set(cardiac_clinical.DIAGNOSES)|set(hepatic_clinical.DIAGNOSES)|set(cardiorenal_clinical.DIAGNOSES)|set(water_balance_clinical.DIAGNOSES)|set(adrenal_clinical.DIAGNOSES)|{DEFER}):
    raise ValueError("marker extension diagnosis collides with legacy catalog")


def diagnosis_catalog_for(model, practice=False):
    if model["version"] in patient_state.WHOLE_BODY_MODELS and not practice:
        return {**DIAGNOSES, **whole_body.DIAGNOSES, **(whole_body.cases24.DIAGNOSES if model["version"] == whole_body.VERSION_V7 else {}), **(whole_body.cases25.DIAGNOSES if model["version"] == whole_body.VERSION_V8 else {}), **(whole_body.cases26.DIAGNOSES if model["version"] == whole_body.VERSION_V9 else {}), **(whole_body.cases27.DIAGNOSES if model["version"] == whole_body.VERSION_V10 else {}), **(whole_body.cases28.DIAGNOSES if model["version"] == whole_body.VERSION_V11 else {})}
    if practice in FOCUSED_JUDGMENT_FAMILIES:
        if model["version"]!=FOCUSED_JUDGMENT_FAMILIES[practice]:
            raise ValueError("focused judgment family mismatch")
        return {**diagnosis_catalog_for(model),DEFER:DEFER_LABEL}
    if practice == OVERLAP_PRACTICE_VERSION:
        return diagnosis_catalog_for(model,THIRTEEN_FAMILY_PRACTICE_VERSION)
    if practice == THIRTEEN_FAMILY_PRACTICE_VERSION:
        # Explicit version-pinned families: adding a future extension must not
        # silently alter the catalog in already generated /9 encounters.
        return {**diagnosis_catalog_for(model,ELEVEN_FAMILY_PRACTICE_VERSION),**extensions.THYROID.clinical.DIAGNOSES,**extensions.NUTRITION.clinical.DIAGNOSES}
    if practice == ELEVEN_FAMILY_PRACTICE_VERSION:
        return {**diagnosis_catalog_for(model,SHARED_PRACTICE_VERSION),**adrenal_clinical.DIAGNOSES}
    if practice in DEFERRAL_PRACTICE_VERSIONS:
        return {**diagnosis_catalog_for(model,TEN_FAMILY_PRACTICE_VERSION),DEFER:DEFER_LABEL}
    if practice == TEN_FAMILY_PRACTICE_VERSION:
        return {**DIAGNOSES,**ACID_BASE_DIAGNOSES,**renal_clinical.DIAGNOSES,**cardiac_clinical.DIAGNOSES,
                **hepatic_clinical.DIAGNOSES,**cardiorenal_clinical.DIAGNOSES,**water_balance_clinical.DIAGNOSES}
    if practice == COMPREHENSIVE_PRACTICE_VERSION:
        return {**DIAGNOSES,**ACID_BASE_DIAGNOSES,**renal_clinical.DIAGNOSES,**cardiac_clinical.DIAGNOSES,
                **hepatic_clinical.DIAGNOSES,**cardiorenal_clinical.DIAGNOSES}
    if practice == EXPANDED_PRACTICE_VERSION:
        return {**DIAGNOSES, **ACID_BASE_DIAGNOSES, **renal_clinical.DIAGNOSES}
    family=extensions.family_for(model["version"])
    if family:return dict(family.clinical.DIAGNOSES) if family.own_catalogue else {**DIAGNOSES,**family.clinical.DIAGNOSES}
    if model["version"] == patient_state.ADRENAL_MODEL:
        return {**DIAGNOSES, **adrenal_clinical.DIAGNOSES}
    if model["version"] == patient_state.WATER_BALANCE_MODEL:
        return {**DIAGNOSES, **water_balance_clinical.DIAGNOSES}
    if model["version"] == patient_state.CARDIORENAL_MODEL:
        return {**DIAGNOSES, **cardiorenal_clinical.DIAGNOSES}
    if model["version"] == patient_state.HEPATIC_MODEL:
        return {**DIAGNOSES, **hepatic_clinical.DIAGNOSES}
    if model["version"] == patient_state.CARDIAC_MODEL:
        return {**DIAGNOSES, **cardiac_clinical.DIAGNOSES}
    if model["version"] == patient_state.RENAL_MODEL:
        return {**DIAGNOSES, **renal_clinical.DIAGNOSES}
    return {**DIAGNOSES, **ACID_BASE_DIAGNOSES} if practice or model["version"] == patient_state.ACID_BASE_MODEL else DIAGNOSES


def diagnosis_label(diagnosis):
    if diagnosis==DEFER:return DEFER_LABEL
    if diagnosis in whole_body.cases28.DIAGNOSES:
        return whole_body.cases28.DIAGNOSES[diagnosis]
    if diagnosis in whole_body.cases27.DIAGNOSES:
        return whole_body.cases27.DIAGNOSES[diagnosis]
    if diagnosis in whole_body.cases26.DIAGNOSES:
        return whole_body.cases26.DIAGNOSES[diagnosis]
    if diagnosis in whole_body.cases25.DIAGNOSES:
        return whole_body.cases25.DIAGNOSES[diagnosis]
    if diagnosis in whole_body.cases24.DIAGNOSES:
        return whole_body.cases24.DIAGNOSES[diagnosis]
    if diagnosis in DIAGNOSES:
        return DIAGNOSES[diagnosis]
    if diagnosis in ACID_BASE_DIAGNOSES:
        return ACID_BASE_DIAGNOSES[diagnosis]
    if diagnosis in renal_clinical.DIAGNOSES:
        return renal_clinical.DIAGNOSES[diagnosis]
    if diagnosis in cardiac_clinical.DIAGNOSES:
        return cardiac_clinical.DIAGNOSES[diagnosis]
    if diagnosis in hepatic_clinical.DIAGNOSES:
        return hepatic_clinical.DIAGNOSES[diagnosis]
    if diagnosis in cardiorenal_clinical.DIAGNOSES:
        return cardiorenal_clinical.DIAGNOSES[diagnosis]
    if diagnosis in adrenal_clinical.DIAGNOSES:
        return adrenal_clinical.DIAGNOSES[diagnosis]
    if diagnosis in extensions.DIAGNOSES:return extensions.DIAGNOSES[diagnosis]
    return water_balance_clinical.DIAGNOSES[diagnosis]


EXAMS = {
    "general": "General appearance and vital signs",
    "respiratory": "Respiratory examination",
    "cardiovascular": "Cardiovascular examination",
    "pallor": "Examine conjunctivae and hands",
    "abdomen": "Abdominal examination",
}
# Collection and release are simulated times measured from the order.
if set(EXAMS)&set(extensions.EXAM_LABELS):raise ValueError("marker extension exam collides with legacy catalog")
EXAMS.update(extensions.EXAM_LABELS)
if any(not set(family.exams)<=set(EXAMS) for family in extensions.FAMILIES.values()):raise ValueError("unregistered family exam")


INVESTIGATIONS = {
    **whole_body.V28_PANELS,
    **whole_body.V27_PANELS,
    **whole_body.V26_PANELS,
    **whole_body.V25_PANELS,
    **whole_body.V24_PANELS,
    **whole_body.QUANT_PANELS,
    **whole_body.LACTATE_PANELS,
    "cbc": {"label": "Full blood count", "delay_ms": 900000},
    "chemistry": {"label": "Chemistry panel", "delay_ms": 1800000},
    "abg": {"label": "Arterial blood gas", "delay_ms": 900000},
    "ferritin": {"label": "Serum ferritin", "delay_ms": 3600000},
    "iron_studies": {"label": "Iron studies", "delay_ms": 3600000},
    "soluble_transferrin_receptor": {"label": "Soluble transferrin receptor", "delay_ms": 7200000},
    "chest_xray": {"label": "Chest radiograph report", "delay_ms": 1800000},
    "crp": {"label": "C-reactive protein", "delay_ms": 1800000},
    "ecg": {"label": "12-lead ECG report", "delay_ms": 900000},
    "urinalysis": {"label": "Urinalysis", "delay_ms": 900000},
    "beta_hydroxybutyrate": {"label": "Blood ketones (beta-hydroxybutyrate)", "delay_ms": 900000},
    "lactate": {"label": "Blood lactate", "delay_ms": 900000},
    **renal_clinical.WRITTEN,
    "bnp":{"label":"BNP","delay_ms":900000},
    "echo_measurements":cardiac_clinical.WRITTEN["echo_measurements"],
    **hepatic_clinical.PANELS,
    "renal_function":{"label":cardiorenal_clinical.RENAL_LABEL,"delay_ms":1800000},
    **water_balance_clinical.PANELS,
    "basal_adrenal_markers":adrenal_clinical.PANELS["basal_adrenal_markers"],
}
if set(INVESTIGATIONS)&set(extensions.PANELS):raise ValueError("marker extension panel collides with legacy catalog")
if any(INVESTIGATIONS.get(key)!=spec for key,spec in extensions.REUSED_PANELS.items()):raise ValueError("shared panel metadata differs from pinned public catalog")
INVESTIGATIONS.update(extensions.PANELS)
# Pinned /7 adult-assessment menu: availability is not an advance clue to
# the latent family. These identifiers do not expand model capabilities.
SHARED_PRACTICE_EXAMS = ("general", "respiratory", "cardiovascular", "pallor", "abdomen")
SHARED_PRACTICE_INVESTIGATIONS = (
    "cbc", "chemistry", "abg", "ferritin", "iron_studies", "soluble_transferrin_receptor",
    "chest_xray", "crp", "ecg", "urinalysis", "beta_hydroxybutyrate", "lactate",
    "prior_creatinine", "urine_sediment", "bnp", "echo_measurements", "liver_enzymes",
    "bilirubin_fractionation", "renal_function", "sodium_osmolality", "urine_osmolality_sodium",
)
MODALITY_GAPS = (
    {"label": "Ultrasound", "reason": "A case-linked anatomical and acoustic model is not available."},
    {"label": "CT and MRI", "reason": "No case-linked volumetric anatomy and acquisition model is available."},
    {"label": "EEG and EMG", "reason": "No case-linked neural or muscle signal model is available."},
)
TOPICS = [
    ("blood_loss", r"bleed|blood loss|blood in (?:your |the )?(?:stool|urine)|black stool|period|menstrua|heavy flow"),
    ("urination", r"urin(?:e|at|ary)|pee(?:ing)?|waterworks|passing water|nocturia"),
    ("thirst", r"thirst|drinking more|polydipsia"),
    ("fluid_intake", r"fluid intake|drinking (?:less|enough)|drink enough|keeping up with fluids|dehydrat"),
    ("diet", r"\bdiet\b|vegetarian|vegan|nutrition|iron intake|eat meat"),
    ("sputum", r"sputum|phlegm|mucus|productive|cough up"),
    ("cough", r"\bcough(?:ing)?\b"),
    ("fever", r"fever|temperature|chill|rigor|sweat|shiver"),
    ("chest_pain", r"chest pain|pain.*(?:chest|breath)|pleuritic|hurt.*(?:breath|chest)"),
    ("breath", r"breath|dyspn|short of air|winded|breathing"),
    ("fatigue", r"fatigue|tired|weak|energy|exhaust|dizz|light.?headed"),
    ("medication", r"medicin|medicat|drug|tablet|prescri|supplement"),
    ("smoking", r"smok|vaping|vape|tobacco"),
    ("history", r"medical history|past history|previous|prior|asthma|heart disease|conditions|joint(?:s| pain| stiffness)?|morning stiffness|stiff hands"),
    ("exposure", r"travel|contact|sick|infection|expos"),
    ("onset", r"when|how long|start|began|onset|duration"),
    ("presenting", r"what brings|what.?s wrong|how can|tell me|symptom|presenting"),
]

HEPATIC_TOPICS = [
    ("nausea",r"nausea|nauseous|sick to (?:your|the )?stomach"),
    ("itch",r"itch|prurit"),
    ("dark_urine",r"dark(?:er)? (?:colou?r(?:ed)? )?(?:urine|pee)|(?:urine|pee).{0,30}dark"),
    ("pale_stool",r"pale(?:r)? (?:stool|faeces|feces|poo)|(?:stool|faeces|feces|poo).{0,30}pale"),
    ("jaundice",r"jaundic|yellow(?:ish|ing)?.{0,20}(?:eye|skin)|(?:eye|skin).{0,20}yellow"),
    ("abdominal_discomfort",r"right (?:upper quadrant|rib)|under (?:your |the )?right ribs|abdom(?:en|inal)|stomach pain"),
]
WATER_BALANCE_TOPICS = [
    ("nausea",r"nausea|nauseous|sick to (?:your|the )?stomach"),
    ("headache",r"headache|head pain|head hurts"),
    ("confusion",r"confus|concentrat|thinking clearly|disorient"),
    ("fluid_loss",r"vomit|diarrh|loose stool|upset stomach|fluid loss"),
]


ADRENAL_TOPICS = [
    ("nausea",r"nausea|nauseous|sick to (?:your|the )?stomach"),
    ("confusion",r"confus|concentrat|thinking clearly|disorient"),
    ("fluid_loss",r"vomit|diarrh|loose stool|upset stomach|fluid loss"),
    ("weight_change",r"weight|losing pounds|clothes.*loos"),
    ("skin_change",r"skin.*(?:dark|colou?r|pigment)|dark.*skin|hyperpigment"),
    ("salt_craving",r"salt.*crav|crav.*salt|salty food"),
]


WHOLE_BODY_TOPICS = [('nausea', 'nausea|nauseous|sick to (?:your|the) stomach'), ('confusion', 'confus|concentrat|thinking clearly'), ('dizziness', 'dizz|light.?headed|faint'), ('palpitations', 'palpitat|heart (?:racing|flutter)|racing heart'), ('swelling', 'swoll|swell|oedema|edema|ankle swelling'), ('itch', 'itch|prurit'), ('jaundice', 'jaundic|yellow(?:ing)?.{0,20}(?:eye|skin)|(?:eye|skin).{0,20}yellow'), ('dark_urine', 'dark(?:er)? (?:colou?r(?:ed)? )?(?:urine|pee)|(?:urine|pee).{0,30}dark'), ('pale_stool', 'pale(?:r)? (?:stool|faeces|feces|poo)|(?:stool|faeces|feces|poo).{0,30}pale'), ('weight_change', 'weight (?:loss|change)|los(?:t|ing) weight'), ('cold_intolerance', 'cold intolerance|unusually cold|feeling cold'), ('heat_intolerance', 'heat intolerance|unusually hot|feeling hot'), ('abdominal_discomfort', 'abdom(?:en|inal)|stomach pain')]


def family_topic_patterns(model_version):
    if model_version in patient_state.WHOLE_BODY_MODELS:
        return WHOLE_BODY_TOPICS
    family=extensions.family_for(model_version)
    if family:return list(family.topics)
    if model_version==patient_state.ADRENAL_MODEL:
        return ADRENAL_TOPICS
    if model_version==patient_state.HEPATIC_MODEL:
        return HEPATIC_TOPICS
    if model_version==patient_state.WATER_BALANCE_MODEL:
        return WATER_BALANCE_TOPICS
    return []


if [name for name,_ in TOPICS]+["unknown"]!=topic_vocabulary(None):
    raise ValueError("legacy interview vocabulary mismatch")
if [name for name,_ in TOPICS+HEPATIC_TOPICS]+["unknown"]!=topic_vocabulary(patient_state.HEPATIC_MODEL):
    raise ValueError("hepatic interview vocabulary mismatch")
if [name for name,_ in TOPICS+WATER_BALANCE_TOPICS]+["unknown"]!=topic_vocabulary(patient_state.WATER_BALANCE_MODEL):
    raise ValueError("water-balance interview vocabulary mismatch")
if [name for name,_ in TOPICS+ADRENAL_TOPICS]+["unknown"]!=topic_vocabulary(patient_state.ADRENAL_MODEL):
    raise ValueError("adrenal interview vocabulary mismatch")
for version,family in extensions.FAMILIES.items():
    if [name for name,_ in TOPICS+list(family.topics)]+["unknown"]!=topic_vocabulary(version):
        raise ValueError("marker-family interview vocabulary mismatch")

MAX_INTERVIEW_CHARS = 2000
MAX_INTERVIEW_PARTS = 24
MODEL_PART_CHARS = 500
_INTERVIEW_SEPARATOR = re.compile(
    r"[?;\n]+|(?<=[.!])\s+|,\s*(?:(?:and|or|also|as well as)\b\s*)?"
    r"|\s+(?:and|or|also|as well as|along with|plus)\s+"
    r"|\s+with\s+(?=(?:(?:a|an|any|your|high|low)\s+)*"
    r"(?:fever|chest pain|shortness of breath|fatigue|phlegm|sputum)\b)", re.IGNORECASE)


def interview_parts(question):
    """Split a compound interview without silently truncating the request."""
    if not isinstance(question, str) or not question.strip() or len(question) > MAX_INTERVIEW_CHARS:
        raise ValueError("invalid interview question")
    fragments, start = [], 0
    for separator in _INTERVIEW_SEPARATOR.finditer(question):
        left, right = question[start:separator.start()], question[separator.end():]
        # Breathing and coughing can describe what triggers the same pain.
        if (re.search(r"\b(?:when|while|on|during|with)\s+(?:you\s+)?(?:breathing|coughing)\s*$",
                      left, re.IGNORECASE)
                and re.match(r"(?:breathing|coughing)\b", right, re.IGNORECASE)):
            continue
        fragments.append(left)
        start = separator.end()
    fragments.append(question[start:])
    parts = []
    for fragment in fragments:
        fragment = fragment.strip(" .!?\t\r")
        if not fragment:
            continue
        # Older model gateways accept at most 500 characters per request.
        parts.extend(textwrap.wrap(fragment, width=MODEL_PART_CHARS,
                                   break_long_words=False, break_on_hyphens=False))
    if not parts or len(parts) > MAX_INTERVIEW_PARTS or any(len(p) > MODEL_PART_CHARS for p in parts):
        raise ValueError("interview question too complex")
    return parts


def unmodeled_interview_part(part):
    """Specific details absent from the authored patient reports stay unknown."""
    return bool(re.search(
        r"\b(?:breakfast|lunch|dinner|supper|shoe size|hidden diagnosis|scoring key)\b"
        r"|\b(?:cough(?:ed|ing)?|coughed)\s+up\s+blood\b"
        r"|\b(?:exact|measured|recorded|reading|number)\b.{0,45}\btemperature\b"
        r"|\bhow high\b.{0,30}\b(?:temperature|fever)\b"
        r"|\bwhat(?:'s| is| was| were)\b.{0,30}\btemperature\b",
        part, re.IGNORECASE))


def interview_plan(question):
    parts, other = interview_scope.partition(interview_parts(question))
    return [p for p in parts if not unmodeled_interview_part(p)], bool(other) or any(
        unmodeled_interview_part(p) for p in parts)


def _other_subject_topics(question, model_version):
    own, other = interview_scope.partition(interview_parts(question))
    patterns = TOPICS + family_topic_patterns(model_version)
    def matched(parts):
        return {name for name,pattern in patterns if any(re.search(pattern,p,re.I) for p in parts)}
    contacts=[part for part in own if interview_scope.patient_contact(part)]
    personal=[part for part in own if not interview_scope.patient_contact(part)]
    allowed=matched(personal) | ({"exposure"} if contacts else set())
    return own,other,(matched(other)|matched(contacts))-allowed


def ordered_topics(question, topics, model_version=None):
    """Deduplicate validated topics in question order, independent of model completion order."""
    allowed = topic_ids(model_version)
    if (not isinstance(topics, list) or not topics or len(topics) > len(allowed)
            or any(not isinstance(t, str) or t not in allowed for t in topics)):
        raise ValueError("invalid interview topics")
    unique = set(topics)
    def position(topic):
        if topic == "unknown":
            return (len(question) + 1, len(allowed))
        patterns=TOPICS+family_topic_patterns(model_version)
        pattern = dict(patterns)[topic]
        match = re.search(pattern, question, re.IGNORECASE)
        return (match.start() if match else len(question), allowed.index(topic))
    return sorted(unique, key=position)


def model_topics(question, results, include_unknown=False, model_version=None):
    """Accept only topic identifiers from the trusted patient vocabulary."""
    topics = ["unknown"] if include_unknown else []
    for result in results:
        if not isinstance(result, dict) or result.get("status") != "success":
            return {"status": (result.get("status", "error") if isinstance(result, dict) else "error")}
        if set(result) not in ({"status", "topic_id"}, {"status", "topic_ids"}):
            return {"status": "invalid_model_output"}
        values = result.get("topic_ids") if "topic_ids" in result else [result.get("topic_id")]
        try:
            topics.extend(ordered_topics(question, values, model_version))
        except ValueError:
            return {"status": "invalid_model_output"}
    own,other,blocked = _other_subject_topics(question,model_version)
    if not topics or blocked.intersection(topics) or (other and not own and set(topics)!={"unknown"}):
        return {"status": "invalid_model_output"}
    return {"status": "success", "topic_ids": ordered_topics(question, list(set(topics)), model_version)}


def classify_many(question, model_version=None):
    parts, unknown = interview_plan(question)
    topics = [classify(part, model_version) for part in parts]
    if unknown:
        topics.append("unknown")
    return ordered_topics(question, list(set(topics)), model_version)

def digest(value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def case_id_for(seed, version=MODEL_VERSION):
    if (type(seed) is not int or not 0 <= seed <= 2**31 - 1 or not isinstance(version, str)
            or version not in patient_state.SUPPORTED_MODELS):
        raise ValueError("invalid seed")
    return "clinical-" + digest([version, seed])[:16]


def unsupported_model_version(play):
    """Recognize a retired save before attempting to reconstruct its patient."""
    if not isinstance(play, dict):
        return False
    case = play.get("_private_case")
    model = case.get("clinical_model") if isinstance(case, dict) else None
    return (isinstance(model, dict) and isinstance(model.get("version"), str)
            and model["version"] in patient_state.RETIRED_MODELS)


def make_case(seed, version=MODEL_VERSION, replay=False):
    """Build a supported case. Retired whole-body saves cannot be replayed."""
    if version in patient_state.RETIRED_MODELS:
        raise ValueError("unsupported model version")
    case_id=case_id_for(seed,version)
    profile = ("pneumonia", "iron_deficiency_anemia", "both")[seed % 3]
    renal = version == patient_state.MULTIMODAL_MODEL and seed % 6 >= 3
    sex = "female" if (seed // 3) % 2 == 0 else "male"
    age = 30 + ((seed * 17 + 11) % 39)
    model = {
        "version": version, "seed": seed, "sex": sex, "age": age,
        "infection": not renal and profile in ("pneumonia", "both"),
        "iron_deficiency": not renal and profile in ("iron_deficiency_anemia", "both"),
        "variation": (seed // 6) % 5,
    }
    if version in patient_state.WHOLE_BODY_MODELS:
        model = whole_body.profile(seed, version)
    if version == patient_state.MULTIMODAL_MODEL:
        model.update({"volume_depletion": seed % 6 in (3, 5),
                      "hyperglycemia": seed % 6 in (4, 5)})
    family=extensions.family_for(version)
    if family:
        candidate=family.population.profile(seed);selection=candidate["pathologies"]
        model.update(candidate)
        model.update({"infection":False,"iron_deficiency":False,**{k:k in selection for k in family.condition_ids}})
    if version == patient_state.ADRENAL_MODEL:
        candidate=adrenal_population.profile(seed);selection=candidate["pathologies"]
        model.update(candidate)
        model.update({"infection":False,"iron_deficiency":False,
                      **{k:k in selection for k in (adrenal_pathology.PRIMARY,adrenal_pathology.CENTRAL,adrenal_pathology.SOLUTE_LOSS)}})
    if version == patient_state.WATER_BALANCE_MODEL:
        candidate=water_balance_population.profile(seed)
        selection=candidate["pathologies"]
        model.update(candidate)
        model.update({"infection":False,"iron_deficiency":False,
                      **{k:k in selection for k in (water_balance_pathology.SOLUTE_LOSS,water_balance_pathology.WATER_RETENTION)}})
    if version == patient_state.CARDIORENAL_MODEL:
        candidate=cardiorenal_population.profile(seed)
        selection=candidate["pathologies"]
        model.update(candidate)
        model.update({"infection":False,"iron_deficiency":False,
                      "heart_failure":True,"cardiac_associated_renal_impairment":True,
                      "acute_tubular_injury":renal_pathology.TUBULAR_INJURY in selection,
                      **{k:k in selection for k in (cardiac_pathology.SYSTOLIC,cardiac_pathology.FILLING)}})
    if version == patient_state.HEPATIC_MODEL:
        candidate=hepatic_population.profile(seed)
        selection=candidate["pathologies"]
        model.update(candidate)
        model.update({"infection":False,"iron_deficiency":False,
                      **{k:k in selection for k in (hepatic_pathology.CELLULAR,hepatic_pathology.EXCRETION)}})
    if version == patient_state.CARDIAC_MODEL:
        candidate=cardiac_population.profile(seed)
        selection=candidate["pathologies"]
        model.update(candidate)
        model.update({"infection":False,"iron_deficiency":False,
                      **{k:k in selection for k in (cardiac_pathology.SYSTOLIC,cardiac_pathology.FILLING)}})
    if version == patient_state.RENAL_MODEL:
        candidate=renal_population.profile(seed)
        selection=candidate["pathologies"]
        model.update(candidate)
        model.update({"infection":False,"iron_deficiency":False,
                      "volume_depletion":renal_pathology.HYPOPERFUSION in selection,
                      "acute_tubular_injury":renal_pathology.TUBULAR_INJURY in selection})
    if version == patient_state.ACID_BASE_MODEL:
        candidate = acid_base_population.profile(seed)
        selection = candidate["pathologies"]
        model.update(candidate)
        model.update({"infection": False, "iron_deficiency": False,
                      "ketotic_acidosis": acid_base_pathology.KETOTIC in selection})
    if version == patient_state.RESPIRATORY_MODEL:
        respiratory = respiratory_population.profile(seed)
        selection = respiratory["pathologies"]
        model.update(respiratory)
        model.update({"infection": respiratory_pathology.INFECTION in selection,
                      "asthma": respiratory_pathology.OBSTRUCTION in selection,
                      "iron_deficiency": False})
    if version == patient_state.MULTISYSTEM_MODEL:
        mixed = multisystem_population.profile(seed)
        selection = mixed["pathologies"]
        model.update(mixed)
        model.update({"infection": False, "iron_deficiency": anaemia.IRON in selection,
                      "anemia_of_inflammation": anaemia.INFLAMMATION in selection,
                      "volume_depletion": acute_pathology.VOLUME in selection,
                      "hyperglycemia": acute_pathology.GLUCOSE in selection})
    if version == patient_state.METABOLIC_MODEL:
        metabolic = metabolic_population.profile(seed)
        selection = metabolic["pathologies"]
        model.update(metabolic)
        model.update({"infection": False, "iron_deficiency": False,
                      "volume_depletion": acute_pathology.VOLUME in selection,
                      "hyperglycemia": acute_pathology.GLUCOSE in selection})
    if version in patient_state.COMPOSED_MODELS:
        demographic = anaemia_population.demographics(seed) if version == patient_state.VARIED_MODEL else None
        varied = anaemia_population.profile(seed, demographic["sex"]) if demographic is not None else None
        selection = varied["pathologies"] if varied is not None else anaemia.profile(seed)
        model.update({"infection": False, "iron_deficiency": anaemia.IRON in selection,
                      "anemia_of_inflammation": anaemia.INFLAMMATION in selection,
                      "volume_depletion": False, "hyperglycemia": False,
                      "pathologies": selection, "variation": (seed // 3) % 5,
                      "sex": "female" if seed % 2 == 0 else "male"})
        if varied is not None:
            model.update(demographic)
            model["phenotype"] = varied["phenotype"]
    return {
        "case_id": case_id, "case_version_id": case_id + ":" + version,
        "schema_version": 1, "initial_state": {}, "trajectory": [],
        "dialogue_mode": "clinical_grounded", "clinical_model": model, "published": True,
    }

def practice_families(version):
    if version in FOCUSED_JUDGMENT_FAMILIES:
        return (FOCUSED_JUDGMENT_FAMILIES[version],)
    if version in (PRACTICE_VERSION,MEASURED_PRACTICE_VERSION):
        return PRACTICE_FAMILIES
    if version==EXPANDED_PRACTICE_VERSION:
        return EXPANDED_PRACTICE_FAMILIES
    if version==COMPREHENSIVE_PRACTICE_VERSION:
        return COMPREHENSIVE_PRACTICE_FAMILIES
    if version==OVERLAP_PRACTICE_VERSION:
        return OVERLAP_PRACTICE_FAMILIES
    if version==THIRTEEN_FAMILY_PRACTICE_VERSION:
        return THIRTEEN_FAMILY_PRACTICE_FAMILIES
    if version==ELEVEN_FAMILY_PRACTICE_VERSION:
        return ELEVEN_FAMILY_PRACTICE_FAMILIES
    if version in (TEN_FAMILY_PRACTICE_VERSION,*DEFERRAL_PRACTICE_VERSIONS):
        return TEN_FAMILY_PRACTICE_FAMILIES
    raise ValueError("invalid practice version")


def make_practice_case(seed, version=PRACTICE_VERSION):
    if type(seed) is not int or not 0 <= seed <= 2**31 - 1 or version not in PRACTICE_VERSIONS:
        raise ValueError("invalid practice seed")
    domain = (version if version in (ELEVEN_FAMILY_PRACTICE_VERSION,THIRTEEN_FAMILY_PRACTICE_VERSION,OVERLAP_PRACTICE_VERSION,*FOCUSED_JUDGMENT_FAMILIES) else
              TEN_FAMILY_PRACTICE_VERSION if version in DEFERRAL_PRACTICE_VERSIONS else
              version if version in (EXPANDED_PRACTICE_VERSION,COMPREHENSIVE_PRACTICE_VERSION,TEN_FAMILY_PRACTICE_VERSION) else PRACTICE_VERSION)
    families = practice_families(version)
    family = families[int(digest([domain, seed, "family"])[:16], 16) % len(families)]
    focused = make_case(seed, family)
    # Preserve the family/latent profile between the two practice protocols.
    case_id = "practice-" + digest([version, seed, "case"])[:16]
    return {**focused, "case_id": case_id, "case_version_id": case_id + ":" + version,
            "practice_version": version}


def diagnoses(model):
    if model["version"] in patient_state.WHOLE_BODY_MODELS:
        return sorted(whole_body.truth(model))
    family=extensions.family_for(model["version"])
    if family:return family.clinical.diagnoses(model)
    if model["version"] == patient_state.ADRENAL_MODEL:
        return adrenal_clinical.diagnoses(model)
    if model["version"] == patient_state.WATER_BALANCE_MODEL:
        return water_balance_clinical.diagnoses(model)
    if model["version"] == patient_state.CARDIORENAL_MODEL:
        return cardiorenal_clinical.diagnoses(model)
    if model["version"] == patient_state.HEPATIC_MODEL:
        return hepatic_clinical.diagnoses(model)
    if model["version"] == patient_state.CARDIAC_MODEL:
        return cardiac_clinical.diagnoses(model)
    if model["version"] == patient_state.RENAL_MODEL:
        return renal_clinical.diagnoses(model)
    if model["version"] == patient_state.ACID_BASE_MODEL:
        return [key for key, present in (("ketotic_acidosis", model["ketotic_acidosis"]),
                ("lactate_associated_acidosis", model["lactate_component"])) if present]
    if model["version"] == patient_state.RESPIRATORY_MODEL:
        return [key for key, present in (("pneumonia", model["infection"]), ("asthma", model["asthma"])) if present]
    if model["version"] == patient_state.MULTISYSTEM_MODEL:
        return [key for key, present in (("iron_deficiency_anemia", model["iron_deficiency"]),
                ("anemia_of_inflammation", model["anemia_of_inflammation"]),
                ("volume_depletion", model["volume_depletion"]),
                ("hyperglycemia", model["hyperglycemia"])) if present]
    if model["version"] in patient_state.COMPOSED_MODELS:
        return [key for key, present in (("iron_deficiency_anemia", model["iron_deficiency"]),
                ("anemia_of_inflammation", model["anemia_of_inflammation"])) if present]
    return [key for key, present in (("pneumonia", model["infection"]),
            ("iron_deficiency_anemia", model["iron_deficiency"]),
            ("volume_depletion", model.get("volume_depletion", False)),
            ("hyperglycemia", model.get("hyperglycemia", False))) if present]

def state_at(model, time_ms, patient=None):
    """Project the shared patient into the existing clinical field names."""
    values=patient_state.values_for(model,time_ms,patient)
    if model["version"] in patient_state.WHOLE_BODY_MODELS:
        return whole_body.vitals(values, patient_state.OWNER)
    family=extensions.family_for(model["version"])
    if family:return family.clinical.vitals(values)
    if model["version"] == patient_state.ADRENAL_MODEL:
        return adrenal_clinical.vitals(values)
    if model["version"] == patient_state.WATER_BALANCE_MODEL:
        return water_balance_clinical.vitals(values)
    if model["version"] == patient_state.CARDIORENAL_MODEL:
        return cardiorenal_clinical.vitals(values)
    if model["version"] == patient_state.HEPATIC_MODEL:
        return hepatic_clinical.vitals(values)
    if model["version"] == patient_state.CARDIAC_MODEL:
        return cardiac_clinical.vitals(values)
    if model["version"] == patient_state.RENAL_MODEL:
        return renal_clinical.vitals(values)
    return patient_state.legacy_values(values)

def vitals(state):
    return {"temperature_c": state["temperature_c"], "respiratory_rate": state["respiratory_rate"],
            "spo2_percent": state["spo2_percent"], "heart_rate": state["heart_rate"],
            "blood_pressure": state["blood_pressure"]}

def presentation(model):
    if model["version"] in patient_state.WHOLE_BODY_MODELS:
        return {"age": model["age"], "sex": model["sex"], "chief_complaint": "Feeling unwell and reduced exercise tolerance",
                "setting": "Adult assessment unit", "initial_vitals": vitals(state_at(model, 0)), "model_version": model["version"]}
    family=extensions.family_for(model["version"])
    if family:
        # A family whose patient volunteers a specific complaint says it here,
        # rather than the one line every case used to show.
        complaint=(family.population.chief_complaint(model)
                   if hasattr(family.population,"chief_complaint") else family.chief_complaint)
        return {"age":model["age"],"sex":model["sex"],"chief_complaint":complaint,"setting":"Adult assessment unit","initial_vitals":vitals(state_at(model,0)),"model_version":model["version"]}
    if model["version"] == patient_state.ADRENAL_MODEL:
        return {"age":model["age"],"sex":model["sex"],"chief_complaint":"Fatigue and feeling generally unwell",
                "setting":"Adult assessment unit","initial_vitals":vitals(state_at(model,0)),"model_version":model["version"]}
    if model["version"] == patient_state.WATER_BALANCE_MODEL:
        return {"age":model["age"],"sex":model["sex"],"chief_complaint":"Fatigue and feeling generally unwell",
                "setting":"Adult assessment unit","initial_vitals":vitals(state_at(model,0)),
                "model_version":model["version"]}
    if model["version"] == patient_state.HEPATIC_MODEL:
        return {"age":model["age"],"sex":model["sex"],"chief_complaint":"Fatigue and feeling generally unwell",
                "setting":"Adult assessment unit","initial_vitals":vitals(state_at(model,0)),
                "model_version":model["version"]}
    if model["version"] in (patient_state.CARDIAC_MODEL,patient_state.CARDIORENAL_MODEL):
        return {"age":model["age"],"sex":model["sex"],"chief_complaint":"Exertional breathlessness and fatigue",
                "setting":"Adult assessment unit","initial_vitals":vitals(state_at(model,0)),
                "model_version":model["version"]}
    if model["version"] == patient_state.RENAL_MODEL:
        return {"age":model["age"],"sex":model["sex"],"chief_complaint":"Tiredness and feeling unwell",
                "setting":"Adult assessment unit","initial_vitals":vitals(state_at(model,0)),
                "model_version":model["version"]}
    if model["version"] == patient_state.ACID_BASE_MODEL:
        return {"age": model["age"], "sex": model["sex"], "chief_complaint": "Tiredness and rapid breathing",
                "setting": "Adult assessment unit", "initial_vitals": vitals(state_at(model, 0)),
                "model_version": model["version"]}
    if model["version"] == patient_state.RESPIRATORY_MODEL:
        return {"age": model["age"], "sex": model["sex"], "chief_complaint": "Shortness of breath and cough",
                "setting": "Adult assessment unit", "initial_vitals": vitals(state_at(model, 0)),
                "model_version": model["version"]}
    if model["version"] == patient_state.MULTISYSTEM_MODEL:
        return {"age": model["age"], "sex": model["sex"],
                "chief_complaint": "Tiredness with recent thirst",
                "setting": "Adult assessment unit", "initial_vitals": vitals(state_at(model, 0)),
                "model_version": model["version"]}
    if model["version"] in patient_state.COMPOSED_MODELS:
        return {"age": model["age"], "sex": model["sex"], "chief_complaint": "Tiredness and reduced exercise tolerance",
                "setting": "Adult assessment unit", "initial_vitals": vitals(state_at(model, 0)),
                "model_version": model["version"]}
    complaint = ("Thirst and light-headedness" if model.get("volume_depletion") and not model.get("hyperglycemia")
                 else "Thirst and frequent urination" if model.get("hyperglycemia")
                 else "Shortness of breath and tiredness")
    return {
        "age": model["age"], "sex": model["sex"],
        "chief_complaint": complaint,
        "setting": "Adult acute assessment unit",
        "initial_vitals": vitals(state_at(model, 0)),
        "model_version": model["version"],
    }

def classify(question, model_version=None):
    if interview_scope.patient_contact(question):
        return "exposure"
    if model_version in patient_state.WHOLE_BODY_MODELS and re.search(r"\b(?:kidney|renal|nephro\w*)\b", question, re.I):
        return "history"
    specific=next((name for name,pattern in family_topic_patterns(model_version) if re.search(pattern,question,re.I)),None)
    if specific:
        return specific
    # Pain on breathing or coughing is a chest-pain question.
    if re.search(dict(TOPICS)["chest_pain"], question.lower()):
        return "chest_pain"
    if model_version in (patient_state.CARDIAC_MODEL,patient_state.CARDIORENAL_MODEL):
        if re.search(r"lying flat|lie flat|pillows?|orthopn",question,re.I):
            return "breath"
        if re.search(r"swelling|oedema|edema|ankle",question,re.I):
            return "presenting"
    if model_version == patient_state.RENAL_MODEL:
        if re.search(r"\b(?:kidney|renal|nephro\w*)\b",question,re.I):
            return "history"
        if re.search(r"pain relief|painkillers?|analgesic",question,re.I):
            return "medication"
        if re.search(r"vomit|diarrh|upset stomach|gastrointestinal",question,re.I):
            return "diet"
    if model_version == patient_state.ACID_BASE_MODEL:
        if re.search(r"\bdiabet\w*\b", question, re.I):
            return "history"
        if re.search(r"nausea|nauseous|sick to (?:your|the) stomach", question, re.I):
            return "presenting"
    if model_version == patient_state.RESPIRATORY_MODEL and re.search(r"wheez|chest tight", question, re.I):
        return "history" if re.search(r"before|prior|previous|past|spells|episodes", question, re.I) else "breath"
    return next((name for name, pattern in TOPICS if re.search(pattern, question.lower())), "unknown")

def topic_ids(model_version=None):
    return topic_vocabulary(model_version)

_JOINT_HISTORY = re.compile(r"\b(?:joint(?:s| pain| stiffness)?|morning stiffness|stiff hands)\b", re.I)
_LEGACY_HISTORY = re.compile(r"\b(?:asthma|heart disease)\b", re.I)
_FAMILY_HISTORY = re.compile(r"\b(?:family|mother|father|parent|sibling|brother|sister|grandparent)\b", re.I)
_BROAD_HISTORY = re.compile(
    r"(?:(?:what(?:'s| is) your|do you have(?: any)?|have you had(?: any)?|any)\s+)?"
    r"(?:past medical history|medical history|past history|previous conditions|prior conditions|medical conditions)", re.I)


def history_report(model, question, answers):
    """Return only the history facts actually requested, with uncertainty for other parts."""
    parts = interview_parts(question)
    if model["version"] in (patient_state.RENAL_MODEL,patient_state.CARDIAC_MODEL,patient_state.HEPATIC_MODEL,patient_state.CARDIORENAL_MODEL,patient_state.WATER_BALANCE_MODEL,patient_state.ADRENAL_MODEL):
        return answers["unknown"],[]
    if model["version"] == patient_state.ACID_BASE_MODEL:
        known, unknown = False, False
        for part in parts:
            if _FAMILY_HISTORY.search(part):
                unknown = True
            elif re.search(r"\bdiabet\w*\b", part, re.I):
                known = True
            elif classify(part, model["version"]) in ("history", "unknown"):
                unknown = True
        if not known:
            return answers["unknown"], []
        return answers["history"] + (" " + answers["unknown"] if unknown else ""), []
    if model["version"] == patient_state.RESPIRATORY_MODEL:
        known, unknown = False, False
        for part in parts:
            if _FAMILY_HISTORY.search(part):
                unknown = True
            elif re.search(r"\basthma\b|wheez|chest tight", part, re.I) and (
                    classify(part, model["version"]) == "history" or re.search(r"\basthma\b", part, re.I)):
                known = True
            elif classify(part, model["version"]) in ("history", "unknown"):
                unknown = True
        if not known:
            return answers["unknown"], []
        text = answers["history"] + (" " + answers["unknown"] if unknown else "")
        return text, (["asthma"] if model["phenotype"]["prior_wheeze"] else [])
    composed = model["version"] in patient_state.ANAEMIA_MODELS
    known, unknown = False, False
    for part in parts:
        if _FAMILY_HISTORY.search(part):
            unknown = True
        elif (_JOINT_HISTORY if composed else _LEGACY_HISTORY).search(part):
            known = True
        elif not composed and _BROAD_HISTORY.fullmatch(part):
            known = True
        elif classify(part) in ("history", "unknown"):
            unknown = True
    if not known:
        return answers["unknown"], []
    support = (["anemia_of_inflammation"] if composed and model["anemia_of_inflammation"] else [])
    text = answers["history"]
    if model["version"] == patient_state.MULTISYSTEM_MODEL:
        support = (["anemia_of_inflammation"] if model["phenotype"]["chronic"]["joint_history"] else [])
    if model["version"] == patient_state.VARIED_MODEL:
        # Positive symptoms are suggestive evidence, not proof of hidden cause.
        support = (["anemia_of_inflammation"] if model["phenotype"]["joint_history"] else [])
    if unknown:
        text += " " + answers["unknown"]
    return text, support


def answer(model, question, topic=None, patient=None):
    if topic is None:
        topic = classify(question, model["version"])
    if topic not in topic_ids(model["version"]):
        raise ValueError("unknown interview topic")
    if patient is not None and patient["model_version"] != model["version"]:
        raise ValueError("shared patient model mismatch")
    knowledge = patient["knowledge"] if patient is not None else patient_state.knowledge_for(model)
    infection, iron = model["infection"], model["iron_deficiency"]
    answers = {key: fact["text"] for key, fact in knowledge.items()}
    if model["version"] in patient_state.WHOLE_BODY_MODELS:
        return topic, answers.get(topic, answers["unknown"]), []
    support = []
    family=extensions.family_for(model["version"])
    if family:return family.clinical.knowledge_topic(answers,topic)
    if topic == "history":
        text, support = history_report(model, question, answers)
        return topic, text, support
    if model["version"] == patient_state.ADRENAL_MODEL:
        text=answers.get(topic,answers["unknown"])
        roles=adrenal_clinical.evidence_roles([{"kind":"interview","body":{"answer":text}}])
        return topic,text,[adrenal_pathology.SOLUTE_LOSS] if "loss_history" in roles else []
    if model["version"] == patient_state.WATER_BALANCE_MODEL:
        text=answers.get(topic,answers["unknown"])
        roles=water_balance_clinical.evidence_roles([{"kind":"interview","body":{"answer":text}}])
        return topic,text,[water_balance_pathology.SOLUTE_LOSS] if "loss_history" in roles else []
    if model["version"] == patient_state.HEPATIC_MODEL:
        text=answers.get(topic,answers["unknown"])
        roles=hepatic_clinical.evidence_roles([{"kind":"interview","body":{"answer":text}}])
        return topic,text,[hepatic_clinical.BROAD] if "compatible_subjective_clue" in roles else []
    if model["version"] == patient_state.CARDIORENAL_MODEL:
        text=answers.get(topic,answers["unknown"])
        supports=["heart_failure"] if any(x in text for x in ("I get breathless when I walk","getting out of breath much more easily")) else []
        if "passing less urine than usual" in text:
            supports.append("renal_dysfunction_unspecified")
        return topic,text,supports
    if model["version"] == patient_state.CARDIAC_MODEL:
        text=answers.get(topic,answers["unknown"])
        return topic,text,["heart_failure"] if any(x in text for x in ("I get breathless when I walk","getting out of breath much more easily")) else []
    if model["version"] == patient_state.RENAL_MODEL:
        text=answers.get(topic,answers["unknown"])
        return topic,text,["volume_depletion"] if any(x in text for x in (renal_clinical.LOW_INTAKE,renal_clinical.GI)) else []
    if model["version"] == patient_state.ACID_BASE_MODEL:
        return topic, answers.get(topic, answers["unknown"]), []
    if model["version"] == patient_state.RESPIRATORY_MODEL:
        text = answers.get(topic, answers["unknown"])
        if topic in ("cough", "sputum", "fever", "chest_pain", "breath", "presenting") and (
                "cough" in text.lower() or "feverish and shivery" in text.lower()
                or "hurts on one side" in text.lower() or "breathless" in text.lower()):
            support.append("pneumonia")  # compatible symptom, not cause confirmation
        if topic == "breath" and "wheezing sound" in text:
            support.append("asthma")
        return topic, text, support
    if model["version"] == patient_state.MULTISYSTEM_MODEL:
        text = answers.get(topic, answers["unknown"])
        lower = text.lower()
        if topic == "blood_loss" and "periods have been heavier" in lower:
            support.append("iron_deficiency_anemia")
        if "trouble keeping up with fluids" in lower or "haven't been drinking enough" in lower:
            support.append("volume_depletion")
        if "passing urine much more often" in lower or "passing urine frequently" in lower:
            support.append("hyperglycemia")
        return topic, text, support
    if model["version"] in patient_state.COMPOSED_MODELS:
        if (iron and model["sex"] == "female" and topic == "blood_loss"
                and (model["version"] != patient_state.VARIED_MODEL or model["phenotype"]["heavy_periods"])):
            support.append("iron_deficiency_anemia")
        text = answers.get(topic, answers["unknown"])
        return topic, text, support
    if infection and topic in ("cough", "sputum", "fever", "chest_pain", "breath", "onset", "presenting"):
        support.append("pneumonia")
    if iron and topic in ("fatigue", "blood_loss", "breath", "onset", "presenting"):
        support.append("iron_deficiency_anemia")
    if model.get("volume_depletion") and topic in ("thirst", "urination", "fluid_intake", "presenting", "onset"):
        support.append("volume_depletion")
    if model.get("hyperglycemia") and topic in ("thirst", "urination", "presenting"):
        support.append("hyperglycemia")
    return topic, answers.get(topic, answers["unknown"]), support


def answer_many(model, question, topics, patient=None):
    """Render only authored patient reports for all requested topics."""
    topics = ordered_topics(question, topics, model["version"])
    own,other,blocked = _other_subject_topics(question,model["version"])
    if other or blocked.intersection(topics):
        topics = ordered_topics(question, list({"unknown",*(t for t in topics if own and t not in blocked)}),model["version"])
    knowledge = patient["knowledge"] if patient is not None else patient_state.knowledge_for(model)
    if any(topic not in knowledge for topic in topics):
        topics = ordered_topics(question, list({topic if topic in knowledge else "unknown" for topic in topics}),model["version"])
    answers, refs, supports, roles = [], [], [], []
    for topic in topics:
        _, text, evidence = answer(model, question, topic, patient)
        if text not in answers and not (
                text == knowledge["unknown"]["text"] and any(text in answer for answer in answers)):
            answers.append(text)
        if topic != "unknown" and text != knowledge["unknown"]["text"]:
            refs.append(topic)
        for item in evidence:
            if item not in supports:
                supports.append(item)
        for role in interview_roles(topic, evidence):
            if role not in roles:
                roles.append(role)
    return refs, " ".join(answers), supports, roles

def exam(model, time_ms, exam_id, patient=None):
    if exam_id not in examinations_for(model):
        raise ValueError("unknown examination")
    values = patient_state.values_for(model, time_ms, patient)
    if model["version"] in patient_state.WHOLE_BODY_MODELS:
        return whole_body.examine(values, exam_id, patient_state.OWNER)
    family=extensions.family_for(model["version"])
    if family:return family.clinical.examine(values,exam_id)
    if model["version"] == patient_state.ADRENAL_MODEL:
        return adrenal_clinical.examine(values,exam_id)
    if model["version"] == patient_state.WATER_BALANCE_MODEL:
        return water_balance_clinical.examine(values,exam_id)
    if model["version"] == patient_state.CARDIORENAL_MODEL:
        return cardiorenal_clinical.examine(values,exam_id)
    if model["version"] == patient_state.HEPATIC_MODEL:
        return hepatic_clinical.examine(values,exam_id)
    if model["version"] == patient_state.CARDIAC_MODEL:
        return cardiac_clinical.examine(values,exam_id)
    if model["version"] == patient_state.RENAL_MODEL:
        return renal_clinical.examine(values,exam_id)
    s = patient_state.legacy_values(values)
    infection = s["focal_opacity"]
    iron = values["state.pallor"]["value"] == "present"
    findings = {
        "general": [f"Temperature {s['temperature_c']} °C", f"Respiratory rate {s['respiratory_rate']} /min",
                    f"SpO₂ {s['spo2_percent']}%", f"Pulse {s['heart_rate']} /min",
                    f"Blood pressure {s['blood_pressure']} mmHg",
                    "Appears unwell and mildly breathless." if infection else "Alert and comfortable at rest."],
        "respiratory": (["Focal inspiratory crackles at the right base.", "Reduced air entry at the right base."]
                        if infection else ["Breath sounds vesicular and equal.", "No focal crackles or wheeze."]),
        "cardiovascular": [f"Pulse {s['heart_rate']} /min, regular.", "Heart sounds normal.",
                           "No peripheral oedema or raised jugular venous pressure."],
        "pallor": ["Conjunctival and palmar pallor present." if iron else "No evident conjunctival or palmar pallor."],
        "abdomen": ["Abdomen soft and non-tender.", "No palpable organ enlargement."],
    }[exam_id]
    if model["version"] == patient_state.ACID_BASE_MODEL:
        if exam_id == "general":
            findings[-1] = "Alert, breathing more rapidly." if s["respiratory_rate"] > 20 else "Alert, no obvious distress at rest."
        return {"findings": findings, **({"vitals": vitals(s)} if exam_id == "general" else {})}, []
    if model["version"] == patient_state.RESPIRATORY_MODEL:
        wheeze = values["state.airway_wheeze"]["value"] == "present"
        if exam_id == "respiratory":
            findings = []
            if infection:
                findings.extend(["Focal inspiratory crackles at the right base.", "Reduced air entry at the right base."])
            else:
                findings.append("No focal crackles.")
            findings.append("Diffuse expiratory wheeze." if wheeze else "No diffuse wheeze.")
        elif exam_id == "general":
            findings[-1] = "Alert, breathing more rapidly." if s["respiratory_rate"] > 22 else "Alert, no obvious distress at rest."
        support = []
        if exam_id == "respiratory" and infection:
            support.append("pneumonia")
        if exam_id == "respiratory" and wheeze:
            support.append("asthma")
        return {"findings": findings, **({"vitals": vitals(s)} if exam_id == "general" else {})}, support
    if exam_id == "general" and model.get("volume_depletion"):
        findings[-1] = "Mucous membranes appear dry."
    support = []
    if model["version"] == patient_state.MULTISYSTEM_MODEL:
        if iron and exam_id in ("general", "pallor"):
            support.append("anemia_unspecified")
        if "Mucous membranes appear dry." in findings:
            support.append("volume_depletion")
        return {"findings": findings, **({"vitals": vitals(s)} if exam_id == "general" else {})}, support
    if model["version"] in patient_state.COMPOSED_MODELS:
        if values["state.pallor"]["value"] == "present" and exam_id in ("general", "pallor"):
            support.append("anemia_unspecified")
        return {"findings": findings, **({"vitals": vitals(s)} if exam_id == "general" else {})}, support
    if infection and exam_id in ("general", "respiratory"):
        support.append("pneumonia")
    if iron and exam_id in ("general", "pallor"):
        support.append("iron_deficiency_anemia")
    if model.get("volume_depletion") and exam_id == "general":
        support.append("volume_depletion")
    body = {"findings": findings}
    if exam_id == "general":
        body["vitals"] = vitals(s)
    return body, support

def examinations_for(model):
    return {key: EXAMS[key] for key in patient_state.case_capabilities(model["version"]).examinations}


def investigations_for(model):
    return {key: INVESTIGATIONS[key] for key in patient_state.case_capabilities(model["version"]).investigations}


def shared_practice_menu(case):
    return case.get("practice_version") in SHARED_MENU_PRACTICE_VERSIONS


def shared_practice_examinations(case):
    if case.get("practice_version") in (THIRTEEN_FAMILY_PRACTICE_VERSION,OVERLAP_PRACTICE_VERSION):
        return (*SHARED_PRACTICE_EXAMS,"neuro_sensation_gait")
    return SHARED_PRACTICE_EXAMS if shared_practice_menu(case) else ()


def shared_practice_investigations(case):
    if case.get("practice_version") in (THIRTEEN_FAMILY_PRACTICE_VERSION,OVERLAP_PRACTICE_VERSION):
        return (*SHARED_PRACTICE_INVESTIGATIONS,"basal_adrenal_markers","thyroid_function","nutritional_vitamin_markers","nutritional_functional_markers")
    if case.get("practice_version") == ELEVEN_FAMILY_PRACTICE_VERSION:
        return (*SHARED_PRACTICE_INVESTIGATIONS,"basal_adrenal_markers")
    if shared_practice_menu(case):
        return SHARED_PRACTICE_INVESTIGATIONS
    return ()


def report(model, time_ms, test_id, patient=None, *, measured_body=None):
    if test_id not in investigations_for(model):
        raise ValueError("unknown investigation")
    if measured_body is not None and (not laboratory.managed(test_id, model["version"])
            or (model["version"] not in patient_state.WHOLE_BODY_MODELS and
                (test_id not in measurement_noise.PANELS or model["version"] not in measurement_noise.MODELS))):
        raise ValueError("unsupported measured report")
    values = patient_state.values_for(model, time_ms, patient)
    if model["version"] in patient_state.WHOLE_BODY_MODELS:
        body = laboratory.measure(values, model["sex"], panel=test_id, model_version=model["version"]) if measured_body is None else measured_body
        return body, []
    family=extensions.family_for(model["version"])
    if family:return family.clinical.report(model,values,test_id,patient is not None,measured_body=measured_body)
    if model["version"] == patient_state.ADRENAL_MODEL:
        return adrenal_clinical.report(model,values,test_id,patient is not None,measured_body=measured_body)
    if model["version"] == patient_state.WATER_BALANCE_MODEL:
        return water_balance_clinical.report(model,values,test_id,patient is not None,measured_body=measured_body)
    if model["version"] == patient_state.CARDIORENAL_MODEL:
        return cardiorenal_clinical.report(model,values,test_id,patient is not None,measured_body=measured_body)
    if model["version"] == patient_state.HEPATIC_MODEL:
        return hepatic_clinical.report(model,values,test_id,patient is not None,measured_body=measured_body)
    if model["version"] == patient_state.CARDIAC_MODEL:
        return cardiac_clinical.report(model,values,test_id,patient is not None,measured_body=measured_body)
    if model["version"] == patient_state.RENAL_MODEL:
        return renal_clinical.report(model,values,test_id,patient is not None,measured_body=measured_body)
    s = patient_state.legacy_values(values)
    iron = values["state.iron_stores"]["value"] == "reduced"
    infection = s["focal_opacity"]
    def measurement(name, value, unit, reference):
        return {"name": name, "value": value, "unit": unit, "reference": reference}
    if laboratory.managed(test_id, model["version"]):
        sex = patient["profile"]["sex"] if patient is not None else model["sex"]
        # Only the authority may pass a freshly verified immutable measured body.
        body = measured_body if measured_body is not None else laboratory.measure(
            values, sex, annotate=patient is not None, panel=test_id, model_version=model["version"])
    elif test_id == "ferritin":
        body = {"measurements": [measurement("Ferritin", s["ferritin"], "µg/L", "15–150")],
                "notes": ["Ferritin can rise with inflammation."]}
    elif test_id == "chest_xray":
        if model["version"] == patient_state.RESPIRATORY_MODEL:
            infection = values["state.radiographic_opacity"]["value"] == "present"
        body = {"findings": ["Right lower-zone air-space opacity.", "No pleural effusion."]
                if infection else ["No focal air-space opacity.", "No pleural effusion."],
                "notes": ["Fictional written report. No radiograph image is available."]}
    elif test_id == "crp":
        body = {"measurements": [measurement("CRP", s["crp"], "mg/L", "0–5")]}
    elif test_id == "ecg" and model["version"] in patient_state.SIGNAL_MODELS and patient is not None:
        body = clinical_ecg.report(patient)
    elif test_id == "ecg":
        body = {"findings": [f"Regular sinus rhythm at {s['heart_rate']} /min.",
                             "No acute ST-segment abnormality in this fictional report."],
                "notes": ["Fictional written report. No ECG waveform is available."]}
    else:
        raise ValueError("unavailable investigation")
    support = []
    if model["version"] == patient_state.ACID_BASE_MODEL:
        roles = acid_base_evidence_roles({"kind": "investigation", "label": INVESTIGATIONS[test_id]["label"], "body": body})
        for role, diagnosis in (("metabolic_acidosis", "metabolic_acidosis_unspecified"),
                                ("ketone_marker", "ketotic_acidosis"), ("lactate_marker", "lactate_associated_acidosis"),
                                ("high_glucose", "hyperglycemia")):
            if role in roles:
                support.append(diagnosis)
        return body, support
    if model["version"] == patient_state.RESPIRATORY_MODEL:
        if test_id == "chest_xray" and infection:
            support.append("pneumonia")
        return body, support
    if model["version"] == patient_state.MULTISYSTEM_MODEL:
        if laboratory.managed(test_id, model["version"]):
            roles = set(laboratory.evidence_roles(body, model["sex"], test_id))
            if "low_haemoglobin" in roles:
                support.append("anemia_unspecified")
            if roles & {"low_ferritin", "raised_soluble_transferrin_receptor"}:
                support.append("iron_deficiency_anemia")
            if roles & {"raised_creatinine", "raised_urea_nitrogen"}:
                support.append("volume_depletion")
            if roles & {"high_glucose", "glycosuria"}:
                support.append("hyperglycemia")
        return body, support
    if model["version"] in patient_state.COMPOSED_MODELS:
        if laboratory.managed(test_id, model["version"]):
            roles = laboratory.evidence_roles(body, model["sex"], test_id)
            if set(roles) & {"low_ferritin", "raised_soluble_transferrin_receptor"}:
                support.append("iron_deficiency_anemia")
        return body, support
    if model["version"] == patient_state.METABOLIC_MODEL:
        if laboratory.managed(test_id, model["version"]):
            roles = set(laboratory.evidence_roles(body, model["sex"], test_id))
            if roles & {"raised_creatinine", "raised_urea_nitrogen"}:
                support.append("volume_depletion")
            if roles & {"high_glucose", "glycosuria"}:
                support.append("hyperglycemia")
        return body, support
    if iron and test_id in ("cbc", "ferritin"):
        support.append("iron_deficiency_anemia")
    if infection and test_id in ("chest_xray", "crp", "cbc"):
        support.append("pneumonia")
    if model.get("volume_depletion") and test_id == "chemistry":
        support.append("volume_depletion")
    if model.get("hyperglycemia") and test_id in ("chemistry", "urinalysis"):
        support.append("hyperglycemia")
    return body, support

def initialize():
    return {"evidence": [], "orders": {}}

def add_evidence(play, kind, label, body, supports, source_ms=None, roles=(), acquisition=None):
    clinical = play["clinical"]
    item = {
        "id": "evidence-" + digest([play["playthrough_id"], len(clinical["evidence"]) + 1])[:20],
        "kind": kind, "label": label,
        "at_ms": play["elapsed_ms"], "source_ms": play["elapsed_ms"] if source_ms is None else source_ms,
        "body": body, "supports": supports, "roles": list(roles),
    }
    if acquisition is not None:
        item["acquisition"] = acquisition
    item["sha256"] = digest({k: v for k, v in item.items() if k not in ("supports", "roles")})
    clinical["evidence"].append(item)
    return item

def annotations_digest(item):
    """Bind an item's private grading annotations to the item itself.

    `supports` and `roles` decide how an observation is graded and are never
    shown to the player, so they sit outside the item's own digest, which is
    the one the player can see and quote. A stored save cannot re-derive
    either from the model, so the authority records this digest beside the
    item when the observation is made, and restoration checks it. It covers
    the item's own digest as well, which is what makes a rewritten finding or
    answer visible even when the item and its event have both been rehashed.

    This is tamper evidence, not proof: anyone who can write to the database
    can rewrite a chain that lives inside it. It is the same depth of evidence
    a released laboratory result carries.
    """
    return digest({"id": item["id"], "sha256": item["sha256"],
                   "supports": item["supports"], "roles": item["roles"]})


def public_evidence(item):
    return {k: item[k] for k in ("id", "kind", "label", "at_ms", "source_ms", "body", "sha256", "acquisition") if k in item}

def clinical_cancel_available(play,order):
    """Only an active, uncollected order is cancellable; authority owns cutoff."""
    return (play["status"]=="active" and order["status"]=="ordered"
            and play["elapsed_ms"]<order["capture_at_ms"] and "capture" not in order and "evidence_id" not in order)


def projection(play):
    case = play["_private_case"]
    model = case["clinical_model"]
    practice_version = case.get("practice_version")
    practice = practice_version in PRACTICE_VERSIONS
    clinical = play["clinical"]
    # Only an actual committed capture event may appear before the result.
    # Its timestamp and public modality are not an observation or evidence ID.
    captured_events={}
    for event in play["events"]:
        if event["kind"]=="clinical_investigation_captured":
            captured_events.setdefault(event["subject_id"],[]).append(event)
    orders=[]
    for order in clinical["orders"].values():
        public={**{k:order[k] for k in ("order_id","test_id","status","ordered_at_ms","release_at_ms","evidence_id","cancelled_at_ms") if k in order},
                "cancel_available":clinical_cancel_available(play,order)}
        events=captured_events.get(order["order_id"],[])
        if (order["status"] in {"processing","released","closed_at_submission"} and "capture" in order and len(events)==1
                and events[0]["clinical_time_ms"]==order["capture_at_ms"]<=play["elapsed_ms"]
                and events[0]["payload"].get("test_id")==order["test_id"]):
            kind=("historical_chart" if order["test_id"]=="prior_creatinine" else
                  "laboratory_sample" if laboratory.managed(order["test_id"],model["version"]) else "investigation_capture")
            public.update(captured_at_ms=order["capture_at_ms"],capture_kind=kind)
        orders.append(public)
    presenting = presentation(model)
    if practice:
        presenting["practice_version"] = practice_version
        if play["status"] != "encounter_complete":
            presenting["model_version"] = practice_version
    shared = shared_practice_menu(case) and play["status"] == "active"
    exam_catalog = {k:EXAMS[k] for k in shared_practice_examinations(case)} if shared else examinations_for(model)
    investigation_catalog = {k:INVESTIGATIONS[k] for k in shared_practice_investigations(case)} if shared else investigations_for(model)
    result = {
        "presentation": presenting, "current_vitals": vitals(state_at(model, play["elapsed_ms"], play.get("shared_patient"))),
        "exams": [{"id": k, "label": v} for k, v in exam_catalog.items()],
        "investigations": [{"id": k, "label": v["label"]} for k, v in investigation_catalog.items()],
        "diagnosis_catalog": [{"id": k, "label": v} for k, v in diagnosis_catalog_for(model, practice_version or False).items()],
        "orders": orders, "evidence": [public_evidence(e) for e in clinical["evidence"]],
    }
    if shared:
        result["unavailable_modalities"] = [*MODALITY_GAPS, {
            "label":"Shared assessment menu", "reason":"Some listed requests are not modeled in this fictional encounter. A declined request is not a negative finding and cannot be cited. The available model scope is revealed after submission."}]
        return result
    if patient_state.case_capabilities(model["version"]).modality_gaps:
        result["unavailable_modalities"] = list(MODALITY_GAPS)
    family=extensions.family_for(model["version"])
    if family:result["unavailable_modalities"].extend({"label":label,"reason":reason} for label,reason in family.gaps)
    if model["version"] == patient_state.ADRENAL_MODEL:
        result["unavailable_modalities"].extend([
            {"label":"ACTH stimulation / thyroid / renin and aldosterone","reason":"Dynamic testing, additional endocrine axes and clinical etiology are not modeled; available basal markers are fictional."},
            {"label":"Full chemistry / CBC / arterial blood gas / ECG","reason":"Only scoped serum, spot urine and basal hormone markers are available."}])
    if model["version"] == patient_state.WATER_BALANCE_MODEL:
        result["unavailable_modalities"].extend([
            {"label":"TSH / cortisol / adrenal and thyroid workup","reason":"Endocrine etiologies and excluded-cause testing are not modeled; no diagnosis of SIADH is established."},
            {"label":"Full chemistry / CBC / arterial blood gas / ECG / timed urine","reason":"Only scoped serum and spot urine observations are modeled; no measured hormones, complete renal physiology or timed excretion."}])
    if model["version"] == patient_state.CARDIORENAL_MODEL:
        result["unavailable_modalities"].extend([
            {"label":"Full chemistry / CBC / arterial blood gas / ECG","reason":"Only a scoped renal function panel and BNP are modeled alongside written cardiovascular findings."},
            {"label":"Timed urine output / eGFR / measured filling pressures / echo imaging","reason":"Renal and cardiac hemodynamic values are fictional proxies; no validated flow, GFR, invasive pressure or ultrasound image is available."}])
    if model["version"] == patient_state.HEPATIC_MODEL:
        result["unavailable_modalities"].extend([
            {"label":"INR / albumin / hepatic synthetic function","reason":"Synthetic liver function and acute liver failure are not modeled."},
            {"label":"CBC / chemistry / arterial blood gas / ECG","reason":"These mechanisms are not modeled for this case."},
            {"label":"Viral serology / biliary anatomy / urinalysis","reason":"Etiologic, imaging and urine assays are not modeled; available reports cannot establish a specific cause."}])
    if model["version"] == patient_state.CARDIAC_MODEL:
        result["unavailable_modalities"].extend([
            {"label":"CBC / chemistry / arterial blood gas / ECG","reason":"These laboratory and electrical mechanisms are not modeled for this cardiac case."},
            {"label":"Echocardiography imaging / catheterization","reason":"Only written fictional echo measurements and a qualitative filling clue are available; no measured filling pressure or ultrasound image."}])
    if model["version"] == patient_state.RENAL_MODEL:
        result["unavailable_modalities"].extend([
            {"label":"Arterial blood gas / ECG","reason":"Gas exchange and cardiac electrical effects are not modeled for this renal case."},
            {"label":"Urine chemistry / timed urine output","reason":"Only synthetic written sediment and subjective urine reports are modeled; no timed collection is available."}])
    if model["version"] == patient_state.ACID_BASE_MODEL:
        result["unavailable_modalities"].append({"label": "Urinalysis",
            "reason": "Urine ketone and renal handling are not modeled for this case. Blood beta-hydroxybutyrate is available."})
    return result

def public_case(case):
    version=case.get("practice_version")
    if version in FOCUSED_JUDGMENT_FAMILIES:
        family=version.split("/")[1]
        return {"id":case["case_id"],"label":f"Focused {family} judgment practice (measurement variation)",
                "complaint":presentation(case["clinical_model"])["chief_complaint"]}
    if version in PRACTICE_VERSIONS:
        label = ("Seven-family metabolic, endocrine and nutrition practice (measurement variation)"
                 if case["practice_version"] == OVERLAP_PRACTICE_VERSION else
                 "Thirteen-family shared clinical practice (measurement variation)"
                 if case["practice_version"] == THIRTEEN_FAMILY_PRACTICE_VERSION else
                 "Eleven-family shared clinical practice"
                 if case["practice_version"] == ELEVEN_FAMILY_PRACTICE_VERSION else
                 "Shared-catalog mixed clinical practice"
                 if case["practice_version"] == SHARED_PRACTICE_VERSION else
                 "Clinical judgment mixed practice (measurement variation)"
                 if case["practice_version"] == JUDGMENT_PRACTICE_VERSION else
                 "Ten-family mixed clinical practice (measurement variation)"
                 if case["practice_version"] == TEN_FAMILY_PRACTICE_VERSION else
                 "Comprehensive mixed clinical practice (measurement variation)"
                 if case["practice_version"] == COMPREHENSIVE_PRACTICE_VERSION else
                 "Expanded mixed clinical practice (measurement variation)"
                 if case["practice_version"] == EXPANDED_PRACTICE_VERSION else
                 "Mixed clinical practice (measurement variation)"
                 if case["practice_version"] == MEASURED_PRACTICE_VERSION else "Mixed clinical practice")
        return {"id": case["case_id"], "label": label,
                "complaint": presentation(case["clinical_model"])["chief_complaint"]}
    family=extensions.family_for(case["clinical_model"]["version"])
    label = family.title if family else "Adult acute assessment"
    if case["clinical_model"]["version"] in patient_state.COMPOSED_MODELS:
        label = "Adult assessment · fatigue"
    if case["clinical_model"]["version"] == patient_state.VARIED_MODEL:
        label += " (varied)"
    if case["clinical_model"]["version"] == patient_state.ADRENAL_MODEL:
        label = "Adult adrenal-axis assessment"
    if case["clinical_model"]["version"] == patient_state.WATER_BALANCE_MODEL:
        label = "Adult sodium/water balance assessment"
    if case["clinical_model"]["version"] == patient_state.CARDIORENAL_MODEL:
        label = "Adult cardiorenal assessment"
    if case["clinical_model"]["version"] == patient_state.HEPATIC_MODEL:
        label = "Adult hepatobiliary assessment"
    if case["clinical_model"]["version"] == patient_state.CARDIAC_MODEL:
        label = "Adult cardiac assessment"
    if case["clinical_model"]["version"] == patient_state.RENAL_MODEL:
        label = "Adult renal assessment"
    if case["clinical_model"]["version"] == patient_state.ACID_BASE_MODEL:
        label = "Adult acid-base assessment"
    if case["clinical_model"]["version"] == patient_state.RESPIRATORY_MODEL:
        label = "Adult respiratory assessment"
    if case["clinical_model"]["version"] == patient_state.MULTISYSTEM_MODEL:
        label = "Adult mixed-system assessment"
    if case["clinical_model"]["version"] == patient_state.METABOLIC_MODEL:
        label = "Adult metabolic assessment"
    if case["clinical_model"]["version"] == patient_state.MODEL:
        label += " (earlier model)"
    return {"id": case["case_id"], "label": label,
            "complaint": presentation(case["clinical_model"])["chief_complaint"]}

def validate_submission(play, payload):
    case = play["_private_case"]
    family=extensions.family_for(case["clinical_model"]["version"])
    catalog = diagnosis_catalog_for(case["clinical_model"], case.get("practice_version") or False)
    leading = payload.get("leading_diagnosis")
    differential = payload.get("differential")
    concurrent = payload.get("concurrent_diagnoses", [])
    cited = payload.get("evidence_ids", [])
    reasoning = payload.get("reasoning")
    if (not isinstance(leading, str) or leading not in catalog or
        not isinstance(differential, list) or not differential or differential[0] != leading or
        not all(isinstance(d, str) and d in catalog for d in differential) or
        len(differential) != len(set(differential)) or
        not isinstance(concurrent, list) or len(concurrent) > 2 or
        not all(isinstance(d, str) and d in catalog for d in concurrent) or
        len(set(differential + concurrent)) != len(differential) + len(concurrent) or
        not isinstance(cited, list) or len(cited) > 64 or
        not all(isinstance(i, str) for i in cited) or len(cited) != len(set(cited)) or
        not set(cited).issubset({e["id"] for e in play["clinical"]["evidence"]}) or
        not (reasoning is None or isinstance(reasoning, str) and len(reasoning) <= 1200)):
        raise ValueError("invalid clinical submission")
    if DEFER in differential+concurrent and (leading!=DEFER or differential!=[DEFER] or concurrent
            or case.get("practice_version") not in DEFERRAL_PRACTICE_VERSIONS):
        raise ValueError("deferral must be the sole conclusion in judgment practice")
    return {
        "leading_diagnosis": leading, "differential": list(differential),
        "concurrent_diagnoses": list(concurrent), "reasoning": reasoning,
        "cited_evidence_ids": list(cited),
        "evidence_snapshot": [public_evidence(e) for e in play["clinical"]["evidence"]],
        "submitted_at_ms": play["elapsed_ms"], "evidence_cutoff_ms": play["elapsed_ms"],
        **({"rubric_version": whole_body.rubric_for(case["clinical_model"]["version"])} if case["clinical_model"]["version"] in patient_state.WHOLE_BODY_MODELS else
           {"rubric_version": family.clinical.RUBRIC} if family else
           {"rubric_version": ADRENAL_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] == patient_state.ADRENAL_MODEL else
           {"rubric_version": WATER_BALANCE_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] == patient_state.WATER_BALANCE_MODEL else
           {"rubric_version": CARDIORENAL_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] == patient_state.CARDIORENAL_MODEL else
           {"rubric_version": HEPATIC_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] == patient_state.HEPATIC_MODEL else
           {"rubric_version": CARDIAC_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] == patient_state.CARDIAC_MODEL else
           {"rubric_version": RENAL_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] == patient_state.RENAL_MODEL else
           {"rubric_version": ACID_BASE_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] == patient_state.ACID_BASE_MODEL else
           {"rubric_version": RESPIRATORY_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] == patient_state.RESPIRATORY_MODEL else
           {"rubric_version": MULTISYSTEM_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] == patient_state.MULTISYSTEM_MODEL else
           {"rubric_version": METABOLIC_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] == patient_state.METABOLIC_MODEL else
           {"rubric_version": ACUTE_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] == patient_state.MULTIMODAL_MODEL else
           {"rubric_version": COMPOSED_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] in patient_state.COMPOSED_MODELS else
           {"rubric_version": LEGACY_REVISED_RUBRIC}
           if play["_private_case"]["clinical_model"]["version"] in (patient_state.MODEL,patient_state.LAB_MODEL) else {}),
    }


def acute_evidence_roles(item, sex):
    """Derive v3 rubric roles from the observations the learner can see."""
    body = item["body"]
    if item["kind"] == "investigation":
        label = item["label"]
        for panel in ("cbc", "chemistry", "urinalysis", "ferritin"):
            if label == INVESTIGATIONS[panel]["label"]:
                try:
                    roles = laboratory.evidence_roles(body, sex, panel)
                except (KeyError, StopIteration, TypeError, ValueError):
                    # Incomplete or incompatible observations cannot establish a finding.
                    return set()
                return {"low_iron_stores" if r == "low_ferritin" else r for r in roles}
        if label == INVESTIGATIONS["chest_xray"]["label"]:
            return {"focal_opacity"} if "Right lower-zone air-space opacity." in body.get("findings", []) else set()
        return set()
    if item["kind"] == "examination":
        findings = body.get("findings", [])
        roles = set()
        if "Focal inspiratory crackles at the right base." in findings:
            roles.add("focal_chest_signs")
        if "Mucous membranes appear dry." in findings:
            roles.add("dry_mucosa")
        if "febrile_respiratory" in item["roles"] and "Appears unwell and mildly breathless." in findings:
            roles.add("febrile_respiratory")
        return roles
    if item["kind"] == "interview":
        roles = set(item["roles"]) & {"respiratory_history"}
        answer = body.get("answer", "").lower()
        if "trouble keeping up with fluids" in answer or "haven't been drinking enough" in answer:
            roles.add("volume_history")
        return roles
    return set()


def metabolic_evidence_feedback(selected, roles):
    """Explain this bounded teaching rubric from cited observations, not truth."""
    requirements = {
        "hyperglycemia": [
            ("elevated blood glucose in the modeled chemistry panel", {"high_glucose"}),
            ("positive urine glucose in the modeled urine panel", {"glycosuria"}),
        ],
        "volume_depletion": [
            ("raised creatinine in the modeled chemistry panel", {"raised_creatinine"}),
            ("reported fluid-intake deficit or dry mucosa in the examination", {"volume_history", "dry_mucosa"}),
        ],
    }
    cited_findings, missing_findings = [], []
    for diagnosis in sorted(selected):
        label = diagnosis_label(diagnosis)
        if diagnosis not in requirements:
            missing_findings.append(f"{label}: no modeled evidence pathway in this case family.")
            continue
        for description, accepted_roles in requirements[diagnosis]:
            target = cited_findings if roles & accepted_roles else missing_findings
            target.append(f"{label}: {description}.")
    return {"cited_findings": cited_findings, "missing_findings": missing_findings,
            "interpretation": "These are requirements of this fictional teaching rubric, not clinical diagnostic rules."}


def grade(play,submission):
    if DEFER in [submission["leading_diagnosis"],*submission["differential"],*submission["concurrent_diagnoses"]]:
        if (play["_private_case"].get("practice_version") not in DEFERRAL_PRACTICE_VERSIONS
                or submission["leading_diagnosis"]!=DEFER or submission["differential"]!=[DEFER]
                or submission["concurrent_diagnoses"]):
            raise ValueError("invalid deferral submission")
    result=_grade_reference(play,submission)
    if submission["leading_diagnosis"]!=DEFER:
        return result
    # Evaluate all released evidence as well as cited evidence: deliberately
    # overlooking a supported conclusion cannot earn uncertainty credit.
    all_ids=[e["id"] for e in play["clinical"]["evidence"]]
    all_feedback=_grade_reference(play,{**submission,"cited_evidence_ids":all_ids})
    available=all_feedback["dimensions"]["evidence_binding"]["supported_diagnoses"]
    cited=set(submission["cited_evidence_ids"])
    workup=result["dimensions"]["test_selection"]
    required=set(workup["required"])
    cited_core={o["test_id"] for o in play["clinical"]["orders"].values()
                if o["status"]=="released" and o.get("evidence_id") in cited}
    offered_exams=set(examinations_for(play["_private_case"]["clinical_model"]).values())
    cited_exams={e["label"] for e in play["clinical"]["evidence"]
                 if e["kind"]=="examination" and e["id"] in cited}
    history_topics={ref for turn in play["dialogue_history"] if turn.get("evidence_id") in cited
                    for ref in turn.get("fact_refs",[])}
    complete=(workup["status"]=="core_released" and bool(required) and required<=cited_core
              and offered_exams<=cited_exams and len(history_topics)>=2)
    if available:
        status="incorrect"
        explanation="Released observations support at least one modeled conclusion. Consider that finding rather than deferring all diagnoses."
    elif complete:
        status="appropriate_uncertainty"
        explanation="The cited core workup, grounded history and examinations are complete and no available released evidence meets a modeled diagnosis pathway. Deferring a more specific conclusion is reasonable within this fictional rubric."
    else:
        status="partial" if cited_core else "incorrect"
        explanation="A deferred conclusion is not yet justified: complete and cite the required available workup, at least two grounded history topics and offered examinations before claiming insufficient evidence."
    result["rubric_version"]=DEFERRAL_RUBRIC
    result["dimensions"]["diagnostic_accuracy"]={"status":status,"deferred":True,
        "explanation":explanation,"available_supported_conclusions":available,
        "missing_cited_core":sorted(required-cited_core),"missing_cited_examinations":sorted(offered_exams-cited_exams),
        "grounded_history_topics":len(history_topics)}
    result["dimensions"]["evidence_binding"]={"status":"not_assessed" if cited else "none_cited",
        "cited_count":len(cited),"supported_diagnoses":[],"missing_diagnoses":[],
        "interpretation":"No specific diagnosis was asserted. Deferral is reviewed separately; it is not evidence supporting a diagnosis."}
    result["dimensions"]["differential_quality"]={"status":"not_assessed","ranked":submission["differential"]}
    result["reference_explanation"].append(explanation)
    return result


def _grade_reference(play, submission):
    model = play["_private_case"]["clinical_model"]
    rubric = submission.get("rubric_version")
    if model["version"] in patient_state.WHOLE_BODY_MODELS:
        if rubric != whole_body.rubric_for(model["version"]):
            raise ValueError("unsupported whole-body rubric")
        return whole_body.grade(play, submission, diagnosis_catalog_for(model))
    family=extensions.family_for(model["version"])
    if family:
        if rubric!=family.clinical.RUBRIC:raise ValueError("unsupported marker-family rubric")
        return family.clinical.grade(play,submission,diagnosis_catalog_for(model,play["_private_case"].get("practice_version") or False))
    expected_rubric = {patient_state.MODEL: LEGACY_REVISED_RUBRIC,
                       patient_state.LAB_MODEL: LEGACY_REVISED_RUBRIC,
                       patient_state.MULTIMODAL_MODEL: ACUTE_RUBRIC,
                       patient_state.COMPOSED_MODEL: COMPOSED_RUBRIC,
                       patient_state.VARIED_MODEL: COMPOSED_RUBRIC,
                       patient_state.METABOLIC_MODEL: METABOLIC_RUBRIC,
                       patient_state.MULTISYSTEM_MODEL: MULTISYSTEM_RUBRIC,
                       patient_state.RESPIRATORY_MODEL: RESPIRATORY_RUBRIC,
                       patient_state.ACID_BASE_MODEL: ACID_BASE_RUBRIC,
                       patient_state.RENAL_MODEL: RENAL_RUBRIC,
                       patient_state.CARDIAC_MODEL: CARDIAC_RUBRIC,
                       patient_state.HEPATIC_MODEL: HEPATIC_RUBRIC,
                       patient_state.CARDIORENAL_MODEL: CARDIORENAL_RUBRIC,
                       patient_state.WATER_BALANCE_MODEL: WATER_BALANCE_RUBRIC,
                       patient_state.ADRENAL_MODEL: ADRENAL_RUBRIC}.get(model["version"])
    if (rubric is not None and rubric != expected_rubric
            or model["version"] == patient_state.METABOLIC_MODEL and rubric != METABOLIC_RUBRIC
            or model["version"] == patient_state.MULTISYSTEM_MODEL and rubric != MULTISYSTEM_RUBRIC
            or model["version"] == patient_state.RESPIRATORY_MODEL and rubric != RESPIRATORY_RUBRIC
            or model["version"] == patient_state.ACID_BASE_MODEL and rubric != ACID_BASE_RUBRIC
            or model["version"] == patient_state.RENAL_MODEL and rubric != RENAL_RUBRIC
            or model["version"] == patient_state.CARDIAC_MODEL and rubric != CARDIAC_RUBRIC
            or model["version"] == patient_state.HEPATIC_MODEL and rubric != HEPATIC_RUBRIC
            or model["version"] == patient_state.CARDIORENAL_MODEL and rubric != CARDIORENAL_RUBRIC
            or model["version"] == patient_state.WATER_BALANCE_MODEL and rubric != WATER_BALANCE_RUBRIC
            or model["version"] == patient_state.ADRENAL_MODEL and rubric != ADRENAL_RUBRIC):
        raise ValueError("unsupported clinical rubric")
    if model["version"] == patient_state.ADRENAL_MODEL:
        return adrenal_clinical.grade(play,submission,diagnosis_catalog_for(model,play["_private_case"].get("practice_version") or False))
    if model["version"] == patient_state.WATER_BALANCE_MODEL:
        return water_balance_clinical.grade(play,submission,diagnosis_catalog_for(model,play["_private_case"].get("practice_version") or False))
    if model["version"] == patient_state.CARDIORENAL_MODEL:
        return cardiorenal_clinical.grade(play,submission,diagnosis_catalog_for(model,play["_private_case"].get("practice_version") or False))
    if model["version"] == patient_state.HEPATIC_MODEL:
        return hepatic_clinical.grade(play,submission,diagnosis_catalog_for(model,play["_private_case"].get("practice_version") or False))
    if model["version"] == patient_state.CARDIAC_MODEL:
        return cardiac_clinical.grade(play,submission,diagnosis_catalog_for(model,play["_private_case"].get("practice_version") or False))
    if model["version"] == patient_state.RENAL_MODEL:
        return renal_clinical.grade(play,submission,diagnosis_catalog_for(model,play["_private_case"].get("practice_version") or False))
    if model["version"] == patient_state.ACID_BASE_MODEL:
        return grade_acid_base(play, submission)
    if model["version"] == patient_state.RESPIRATORY_MODEL:
        return grade_respiratory(play, submission)
    if model["version"] == patient_state.MULTISYSTEM_MODEL:
        return grade_multisystem(play, submission)
    if model["version"] in patient_state.COMPOSED_MODELS:
        return grade_composed(play, submission)
    truth = set(diagnoses(model))
    selected = {submission["leading_diagnosis"], *submission["concurrent_diagnoses"]}
    cited = set(submission["cited_evidence_ids"])
    evidence = play["clinical"]["evidence"]
    if rubric in (LEGACY_REVISED_RUBRIC, ACUTE_RUBRIC, METABOLIC_RUBRIC):
        roles = {role for item in evidence if item["id"] in cited
                 for role in acute_evidence_roles(item, model["sex"])}
    else:
        roles = {role for item in evidence if item["id"] in cited for role in item["roles"]}
    supported = set()
    if "focal_opacity" in roles and roles.intersection({"respiratory_history", "focal_chest_signs", "febrile_respiratory"}):
        supported.add("pneumonia")
    if {"low_haemoglobin", "low_iron_stores"}.issubset(roles):
        supported.add("iron_deficiency_anemia")
    if rubric in (LEGACY_REVISED_RUBRIC, ACUTE_RUBRIC, METABOLIC_RUBRIC) and "low_haemoglobin" in roles:
        supported.add("anemia_unspecified")
    if {"high_glucose", "glycosuria"}.issubset(roles):
        supported.add("hyperglycemia")
    if "raised_creatinine" in roles and roles.intersection({"volume_history", "dry_mucosa"}):
        supported.add("volume_depletion")
    required = ({"chest_xray"} if model["infection"] else set()) | (
        {"cbc", "ferritin"} if model["iron_deficiency"] else set())
    if model.get("volume_depletion") or model.get("hyperglycemia"):
        required.update({"chemistry", "urinalysis"})
    orders = list(play["clinical"]["orders"].values())
    ordered = {o["test_id"] for o in orders}
    released = {o["test_id"] for o in orders if o["status"] == "released"}
    status = "correct" if selected == truth else "partial" if selected & truth else "incorrect"
    if (rubric in (LEGACY_REVISED_RUBRIC, ACUTE_RUBRIC) and selected == {"anemia_unspecified"}
            and truth == {"iron_deficiency_anemia"} and "anemia_unspecified" in supported
            and "iron_deficiency_anemia" not in supported):
        status = "appropriate_uncertainty"
    if rubric in (LEGACY_REVISED_RUBRIC, ACUTE_RUBRIC, METABOLIC_RUBRIC):
        binding_status = ("none_cited" if not cited else "supported" if selected <= supported
                          else "partial" if selected & supported else "insufficient")
        missing_evidence = selected - supported
    else:
        # Completed encounters retain the rubric used when they were submitted.
        binding_status = "none_cited" if not cited else "supported" if truth <= supported else "partial"
        missing_evidence = truth - supported
    result = {
        "rubric_version": (rubric if rubric in (LEGACY_REVISED_RUBRIC, ACUTE_RUBRIC, METABOLIC_RUBRIC) else
                           "adult-acute-rubric-v2" if model["version"] == patient_state.MULTIMODAL_MODEL
                           else RUBRIC_VERSION), "submitted_at_ms": submission["submitted_at_ms"],
        "reference_diagnoses": [d for d in DIAGNOSES if d in truth],
        "reference_explanation": ([ "The acute respiratory illness and focal air-space opacity support pneumonia." ]
                                  if model["infection"] else []) + (
                                  [ "Low haemoglobin, small red cells and low ferritin support iron deficiency anaemia." ]
                                  if model["iron_deficiency"] else []) + (
                                  ["Fluid loss, examination and renal chemistry support volume depletion."]
                                  if model.get("volume_depletion") else []) + (
                                  ["Raised blood glucose and urine glucose support hyperglycaemia."]
                                  if model.get("hyperglycemia") else []),
        "dimensions": {
            "diagnostic_accuracy": {"status": status, "missed": sorted(truth - selected),
                                    "unsupported": sorted(selected - truth)},
            "differential_quality": {"status": "covers_reference" if truth.issubset(
                set(submission["differential"]) | set(submission["concurrent_diagnoses"])) else "partial",
                "ranked": submission["differential"]},
            "test_selection": {"status": "core_released" if required.issubset(released) else "incomplete",
                               "required": sorted(required), "ordered": sorted(ordered),
                               "released": sorted(released), "missing_released": sorted(required - released)},
            "evidence_binding": {"status": binding_status,
                                 "cited_count": len(cited), "supported_diagnoses": sorted(supported),
                                 "missing_diagnoses": sorted(missing_evidence)},
            "reasoning": {"status": "recorded_unassessed" if submission.get("reasoning") else "not_recorded"},
        },
        "key_evidence": [{"item_id": e["id"], "observation": e["label"],
                          "cited": e["id"] in cited, "supports": e["supports"]} for e in evidence],
        "uncertainty": {"scope": "Fictional, bounded teaching model. Free-text reasoning is not automatically assessed.",
                        "cause": ("The cause of hyperglycaemia and the type of diabetes are not established by this encounter."
                                  if model.get("hyperglycemia") else
                                  "The underlying cause of iron deficiency is not established by this encounter."
                                  if model["iron_deficiency"] else "The organism is not established by this encounter.")},
        "sources": SOURCES if model["version"] == patient_state.MULTIMODAL_MODEL else SOURCES[:2],
    }
    if rubric == METABOLIC_RUBRIC:
        result["dimensions"]["evidence_binding"].update(metabolic_evidence_feedback(selected, roles))
        result["reference_explanation"] = (
            (["A primary volume-deficit drive contributes to reduced modeled renal perfusion."]
             if model["volume_depletion"] else []) +
            (["An excess glucose drive contributes to glycosuria and secondary osmotic water loss."]
             if model["hyperglycemia"] else []) +
            (["Both pathways influence the shared deficit and circulating measurements."]
             if model["volume_depletion"] and model["hyperglycemia"] else []))
        result["uncertainty"]["cause"] = (
            "The cause of hyperglycaemia and diabetes type are not established. "
            "Renal perfusion and fluid deficit are illustrative proxies, not clinically validated measurements."
            if model["hyperglycemia"] else
            "The renal perfusion and fluid deficit are illustrative proxies. This scenario does not establish a clinical kidney-injury diagnosis.")
        result["sources"] = [
            {"title": "Glucose-associated diuresis, exploratory study", "url": "https://pubmed.ncbi.nlm.nih.gov/32386325/"},
            {"title": "Acute hydration and plasma volume", "url": "https://pubmed.ncbi.nlm.nih.gov/10367716/"},
            SOURCES[2],
        ]
    return result


def composed_evidence_roles(item, sex):
    """Interpret only the visible, bounded teaching observations for the new rubric."""
    body = item.get("body")
    if not isinstance(body, dict):
        return set()
    if item.get("kind") == "interview":
        answer = body.get("answer", "")
        # Recognize the positive authored statement, not an arbitrary history
        # label or the patient's hidden diagnosis. Compound answers can contain it.
        return ({"chronic_inflammatory_history"}
                if isinstance(answer, str) and
                "I've had painful, stiff joints for several months, especially in the mornings." in answer
                else set())
    if item.get("kind") != "investigation":
        return set()
    panels = ("cbc", "ferritin", "iron_studies", "crp", "soluble_transferrin_receptor")
    panel = next((name for name in panels if item.get("label") == INVESTIGATIONS[name]["label"]), None)
    if panel is None:
        return set()
    measurements = body.get("measurements")
    if not isinstance(measurements, list):
        return set()
    seen = set()
    for measurement in measurements:
        if not isinstance(measurement, dict):
            return set()
        name, value = measurement.get("name"), measurement.get("value")
        if (not isinstance(name, str) or name in seen or type(value) not in (int, float)):
            return set()
        try:
            if not math.isfinite(value):
                return set()
        except OverflowError:
            return set()
        seen.add(name)
    try:
        return set(laboratory.evidence_roles(body, sex, panel))
    except (KeyError, StopIteration, TypeError, ValueError):
        return set()


def composed_workup(truth, released, observed):
    """Minimal model-specific cause workup, distinct from citations and diagnosis."""
    required = {"cbc"}
    if "anemia_of_inflammation" in truth:
        required.update(("iron_studies", "crp"))
    if "iron_deficiency_anemia" in truth:
        if "low_ferritin" in observed:
            required.add("iron_studies" if "iron_studies" in released else "ferritin")
        else:
            required.add("iron_studies")
            if "iron_studies" in released:
                required.add("soluble_transferrin_receptor")
    return required


def grade_composed(play, submission):
    """Assess observable evidence separately from hidden case truth.

    Unmarked submissions are the original rubric and must replay byte-for-byte.
    """
    model = play["_private_case"]["clinical_model"]
    truth = set(diagnoses(model))
    selected = {submission["leading_diagnosis"], *submission["concurrent_diagnoses"]}
    cited = set(submission["cited_evidence_ids"])
    evidence = play["clinical"]["evidence"]
    revised = submission.get("rubric_version") == COMPOSED_RUBRIC
    roles = ({role for item in evidence if item["id"] in cited
              for role in composed_evidence_roles(item, model["sex"])} if revised else
             {role for item in evidence if item["id"] in cited for role in item["roles"]})
    supported = set()
    if "low_haemoglobin" in roles:
        supported.add("anemia_unspecified")
        if ("low_ferritin" in roles or
                {"raised_soluble_transferrin_receptor", "low_transferrin_saturation"} <= roles):
            supported.add("iron_deficiency_anemia")
        if {"raised_crp", "low_transferrin_saturation", "chronic_inflammatory_history"} <= roles:
            supported.add("anemia_of_inflammation")
    released = {o["test_id"] for o in play["clinical"]["orders"].values() if o["status"] == "released"}
    ordered = {o["test_id"] for o in play["clinical"]["orders"].values()}
    observed = ({role for item in evidence for role in composed_evidence_roles(item, model["sex"])}
                if revised else set())
    required = composed_workup(truth, released, observed) if revised else {"cbc"}
    status = "correct" if selected == truth else "partial" if selected & truth else "incorrect"
    if selected == {"anemia_unspecified"} and "low_haemoglobin" in roles and not truth <= supported:
        status = "appropriate_uncertainty"
    explanations = []
    if "iron_deficiency_anemia" in truth:
        explanations.append("Reduced iron stores contribute to the anaemia in this model.")
    if "anemia_of_inflammation" in truth:
        explanations.append("Sustained inflammation restricts iron availability and reduces red-cell production in this model.")
    return {
        "rubric_version": COMPOSED_RUBRIC if revised else "adult-anaemia-composition-rubric/1",
        "submitted_at_ms": submission["submitted_at_ms"],
        "reference_diagnoses": [d for d in DIAGNOSES if d in truth], "reference_explanation": explanations,
        "dimensions": {
            "diagnostic_accuracy": {"status": status, "missed": sorted(truth - selected),
                                    "outside_reference": sorted(selected - truth)},
            "differential_quality": {"status": "covers_reference" if truth <=
                (set(submission["differential"]) | set(submission["concurrent_diagnoses"])) else "partial",
                "ranked": submission["differential"]},
            "test_selection": {"status": "core_released" if required <= released else "incomplete",
                               "required": sorted(required), "ordered": sorted(ordered), "released": sorted(released),
                               "missing_released": sorted(required - released)},
            "evidence_binding": {"status": "none_cited" if not cited else "supported" if selected <= supported
                                 else "partial" if selected & supported else "insufficient",
                                 "cited_count": len(cited), "supported_diagnoses": sorted(supported),
                                 "missing_diagnoses": sorted((selected if revised else truth) - supported)},
            "reasoning": {"status": "recorded_unassessed" if submission.get("reasoning") else "not_recorded"},
        },
        "key_evidence": [{"item_id": e["id"], "observation": e["label"],
                          "cited": e["id"] in cited, "supports": e["supports"]} for e in evidence],
        "uncertainty": {"scope": "Fictional, bounded teaching model. Free-text reasoning is not automatically assessed.",
                        "cause": "The underlying cause of iron deficiency or chronic inflammation is not established.",
                        "interpretation": "Ferritin and iron saturation can overlap across conditions. Interpret them with the history and other tests."},
        "sources": [SOURCES[1], {"title": "Weiss, Ganz and Goodnough, Anemia of inflammation",
                                 "url": "https://pmc.ncbi.nlm.nih.gov/articles/PMC6536698/"}],
    }


def multisystem_evidence_roles(item, sex):
    """Fail closed on incompatible visible panel data; no hidden support flags."""
    body = item.get("body")
    if not isinstance(body, dict):
        return set()
    if item.get("kind") == "interview":
        roles = composed_evidence_roles(item, sex)
        answer = body.get("answer", "")
        if isinstance(answer, str) and ("trouble keeping up with fluids" in answer.lower()
                                     or "haven't been drinking enough" in answer.lower()):
            roles.add("volume_history")
        return roles
    if item.get("kind") == "examination":
        findings = body.get("findings")
        return {"dry_mucosa"} if isinstance(findings, list) and "Mucous membranes appear dry." in findings else set()
    if item.get("kind") != "investigation":
        return set()
    panel = next((name for name in ("cbc", "chemistry", "urinalysis", *laboratory.COMPOSED_PANELS)
                  if item.get("label") == INVESTIGATIONS[name]["label"]), None)
    if panel is None:
        return set()
    specs = laboratory.URINALYSIS if panel == "urinalysis" else (
        laboratory.COMPOSED_PANELS[panel] if panel in laboratory.COMPOSED_PANELS else laboratory.PANELS[panel])
    expected = {name: unit for _, name, unit, _ in specs}
    measurements = body.get("measurements")
    if not isinstance(measurements, list) or len(measurements) != len(expected):
        return set()
    seen = set()
    for measurement in measurements:
        if not isinstance(measurement, dict):
            return set()
        name, value = measurement.get("name"), measurement.get("value")
        if (not isinstance(name, str) or name in seen or name not in expected
                or measurement.get("unit") != expected[name] or type(value) not in (int, float)):
            return set()
        try:
            if not math.isfinite(value) or value < 0:
                return set()
        except OverflowError:
            return set()
        seen.add(name)
    if panel == "urinalysis":
        expected_qualitative = {name: patient_state.CATEGORIES["state." + key]
                                for key, name in laboratory.URINE_QUALITATIVE}
        qualitative = body.get("qualitative")
        if not isinstance(qualitative, list) or len(qualitative) != len(expected_qualitative):
            return set()
        seen = set()
        for result in qualitative:
            if not isinstance(result, dict):
                return set()
            name, value = result.get("name"), result.get("value")
            if (not isinstance(name, str) or name not in expected_qualitative or name in seen
                    or not isinstance(value, str) or value not in expected_qualitative[name]):
                return set()
            seen.add(name)
    try:
        roles = set(laboratory.evidence_roles(body, sex, panel))
        if panel == "cbc":
            roles.add("cbc_captured")
        return roles
    except (KeyError, StopIteration, TypeError, ValueError):
        return set()


def multisystem_evidence_feedback(selected, roles):
    """Return conjunctions of visible findings, not a clinical diagnostic rule."""
    requirements = {
        "anemia_unspecified": [
            ("low haemoglobin in the captured blood count", ({"low_haemoglobin"},)),
        ],
        "iron_deficiency_anemia": [
            ("low haemoglobin in the captured blood count", ({"low_haemoglobin"},)),
            ("low ferritin, or raised soluble transferrin receptor together with low transferrin saturation",
             ({"low_ferritin"}, {"raised_soluble_transferrin_receptor", "low_transferrin_saturation"})),
        ],
        "anemia_of_inflammation": [
            ("low haemoglobin in the captured blood count", ({"low_haemoglobin"},)),
            ("raised CRP and low transferrin saturation", ({"raised_crp", "low_transferrin_saturation"},)),
            ("reported chronic inflammatory symptoms", ({"chronic_inflammatory_history"},)),
        ],
        "volume_depletion": [
            ("raised creatinine or urea nitrogen in the modeled chemistry panel",
             ({"raised_creatinine"}, {"raised_urea_nitrogen"})),
            ("reported fluid deficit or dry mucosa in the examination", ({"volume_history"}, {"dry_mucosa"})),
        ],
        "hyperglycemia": [
            ("elevated blood glucose in the modeled chemistry panel", ({"high_glucose"},)),
            ("positive urine glucose in the modeled urine panel", ({"glycosuria"},)),
        ],
    }
    supported = {diagnosis for diagnosis, checks in requirements.items()
                 if all(any(path <= roles for path in alternatives) for _, alternatives in checks)}
    cited_findings, missing_findings = [], []
    for diagnosis in sorted(selected):
        if diagnosis not in requirements:
            missing_findings.append(f"{diagnosis_label(diagnosis)}: no modeled evidence pathway in this case family.")
            continue
        for description, alternatives in requirements[diagnosis]:
            target = cited_findings if any(path <= roles for path in alternatives) else missing_findings
            target.append(f"{diagnosis_label(diagnosis)}: {description}.")
    return supported, {"cited_findings": cited_findings, "missing_findings": missing_findings,
                       "interpretation": "These are model-specific teaching pathways, not validated clinical diagnostic criteria."}


def grade_multisystem(play, submission):
    model = play["_private_case"]["clinical_model"]
    truth = set(diagnoses(model))
    selected = {submission["leading_diagnosis"], *submission["concurrent_diagnoses"]}
    cited = set(submission["cited_evidence_ids"])
    evidence = play["clinical"]["evidence"]
    roles = {role for item in evidence if item["id"] in cited
             for role in multisystem_evidence_roles(item, model["sex"])}
    supported, feedback = multisystem_evidence_feedback(selected, roles)
    observed = {role for item in evidence for role in multisystem_evidence_roles(item, model["sex"])}
    ordered = {o["test_id"] for o in play["clinical"]["orders"].values()}
    released = {o["test_id"] for o in play["clinical"]["orders"].values() if o["status"] == "released"}
    required = composed_workup(truth, released, observed) | {"chemistry", "urinalysis"}
    status = "correct" if selected == truth else "partial" if selected & truth else "incorrect"
    chronic_truth = truth & {"iron_deficiency_anemia", "anemia_of_inflammation"}
    acute_truth = truth - chronic_truth
    if (selected == acute_truth | {"anemia_unspecified"} and selected <= supported
            and not chronic_truth <= supported):
        status = "appropriate_uncertainty"
    # If hemoconcentration has obscured the low Hb, do not penalize a learner
    # who cites a valid captured CBC and confirms the acute finding but does
    # not assert the latent chronic cause. This is not a full diagnosis.
    if (selected == acute_truth and selected <= supported and "cbc_captured" in roles
            and "low_haemoglobin" not in roles):
        status = "appropriate_uncertainty"
    explanations = []
    if model["iron_deficiency"]:
        explanations.append("Reduced iron stores limit chronic red-cell production in this model.")
    if model["anemia_of_inflammation"]:
        explanations.append("Inflammatory restriction of iron availability also reduces marrow production in this model.")
    if model["volume_depletion"]:
        explanations.append("A separate intake deficit contributes to the modeled reduction in circulating volume and renal perfusion.")
    if model["hyperglycemia"]:
        explanations.append("Excess glucose contributes to glycosuria and secondary osmotic water loss.")
    explanations.append("An acute plasma-volume shift can concentrate circulating haemoglobin without increasing red-cell production.")
    return {
        "rubric_version": MULTISYSTEM_RUBRIC, "submitted_at_ms": submission["submitted_at_ms"],
        "reference_diagnoses": [d for d in DIAGNOSES if d in truth], "reference_explanation": explanations,
        "dimensions": {
            "diagnostic_accuracy": {"status": status, "missed": sorted(truth - selected),
                                    "outside_reference": sorted(selected - truth)},
            "differential_quality": {"status": "covers_reference" if truth <=
                (set(submission["differential"]) | set(submission["concurrent_diagnoses"])) else "partial",
                "ranked": submission["differential"]},
            "test_selection": {"status": "core_released" if required <= released else "incomplete",
                               "required": sorted(required), "ordered": sorted(ordered), "released": sorted(released),
                               "missing_released": sorted(required - released)},
            "evidence_binding": {"status": "none_cited" if not cited else "supported" if selected <= supported
                                 else "partial" if selected & supported else "insufficient",
                                 "cited_count": len(cited), "supported_diagnoses": sorted(supported),
                                 "missing_diagnoses": sorted(selected - supported), **feedback},
            "reasoning": {"status": "recorded_unassessed" if submission.get("reasoning") else "not_recorded"},
        },
        "key_evidence": [{"item_id": e["id"], "observation": e["label"],
                          "cited": e["id"] in cited, "supports": e["supports"]} for e in evidence],
        "uncertainty": {"scope": "Fictional, bounded teaching model. Free-text reasoning is not automatically assessed.",
                        "cause": "The reference includes latent chronic production mechanisms. An acute volume shift may obscure low haemoglobin; the clinical cause of iron deficiency, inflammation or hyperglycaemia is not established.",
                        "interpretation": "The simulated blood and serum concentrations are illustrative, not clinically validated measures."},
        "sources": [
            {"title": "Skikne et al., iron studies in iron-deficiency and inflammatory anaemia", "url": "https://pubmed.ncbi.nlm.nih.gov/21812017/"},
            {"title": "Jimenez et al., acute hydration and plasma volume", "url": "https://pubmed.ncbi.nlm.nih.gov/10367716/"},
            {"title": "Glucose-associated diuresis, exploratory study", "url": "https://pubmed.ncbi.nlm.nih.gov/32386325/"},
        ],
    }


def respiratory_evidence_roles(item):
    """Read only visible respiratory observations; ABG describes severity."""
    body = item.get("body")
    if not isinstance(body, dict):
        return set()
    roles = set()
    if item.get("kind") == "interview":
        text = body.get("answer")
        if not isinstance(text, str):
            return roles
        if "I've had spells of wheezing and chest tightness before this illness." in text:
            roles.add("prior_episodic_wheeze")
        if any(phrase in text for phrase in ("I've had a cough", "yellowish phlegm", "felt feverish and shivery",
                                              "hurts on one side", "short of breath", "more breathless than usual")):
            roles.add("compatible_respiratory_history")
    elif item.get("kind") == "examination":
        findings = body.get("findings")
        if isinstance(findings, list):
            if "Diffuse expiratory wheeze." in findings:
                roles.add("diffuse_wheeze")
            if "Focal inspiratory crackles at the right base." in findings:
                roles.add("focal_crackles")
    elif item.get("kind") == "investigation" and item.get("label") == INVESTIGATIONS["chest_xray"]["label"]:
        findings = body.get("findings")
        if isinstance(findings, list) and "Right lower-zone air-space opacity." in findings:
            roles.add("focal_opacity")
    return roles


def grade_respiratory(play, submission):
    model = play["_private_case"]["clinical_model"]
    truth = set(diagnoses(model))
    selected = {submission["leading_diagnosis"], *submission["concurrent_diagnoses"]}
    cited = set(submission["cited_evidence_ids"])
    evidence = play["clinical"]["evidence"]
    roles = {role for item in evidence if item["id"] in cited for role in respiratory_evidence_roles(item)}
    pathways = {
        "pneumonia": [("focal air-space opacity in the written chest radiograph report", {"focal_opacity"}),
                      ("compatible respiratory history or focal crackles", {"compatible_respiratory_history", "focal_crackles"})],
        "asthma": [("reported previous episodic wheeze and chest tightness", {"prior_episodic_wheeze"}),
                   ("current diffuse expiratory wheeze on examination", {"diffuse_wheeze"})],
    }
    supported = {diagnosis for diagnosis, checks in pathways.items()
                 if all(roles & alternatives for _, alternatives in checks)}
    cited_findings, missing_findings = [], []
    for diagnosis in sorted(selected):
        if diagnosis not in pathways:
            missing_findings.append(f"{diagnosis_label(diagnosis)}: no modeled evidence pathway in this case family.")
            continue
        for description, alternatives in pathways[diagnosis]:
            target = cited_findings if roles & alternatives else missing_findings
            target.append(f"{diagnosis_label(diagnosis)}: {description}.")
    ordered = {o["test_id"] for o in play["clinical"]["orders"].values()}
    released = {o["test_id"] for o in play["clinical"]["orders"].values() if o["status"] == "released"}
    required = {"abg", "chest_xray"} | ({"cbc", "crp"} if model["infection"] else set())
    status = "correct" if selected == truth else "partial" if selected & truth else "incorrect"
    explanations = []
    if model["infection"]:
        explanations.append("The infectious impairment component contributes to the modeled ventilation/perfusion mismatch and inflammatory response.")
    if model["asthma"]:
        explanations.append("The obstruction component contributes to the modeled airflow limitation and gas-exchange impairment independently of ventilatory effort.")
    return {
        "rubric_version": RESPIRATORY_RUBRIC, "submitted_at_ms": submission["submitted_at_ms"],
        "reference_diagnoses": [d for d in DIAGNOSES if d in truth], "reference_explanation": explanations,
        "dimensions": {
            "diagnostic_accuracy": {"status": status, "missed": sorted(truth - selected),
                                    "outside_reference": sorted(selected - truth)},
            "differential_quality": {"status": "covers_reference" if truth <=
                (set(submission["differential"]) | set(submission["concurrent_diagnoses"])) else "partial",
                "ranked": submission["differential"]},
            "test_selection": {"status": "core_released" if required <= released else "incomplete",
                               "required": sorted(required), "ordered": sorted(ordered), "released": sorted(released),
                               "missing_released": sorted(required - released)},
            "evidence_binding": {"status": "none_cited" if not cited else "supported" if selected <= supported
                                 else "partial" if selected & supported else "insufficient",
                                 "cited_count": len(cited), "supported_diagnoses": sorted(supported),
                                 "missing_diagnoses": sorted(selected - supported),
                                 "cited_findings": cited_findings, "missing_findings": missing_findings,
                                 "interpretation": "These findings are illustrative teaching pathways, not validated diagnostic criteria. Blood gases describe the modeled respiratory disturbance, not its specific cause."},
            "reasoning": {"status": "recorded_unassessed" if submission.get("reasoning") else "not_recorded"},
        },
        "key_evidence": [{"item_id": e["id"], "observation": e["label"],
                          "cited": e["id"] in cited, "supports": e["supports"]} for e in evidence],
        "uncertainty": {"scope": "Fictional, bounded teaching model. Free-text reasoning is not automatically assessed.",
                        "cause": "The reference includes a latent obstructive asthma pattern, not definitive asthma confirmation. No organism or definitive airflow-variability test is modeled.",
                        "interpretation": "Symptoms, examination and radiograph may disagree. Gas exchange and shared pulse are illustrative approximations, not patient-specific measurements."},
        "sources": [{"title": "Mechanisms of abnormal gas exchange in pneumonia", "url": "https://pubmed.ncbi.nlm.nih.gov/1952203/"},
                    {"title": "Airway obstruction and V/Q relationships in asthma", "url": "https://pubmed.ncbi.nlm.nih.gov/8442590/"},
                    {"title": "Severinghaus, reference oxygen dissociation equation", "url": "https://pubmed.ncbi.nlm.nih.gov/35496/"}],
    }


def acid_base_evidence_roles(item):
    """Validate visible v9 panel identity, units and algebra; no hidden causes."""
    if item.get("kind") != "investigation":
        return set()
    body = item.get("body")
    if not isinstance(body, dict):
        return set()
    panel = next((name for name in ("abg", "chemistry", "beta_hydroxybutyrate", "lactate")
                  if item.get("label") == INVESTIGATIONS[name]["label"]), None)
    if panel is None:
        return set()
    specs = laboratory.specifications(panel, patient_state.ACID_BASE_MODEL)
    expected = {name: (key, unit) for key, name, unit, _ in specs}
    measurements = body.get("measurements")
    if not isinstance(measurements, list) or len(measurements) != len(expected):
        return set()
    values = {}
    seen = set()
    for measurement in measurements:
        if not isinstance(measurement, dict):
            return set()
        name, value = measurement.get("name"), measurement.get("value")
        if not isinstance(name, str) or name in seen or name not in expected:
            return set()
        key, unit = expected[name]
        if measurement.get("unit") != unit or type(value) not in (int, float):
            return set()
        try:
            if not math.isfinite(value) or value < 0:
                return set()
        except OverflowError:
            return set()
        seen.add(name)
        values[key] = value
    roles = set()
    if panel == "abg":
        ph, bicarbonate, pco2 = (values[key] for key in ("arterial_ph", "arterial_bicarbonate", "arterial_pco2"))
        if pco2 <= 0 or bicarbonate <= 0:
            return set()
        try:
            calculated_ph = 6.1 + math.log10(bicarbonate / (.03 * pco2))
        except (ValueError, OverflowError, ZeroDivisionError):
            return set()
        if not math.isfinite(calculated_ph) or abs(ph - calculated_ph) > .001:
            return set()
        if ph < 7.35 and bicarbonate <= 20:
            roles.add("metabolic_acidosis")
            if abs(pco2 - (1.5 * bicarbonate + 8)) <= 2:
                roles.add("reference_compensation")
    elif panel == "chemistry":
        ag = values["sodium"] - values["chloride"] - values["serum_total_co2"]
        if (abs(ag - values["anion_gap"]) > .051 or
                abs(values["corrected_anion_gap"] - (values["anion_gap"] + .25 * (40 - values["albumin"]))) > .051):
            return set()
        if values["glucose"] >= 11:
            roles.add("high_glucose")
        if values["anion_gap"] > 12:
            roles.add("observed_gap_elevated")
        if values["corrected_anion_gap"] > 12:
            roles.add("adjusted_gap_elevated")
    elif panel == "beta_hydroxybutyrate" and values["beta_hydroxybutyrate"] >= 3:
        roles.add("ketone_marker")
    elif panel == "lactate" and values["lactate"] >= acid_base_population.LACTATE_CONTRIBUTION_MARKER:
        roles.add("lactate_marker")
    return roles


def grade_acid_base(play, submission):
    model = play["_private_case"]["clinical_model"]
    catalog = diagnosis_catalog_for(model,play["_private_case"].get("practice_version") or False)
    truth = set(diagnoses(model))
    selected = {submission["leading_diagnosis"], *submission["concurrent_diagnoses"]}
    cited = set(submission["cited_evidence_ids"])
    evidence = play["clinical"]["evidence"]
    roles = {role for item in evidence if item["id"] in cited for role in acid_base_evidence_roles(item)}
    pathways = {
        "metabolic_acidosis_unspecified": [
            ("low pH and bicarbonate in the captured arterial blood gas", {"metabolic_acidosis"})],
        "ketotic_acidosis": [
            ("low pH and bicarbonate in the captured arterial blood gas", {"metabolic_acidosis"}),
            ("raised glucose in the modeled chemistry panel", {"high_glucose"}),
            ("raised blood beta-hydroxybutyrate", {"ketone_marker"})],
        "lactate_associated_acidosis": [
            ("low pH and bicarbonate in the captured arterial blood gas", {"metabolic_acidosis"}),
            ("blood lactate above the model's contribution marker", {"lactate_marker"})],
        "hyperglycemia": [
            ("raised glucose in the modeled chemistry panel", {"high_glucose"})],
    }
    supported = {diagnosis for diagnosis, checks in pathways.items()
                 if all(roles & alternatives for _, alternatives in checks)}
    cited_findings, missing_findings = [], []
    for diagnosis in sorted(selected):
        if diagnosis not in pathways:
            missing_findings.append(f"{catalog[diagnosis]}: no modeled evidence pathway in this case family.")
            continue
        for description, alternatives in pathways[diagnosis]:
            target = cited_findings if roles & alternatives else missing_findings
            target.append(f"{catalog[diagnosis]}: {description}.")
    ordered = {o["test_id"] for o in play["clinical"]["orders"].values()}
    released = {o["test_id"] for o in play["clinical"]["orders"].values() if o["status"] == "released"}
    required = {"abg", "chemistry", "beta_hydroxybutyrate", "lactate"}
    status = "correct" if selected == truth else "partial" if selected & truth else "incorrect"
    if ("metabolic_acidosis_unspecified" in selected and selected <= supported
            and selected <= truth | {"metabolic_acidosis_unspecified", "hyperglycemia"}
            and not truth <= supported):
        status = "appropriate_uncertainty"
    explanations = []
    if model["ketotic_acidosis"]:
        explanations.append("The modeled ketotic hyperglycaemic pathway contributes to lower bicarbonate and metabolic acidemia.")
    if model["lactate_component"]:
        explanations.append("The modeled blood lactate contribution is also observable; it may be secondary to ketosis. These results do not prove an independent lactate-producing disease.")
    explanations.append("The same bicarbonate and PaCO2 determine pH; observed anion gap depends on chloride, total CO2 and background albumin. A low observed gap does not exclude the modeled acid burden.")
    return {
        "rubric_version": ACID_BASE_RUBRIC, "submitted_at_ms": submission["submitted_at_ms"],
        "reference_diagnoses": [d for d in catalog if d in truth], "reference_explanation": explanations,
        "dimensions": {
            "diagnostic_accuracy": {"status": status, "missed": sorted(truth - selected),
                                    "outside_reference": sorted(selected - truth)},
            "differential_quality": {"status": "covers_reference" if truth <=
                (set(submission["differential"]) | set(submission["concurrent_diagnoses"])) else "partial",
                "ranked": submission["differential"]},
            "test_selection": {"status": "core_released" if required <= released else "incomplete",
                               "required": sorted(required), "ordered": sorted(ordered), "released": sorted(released),
                               "missing_released": sorted(required - released)},
            "evidence_binding": {"status": "none_cited" if not cited else "supported" if selected <= supported
                                 else "partial" if selected & supported else "insufficient",
                                 "cited_count": len(cited), "supported_diagnoses": sorted(supported),
                                 "missing_diagnoses": sorted(selected - supported),
                                 "cited_findings": cited_findings, "missing_findings": missing_findings,
                                 "interpretation": "These are model-specific marker pathways, not validated diagnostic criteria. Anion gap and compensation are not proof of cause."},
            "reasoning": {"status": "recorded_unassessed" if submission.get("reasoning") else "not_recorded"},
        },
        "key_evidence": [{"item_id": e["id"], "observation": e["label"],
                          "cited": e["id"] in cited, "supports": e["supports"]} for e in evidence],
        "uncertainty": {"scope": "Fictional, bounded teaching model. Free-text reasoning is not automatically assessed.",
                        "cause": "The underlying etiology, diabetes type, lactate source and actual volume/potassium status are not established. No treatment or clinical management is simulated.",
                        "interpretation": "Blood BHB and lactate are modeled contributors. The reference label does not distinguish an independent lactate disease from a secondary contribution."},
        "sources": [{"title": "BHB and DKA severity, prospective comparison", "url": "https://pubmed.ncbi.nlm.nih.gov/21955959/"},
                    {"title": "Lactate elevation in DKA", "url": "https://pubmed.ncbi.nlm.nih.gov/22033060/"},
                    {"title": "Anion gap and hypoalbuminemia", "url": "https://pubmed.ncbi.nlm.nih.gov/9824071/"},
                    {"title": "Anion gap and blood lactate, prospective study", "url": "https://pubmed.ncbi.nlm.nih.gov/9142581/"}],
    }


def validate_state(play, connection=None):
    model = play["_private_case"]["clinical_model"]
    practice_version = play["_private_case"].get("practice_version")
    expected_case = (make_practice_case(model["seed"], practice_version) if practice_version in PRACTICE_VERSIONS
                     else make_case(model["seed"], model["version"],
                                    replay=model["version"] in patient_state.RETIRED_MODELS))
    if expected_case != play["_private_case"]:
        raise ValueError("case version mismatch")
    if patient_state.case_capabilities(model["version"]).requires_shared_patient and "shared_patient" not in play:
        raise ValueError("missing shared patient for laboratory model")
    state_at(model, play["elapsed_ms"])
    if "shared_patient" in play:
        patient_state.validate(play)
    clinical = play["clinical"]
    evidence = clinical["evidence"]
    if len({e["id"] for e in evidence}) != len(evidence):
        raise ValueError("duplicate evidence")
    by_id = {}
    if (model["version"] in patient_state.WHOLE_BODY_MODELS
            or patient_state.stores_values(model["version"])):
        # A stored save binds its history and examinations to the events that
        # produced them; without this they were covered only by their own
        # digest, which omits the private grading annotations.
        validate_whole_body_observations(play)
    for item in evidence:
        if (item["kind"] not in ("interview", "examination", "investigation") or
            not 0 <= item["source_ms"] <= item["at_ms"] <= play["elapsed_ms"] or
            item["sha256"] != digest({k: v for k, v in item.items() if k not in ("sha256", "supports", "roles")})):
            raise ValueError("invalid evidence")
        by_id[item["id"]] = item
    for order_id, order in clinical["orders"].items():
        if (order_id != order["order_id"] or order["test_id"] not in investigations_for(model) or
            order["status"] not in ("ordered", "processing", "released", "closed_at_submission", "unavailable", "cancelled") or
            order["ordered_at_ms"] > play["elapsed_ms"] or order["release_at_ms"] < order["capture_at_ms"]):
            raise ValueError("invalid clinical order")
        if "shared_patient" in play:
            ordered, now = order["ordered_at_ms"], play["elapsed_ms"]
            if (type(ordered) is not int or ordered < 0
                    or order["capture_at_ms"] != ordered + 300000
                    or order["release_at_ms"] != ordered + INVESTIGATIONS[order["test_id"]]["delay_ms"]
                    or (order["status"] == "ordered" and (now >= order["capture_at_ms"] or "capture" in order))
                    or (order["status"] == "processing" and not order["capture_at_ms"] <= now < order["release_at_ms"])
                    or (order["status"] == "released" and now < order["release_at_ms"])
                    or (order["status"] == "closed_at_submission" and play["status"] != "encounter_complete")):
                raise ValueError("invalid shared clinical order boundary")
        cancellations=[e for e in play["events"] if e["kind"]=="clinical_investigation_cancelled" and e["subject_id"]==order_id]
        if order["status"] == "cancelled":
            at=order.get("cancelled_at_ms")
            if (type(at) is not int or not 0<=order["ordered_at_ms"]<=at<order["capture_at_ms"] or at>play["elapsed_ms"]
                    or "capture" in order or "evidence_id" in order or len(cancellations)!=1
                    or cancellations[0]["clinical_time_ms"]!=at or cancellations[0]["payload"]!={"test_id":order["test_id"]}
                    or any(e["subject_id"]==order_id and e["kind"] in {"clinical_capture","clinical_release"} for e in play["schedule"])
                    or any(e["subject_id"]==order_id and e["kind"] in {"clinical_investigation_captured","clinical_investigation_released","clinical_investigation_unavailable"} for e in play["events"])):
                raise ValueError("invalid clinical cancellation")
            continue
        if "cancelled_at_ms" in order or cancellations:
            raise ValueError("unexpected clinical cancellation record")
        if order["status"] == "unavailable":
            failures = [e for e in play["events"] if e["kind"] == "clinical_investigation_unavailable"
                        and e["subject_id"] == order_id]
            if (model["version"] not in patient_state.SIGNAL_MODELS or order["test_id"] != "ecg"
                    or "capture" in order or play["elapsed_ms"] < order["capture_at_ms"]
                    or len(failures) != 1 or failures[0]["clinical_time_ms"] != order["capture_at_ms"]
                    or failures[0]["payload"] != {"test_id": "ecg", "reason": "signal_provider_unavailable"}):
                raise ValueError("invalid unavailable ECG")
            continue
        acquisition = None
        if "shared_patient" not in play and "acquisition" in order.get("capture", {}):
            raise ValueError("missing shared patient for CBC acquisition")
        if (model["version"] in patient_state.SIGNAL_MODELS and order["test_id"] == "ecg"
                and "capture" in order):
            clinical_ecg.validate_capture(play, order_id, order, connection)
            acquisition = laboratory.public_acquisition(order["capture"]["acquisition"])
            captured = order["capture"]["acquisition"]
            events = [event for event in play["events"] if event["kind"] == "clinical_investigation_captured"
                      and event["subject_id"] == order_id]
            if (len(events) != 1 or events[0]["clinical_time_ms"] != order["capture_at_ms"]
                    or events[0]["payload"] != {"test_id": "ecg", "sha256": captured["sha256"],
                                                "acquisition_id": captured["acquisition_id"]}):
                raise ValueError("invalid ECG capture event")
        elif ("shared_patient" in play and laboratory.managed(order["test_id"], model["version"])
                and "capture" in order):
            acquisition = laboratory.validate_capture(play, order_id, order)
            measured = (order["capture"]["body"] if laboratory.measurement_protocol(
                play["_private_case"], order["test_id"]) is not None else None)
            _, expected_supports = report(model, order["capture_at_ms"], order["test_id"], measured_body=measured)
            if order["capture"]["supports"] != expected_supports:
                raise ValueError("invalid laboratory assessment binding")
            captured = order["capture"]["acquisition"]
            events = [event for event in play["events"] if event["kind"] == "clinical_investigation_captured"
                      and event["subject_id"] == order_id]
            if (len(events) != 1 or events[0]["clinical_time_ms"] != order["capture_at_ms"]
                    or events[0]["payload"] != {"test_id": order["test_id"], "sha256": captured["sha256"],
                                                "acquisition_id": captured["acquisition_id"]}):
                raise ValueError("invalid laboratory capture event")
        elif (order["test_id"] in patient_state.case_capabilities(model["version"]).written_reports
              and "capture" in order):
            expected_body,expected_supports=report(model,order["capture_at_ms"],order["test_id"])
            events=[event for event in play["events"] if event["kind"]=="clinical_investigation_captured"
                    and event["subject_id"]==order_id]
            if (order["capture"]!={"body":expected_body,"supports":expected_supports}
                    or len(events)!=1 or events[0]["clinical_time_ms"]!=order["capture_at_ms"]
                    or events[0]["payload"]!={"test_id":order["test_id"],"sha256":digest(expected_body)}):
                raise ValueError("invalid renal written capture" if model["version"]==patient_state.RENAL_MODEL
                                 else "invalid cardiorenal written capture" if model["version"]==patient_state.CARDIORENAL_MODEL
                                 else "invalid cardiac written capture")
        elif ("shared_patient" in play and laboratory.managed(order["test_id"], model["version"])
              and order["status"] in {"processing", "released"}):
            raise ValueError("missing laboratory acquisition")
        elif (model["version"] in patient_state.SIGNAL_MODELS and order["test_id"] == "ecg"
              and order["status"] in {"processing", "released"}):
            raise ValueError("missing ECG acquisition")
        if order["status"] == "released":
            item = by_id.get(order.get("evidence_id"))
            expected_body = (clinical_ecg.released_body(order["capture"], order["release_at_ms"])
                             if model["version"] in patient_state.SIGNAL_MODELS and order["test_id"] == "ecg"
                             else order["capture"]["body"])
            if (not item or item["kind"] != "investigation" or item["at_ms"] != order["release_at_ms"] or
                item["source_ms"] != order["capture_at_ms"] or item["body"] != expected_body):
                raise ValueError("invalid released clinical order")
            expected_roles = ([] if order["test_id"] == "ecg" else
                              laboratory.evidence_roles(item["body"], model["sex"], order["test_id"], model_version=model["version"])) if acquisition else []
            if acquisition is not None and (
                    item.get("acquisition") != acquisition
                    or item["supports"] != order["capture"]["supports"]
                    or item["roles"] != expected_roles):
                raise ValueError("invalid released laboratory evidence binding")
            if (order["test_id"] in patient_state.case_capabilities(model["version"]).written_reports
                    and (item["supports"]!=order["capture"]["supports"]
                         or item["roles"]!=investigation_roles(order["test_id"],order["capture"]["supports"]))):
                raise ValueError("invalid released renal written evidence binding" if model["version"]==patient_state.RENAL_MODEL
                                 else "invalid released cardiorenal written evidence binding" if model["version"]==patient_state.CARDIORENAL_MODEL
                                 else "invalid released cardiac written evidence binding")
        elif order["status"] == "processing" and "capture" not in order:
            raise ValueError("missing clinical capture")
    if play["submission"] is not None:
        sub = play["submission"]
        if (sub["evidence_snapshot"] != [public_evidence(e) for e in evidence
                if e["at_ms"] <= sub["evidence_cutoff_ms"]] or
            not set(sub["cited_evidence_ids"]).issubset(by_id) or play["debrief"] != grade(play, sub)):
            raise ValueError("invalid clinical submission")

def validate_whole_body_observations(play):
    """Check released history and examinations against the save.

    A case that stores its patient's values keeps its recorded history and
    examinations too: they are verified through their own hashes and bindings,
    not rebuilt from today's model. Rebuilding them made a recorded
    examination, and every answer the patient had given, depend on no vital
    sign or symptom ever changing again: one corrected heart rate turned a
    saved encounter into `restore_blocked`. What a stored save still has to
    show is that each item hashes to what the authority recorded at the time,
    that it is bound to the event or dialogue turn that produced it, and that
    its grading roles are ones its own findings allow.

    An observation recorded before the authority wrote that annotation digest
    is still checked the old way, against the model, so an encounter saved
    earlier opens exactly as it did before.
    """
    model = play["_private_case"]["clinical_model"]
    events = play["events"]
    turns = {turn.get("evidence_id"): turn for turn in play["dialogue_history"]}
    stored = patient_state.stores_values(model["version"])
    snapshots = {}
    for item in play["clinical"]["evidence"]:
        if item["kind"] not in ("interview", "examination"):
            continue
        time_ms = item["source_ms"]
        if stored and _validate_stored_observation(play, item, events, turns, time_ms):
            continue
        if time_ms not in snapshots:
            snapshots[time_ms] = patient_state.snapshot(
                model, play["playthrough_id"], play["case_version_id"], time_ms, 0)
        patient = snapshots[time_ms]
        if item["kind"] == "examination":
            matching = [e for e in events if e["kind"] == "clinical_examination_recorded"
                        and e["subject_id"] == item["id"]]
            if len(matching) != 1:
                raise ValueError("invalid whole-body examination event")
            exam_id = matching[0]["payload"]["exam_id"]
            body, supports = exam(model, time_ms, exam_id, patient)
            if (item["label"] != EXAMS[exam_id] or item["body"] != body
                    or item["supports"] != supports or item["roles"] != examination_roles(exam_id, supports)
                    or matching[0]["payload"]["sha256"] != item["sha256"]
                    or matching[0]["clinical_time_ms"] != time_ms):
                raise ValueError("invalid whole-body examination binding")
        else:
            turn = turns.get(item["id"])
            if not turn or turn["at_ms"] != time_ms:
                raise ValueError("invalid whole-body interview binding")
            topics = item["body"].get("topics", turn["fact_refs"] or ["unknown"])
            refs, text, supports, roles = answer_many(model, turn["question"], topics, patient)
            if (refs != turn["fact_refs"] or text != turn["answer"] or item["body"]["answer"] != text
                    or item["body"]["question"] != turn["question"] or item["supports"] != supports
                    or item["roles"] != roles):
                raise ValueError("invalid whole-body interview binding")


def _validate_stored_observation(play, item, events, turns, time_ms):
    """Verify one recorded observation without consulting the model.

    Returns True when the item was verified here, and False when it predates
    the annotation digest and must fall back to the model.

    The public content of an item is covered by its own digest, which the
    caller recomputes, and by the digest the authority wrote into the event
    that produced it. `supports` and `roles` are the private grading
    annotations and sit outside that digest, as they do for every other case
    version, so they are checked for internal consistency: an examination's
    roles must be exactly the ones its findings give, and an interview's must
    be ones its own recorded topics allow.
    """
    if item["kind"] == "examination":
        matching = [e for e in events if e["kind"] == "clinical_examination_recorded"
                    and e["subject_id"] == item["id"]]
        if len(matching) != 1:
            raise ValueError("invalid whole-body examination event")
        payload = matching[0]["payload"]
        exam_id = payload["exam_id"]
        if (item["label"] != EXAMS[exam_id] or payload["sha256"] != item["sha256"]
                or matching[0]["clinical_time_ms"] != time_ms
                or not isinstance(item["body"], dict) or "findings" not in item["body"]
                or item["roles"] != examination_roles(exam_id, item["supports"])):
            raise ValueError("invalid whole-body examination binding")
        if "annotations_sha256" not in payload:
            return False
        if payload["annotations_sha256"] != annotations_digest(item):
            raise ValueError("invalid whole-body examination binding")
        return True
    turn = turns.get(item["id"])
    if not turn or turn["at_ms"] != time_ms:
        raise ValueError("invalid whole-body interview binding")
    topics = item["body"].get("topics", turn["fact_refs"] or ["unknown"])
    allowed = {role for topic in topics for role in interview_roles(topic, item["supports"])}
    if (item["body"]["question"] != turn["question"] or item["body"]["answer"] != turn["answer"]
            or turn["fact_refs"] != [topic for topic in topics if topic in turn["fact_refs"]]
            or not set(item["roles"]) <= allowed):
        raise ValueError("invalid whole-body interview binding")
    if "annotations_sha256" not in turn:
        return False
    if turn["annotations_sha256"] != annotations_digest(item):
        raise ValueError("invalid whole-body interview binding")
    return True


def interview_roles(topic, supports):
    roles = ["respiratory_history"] if "pneumonia" in supports and topic in (
        "cough", "sputum", "fever", "chest_pain", "breath", "onset", "presenting") else []
    if "anemia_of_inflammation" in supports and topic == "history":
        roles.append("chronic_inflammatory_history")
    if "volume_depletion" in supports and topic in ("urination", "fluid_intake", "presenting"):
        roles.append("volume_history")
    return roles

def examination_roles(exam_id, supports):
    if exam_id == "general" and "volume_depletion" in supports:
        return ["dry_mucosa"]
    return (["focal_chest_signs"] if exam_id == "respiratory" and "pneumonia" in supports else
            ["febrile_respiratory"] if exam_id == "general" and "pneumonia" in supports else [])

def investigation_roles(test_id, supports):
    roles = []
    if "pneumonia" in supports and test_id == "chest_xray":
        roles.append("focal_opacity")
    if "iron_deficiency_anemia" in supports:
        if test_id == "cbc":
            roles.append("low_haemoglobin")
        elif test_id == "ferritin":
            roles.append("low_iron_stores")
    return roles
