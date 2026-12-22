"""Conservative, source-specific test mappings. Changes require a catalog version bump."""
from dataclasses import dataclass
from functools import lru_cache

CATALOG_VERSION = "1"


@dataclass(frozen=True)
class Test:
    id: str
    unit: str
    bounds: tuple[float, float] | None = None


# Bounds are broad data-quality screens, never reference intervals or diagnoses.
TESTS = {
    t.id: t for t in (
        Test("lab.sodium", "mmol/L"), Test("lab.potassium", "mmol/L"),
        Test("lab.chloride", "mmol/L"), Test("lab.glucose", "mg/dL"),
        Test("lab.glucose_poc", "mg/dL"), Test("lab.creatinine", "mg/dL"),
        Test("lab.bun", "mg/dL"), Test("lab.hemoglobin", "g/dL"),
        Test("lab.hematocrit", "%"), Test("lab.wbc", "10^9/L"),
        Test("lab.platelets", "10^9/L"), Test("lab.albumin", "g/dL"),
        Test("lab.total_protein", "g/dL"), Test("lab.total_bilirubin", "mg/dL"),
        Test("lab.ast", "U/L"), Test("lab.alt", "U/L"),
        Test("lab.crp", "mg/L"), Test("lab.lactate", "mmol/L"),
        Test("lab.bicarbonate", "mmol/L"), Test("lab.blood_gas_bicarbonate", "mmol/L"),
        Test("lab.blood_gas_ph", "1"), Test("lab.pao2", "mmHg"),
        Test("lab.paco2", "mmHg"), Test("lab.arterial_o2_saturation", "%"),
        Test("lab.inr", "1"), Test("lab.aptt", "s"), Test("lab.ptt_seconds", "s"),
        Test("lab.pt_seconds", "s"),
        Test("lab.rbc", "10^12/L"), Test("lab.mcv", "fL"),
        Test("lab.mch", "pg"), Test("lab.mchc", "g/dL"),
        Test("lab.rdw_cv", "%"), Test("lab.mpv", "fL"),
        Test("lab.calcium_total", "mg/dL"), Test("lab.calcium_ionized", "mmol/L"),
        Test("lab.magnesium", "mg/dL"), Test("lab.anion_gap", "mmol/L"),
        Test("lab.alkaline_phosphatase", "U/L"), Test("lab.gfr_indexed", "mL/min/1.73m2"),
        Test("lab.creatinine_clearance", "mL/min"), Test("lab.pt_percent", "%"),
        Test("lab.fibrinogen", "mg/dL"), Test("lab.arterial_base_excess", "mmol/L"),
        Test("lab.esr", "mm/h"), Test("lab.ammonia", "mcg/dL"),
        Test("vital.heart_rate", "1/min", (0, 350)),
        Test("vital.respiratory_rate", "1/min", (0, 100)),
        Test("vital.spo2", "%", (0, 100)),
        Test("vital.temperature", "Cel", (20, 45)),
        Test("vital.arterial_systolic", "mmHg", (0, 350)),
        Test("vital.arterial_diastolic", "mmHg", (0, 250)),
        Test("vital.arterial_mean", "mmHg", (0, 300)),
        Test("vital.cuff_systolic", "mmHg", (0, 350)),
        Test("vital.cuff_diastolic", "mmHg", (0, 250)),
        Test("vital.cuff_mean", "mmHg", (0, 300)),
        Test("vital.etco2", "mmHg", (0, 150)),
    )
}


def label_key(value):
    return " ".join((value or "").strip().casefold().split())


