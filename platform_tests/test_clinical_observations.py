"""Offline regression tests using invented records only."""
import csv
from contextlib import closing, contextmanager
import gzip
import hashlib
import io
import json
from pathlib import Path
import sqlite3
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import sys

from tools.clinical_observations import catalog, native_reader, pathologies, sources
from tools.clinical_observations.importer import (audit_labels, build_database, normalize,
                                                  number, report_database)


def write_csv(path, fields, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with gzip.open(path, "wt", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields.split())
        writer.writeheader()
        writer.writerows(rows)


def eicu_fixture(root):
    write_csv(root / "patient.csv.gz", "patientunitstayid patienthealthsystemstayid uniquepid age gender", [
        dict(patientunitstayid="1", patienthealthsystemstayid="10", uniquepid="p1", age="60", gender="F"),
        dict(patientunitstayid="2", patienthealthsystemstayid="20", uniquepid="p2", age="> 89", gender="M"),
    ])
    fields = ("labid patientunitstayid labresultoffset labtypeid labname labresult labresulttext "
              "labmeasurenamesystem labmeasurenameinterface labresultrevisedoffset")
    rows = []
    for i, ep, t, category, name, value, text, unit, alt in [
        (1, 1, -2, 1, "glucose", "90", "90", "mg/dL", "MG/DL"),
        (2, 1, 5, 1, "sodium", "140", "140", "mmol/L", "mEq/L"),
        (3, 1, 8, 1, "creatinine", "1.2", "<1.2", "mg/dL", ""),
        (4, 1, 9, 1, "glucose", "5", "5", "mg/dL", "mmol/L"),
        (5, 1, 10, 7, "pH", "7.4", "7.4", "", ""),
        (6, 1, "", 1, "glucose", "90", "90", "mg/dL", ""),
        (7, 1, 12, 1, "unmapped assay", "2", "2", "mg/dL", ""),
        (8, 99, 1, 1, "glucose", "90", "90", "mg/dL", ""),
        (9, 2, 3, 1, "glucose", "90", "95", "mg/dL", ""),
    ]:
        rows.append(dict(labid=i, patientunitstayid=ep, labresultoffset=t, labtypeid=category,
                         labname=name, labresult=value, labresulttext=text,
                         labmeasurenamesystem=unit, labmeasurenameinterface=alt,
                         labresultrevisedoffset=15))
    write_csv(root / "lab.csv.gz", fields, rows)
    periodic = "vitalperiodicid patientunitstayid observationoffset " + " ".join(catalog.EICU_PERIODIC)
    write_csv(root / "vitalPeriodic.csv.gz", periodic, [
        dict(vitalperiodicid=1, patientunitstayid=1, observationoffset=4,
             heartrate=80, sao2=97, systemicsystolic=-8),
    ])
    aperiodic = "vitalaperiodicid patientunitstayid observationoffset " + " ".join(catalog.EICU_APERIODIC)
    write_csv(root / "vitalAperiodic.csv.gz", aperiodic, [
        dict(vitalaperiodicid=1, patientunitstayid=1, observationoffset=6, noninvasivesystolic=120),
    ])
    write_csv(root / "diagnosis.csv.gz",
              "diagnosisid patientunitstayid diagnosisoffset diagnosisstring icd9code diagnosispriority activeupondischarge", [
        dict(diagnosisid=1, patientunitstayid=1, diagnosisoffset=20, diagnosisstring="pneumonia",
             icd9code="486, J18.9", diagnosispriority="Primary", activeupondischarge="True"),
        dict(diagnosisid=2, patientunitstayid=2, diagnosisoffset=25, diagnosisstring="mixed",
             icd9code="J18.9, N17.9", diagnosispriority="", activeupondischarge="False"),
        dict(diagnosisid=3, patientunitstayid=2, diagnosisoffset=30, diagnosisstring="no pneumonia",
             icd9code="", diagnosispriority="", activeupondischarge=""),
    ])
    write_csv(root / "admissionDx.csv.gz", "admissiondxid patientunitstayid admitdxenteredoffset admitdxpath", [
        dict(admissiondxid=1, patientunitstayid=1, admitdxenteredoffset=2, admitdxpath="unmapped path"),
    ])
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in root.glob("*.csv.gz")}


