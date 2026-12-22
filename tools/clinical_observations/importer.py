"""Build a local SQLite database of observations and unverified chart labels."""
from __future__ import annotations

import csv
from contextlib import closing
import json
import math
import os
from pathlib import Path
import re
import sqlite3
import tempfile

from . import catalog as cat
from . import pathologies
from .native_reader import DECODER_VERSION, read_vital_tracks
from .sources import MANIFEST, open_csv, require_fields, verify_snapshot

SCHEMA_VERSION = "1"
NUMBER = re.compile(r"^\s*(<=|>=|<|>|≤|≥|=)?\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?)\s*$")


def number(value):
    """Parse only a complete finite numeric result, retaining censoring."""
    match = NUMBER.fullmatch(value or "")
    if not match:
        return None
    n = float(match[2])
    if not math.isfinite(n):
        return None
    return n, {"≤": "<=", "≥": ">="}.get(match[1], match[1] or "=")


def finite(value):
    parsed = number(value)
    return parsed[0] if parsed and parsed[1] == "=" else None


def normalize(test_id, raw_value, raw_text, unit, alternate_unit, unit_basis, time_s):
    flags = []
    primary, text = number(raw_value), number(raw_text)
    if raw_value and primary is None:
        flags.append("unparsed_numeric_field")
    result = primary or text
    if primary and text and (not math.isclose(primary[0], text[0], rel_tol=1e-6, abs_tol=1e-8)
                             or (primary[1] != "=" and text[1] != "=" and primary[1] != text[1])):
        flags.append("conflicting_values")
    if result and text and text[1] != "=":
        result = (result[0], text[1])
    if raw_text and not text and primary:
        flags.append("unparsed_result_text")
    if not result:
        flags.append("non_numeric")
    if time_s is None:
        flags.append("invalid_time")
    value = normalized_unit = None
    comparator = result[1] if result else None
    if test_id is None:
        flags.append("unknown_test")
    else:
        rule = cat.unit_rule(test_id, unit) if unit else None
        alt = cat.unit_rule(test_id, alternate_unit) if alternate_unit else None
        if unit and alternate_unit and cat.unit_key(unit) != cat.unit_key(alternate_unit) and (
            rule is None or alt is None or rule != alt
        ):
            flags.append("conflicting_units")
            rule = None
        else:
            rule = rule if unit else alt
            if not unit and alternate_unit:
                unit_basis = "source_interface"
            # pH is dimensionless. Missing units on other tests are never inferred.
            if not unit and not alternate_unit and test_id == "lab.blood_gas_ph":
                rule, unit_basis = (1.0, 0.0), "intrinsic"
            if rule is None:
                flags.append("unknown_unit" if unit or alternate_unit else "missing_unit")
        if rule is not None and result and "conflicting_values" not in flags:
            value = result[0] * rule[0] + rule[1]
            if not math.isfinite(value):
                value = None
                flags.append("non_finite_conversion")
            else:
                normalized_unit = cat.TESTS[test_id].unit
                bounds = cat.TESTS[test_id].bounds
                if bounds and not bounds[0] <= value <= bounds[1]:
                    flags.append("outside_quality_bounds")
    return value, normalized_unit, comparator, unit_basis, json.dumps(flags, separators=(",", ":"))