# eICU lab names are hospital-specific. Do not match by substring.
EICU_LABS = {
    label_key(name): test for test, names in {
        "lab.sodium": ("sodium",), "lab.potassium": ("potassium",),
        "lab.chloride": ("chloride",), "lab.glucose": ("glucose",),
        "lab.glucose_poc": ("bedside glucose",), "lab.creatinine": ("creatinine",),
        "lab.bun": ("BUN",), "lab.hemoglobin": ("Hgb",),
        "lab.hematocrit": ("Hct",), "lab.wbc": ("WBC x 1000",),
        "lab.platelets": ("platelets x 1000",), "lab.albumin": ("albumin",),
        "lab.total_protein": ("total protein",), "lab.total_bilirubin": ("total bilirubin",),
        "lab.ast": ("AST (SGOT)",), "lab.alt": ("ALT (SGPT)",),
        "lab.crp": ("C-reactive protein",), "lab.lactate": ("lactate",),
        "lab.bicarbonate": ("bicarbonate",), "lab.inr": ("PT - INR",),
        "lab.ptt_seconds": ("PTT",), "lab.pt_seconds": ("PT",),
        "lab.rbc": ("RBC",), "lab.mcv": ("MCV",), "lab.mch": ("MCH",),
        "lab.mchc": ("MCHC",), "lab.rdw_cv": ("RDW",), "lab.mpv": ("MPV",),
        "lab.calcium_total": ("calcium",), "lab.magnesium": ("magnesium",),
        "lab.anion_gap": ("anion gap",), "lab.alkaline_phosphatase": ("alkaline phos.",),
    }.items() for name in names
}
# These names are only mapped in the eICU arterial blood gas lab category (7).
EICU_ABG = {
    "ph": "lab.blood_gas_ph", "pao2": "lab.pao2", "paco2": "lab.paco2",
    "hco3": "lab.blood_gas_bicarbonate", "o2 sat (%)": "lab.arterial_o2_saturation",
}
EICU_PERIODIC = {
    "heartrate": ("vital.heart_rate", "1/min"),
    "respiration": ("vital.respiratory_rate", "1/min"),
    # eICU documents SaO2 here as pulse oximetry.
    "sao2": ("vital.spo2", "%"), "temperature": ("vital.temperature", "Cel"),
    "systemicsystolic": ("vital.arterial_systolic", "mmHg"),
    "systemicdiastolic": ("vital.arterial_diastolic", "mmHg"),
    "systemicmean": ("vital.arterial_mean", "mmHg"),
    "etco2": ("vital.etco2", "mmHg"),
}
EICU_APERIODIC = {
    "noninvasivesystolic": ("vital.cuff_systolic", "mmHg"),
    "noninvasivediastolic": ("vital.cuff_diastolic", "mmHg"),
    "noninvasivemean": ("vital.cuff_mean", "mmHg"),
}

# VitalDB lab units come from the published parameter list, not the /labs CSV.
# https://vitaldb.net/dataset/?query=overview
VITALDB_LABS = {
    "na": ("lab.sodium", "mmol/L"), "k": ("lab.potassium", "mmol/L"),
    "cl": ("lab.chloride", "mmol/L"), "gluc": ("lab.glucose", "mg/dL"),
    "cr": ("lab.creatinine", "mg/dL"), "bun": ("lab.bun", "mg/dL"),
    "hb": ("lab.hemoglobin", "g/dL"), "hct": ("lab.hematocrit", "%"),
    "wbc": ("lab.wbc", "10^9/L"), "plt": ("lab.platelets", "10^9/L"),
    "alb": ("lab.albumin", "g/dL"), "tprot": ("lab.total_protein", "g/dL"),
    "tbil": ("lab.total_bilirubin", "mg/dL"), "ast": ("lab.ast", "U/L"),
    "alt": ("lab.alt", "U/L"), "crp": ("lab.crp", "mg/dL"),
    "lac": ("lab.lactate", "mmol/L"), "ptinr": ("lab.inr", "1"),
    "ptsec": ("lab.pt_seconds", "s"), "aptt": ("lab.aptt", "s"),
    "ph": ("lab.blood_gas_ph", "1"), "hco3": ("lab.blood_gas_bicarbonate", "mmol/L"),
    "po2": ("lab.pao2", "mmHg"), "pco2": ("lab.paco2", "mmHg"),
    "sao2": ("lab.arterial_o2_saturation", "%"),
    "gfr": ("lab.gfr_indexed", "mL/min/1.73m2"),
    "ccr": ("lab.creatinine_clearance", "mL/min"),
    "ica": ("lab.calcium_ionized", "mmol/L"), "pt%": ("lab.pt_percent", "%"),
    "fib": ("lab.fibrinogen", "mg/dL"), "be": ("lab.arterial_base_excess", "mmol/L"),
    "esr": ("lab.esr", "mm/hr"), "ammo": ("lab.ammonia", "mcg/dL"),
}
VITALDB_TRACKS = {
    "Solar8000/HR": ("vital.heart_rate", "1/min"),
    "Solar8000/PLETH_SPO2": ("vital.spo2", "%"),
    "Solar8000/ART_SBP": ("vital.arterial_systolic", "mmHg"),
    "Solar8000/ART_DBP": ("vital.arterial_diastolic", "mmHg"),
    "Solar8000/ART_MBP": ("vital.arterial_mean", "mmHg"),
    "Solar8000/BT": ("vital.temperature", "Cel"),
    "Solar8000/ETCO2": ("vital.etco2", "mmHg"),
}


@lru_cache(maxsize=4096)
def unit_key(unit):
    return "".join((unit or "").casefold().replace("µ", "u").replace("μ", "u")
                   .replace("×", "x").split())