def vital_fixture(root, *, wrong_header=False):
    write_csv(root / "cases.csv.gz", "caseid subjectid age sex dx casestart", [
        dict(caseid="1", subjectid="s1", age=40, sex="F", dx=" Early gastric cancer ", casestart=0),
        dict(caseid="2", subjectid="s2", age=50, sex="M", dx="No pneumonia", casestart=0),
    ])
    write_csv(root / "labs.csv.gz", "caseid dt name result", [
        dict(caseid=1, dt=-30, name="crp", result="0.4"),
        dict(caseid=1, dt=10, name="gluc", result="105"),
        dict(caseid=2, dt=12, name="ph", result="7.32"),
        dict(caseid=2, dt=15, name="unknown", result="12"),
    ])
    (root / "monitor").mkdir()
    (root / "monitor/1.vital").write_bytes(b"bad" if wrong_header else b"synthetic native fixture")
    sources.snapshot(root, "vitaldb")


def fake_native_reader(path, case_start):
    if path.read_bytes() != b"synthetic native fixture":
        raise ValueError("Invalid native recording")
    yield "Solar8000/HR", 1, "80", "/min", "source_reported", case_start
    yield "Solar8000/HR", 2, "999", "/min", "source_reported", case_start + 2


@contextmanager
def fixtures(wrong_header=False):
    with tempfile.TemporaryDirectory() as temp:
        base = Path(temp)
        eicu, vital = base / "eicu", base / "vital"
        eicu.mkdir()
        vital.mkdir()
        hashes = eicu_fixture(eicu)
        with patch.dict(sources.EICU_HASHES, hashes, clear=True), patch(
            "tools.clinical_observations.importer.read_vital_tracks", side_effect=fake_native_reader
        ):
            sources.snapshot(eicu, "eicu")
            vital_fixture(vital, wrong_header=wrong_header)
            yield base, eicu, vital


