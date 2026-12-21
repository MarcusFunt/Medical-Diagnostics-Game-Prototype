"""Import the pinned public MIMIC-IV demo into a local SQLite database.

The documented paths keep records outside version control. No patient records
are sent to external services.
Source identifiers and timestamps are preserved for linkage and auditing.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import tempfile
from contextlib import closing
from statistics import median
from urllib.request import urlopen


MANIFEST_PATH = Path(__file__).with_name("manifest.json")
SCHEMA_VERSION = "1"

# Only the listed fields are imported. Provider identifiers and free-text
# comments are intentionally omitted. Codes remain text to retain leading zeros.
SPECS = {
    "hosp/patients.csv.gz": ("patients", """
        subject_id:i gender:t anchor_age:i anchor_year:i anchor_year_group:t dod:t
    """, "PRIMARY KEY (subject_id)"),
    "hosp/admissions.csv.gz": ("admissions", """
        subject_id:i hadm_id:i admittime:t dischtime:t deathtime:t
        admission_type:t admission_location:t discharge_location:t insurance:t
        language:t marital_status:t race:t edregtime:t edouttime:t hospital_expire_flag:i
    """, "PRIMARY KEY (hadm_id)"),
    "hosp/d_icd_diagnoses.csv.gz": ("diagnosis_dictionary", """
        icd_code:t icd_version:i long_title:t
    """, "PRIMARY KEY (icd_code, icd_version)"),
    "hosp/diagnoses_icd.csv.gz": ("diagnoses", """
        subject_id:i hadm_id:i seq_num:i icd_code:t icd_version:i
    """, ""),
    "hosp/d_labitems.csv.gz": ("lab_items", """
        itemid:i label:t fluid:t category:t
    """, "PRIMARY KEY (itemid)"),
    "hosp/labevents.csv.gz": ("lab_events", """
        labevent_id:i subject_id:i hadm_id:i specimen_id:i itemid:i charttime:t
        storetime:t value:t valuenum:r valueuom:t ref_range_lower:r
        ref_range_upper:r flag:t priority:t
    """, "PRIMARY KEY (labevent_id)"),
    "hosp/microbiologyevents.csv.gz": ("microbiology_events", """
        microevent_id:i subject_id:i hadm_id:i micro_specimen_id:i chartdate:t
        charttime:t spec_itemid:i spec_type_desc:t test_seq:i storedate:t storetime:t
        test_itemid:i test_name:t org_itemid:i org_name:t isolate_num:i quantity:t
        ab_itemid:i ab_name:t dilution_text:t dilution_comparison:t dilution_value:t
        interpretation:t
    """, "PRIMARY KEY (microevent_id)"),
    "icu/icustays.csv.gz": ("icu_stays", """
        subject_id:i hadm_id:i stay_id:i first_careunit:t last_careunit:t
        intime:t outtime:t los:r
    """, "PRIMARY KEY (stay_id)"),
    "icu/d_items.csv.gz": ("chart_items", """
        itemid:i label:t abbreviation:t linksto:t category:t unitname:t param_type:t
        lownormalvalue:r highnormalvalue:r
    """, "PRIMARY KEY (itemid)"),
    "icu/chartevents.csv.gz": ("chart_events", """
        subject_id:i hadm_id:i stay_id:i charttime:t storetime:t itemid:i
        value:t valuenum:r valueuom:t warning:i
    """, "PRIMARY KEY (source_row)"),
}
SQL_TYPES = {"i": "INTEGER", "r": "REAL", "t": "TEXT"}


def load_manifest():
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    if set(manifest["files"]) != set(SPECS):
        raise ValueError("Manifest files do not match the importer schema")
    return manifest


def file_hash(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_file(path, expected):
    actual = file_hash(path)
    if actual != expected:
        raise ValueError(f"SHA-256 mismatch for {path.name}. Remove the invalid cached file.")


def fetch_demo(cache, manifest=None, progress=None):
    """Fetch only pinned public demo files, verifying before publishing each file."""
    manifest = manifest or load_manifest()
    cache = Path(cache)
    for relative, expected in manifest["files"].items():
        target = cache / relative
        if target.exists():
            verify_file(target, expected)
            if progress:
                progress(f"Verified cached {relative}")
            continue
        if progress:
            progress(f"Downloading {relative}")
        target.parent.mkdir(parents=True, exist_ok=True)
        fd, name = tempfile.mkstemp(prefix=".download-", dir=target.parent)
        temporary = Path(name)
        try:
            with os.fdopen(fd, "wb") as output, urlopen(
                manifest["base_url"] + relative, timeout=90
            ) as response:
                for chunk in iter(lambda: response.read(1024 * 1024), b""):
                    output.write(chunk)
            verify_file(temporary, expected)
            os.replace(temporary, target)
            if progress:
                progress(f"Verified {relative}")
        finally:
            temporary.unlink(missing_ok=True)
    return cache


def fields_for(spec):
    return [tuple(field.split(":")) for field in spec.split()]


def convert(value, kind):
    if value is None or value == "":
        return None
    if kind == "t":
        return value
    if kind == "i":
        return int(value)
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("non-finite numeric value")
    return number


def create_schema(connection):
    connection.executescript("""
        CREATE TABLE metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        CREATE TABLE source_files (
            path TEXT PRIMARY KEY, sha256 TEXT NOT NULL, row_count INTEGER NOT NULL
        );
    """)
    for table, spec, constraint in SPECS.values():
        columns = [f'"{name}" {SQL_TYPES[kind]}' for name, kind in fields_for(spec)]
        if table == "chart_events":
            columns.append("source_row INTEGER NOT NULL")
        if constraint:
            columns.append(constraint)
        connection.execute(f'CREATE TABLE "{table}" ({", ".join(columns)})')


def import_file(connection, path, table, spec):
    fields = fields_for(spec)
    names = [name for name, _ in fields]
    insert_names = names + (["source_row"] if table == "chart_events" else [])
    quoted = ", ".join(f'"{name}"' for name in insert_names)
    placeholders = ", ".join("?" for _ in insert_names)
    statement = f'INSERT INTO "{table}" ({quoted}) VALUES ({placeholders})'
    count = 0
    batch = []
    with gzip.open(path, "rt", encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        if reader.fieldnames is None or not set(names).issubset(reader.fieldnames):
            raise ValueError(f"Missing required columns in {path.name}")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise ValueError(f"Duplicate columns in {path.name}")
        for count, row in enumerate(reader, 1):
            if None in row or any(row[name] is None for name in names):
                raise ValueError(f"Malformed CSV row {count} in {path.name}")
            try:
                values = tuple(convert(row[name], kind) for name, kind in fields)
            except (ValueError, OverflowError) as exc:
                raise ValueError(f"Invalid value in {path.name}, row {count}") from exc
            if table == "chart_events":
                values += (count,)
            batch.append(values)
            if len(batch) >= 5000:
                connection.executemany(statement, batch)
                batch.clear()
        if batch:
            connection.executemany(statement, batch)
    if not count:
        raise ValueError(f"Empty source table: {path.name}")
    return count


def create_indexes(connection):
    connection.executescript("""
        CREATE INDEX admissions_subject ON admissions(subject_id);
        CREATE INDEX diagnoses_code ON diagnoses(icd_version, icd_code, hadm_id);
        CREATE INDEX diagnoses_admission ON diagnoses(hadm_id, subject_id);
        CREATE INDEX labs_admission_item_time ON lab_events(hadm_id, itemid, charttime);
        CREATE INDEX labs_subject ON lab_events(subject_id);
        CREATE INDEX micro_admission ON microbiology_events(hadm_id, subject_id);
        CREATE INDEX chart_stay_item_time ON chart_events(stay_id, itemid, charttime);
        CREATE INDEX chart_admission ON chart_events(hadm_id, subject_id);
        CREATE VIEW linked_lab_results AS
        SELECT l.*, i.label AS item_label, i.fluid, i.category,
               a.admittime, a.dischtime
        FROM lab_events l
        LEFT JOIN lab_items i ON i.itemid = l.itemid
        LEFT JOIN admissions a ON a.hadm_id = l.hadm_id AND a.subject_id = l.subject_id;
    """)


def build_database(source, output, *, replace=False, manifest=None, progress=None):
    """Build atomically. An existing output is preserved on failure."""
    manifest = manifest or load_manifest()
    source, output = Path(source), Path(output)
    if output.exists() and not replace:
        raise FileExistsError(f"Output already exists: {output}")
    for relative in SPECS:
        if (source / relative).resolve() == output.resolve():
            raise ValueError("Output must differ from the source files")
        verify_file(source / relative, manifest["files"][relative])
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=".mimic-build-", suffix=".sqlite3", dir=output.parent)
    os.close(fd)
    temporary = Path(name)
    try:
        with closing(sqlite3.connect(temporary)) as connection:
            create_schema(connection)
            metadata = {
                "schema_version": SCHEMA_VERSION, "dataset": manifest["dataset"],
                "dataset_version": manifest["version"], "doi": manifest["doi"],
                "source_url": manifest["base_url"], "license": manifest["license"],
                "time_basis": "MIMIC shifted source timestamps; no timezone conversion",
            }
            connection.executemany("INSERT INTO metadata VALUES (?, ?)", metadata.items())
            for relative, (table, spec, _) in SPECS.items():
                if progress:
                    progress(f"Importing {relative}")
                count = import_file(connection, source / relative, table, spec)
                connection.execute("INSERT INTO source_files VALUES (?, ?, ?)",
                                   (relative, manifest["files"][relative], count))
            if progress:
                progress("Building indexes and checking database integrity")
            create_indexes(connection)
            connection.commit()
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise ValueError("SQLite integrity check failed")
        if replace:
            os.replace(temporary, output)
        else:
            # A hard link publishes the complete file without overwriting a
            # concurrently created destination. NTFS and common Unix filesystems
            # support this operation.
            os.link(temporary, output)
        return output
    finally:
        temporary.unlink(missing_ok=True)


def open_readonly(path):
    return sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)


def report_database(path):
    with closing(open_readonly(path)) as connection:
        metadata = dict(connection.execute("SELECT key, value FROM metadata"))
        if metadata.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("Unsupported importer schema")
        files = [dict(path=p, sha256=h, rows=n) for p, h, n in connection.execute(
            "SELECT path, sha256, row_count FROM source_files ORDER BY path")]
        def scalar(sql):
            return connection.execute(sql).fetchone()[0]
        return {
            "metadata": metadata, "source_files": files,
            "patients": scalar("SELECT COUNT(*) FROM patients"),
            "admissions": scalar("SELECT COUNT(*) FROM admissions"),
            "diagnosis_rows": scalar("SELECT COUNT(*) FROM diagnoses"),
            "diagnosis_rows_with_unmatched_admission": scalar("""
                SELECT COUNT(*) FROM diagnoses d LEFT JOIN admissions a
                  ON a.hadm_id=d.hadm_id AND a.subject_id=d.subject_id
                WHERE a.hadm_id IS NULL
            """),
            "lab_events": scalar("SELECT COUNT(*) FROM lab_events"),
            "lab_events_without_item_definition": scalar("""
                SELECT COUNT(*) FROM lab_events l LEFT JOIN lab_items i ON i.itemid=l.itemid
                WHERE i.itemid IS NULL
            """),
            "lab_events_without_hadm_id": scalar(
                "SELECT COUNT(*) FROM lab_events WHERE hadm_id IS NULL"),
            "lab_events_with_unmatched_admission": scalar("""
                SELECT COUNT(*) FROM lab_events l LEFT JOIN admissions a
                  ON a.hadm_id=l.hadm_id AND a.subject_id=l.subject_id
                WHERE l.hadm_id IS NOT NULL AND a.hadm_id IS NULL
            """),
            "lab_events_without_numeric_value": scalar(
                "SELECT COUNT(*) FROM lab_events WHERE valuenum IS NULL"),
            "microbiology_events": scalar("SELECT COUNT(*) FROM microbiology_events"),
            "icu_stays": scalar("SELECT COUNT(*) FROM icu_stays"),
            "chart_events": scalar("SELECT COUNT(*) FROM chart_events"),
            "chart_events_with_unmatched_icu_stay": scalar("""
                SELECT COUNT(*) FROM chart_events c LEFT JOIN icu_stays s
                  ON s.stay_id=c.stay_id AND s.hadm_id=c.hadm_id AND s.subject_id=c.subject_id
                WHERE s.stay_id IS NULL
            """),
        }


def cohort_summary(path, code, version, itemid, hours=24):
    """Summarize the first numeric lab per coded admission in a fixed window."""
    code = code.upper().replace(".", "").strip()
    if version not in (9, 10) or not code or itemid <= 0 or not 1 <= hours <= 8760:
        raise ValueError("Invalid cohort parameters")
    cohort = """
        FROM admissions a WHERE EXISTS (
            SELECT 1 FROM diagnoses d WHERE d.hadm_id=a.hadm_id
              AND d.subject_id=a.subject_id AND d.icd_version=?
              AND UPPER(REPLACE(d.icd_code, '.', ''))=?
        )
    """
    with closing(open_readonly(path)) as connection:
        metadata = dict(connection.execute("SELECT key, value FROM metadata"))
        if metadata.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("Unsupported importer schema")
        total = connection.execute("SELECT COUNT(*) " + cohort, (version, code)).fetchone()[0]
        item = connection.execute("SELECT label FROM lab_items WHERE itemid=?", (itemid,)).fetchone()
        if item is None:
            raise ValueError("Unknown laboratory item")
        rows = connection.execute("""
            WITH cohort AS (SELECT a.hadm_id, a.subject_id, a.admittime
        """ + cohort + """), ranked AS (
                SELECT l.valuenum, l.valueuom,
                    ROW_NUMBER() OVER (PARTITION BY a.hadm_id
                        ORDER BY julianday(l.charttime), l.labevent_id) AS rank
                FROM cohort a JOIN lab_events l
                  ON l.hadm_id=a.hadm_id AND l.subject_id=a.subject_id
                WHERE l.itemid=? AND l.valuenum IS NOT NULL
                  AND julianday(l.charttime) >= julianday(a.admittime)
                  AND julianday(l.charttime) < julianday(a.admittime) + (? / 24.0)
            ) SELECT valuenum, valueuom FROM ranked WHERE rank=1
        """, (version, code, itemid, hours)).fetchall()
    groups = {}
    for value, unit in rows:
        groups.setdefault(unit, []).append(value)
    def percentile(values, p):
        ordered = sorted(values)
        position = (len(ordered) - 1) * p
        low = int(position)
        return ordered[low] + (ordered[math.ceil(position)] - ordered[low]) * (position - low)
    return {
        "icd_code": code, "icd_version": version, "itemid": itemid, "item_label": item[0],
        "window_hours_after_admission": hours, "coded_admissions": total,
        "admissions_with_numeric_result": len(rows),
        "admissions_without_numeric_result": total - len(rows),
        "by_unit": [{"unit": unit, "n": len(values), "median": median(values),
                     "p25": percentile(values, .25), "p75": percentile(values, .75)}
                    for unit, values in sorted(groups.items(), key=lambda pair: pair[0] or "")],
        "interpretation": "Descriptive demo only. Codes are billing labels, not confirmed diagnoses. "
                          "Only the first numeric result per admission in the window is used.",
    }