SCHEMA = """
PRAGMA foreign_keys=ON;
PRAGMA user_version=1;
CREATE TABLE metadata(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE datasets(
  dataset TEXT PRIMARY KEY, version TEXT NOT NULL, license TEXT NOT NULL,
  terms_url TEXT NOT NULL, citation TEXT NOT NULL, acquisition TEXT NOT NULL,
  snapshot_utc TEXT NOT NULL
);
CREATE TABLE source_files(
  id INTEGER PRIMARY KEY, dataset TEXT NOT NULL REFERENCES datasets(dataset),
  path TEXT NOT NULL, sha256 TEXT NOT NULL, url TEXT NOT NULL,
  acquisition TEXT NOT NULL, recorded_utc TEXT NOT NULL,
  rows_read INTEGER NOT NULL DEFAULT 0, rows_selected INTEGER NOT NULL DEFAULT 0,
  unlinked_rows INTEGER NOT NULL DEFAULT 0, UNIQUE(dataset,path), UNIQUE(id,dataset)
);
CREATE TABLE episodes(
  dataset TEXT NOT NULL REFERENCES datasets(dataset), episode_id TEXT NOT NULL,
  person_id TEXT, encounter_id TEXT, age_raw TEXT, sex_raw TEXT,
  PRIMARY KEY(dataset,episode_id)
);
CREATE TABLE tests(test_id TEXT PRIMARY KEY, unit TEXT NOT NULL);
CREATE TABLE observations(
  id INTEGER PRIMARY KEY, dataset TEXT NOT NULL, episode_id TEXT NOT NULL,
  test_id TEXT REFERENCES tests(test_id), value REAL, unit TEXT, comparator TEXT,
  time_s REAL, time_origin TEXT NOT NULL, time_kind TEXT NOT NULL, revision_s REAL,
  source_file_id INTEGER NOT NULL, source_row INTEGER NOT NULL, source_record_id TEXT,
  component TEXT NOT NULL, source_test TEXT NOT NULL, source_context TEXT,
  source_unit TEXT, source_unit_alt TEXT, unit_basis TEXT NOT NULL,
  source_value TEXT, source_text TEXT, quality_flags TEXT NOT NULL,
  FOREIGN KEY(dataset,episode_id) REFERENCES episodes(dataset,episode_id),
  FOREIGN KEY(source_file_id,dataset) REFERENCES source_files(id,dataset),
  UNIQUE(source_file_id,source_row,component),
  CHECK((value IS NULL AND unit IS NULL) OR
        (value IS NOT NULL AND unit IS NOT NULL AND test_id IS NOT NULL)),
  CHECK(comparator IS NULL OR comparator IN ('=','<','<=','>','>='))
);
CREATE TABLE chart_labels(
  id INTEGER PRIMARY KEY, dataset TEXT NOT NULL, episode_id TEXT NOT NULL,
  label_kind TEXT NOT NULL, source_text TEXT, source_codes TEXT, source_priority TEXT,
  source_status TEXT,
  time_s REAL, time_origin TEXT NOT NULL, time_kind TEXT NOT NULL,
  source_file_id INTEGER NOT NULL, source_row INTEGER NOT NULL, source_record_id TEXT,
  truth_status TEXT NOT NULL DEFAULT 'unverified' CHECK(truth_status='unverified'),
  FOREIGN KEY(dataset,episode_id) REFERENCES episodes(dataset,episode_id),
  FOREIGN KEY(source_file_id,dataset) REFERENCES source_files(id,dataset),
  UNIQUE(source_file_id,source_row)
);
CREATE TABLE pathology_candidates(
  label_id INTEGER NOT NULL REFERENCES chart_labels(id), pathology_id TEXT NOT NULL,
  match_type TEXT NOT NULL, matched_value TEXT NOT NULL, mapping_version TEXT NOT NULL,
  PRIMARY KEY(label_id,pathology_id,match_type,matched_value)
);
"""
INDEXES = """
CREATE INDEX observations_episode_test_time ON observations(dataset,episode_id,test_id,time_s);
CREATE INDEX observations_test ON observations(test_id);
CREATE INDEX labels_episode ON chart_labels(dataset,episode_id);
CREATE INDEX candidates_pathology ON pathology_candidates(pathology_id);
CREATE VIEW screened_exact_observations AS
SELECT * FROM observations
WHERE test_id IS NOT NULL AND value IS NOT NULL AND time_s IS NOT NULL
  AND comparator='=' AND quality_flags='[]';
CREATE VIEW weak_label_candidates AS
SELECT l.dataset,l.episode_id,l.id AS label_id,l.label_kind,l.time_s,l.time_origin,
       l.time_kind,l.truth_status,l.source_status,c.pathology_id,c.match_type,
       c.matched_value,c.mapping_version,
       (SELECT COUNT(DISTINCT x.pathology_id) FROM pathology_candidates x
        WHERE x.label_id=l.id) AS candidate_group_count
FROM chart_labels l JOIN pathology_candidates c ON c.label_id=l.id;
CREATE VIEW training_weak_positives AS
SELECT dataset,episode_id,pathology_id,label_kind,source_status,truth_status,
       COUNT(DISTINCT label_id) AS evidence_rows
FROM weak_label_candidates WHERE candidate_group_count=1
GROUP BY dataset,episode_id,pathology_id,label_kind,source_status,truth_status;
"""