class ClinicalObservationTests(unittest.TestCase):
    def test_expanded_catalog_preserves_distinct_tests_and_units(self):
        self.assertEqual(catalog.eicu_lab_test("MCV", "3"), "lab.mcv")
        self.assertEqual(catalog.eicu_lab_test("RDW", "3"), "lab.rdw_cv")
        self.assertEqual(catalog.VITALDB_LABS["ica"], ("lab.calcium_ionized", "mmol/L"))
        self.assertEqual(catalog.VITALDB_LABS["pt%"], ("lab.pt_percent", "%"))
        self.assertEqual(normalize("lab.rbc", "4.5", None, "M/mcL", "M/uL",
                                   "source_reported", 1)[:2], (4.5, "10^12/L"))
        self.assertAlmostEqual(normalize("lab.magnesium", "2", None, "mEq/L", None,
                                         "source_reported", 1)[0], 2.4305)
        self.assertIn("unknown_unit", normalize("lab.rdw_cv", "42", None, "fL", None,
                                                "source_reported", 1)[4])

    def test_numeric_and_analyte_specific_units(self):
        self.assertEqual(number("≤ 0.2"), (.2, "<="))
        self.assertIsNone(number("NaN"))
        self.assertIsNone(number("1:2"))
        self.assertEqual(normalize("lab.crp", "0.4", None, "mg/dL", None, "source_dictionary", 1)[:2],
                         (4.0, "mg/L"))
        self.assertAlmostEqual(normalize("lab.creatinine", "88.4", None, "µmol/L", None,
                                         "source_reported", 1)[0], 1)
        self.assertEqual(normalize("lab.sodium", "140", "140", "mmol/L", "mEq/L",
                                   "source_reported", 1)[4], "[]")
        self.assertIn("conflicting_units", normalize("lab.glucose", "5", "5", "mg/dL",
                                                       "mmol/L", "source_reported", 1)[4])
        self.assertIsNone(normalize("lab.glucose", "5", None, "", None, "source_reported", 1)[0])
        self.assertEqual(normalize("lab.blood_gas_ph", "7.4", None, "", None,
                                   "source_reported", 1)[3], "intrinsic")
        self.assertIn("conflicting_values", normalize("lab.glucose", "90", "95", "mg/dL",
                                                        None, "source_reported", 1)[4])

    def test_combined_import_preserves_provenance_and_time(self):
        with fixtures() as (base, eicu, vital):
            output = build_database(base / "out.sqlite3", eicu=eicu, vitaldb=vital)
            with closing(sqlite3.connect(output)) as db:
                row = db.execute("""SELECT value,unit,time_s,time_origin,time_kind,revision_s,
                    source_record_id,unit_basis FROM observations WHERE dataset='eicu'
                    AND source_record_id='1' AND component='labresult'""").fetchone()
                self.assertEqual(row, (90, "mg/dL", -120, "icu_unit_admission", "collection",
                                       900, "1", "source_reported"))
                row = db.execute("""SELECT value,unit,time_s,time_origin,unit_basis FROM observations
                    WHERE dataset='vitaldb' AND source_test='crp'""").fetchone()
                self.assertEqual(row, (4, "mg/L", -30, "vitaldb_recording_start", "source_dictionary"))
                self.assertEqual(db.execute("""SELECT comparator FROM observations WHERE dataset='eicu'
                    AND source_record_id='3' AND component='labresult'""").fetchone()[0], "<")
                self.assertEqual(db.execute("""SELECT COUNT(*) FROM screened_exact_observations
                    WHERE comparator!='=' OR quality_flags!='[]'""").fetchone()[0], 0)
                self.assertEqual(db.execute("""SELECT COUNT(*) FROM observations WHERE quality_flags
                    LIKE '%outside_quality_bounds%'""").fetchone()[0], 2)
                self.assertEqual(db.execute("""SELECT COUNT(*) FROM observations WHERE
                    quality_flags LIKE '%conflicting_units%' AND value IS NULL""").fetchone()[0], 1)
                self.assertEqual(db.execute("""SELECT time_s,time_kind FROM chart_labels
                    WHERE dataset='vitaldb' AND source_text LIKE '%gastric%'""").fetchone(), (None, "unknown"))
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
                self.assertEqual(db.execute("""SELECT rows_read FROM source_files
                    WHERE dataset='vitaldb' AND path='cases.csv.gz'""").fetchone()[0], 2)
            report = report_database(output)
            self.assertEqual(report["episodes"], [{"dataset": "eicu", "n": 2}, {"dataset": "vitaldb", "n": 2}])
            self.assertEqual(next(x for x in report["source_files"] if x["dataset"] == "eicu"
                                  and x["path"] == "lab.csv.gz")["unlinked_rows"], 1)
            self.assertEqual(report["labels"][0]["multiple_groups"], 1)
            audit = audit_labels(output)
            self.assertNotIn("unmapped_examples", audit)
            self.assertTrue(audit_labels(output, include_source_text=True)["unmapped_examples"])
            with self.assertRaises(ValueError):
                audit_labels(output, limit=0)

    def test_weak_labels_are_not_truth_or_negatives(self):
        self.assertEqual(pathologies.candidates("vitaldb", "No pneumonia"), [])
        self.assertEqual(pathologies.candidates("eicu", "not pneumonia", ""), [])
        self.assertEqual(len(pathologies.candidates("eicu", "pneumonia", "486, J18.9")), 2)
        conflict = pathologies.candidates("eicu", "pulmonary|pulmonary infections|pneumonia", "N17.9")
        self.assertEqual({item[0] for item in conflict}, {"pneumonia", "acute_kidney_injury"})
        with fixtures() as (base, eicu, vital):
            output = build_database(base / "out.sqlite3", eicu=eicu, vitaldb=vital)
            with closing(sqlite3.connect(output)) as db:
                self.assertEqual(db.execute("SELECT DISTINCT truth_status FROM chart_labels").fetchall(),
                                 [("unverified",)])
                self.assertEqual(db.execute("""SELECT COUNT(*) FROM training_weak_positives
                    WHERE dataset='eicu' AND episode_id='2'""").fetchone()[0], 0)
                self.assertEqual(db.execute("""SELECT evidence_rows FROM training_weak_positives
                    WHERE dataset='eicu' AND episode_id='1' AND pathology_id='pneumonia'""").fetchone()[0], 1)
                self.assertEqual(db.execute("""SELECT COUNT(*) FROM training_weak_positives
                    WHERE dataset='vitaldb' AND episode_id='2'""").fetchone()[0], 0)
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute("UPDATE chart_labels SET truth_status='confirmed'")

    def test_limits_and_skip_vitals(self):
        with fixtures() as (base, eicu, vital):
            output = build_database(base / "out.sqlite3", eicu=eicu, vitaldb=vital,
                                    limit_episodes=1, skip_vitals=True)
            with closing(sqlite3.connect(output)) as db:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM episodes").fetchone()[0], 2)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM observations WHERE test_id LIKE 'vital.%'")
                                 .fetchone()[0], 0)
                self.assertEqual(db.execute("SELECT COUNT(*) FROM observations WHERE episode_id='2'")
                                 .fetchone()[0], 0)

    def test_corruption_and_existing_output_are_safe(self):
        with fixtures() as (base, eicu, vital):
            output = base / "out.sqlite3"
            build_database(output, eicu=eicu)
            original = output.read_bytes()
            with self.assertRaises(FileExistsError):
                build_database(output, eicu=eicu)
            (eicu / "lab.csv.gz").write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                build_database(output, eicu=eicu, replace=True)
            self.assertEqual(output.read_bytes(), original)
            self.assertFalse(list(base.glob(".clinical-build-*")))

    def test_native_decode_failure_does_not_publish(self):
        with fixtures(wrong_header=True) as (base, eicu, vital):
            with self.assertRaisesRegex(ValueError, "native"):
                build_database(base / "out.sqlite3", vitaldb=vital)
            self.assertFalse((base / "out.sqlite3").exists())
            self.assertFalse(list(base.glob(".clinical-build-*")))

    def test_native_clock_and_reported_units(self):
        track = SimpleNamespace(type=2, unit="/min", recs=[{"dt": 1002.5, "val": 80}])
        recording = SimpleNamespace(dtstart=1000, trks={"Solar8000/HR": track})
        decoder = SimpleNamespace(VitalFile=lambda *args, **kwargs: recording)
        with patch.object(native_reader, "version", return_value="1.7.2"), patch.dict(
            sys.modules, {"vitaldb": decoder}
        ):
            result = list(native_reader.read_vital_tracks(Path("synthetic.vital"), 0))
        self.assertEqual(result, [("Solar8000/HR", 1, "80.0", "/min", "source_reported", 2.5)])

    def test_fetch_resumes_and_verifies_each_file(self):
        cases = gzip.compress(b"caseid\n1\n2\n")
        payloads = {
            sources.VITAL_BASE + "cases": cases,
            sources.VITAL_BASE + "labs": gzip.compress(b"caseid,dt,name,result\n"),
            sources.VITAL_BASE + "1.0.1/1.vital": b"native one",
            sources.VITAL_BASE + "1.0.1/2.vital": b"native two",
        }
        with tempfile.TemporaryDirectory() as temp, patch.object(
            sources, "urlopen", side_effect=lambda url, **kwargs: io.BytesIO(payloads[url])
        ) as request:
            root = Path(temp)
            sources.fetch(root, "vitaldb", ["1"])
            self.assertEqual(request.call_count, 3)
            sources.fetch(root, "vitaldb", all_monitors=True)
            self.assertEqual(request.call_count, 4)
            manifest = sources.verify_snapshot(root, "vitaldb")
            self.assertEqual(len(manifest["files"]), 4)
            (root / "monitor/1.vital").write_bytes(b"corrupt")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                sources.fetch(root, "vitaldb", ["1"])

    def test_download_rejects_bad_upstream_hash(self):
        with tempfile.TemporaryDirectory() as temp, patch.object(
            sources, "urlopen", return_value=io.BytesIO(b"bad")
        ):
            target = Path(temp) / "file.csv.gz"
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                sources.download("https://example.invalid", target, expected="0" * 64)
            self.assertFalse(target.exists())
            self.assertFalse(list(Path(temp).glob(".download-*")))

    def test_manifest_rejects_path_traversal_and_changed_snapshot(self):
        with fixtures() as (base, eicu, vital):
            path = vital / sources.MANIFEST
            manifest = json.loads(path.read_text())
            manifest["files"]["../escape.csv.gz"] = {"sha256": "0" * 64, "url": "https://example.invalid"}
            path.write_text(json.dumps(manifest))
            with self.assertRaises(ValueError):
                sources.verify_snapshot(vital)
            (eicu / "patient.csv.gz").write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "SHA-256"):
                sources.verify_snapshot(eicu)

    def test_unknown_units_and_non_numeric_are_preserved(self):
        result = normalize("lab.glucose", "", "negative", "mg/dL", None, "source_reported", 2)
        self.assertIsNone(result[0])
        self.assertIn("non_numeric", result[4])
        self.assertIn("unknown_unit", normalize("lab.glucose", "5", None, "mystery", None,
                                                 "source_reported", 2)[4])
        self.assertIn("invalid_time", normalize("lab.glucose", "5", None, "mg/dL", None,
                                                 "source_reported", None)[4])


if __name__ == "__main__":
    unittest.main()