# Factors and offsets are specific to the analyte. No general mass/molar conversion.
SAME = {
    "mmol/l": ("mmol/l",), "meq/l": ("meq/l",),
}
COUNT_UNITS = ("10^9/l", "k/ul", "k/mcl", "k/mm3", "k/ucmm", "10^3/ul",
               "10*3/ul", "x10^3/ul", "x1000/ul", "x1000/mcl", "1000/ul")
UNIT_RULES = {}


def units(test_ids, rules):
    for test_id in test_ids:
        UNIT_RULES[test_id] = {unit_key(u): (factor, offset)
                               for u, (factor, offset) in rules.items()}


def identity(*names):
    return {name: (1.0, 0.0) for name in names}


units(("lab.sodium", "lab.potassium", "lab.chloride", "lab.bicarbonate",
       "lab.blood_gas_bicarbonate"), identity("mmol/L", "mEq/L"))
units(("lab.glucose", "lab.glucose_poc"), {**identity("mg/dL"), "mmol/L": (18.0182, 0)})
units(("lab.creatinine",), {**identity("mg/dL"), "umol/L": (1 / 88.4, 0)})
units(("lab.bun",), {**identity("mg/dL"), "mmol/L": (2.8014, 0)})
units(("lab.hemoglobin", "lab.albumin", "lab.total_protein"),
      {**identity("g/dL", "gm/dL"), "g/L": (.1, 0)})
units(("lab.hematocrit",), {**identity("%", "%PCV"), "L/L": (100, 0)})
units(("lab.wbc", "lab.platelets"), identity(*COUNT_UNITS))
units(("lab.total_bilirubin",), {**identity("mg/dL"), "umol/L": (1 / 17.104, 0)})
units(("lab.ast", "lab.alt", "lab.alkaline_phosphatase"), identity("U/L", "IU/L", "Units/L", "unit/L"))
units(("lab.rbc",), identity("10^12/L", "M/mcL", "M/uL", "10^6/uL", "10*12/L"))
units(("lab.mcv", "lab.mpv"), identity("fL"))
units(("lab.mch",), identity("pg"))
units(("lab.mchc",), {**identity("g/dL", "gm/dL"), "g/L": (.1, 0)})
units(("lab.rdw_cv", "lab.pt_percent"), identity("%"))
units(("lab.calcium_total",), {**identity("mg/dL"), "mmol/L": (4.008, 0)})
units(("lab.calcium_ionized",), {**identity("mmol/L"), "mg/dL": (1 / 4.008, 0)})
units(("lab.magnesium",), {**identity("mg/dL"), "mmol/L": (2.4305, 0), "mEq/L": (1.21525, 0)})
units(("lab.anion_gap", "lab.arterial_base_excess"), identity("mmol/L", "mEq/L"))
units(("lab.gfr_indexed",), identity("mL/min/1.73m2", "mL/min/1.73 m2"))
units(("lab.creatinine_clearance",), identity("mL/min"))
units(("lab.fibrinogen",), {**identity("mg/dL"), "g/L": (100, 0)})
units(("lab.esr",), identity("mm/h", "mm/hr"))
units(("lab.ammonia",), identity("mcg/dL", "ug/dL"))
units(("lab.crp",), {**identity("mg/L"), "mg/dL": (10, 0)})
units(("lab.lactate",), {**identity("mmol/L"), "mg/dL": (1 / 9.008, 0)})
units(("lab.blood_gas_ph",), identity("1", "unit(s)", "units"))
units(("lab.pao2", "lab.paco2"), {**identity("mmHg", "mm(hg)"), "kPa": (7.50062, 0)})
units(("lab.arterial_o2_saturation", "vital.spo2"), identity("%", "% Sat."))
units(("lab.inr",), identity("1", "ratio", "INR"))
units(("lab.aptt", "lab.ptt_seconds", "lab.pt_seconds"), identity("s", "sec", "seconds", "second(s)"))
units(("vital.heart_rate", "vital.respiratory_rate"), identity("1/min", "/min", "bpm", "breaths/min"))
units(("vital.temperature",), {**identity("Cel", "C", "°C"), "°F": (5 / 9, -32 * 5 / 9)})
units(("vital.arterial_systolic", "vital.arterial_diastolic", "vital.arterial_mean",
       "vital.cuff_systolic", "vital.cuff_diastolic", "vital.cuff_mean", "vital.etco2"),
      {**identity("mmHg", "mm(hg)"), "kPa": (7.50062, 0)})


@lru_cache(maxsize=4096)
def eicu_lab_test(name, category):
    name = label_key(name)
    if category == "7" and name in EICU_ABG:
        return EICU_ABG[name]
    return EICU_LABS.get(name)


@lru_cache(maxsize=8192)
def unit_rule(test_id, unit):
    return UNIT_RULES.get(test_id, {}).get(unit_key(unit))