class Writer:
    def __init__(self, connection, snapshots):
        self.db = connection
        self.files = {}
        self.stats = {}
        self.observations = []
        self.labels = []
        self.candidates = []
        self.next_label = 1
        for dataset, (root, snapshot) in snapshots.items():
            info = snapshot["source"]
            self.db.execute("INSERT INTO datasets VALUES (?,?,?,?,?,?,?)", (
                dataset, info["version"], info["license"], info["terms_url"],
                info["citation"], snapshot["acquisition"], snapshot["snapshot_utc"]))
            for name, file_info in sorted(snapshot["files"].items()):
                cur = self.db.execute(
                    """INSERT INTO source_files(dataset,path,sha256,url,acquisition,recorded_utc)
                       VALUES (?,?,?,?,?,?)""",
                    (dataset, name, file_info["sha256"], file_info["url"],
                     file_info["acquisition"], file_info["recorded_utc"]))
                self.files[dataset, name] = cur.lastrowid
                self.stats[dataset, name] = [0, 0, 0]

    def rows(self, dataset, name, root, fields, count=True):
        stats = self.stats[dataset, name]
        with open_csv(root / name) as stream:
            reader = csv.DictReader(stream)
            require_fields(reader, fields)
            for n, row in enumerate(reader, 1):
                if None in row or any(row.get(field) is None for field in fields):
                    raise ValueError(f"Malformed CSV row {n} in {name}")
                if count:
                    stats[0] += 1
                yield n, row

    def select(self, dataset, name, episode, selected, all_episodes):
        stats = self.stats[dataset, name]
        if episode in selected:
            stats[1] += 1
            return True
        if episode not in all_episodes:
            stats[2] += 1
        return False

    def observation(self, dataset, episode, name, row, record, component, source_test,
                    context, test_id, raw_value, raw_text, unit, alt_unit, basis,
                    time_s, origin, time_kind, revision=None):
        value, out_unit, comparator, basis, flags = normalize(
            test_id, raw_value, raw_text, unit, alt_unit, basis, time_s)
        self.observations.append((
            dataset, episode, test_id, value, out_unit, comparator, time_s, origin,
            time_kind, revision, self.files[dataset, name], row, record, component,
            source_test, context, unit or None, alt_unit or None, basis,
            raw_value or None, raw_text or None, flags))
        if len(self.observations) >= 10000:
            self.flush_observations()

    def flush_observations(self):
        if self.observations:
            self.db.executemany("""
                INSERT INTO observations(dataset,episode_id,test_id,value,unit,comparator,
                  time_s,time_origin,time_kind,revision_s,source_file_id,source_row,
                  source_record_id,component,source_test,source_context,source_unit,
                  source_unit_alt,unit_basis,source_value,source_text,quality_flags)
                VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, self.observations)
            self.observations.clear()

    def label(self, dataset, episode, name, row, record, kind, text, codes, priority,
              time_s, origin, time_kind, status=None):
        label_id = self.next_label
        self.next_label += 1
        self.labels.append((label_id, dataset, episode, kind, text or None, codes or None,
                            priority or None, status or None, time_s, origin, time_kind,
                            self.files[dataset, name], row, record))
        for group, match_type, matched in pathologies.candidates(dataset, text, codes):
            self.candidates.append((label_id, group, match_type, matched, pathologies.VERSION))
        if len(self.labels) >= 5000:
            self.flush_labels()

    def flush_labels(self):
        if self.labels:
            self.db.executemany("""
                INSERT INTO chart_labels(id,dataset,episode_id,label_kind,source_text,
                  source_codes,source_priority,source_status,time_s,time_origin,time_kind,source_file_id,
                  source_row,source_record_id) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
            """, self.labels)
            self.db.executemany("INSERT INTO pathology_candidates VALUES (?,?,?,?,?)", self.candidates)
            self.labels.clear()
            self.candidates.clear()

    def finish(self):
        self.flush_observations()
        self.flush_labels()
        self.db.executemany("""
            UPDATE source_files SET rows_read=?,rows_selected=?,unlinked_rows=? WHERE id=?
        """, [(*counts, self.files[key]) for key, counts in self.stats.items()])


def episodes(writer, dataset, root, name, fields, limit, fields_fn):
    selected, all_ids = set(), set()
    for _, row in writer.rows(dataset, name, root, fields):
        episode, person, encounter, age, sex = fields_fn(row)
        if not episode or episode in all_ids:
            raise ValueError(f"Missing or duplicate episode ID in {name}")
        all_ids.add(episode)
        if limit is None or len(selected) < limit:
            selected.add(episode)
            writer.db.execute("INSERT INTO episodes VALUES (?,?,?,?,?,?)",
                              (dataset, episode, person or None, encounter or None,
                               age or None, sex or None))
            writer.stats[dataset, name][1] += 1
    return selected, all_ids


def import_eicu(w, root, limit=None, skip_vitals=False):
    ds, origin = "eicu", "icu_unit_admission"
    selected, all_ids = episodes(w, ds, root, "patient.csv.gz",
        {"patientunitstayid", "patienthealthsystemstayid", "uniquepid", "age", "gender"}, limit,
        lambda r: (r["patientunitstayid"], r["uniquepid"], r["patienthealthsystemstayid"],
                   r["age"], r["gender"]))
    name = "lab.csv.gz"
    fields = {"labid", "patientunitstayid", "labresultoffset", "labtypeid", "labname",
              "labresult", "labresulttext", "labmeasurenamesystem", "labmeasurenameinterface",
              "labresultrevisedoffset"}
    for n, r in w.rows(ds, name, root, fields):
        ep = r["patientunitstayid"]
        if not w.select(ds, name, ep, selected, all_ids):
            continue
        t = finite(r["labresultoffset"])
        rev = finite(r["labresultrevisedoffset"])
        w.observation(ds, ep, name, n, r["labid"], "labresult", r["labname"], r["labtypeid"],
                      cat.eicu_lab_test(r["labname"], r["labtypeid"]),
                      r["labresult"], r["labresulttext"], r["labmeasurenamesystem"],
                      r["labmeasurenameinterface"], "source_reported",
                      None if t is None else t * 60, origin, "collection",
                      None if rev is None else rev * 60)
    if not skip_vitals:
        for name, mapping, record_id in (
            ("vitalPeriodic.csv.gz", cat.EICU_PERIODIC, "vitalperiodicid"),
            ("vitalAperiodic.csv.gz", cat.EICU_APERIODIC, "vitalaperiodicid"),
        ):
            fields = {"patientunitstayid", "observationoffset", record_id, *mapping}
            for n, r in w.rows(ds, name, root, fields):
                ep = r["patientunitstayid"]
                if not w.select(ds, name, ep, selected, all_ids):
                    continue
                t = finite(r["observationoffset"])
                for component, (test, unit) in mapping.items():
                    raw = r[component]
                    if raw:
                        w.observation(ds, ep, name, n, r[record_id], component, component,
                                      None, test, raw, None, unit, None, "source_dictionary",
                                      None if t is None else t * 60, origin, "monitor_chart_time")
    name = "diagnosis.csv.gz"
    for n, r in w.rows(ds, name, root, {"diagnosisid", "patientunitstayid", "diagnosisoffset",
                        "diagnosisstring", "icd9code", "diagnosispriority", "activeupondischarge"}):
        ep = r["patientunitstayid"]
        if w.select(ds, name, ep, selected, all_ids):
            t = finite(r["diagnosisoffset"])
            w.label(ds, ep, name, n, r["diagnosisid"], "icu_active_diagnosis",
                    r["diagnosisstring"], r["icd9code"], r["diagnosispriority"],
                    None if t is None else t * 60, origin, "chart_entry", r["activeupondischarge"])
    name = "admissionDx.csv.gz"
    for n, r in w.rows(ds, name, root, {"admissiondxid", "patientunitstayid",
                        "admitdxenteredoffset", "admitdxpath"}):
        ep = r["patientunitstayid"]
        if w.select(ds, name, ep, selected, all_ids):
            t = finite(r["admitdxenteredoffset"])
            w.label(ds, ep, name, n, r["admissiondxid"], "icu_admission_diagnosis",
                    r["admitdxpath"], None, None, None if t is None else t * 60,
                    origin, "chart_entry")


def import_vitaldb(w, root, snapshot, limit=None, skip_vitals=False):
    ds, origin = "vitaldb", "vitaldb_recording_start"
    selected, all_ids = episodes(w, ds, root, "cases.csv.gz",
        {"caseid", "subjectid", "age", "sex", "dx", "casestart"}, limit,
        lambda r: (r["caseid"], r["subjectid"], None, r["age"], r["sex"]))
    name = "cases.csv.gz"
    starts = {}
    # The dx field has no documented timestamp. Never assign recording start.
    for n, r in w.rows(ds, name, root, {"caseid", "dx", "casestart"}, count=False):
        ep = r["caseid"]
        if ep in selected:
            starts[ep] = finite(r["casestart"])
        if ep in selected and r["dx"]:
            w.label(ds, ep, name, n, ep, "surgical_emr_diagnosis",
                    r["dx"], None, None, None, origin, "unknown")
    name = "labs.csv.gz"
    for n, r in w.rows(ds, name, root, {"caseid", "dt", "name", "result"}):
        ep = r["caseid"]
        if not w.select(ds, name, ep, selected, all_ids):
            continue
        test, unit = cat.VITALDB_LABS.get(cat.label_key(r["name"]), (None, None))
        w.observation(ds, ep, name, n, None, "result", r["name"], None, test,
                      r["result"], None, unit, None, "source_dictionary" if unit else "unknown",
                      finite(r["dt"]), origin, "test_time")
    if skip_vitals:
        return
    for name in sorted(snapshot["files"]):
        if not name.startswith("monitor/"):
            continue
        ep = Path(name).stem
        if ep not in all_ids:
            raise ValueError("VitalDB monitor has no matching case")
        if ep not in selected:
            continue
        if starts.get(ep) is None:
            raise ValueError("VitalDB case has no valid recording start")
        stats = w.stats[ds, name]
        for track, n, value, unit, basis, t in read_vital_tracks(root / name, starts[ep]):
            test = cat.VITALDB_TRACKS[track][0]
            stats[0] += 1
            stats[1] += 1
            w.observation(ds, ep, name, n, track, track, track, "native_numeric_track", test,
                          value, None, unit, None, basis, t, origin, "monitor_sample_time")


def build_database(output, *, eicu=None, vitaldb=None, limit_episodes=None,
                   skip_vitals=False, replace=False, progress=None):
    if not eicu and not vitaldb:
        raise ValueError("At least one source cache is required")
    if limit_episodes is not None and (not isinstance(limit_episodes, int) or limit_episodes < 1):
        raise ValueError("Episode limit must be a positive integer")
    snapshots = {}
    for dataset, root in (("eicu", eicu), ("vitaldb", vitaldb)):
        if root:
            root = Path(root).resolve()
            snapshots[dataset] = (root, verify_snapshot(root, dataset))
    output = Path(output).resolve()
    for root, snapshot in snapshots.values():
        if output == root / MANIFEST or any(output == (root / n).resolve() for n in snapshot["files"]):
            raise ValueError("Output must differ from source files")
    if output.exists() and not replace:
        raise FileExistsError(f"Output already exists: {output}")
    output.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".clinical-build-", suffix=".sqlite3", dir=output.parent)
    os.close(fd)
    temp = Path(temp)
    try:
        with closing(sqlite3.connect(temp)) as db:
            db.executescript(SCHEMA)
            db.executemany("INSERT INTO metadata VALUES (?,?)", {
                "schema_version": SCHEMA_VERSION, "test_catalog_version": cat.CATALOG_VERSION,
                "pathology_mapping_version": pathologies.VERSION,
                "pathology_mapping_status": pathologies.CONFIG["status"],
                "vitaldb_native_decoder": (
                    "vitaldb==" + DECODER_VERSION if vitaldb and not skip_vitals and any(
                        n.startswith("monitor/") for n in snapshots["vitaldb"][1]["files"]
                    ) else "not_used"),
                "limit_episodes": json.dumps(limit_episodes),
                "skip_vitals": json.dumps(skip_vitals),
                "truth_policy": "Chart labels are unverified weak evidence. No case truth is generated.",
            }.items())
            db.executemany("INSERT INTO tests VALUES (?,?)", [(t.id, t.unit) for t in cat.TESTS.values()])
            w = Writer(db, snapshots)
            if eicu:
                if progress: progress("Importing eICU")
                import_eicu(w, snapshots["eicu"][0], limit_episodes, skip_vitals)
            if vitaldb:
                if progress: progress("Importing VitalDB")
                root, snapshot = snapshots["vitaldb"]
                import_vitaldb(w, root, snapshot, limit_episodes, skip_vitals)
            w.finish()
            if progress: progress("Building indexes and checking integrity")
            db.executescript(INDEXES)
            db.commit()
            if db.execute("PRAGMA quick_check").fetchone()[0] != "ok" or db.execute(
                "PRAGMA foreign_key_check"
            ).fetchone() is not None:
                raise ValueError("SQLite integrity check failed")
        if replace:
            os.replace(temp, output)
        else:
            os.link(temp, output)
        return output
    finally:
        temp.unlink(missing_ok=True)
        Path(str(temp) + "-journal").unlink(missing_ok=True)


def report_database(path):
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        meta = dict(db.execute("SELECT key,value FROM metadata"))
        if meta.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("Unsupported observation schema")
        def rows(sql):
            return [dict(row) for row in db.execute(sql)]
        return {
            "metadata": meta,
            "datasets": rows("SELECT * FROM datasets ORDER BY dataset"),
            "episodes": rows("SELECT dataset,COUNT(*) AS n FROM episodes GROUP BY dataset"),
            "source_files": rows("""SELECT dataset,path,sha256,url,acquisition,recorded_utc,
                rows_read,rows_selected,unlinked_rows FROM source_files ORDER BY dataset,path"""),
            "observations": rows("""SELECT dataset,COUNT(*) AS n,
                SUM(value IS NOT NULL) AS normalized_numeric,
                SUM(quality_flags='[]' AND comparator='=') AS screened_exact,
                SUM(comparator IN ('<','<=','>','>=')) AS censored
                FROM observations GROUP BY dataset"""),
            "quality_flags": rows("""SELECT dataset,quality_flags,COUNT(*) AS n
                FROM observations GROUP BY dataset,quality_flags ORDER BY dataset,n DESC"""),
            "labels": rows("""SELECT l.dataset,COUNT(*) AS n,
                SUM(EXISTS(SELECT 1 FROM pathology_candidates c WHERE c.label_id=l.id)) AS mapped,
                SUM((SELECT COUNT(DISTINCT pathology_id) FROM pathology_candidates c
                     WHERE c.label_id=l.id)>1) AS multiple_groups
                FROM chart_labels l GROUP BY l.dataset"""),
            "pathology_candidates": rows("""SELECT l.dataset,c.pathology_id,
                COUNT(DISTINCT l.id) AS label_rows,COUNT(DISTINCT l.episode_id) AS episodes
                FROM pathology_candidates c JOIN chart_labels l ON l.id=c.label_id
                GROUP BY l.dataset,c.pathology_id ORDER BY l.dataset,c.pathology_id"""),
            "interpretation": "Counts are descriptive. Chart labels remain unverified and absence is not a negative label."
        }


def audit_labels(path, *, limit=25, include_source_text=False):
    """Report mapping gaps locally. Source text is omitted unless explicitly requested."""
    if not isinstance(limit, int) or not 1 <= limit <= 1000:
        raise ValueError("Audit limit must be between 1 and 1000")
    uri = Path(path).resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.row_factory = sqlite3.Row
        meta = dict(db.execute("SELECT key,value FROM metadata"))
        if meta.get("schema_version") != SCHEMA_VERSION:
            raise ValueError("Unsupported observation schema")
        coverage = [dict(r) for r in db.execute("""
            SELECT l.dataset,l.label_kind,COUNT(*) AS total,
              SUM(NOT EXISTS(SELECT 1 FROM pathology_candidates c WHERE c.label_id=l.id)) AS unmapped,
              SUM((SELECT COUNT(DISTINCT pathology_id) FROM pathology_candidates c
                   WHERE c.label_id=l.id)>1) AS ambiguous
            FROM chart_labels l GROUP BY l.dataset,l.label_kind ORDER BY l.dataset,l.label_kind
        """)]
        result = {"mapping_version": meta["pathology_mapping_version"], "coverage": coverage}
        if include_source_text:
            result["unmapped_examples"] = [dict(r) for r in db.execute("""
                SELECT l.dataset,l.label_kind,l.source_text,l.source_codes,COUNT(*) AS n
                FROM chart_labels l WHERE NOT EXISTS(
                  SELECT 1 FROM pathology_candidates c WHERE c.label_id=l.id)
                GROUP BY l.dataset,l.label_kind,l.source_text,l.source_codes
                ORDER BY n DESC,l.dataset,l.label_kind LIMIT ?
            """, (limit,))]
        return result
