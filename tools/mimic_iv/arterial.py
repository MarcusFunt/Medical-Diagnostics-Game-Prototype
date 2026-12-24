"""Strict same-specimen arterial blood-gas coverage audit.

Aggregate-only output for the public-demo importer. This is a data-quality
tool, not a way to infer an untreated respiratory diagnosis, oxygen support,
or fit clinical cases. Test with synthetic fixtures; do not export patient rows.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from contextlib import closing
from datetime import datetime, timedelta
import math
import re
from statistics import median

from .importer import SCHEMA_VERSION, open_readonly

SCHEMA = "mimic-arterial-panel-audit/1"
ITEMS = {
    52033: "Specimen Type", 50820: "pH", 50818: "pCO2", 50821: "pO2",
    50803: "Calculated Bicarbonate, Whole Blood", 50816: "Oxygen",
    50815: "O2 Flow", 50812: "Intubated",
}
TYPE_ID = 52033
REQUIRED = {"ph": (50820, "units"), "pco2": (50818, "mm Hg"), "po2": (50821, "mm Hg")}
OPTIONAL = {"bicarbonate": (50803, "mEq/L"), "oxygen_percent": (50816, "%"), "flow": (50815, "L/min")}
INTUBATION_ID = 50812
TIME_PATTERN = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}[ T][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]{1,6})?$")
CODE_PATTERN = re.compile(r"^[A-Z0-9]{1,7}(?:\.[A-Z0-9]{1,4})?$")


def _prefixes(prefixes, hours):
    if (type(hours) is not int or not 1 <= hours <= 168 or not isinstance(prefixes, (list, tuple))
            or not 1 <= len(prefixes) <= 32):
        raise ValueError("Invalid arterial cohort parameters")
    result = set()
    for entry in prefixes:
        if not isinstance(entry, (list, tuple)) or len(entry) != 2:
            raise ValueError("Invalid arterial cohort prefix")
        version, code = entry
        if type(version) is not int or version not in (9, 10) or not isinstance(code, str):
            raise ValueError("Invalid arterial cohort prefix")
        if not code.isascii():
            raise ValueError("Invalid arterial cohort prefix")
        code = code.strip().upper()
        if not CODE_PATTERN.fullmatch(code) or len(code.replace(".", "")) > 7:
            raise ValueError("Invalid arterial cohort prefix")
        result.add((version, code.replace(".", "")))
    return sorted(result)


def _time(value):
    if not isinstance(value, str) or not TIME_PATTERN.fullmatch(value):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _numeric(row, key, unit):
    # row: chart time, text, numeric, source unit.
    value = row[2]
    if row[3] != unit or type(value) not in (int, float):
        return None
    try:
        if not math.isfinite(value):
            return None
    except OverflowError:
        return None
    if key == "ph":
        valid = 0 < value <= 14
    elif key in ("pco2", "po2"):
        valid = 0 < value <= 10000
    elif key == "oxygen_percent":
        valid = 0 < value <= 100
    else:
        valid = 0 <= value <= 1000
    return value if valid else None


def _panel(events):
    """Return one complete validated specimen or one mutually exclusive rejection."""
    types = events.get(TYPE_ID, [])
    if not types:
        return None, "missing_specimen_type"
    if len(types) != 1:
        return None, "ambiguous_specimen_type"
    if types[0][1] != "ART.":
        return None, "nonarterial_specimen"
    required_rows = {key: events.get(item, []) for key, (item, _) in REQUIRED.items()}
    if any(not rows for rows in required_rows.values()):
        return None, "missing_required_item"
    if any(len(rows) != 1 for rows in required_rows.values()):
        return None, "duplicate_required_item"
    timestamp = types[0][0]
    if any(rows[0][0] != timestamp for rows in required_rows.values()):
        return None, "mismatched_required_time"
    values = {key: _numeric(required_rows[key][0], key, unit) for key, (_, unit) in REQUIRED.items()}
    if any(value is None for value in values.values()):
        return None, "invalid_required_value_or_unit"
    quality = {}
    def matched_optional(item):
        rows = events.get(item, [])
        if not rows:
            return None, "missing"
        if len(rows) != 1:
            return None, "duplicate"
        if rows[0][0] != timestamp:
            return None, "mismatched_time"
        return rows[0], "valid"

    for key, (item, unit) in OPTIONAL.items():
        row, reason = matched_optional(item)
        value = _numeric(row, key, unit) if row is not None else None
        values[key] = value
        quality[key] = "invalid_value_or_unit" if row is not None and value is None else reason
    row, reason = matched_optional(INTUBATION_ID)
    # Presence is not an assertion about whether the patient was intubated.
    present = row is not None and isinstance(row[1], str) and bool(row[1].strip())
    values["intubation_field_present"] = present
    quality["intubation_field"] = "invalid_text" if row is not None and not present else reason
    values["optional_quality"] = quality
    return (timestamp, values), None


def _summary(values, unit):
    count = len(values)
    observed = [value for value in values if value is not None]
    # Avoid exposing single-record values in small groups.
    summary = {"min": min(observed), "median": median(observed), "max": max(observed)} if len(observed) >= 3 else None
    return {"unit": unit, "n": len(observed), "missing": count - len(observed),
            "summary": summary, "minimum_summary_count": 3}


def arterial_panel_audit(path, prefixes, *, hours=24):
    """Audit the earliest unambiguous complete arterial triple per linked admission.

    Required measurements have exact source units, explicit arterial specimen
    type, matching admission/subject/specimen and identical chart timestamp.
    Optional context never fills a missing value. Tied first complete samples
    are ambiguous and excluded rather than chosen by an arbitrary ID.
    Returns aggregate counts and summaries only; uses read-only SQLite access.
    """
    prefixes = _prefixes(prefixes, hours)
    predicate = " OR ".join("(d.icd_version=? AND UPPER(REPLACE(d.icd_code,'.','')) LIKE ?)" for _ in prefixes)
    parameters = [value for version, prefix in prefixes for value in (version, prefix + "%")]
    cohort_cte = ("WITH selected AS (SELECT DISTINCT a.subject_id,a.hadm_id,a.admittime "
                  "FROM diagnoses d JOIN admissions a ON a.hadm_id=d.hadm_id AND a.subject_id=d.subject_id "
                  "WHERE " + predicate + ") ")
    excluded = Counter()
    rejected = Counter()
    groups = defaultdict(lambda: defaultdict(list))
    with closing(open_readonly(path)) as db:
        # One consistent SQLite read snapshot, including metadata and cohort.
        db.execute("BEGIN")
        metadata = dict(db.execute("SELECT key,value FROM metadata"))
        if metadata.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("Unsupported importer schema")
        marks = ",".join("?" for _ in ITEMS)
        dictionary = {row[0]: tuple(row[1:]) for row in db.execute(
            f"SELECT itemid,label,fluid,category FROM lab_items WHERE itemid IN ({marks})", tuple(ITEMS))}
        if dictionary != {key: (label, "Blood", "Blood Gas") for key, label in ITEMS.items()}:
            raise ValueError("Incompatible blood-gas source item dictionary")
        source_files = [{"path": p, "sha256": h, "rows": n} for p,h,n in db.execute(
            """SELECT path,sha256,row_count FROM source_files
            WHERE path IN ('hosp/admissions.csv.gz','hosp/diagnoses_icd.csv.gz',
                           'hosp/d_labitems.csv.gz','hosp/labevents.csv.gz') ORDER BY path""")]
        admissions = {hadm: (subject, _time(admitted)) for subject, hadm, admitted in db.execute(
            cohort_cte + "SELECT subject_id,hadm_id,admittime FROM selected", parameters)}
        for hadm, expected_subject, specimen, item, charttime, text, numeric, unit, subject in db.execute(
            cohort_cte + f"""SELECT s.hadm_id,s.subject_id,l.specimen_id,l.itemid,l.charttime,l.value,l.valuenum,l.valueuom,l.subject_id
            FROM selected s JOIN lab_events l ON l.hadm_id=s.hadm_id WHERE l.itemid IN ({marks})""",
            parameters + list(ITEMS)):
            if subject != expected_subject:
                excluded["wrong_subject"] += 1
                continue
            if type(specimen) is not int or specimen <= 0:
                excluded["missing_specimen_id"] += 1
                continue
            admitted = admissions[hadm][1]
            timestamp = _time(charttime)
            if admitted is None:
                excluded["invalid_admission_time"] += 1
                continue
            if timestamp is None:
                excluded["invalid_event_time"] += 1
                continue
            if not timedelta(0) <= timestamp - admitted <= timedelta(hours=hours):
                excluded["outside_window"] += 1
                continue
            groups[(hadm, specimen)][item].append((timestamp, text, numeric, unit))

    by_admission = defaultdict(list)
    for (hadm, _), events in groups.items():
        panel, reason = _panel(events)
        if reason is not None:
            rejected[reason] += 1
        else:
            by_admission[hadm].append(panel)
    selected = []
    eligible_subjects = set()
    ambiguous_first = 0
    for hadm, panels in by_admission.items():
        first_time = min(timestamp for timestamp, _ in panels)
        earliest = [values for timestamp, values in panels if timestamp == first_time]
        if len(earliest) != 1:
            ambiguous_first += 1
            continue
        selected.append(earliest[0])
        eligible_subjects.add(admissions[hadm][0])
    count = len(selected)
    measurements = {key: _summary([record[key] for record in selected], unit)
                    for key, (_, unit) in {**REQUIRED, **OPTIONAL}.items()}
    oxygen = [record["oxygen_percent"] for record in selected if record["oxygen_percent"] is not None]
    flow = [record["flow"] for record in selected if record["flow"] is not None]
    return {
        "schema": SCHEMA,
        "source": {key: metadata[key] for key in ("dataset", "dataset_version", "doi", "license", "source_url",
                                                   "time_basis", "schema_version") if key in metadata},
        "source_files": source_files,
        "cohort": {"icd_prefixes": [{"version": v, "prefix": p} for v,p in prefixes], "hours_after_admission": hours},
        "counts": {"coded_admissions": len(admissions), "coded_subjects": len({v[0] for v in admissions.values()}),
                   "invalid_admission_times": sum(v[1] is None for v in admissions.values()),
                   "eligible_admissions": count, "eligible_subjects": len(eligible_subjects),
                   "missing_complete_admissions": len(admissions) - count,
                   "ambiguous_first_admissions": ambiguous_first, "candidate_specimens": len(groups),
                   "complete_specimens": sum(map(len, by_admission.values())),
                   "rejected_specimens": dict(sorted(rejected.items())),
                   "excluded_events": dict(sorted(excluded.items()))},
        "measurements": measurements,
        "numeric_guardrails": {"ph": "(0,14]", "pco2_po2_mmHg": "(0,10000]",
                               "oxygen_percent": "(0,100]", "bicarbonate_mEq_L_and_flow_L_min": "[0,1000]"},
        "optional_context_quality": {key: dict(sorted(Counter(record["optional_quality"][key]
                                     for record in selected).items())) for key in (*OPTIONAL, "intubation_field")},
        "oxygen_context": {"oxygen_percent_known": len(oxygen), "oxygen_percent_unknown": count - len(oxygen),
                           "oxygen_percent_at_21": sum(value == 21 for value in oxygen),
                           "oxygen_percent_above_21": sum(value > 21 for value in oxygen),
                           "oxygen_percent_below_21": sum(value < 21 for value in oxygen),
                           "flow_known": len(flow), "flow_unknown": count - len(flow),
                           "positive_flow": sum(value > 0 for value in flow),
                           "intubation_field_present": sum(record["intubation_field_present"] for record in selected),
                           "room_air_not_verified": True},
        "limitations": [
            "Coded admissions may not establish an active or causal condition; repeat admissions are not independent patients.",
            "Only explicit arterial complete triples with matching chart times and units are used, so selection is not representative.",
            "Samples may follow treatment. A missing oxygen or intubation field is unknown; 21 percent does not independently verify room air.",
            "Optional data are matched to the same specimen and time; duplicates, invalid units or missing values stay unknown.",
            "Broad numeric guards reject impossible or extreme corrupt values; they are data sanity bounds, not clinical thresholds.",
            "Values with fewer than three observations have no numerical summary. No record-level output or clinically calibrated estimates.",
        ],
    }
