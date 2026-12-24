"""Offline synthetic arterial-panel audit tests: no patient data."""
from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from tools.mimic_iv.importer import create_schema, SCHEMA_VERSION

ITEMS = {
    52033: "Specimen Type", 50820: "pH", 50818: "pCO2", 50821: "pO2",
    50803: "Calculated Bicarbonate, Whole Blood", 50816: "Oxygen",
    50815: "O2 Flow", 50812: "Intubated",
}
AT = "2150-01-01 08:00:00"


class ArterialPanelAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "synthetic.sqlite3"
        self.serial = 0
        self.db = sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        create_schema(self.db)
        self.db.executemany("INSERT INTO metadata VALUES (?,?)", [
            ("schema_version", SCHEMA_VERSION), ("dataset", "Synthetic engineering fixture"),
            ("dataset_version", "test"), ("doi", "fixture"), ("license", "fixture")])
        self.db.executemany("INSERT INTO lab_items VALUES (?,?,?,?)",
                           [(item, label, "Blood", "Blood Gas") for item, label in ITEMS.items()])
        for hadm, subject, code, version in (
            (101, 1, "J189", 10), (102, 1, "J189", 10), (103, 2, "486", 9),
            (104, 3, "J189", 10), (105, 4, "J189", 10), (106, 5, "J189", 10),
            (107, 6, "J189", 10), (108, 7, "J189", 10), (109, 8, "J189", 10),
            (110, 9, "0042", 9), (111, 10, "J189", 10),
        ):
            self.db.execute("INSERT INTO admissions(subject_id,hadm_id,admittime) VALUES (?,?,?)",
                            (subject, hadm, "2150-01-01 06:00:00"))
            self.db.execute("INSERT INTO diagnoses(subject_id,hadm_id,seq_num,icd_code,icd_version) VALUES (?,?,?,?,?)",
                            (subject, hadm, 1, code, version))
        # Duplicate code row: not a second admission.
        self.db.execute("INSERT INTO diagnoses(subject_id,hadm_id,seq_num,icd_code,icd_version) VALUES (?,?,?,?,?)",
                        (1, 101, 2, "J189", 10))
        self.db.commit()

    def event(self, hadm, subject, specimen, item, numeric=None, unit=None, text=None, time=AT):
        self.serial += 1
        self.db.execute("""INSERT INTO lab_events
            (labevent_id,subject_id,hadm_id,specimen_id,itemid,charttime,value,valuenum,valueuom)
            VALUES (?,?,?,?,?,?,?,?,?)""",
            (self.serial, subject, hadm, specimen, item, time, text, numeric, unit))

    def panel(self, hadm, subject, specimen, ph=7.4, co2=40, o2=90, *,
              kind="ART.", time=AT, co2_unit="mm Hg", po2_time=None, oxygen=None,
              bicarbonate=None, flow=None, intubated=None, missing_po2=False):
        self.event(hadm, subject, specimen, 52033, text=kind, time=time)
        self.event(hadm, subject, specimen, 50820, ph, "units", time=time)
        self.event(hadm, subject, specimen, 50818, co2, co2_unit, time=time)
        if not missing_po2:
            self.event(hadm, subject, specimen, 50821, o2, "mm Hg", time=po2_time or time)
        if oxygen is not None:
            self.event(hadm, subject, specimen, 50816, oxygen, "%", time=time)
        if bicarbonate is not None:
            self.event(hadm, subject, specimen, 50803, bicarbonate, "mEq/L", time=time)
        if flow is not None:
            self.event(hadm, subject, specimen, 50815, flow, "L/min", time=time)
        if intubated is not None:
            self.event(hadm, subject, specimen, 50812, text=intubated, time=time)

    def audit(self, prefixes=((9, "486"), (10, "J18")), hours=24):
        from tools.mimic_iv.arterial import arterial_panel_audit
        self.db.commit()
        return arterial_panel_audit(self.path, prefixes, hours=hours)

    def populate(self):
        # Admission 101: first eligible triple wins, later measurement must not overwrite;
        # optional duplicate FiO2 is marked unknown, despite a later clear value.
        self.panel(101, 1, 1, 7.3, 35, 75, oxygen=21, bicarbonate=19)
        self.event(101, 1, 1, 50816, 40, "%")
        self.panel(101, 1, 2, 7.45, 50, 180, time="2150-01-01 09:00:00", oxygen=40)
        # Admission 102: repeated subject, distinct admission. O2 field absent.
        self.panel(102, 1, 3, 7.4, 40, 85, flow=0)
        # Admission 103: valid, oxygen context present, no interpretation of intubated string.
        self.panel(103, 2, 4, 7.5, 45, 95, oxygen=30, bicarbonate=25, intubated="No")
        # Admission 104: venous specimen.
        self.panel(104, 3, 5, kind="VEN.")
        # Admission 105: wrong CO2 unit (fails), later valid sample (eligible).
        self.panel(105, 4, 6, co2_unit="kPa")
        self.panel(105, 4, 7, 7.35, 38, 88, time="2150-01-01 09:00:00", oxygen=21)
        # Admission 106: falsely joined gases, distinct time on same specimen.
        self.panel(106, 5, 8, po2_time="2150-01-01 08:01:00")
        # Admission 107: duplicate conflicting CO2.
        self.panel(107, 6, 9)
        self.event(107, 6, 9, 50818, 60, "mm Hg")
        # Admission 108: missing specimen and wrong subject, not a valid match.
        self.panel(108, 7, None)
        self.panel(108, 999, 10)
        # Admission 109: two equally early complete specimens: refuse arbitrary tie.
        self.panel(109, 8, 11)
        self.panel(109, 8, 12, 7.2, 40, 55)
        # Admission 110: unrelated diagnosis prefix.
        self.panel(110, 9, 13)
        # Admission 111: explicit ART/venous conflict and outside-window sample.
        self.panel(111, 10, 14)
        self.event(111, 10, 14, 52033, text="VEN.")
        self.panel(111, 10, 15, time="2150-01-02 07:00:00")
        self.db.commit()

    def test_strict_panel_linkage_context_and_first_eligible(self):
        self.populate()
        original = hashlib.sha256(self.path.read_bytes()).hexdigest()
        result = self.audit()
        self.assertEqual(hashlib.sha256(self.path.read_bytes()).hexdigest(), original)
        counts = result["counts"]
        self.assertEqual(counts["coded_admissions"], 10)
        self.assertEqual(counts["coded_subjects"], 9)
        self.assertEqual(counts["eligible_admissions"], 4)
        self.assertEqual(counts["eligible_subjects"], 3)
        self.assertEqual(counts["missing_complete_admissions"], 6)
        self.assertEqual(counts["ambiguous_first_admissions"], 1)
        self.assertEqual(counts["rejected_specimens"], {
            "nonarterial_specimen": 1, "invalid_required_value_or_unit": 1,
            "mismatched_required_time": 1, "duplicate_required_item": 1,
            "ambiguous_specimen_type": 1,
        })
        self.assertEqual(counts["excluded_events"]["missing_specimen_id"], 4)
        self.assertEqual(counts["excluded_events"]["wrong_subject"], 4)
        self.assertEqual(counts["excluded_events"]["outside_window"], 4)
        self.assertEqual(result["measurements"]["pco2"]["summary"], {"min":35, "median":39, "max":45})
        self.assertEqual(result["measurements"]["po2"]["summary"], {"min":75, "median":86.5, "max":95})
        self.assertEqual(result["measurements"]["bicarbonate"]["n"], 2)
        self.assertIsNone(result["measurements"]["bicarbonate"]["summary"])
        context = result["oxygen_context"]
        self.assertEqual(context["oxygen_percent_known"], 2)
        self.assertEqual(context["oxygen_percent_unknown"], 2)
        self.assertEqual(context["oxygen_percent_at_21"], 1)
        self.assertEqual(context["oxygen_percent_above_21"], 1)
        self.assertEqual(context["intubation_field_present"], 1)
        self.assertTrue(context["room_air_not_verified"])
        self.assertNotIn("subject_id", json.dumps(result))
        self.assertNotIn("hadm_id", json.dumps(result))
        self.assertNotIn("specimen_id", json.dumps({k:v for k,v in result.items() if k != "counts"}))

    def test_invalid_times_missing_values_optional_mismatch_and_suppression(self):
        self.panel(101, 1, 1, missing_po2=True)
        self.panel(102, 1, 2, ph=float("inf"))
        self.panel(103, 2, 3, time="2150-01-01")  # missing clock time
        self.panel(104, 3, 4, oxygen=50)
        self.event(104, 3, 4, 50815, 2, "L/min", time="2150-01-01 08:01:00")
        self.panel(105, 4, 5, oxygen=150)
        result = self.audit()
        self.assertEqual(result["counts"]["eligible_admissions"], 2)
        self.assertEqual(result["counts"]["excluded_events"]["invalid_event_time"], 4)
        self.assertEqual(result["counts"]["rejected_specimens"]["missing_required_item"], 1)
        self.assertEqual(result["counts"]["rejected_specimens"]["invalid_required_value_or_unit"], 1)
        self.assertIsNone(result["measurements"]["ph"]["summary"])
        self.assertEqual(result["oxygen_context"]["oxygen_percent_known"], 1)
        self.assertEqual(result["oxygen_context"]["flow_known"], 0)

    def test_bad_cohort_inputs_and_dictionary_fail_closed(self):
        for prefixes,hours in [((),24), (((10,"J18%"),),24), (((True,"J18"),),24),
                               (((10,"J18"),),True), (((10,"J18"),),0), (((10,"J18"),),169)]:
            with self.subTest(prefixes=prefixes,hours=hours):
                with self.assertRaises(ValueError):
                    self.audit(prefixes,hours)
        empty = self.audit(((10, "Z99"),))
        self.assertEqual(empty["counts"]["coded_admissions"], 0)
        self.assertIsNone(empty["measurements"]["ph"]["summary"])
        self.db.execute("UPDATE lab_items SET label='Wrong item' WHERE itemid=50818")
        with self.assertRaises(ValueError):
            self.audit()

    def test_optional_context_quality_and_code_normalization(self):
        self.populate()
        result = self.audit(((9,"486"),(10,"j18.9"),(10,"J189")))
        self.assertEqual(result["cohort"]["icd_prefixes"], [{"version":9,"prefix":"486"},{"version":10,"prefix":"J189"}])
        self.assertEqual(result["optional_context_quality"]["oxygen_percent"], {"duplicate":1,"missing":1,"valid":2})
        self.assertEqual(result["optional_context_quality"]["flow"], {"missing":3,"valid":1})
        self.assertEqual(result["optional_context_quality"]["intubation_field"], {"missing":3,"valid":1})
        with self.assertRaises(ValueError):
            self.audit(((10,"ß"),))

    def test_cli_emits_only_aggregate_data(self):
        from contextlib import redirect_stdout
        from io import StringIO
        from tools.mimic_iv.__main__ import main
        self.populate()
        output = StringIO()
        with redirect_stdout(output):
            status = main(["arterial-audit","--database",str(self.path),"--prefix","9:486","--prefix","10:J18"])
        self.assertEqual(status, 0)
        body = json.loads(output.getvalue())
        self.assertEqual(body["schema"], "mimic-arterial-panel-audit/1")
        self.assertEqual(body["counts"]["eligible_admissions"], 4)
        self.assertNotIn("subject_id", output.getvalue())

    def test_invalid_extreme_chemistry_values_and_timestamp_bound(self):
        self.db.execute("UPDATE admissions SET admittime='9999-12-31 06:00:00' WHERE hadm_id=101")
        self.panel(101,1,1,time="9999-12-31 08:00:00")
        self.panel(102,1,2,co2=1e308)
        result = self.audit()
        self.assertEqual(result["counts"]["eligible_admissions"],1)
        self.assertEqual(result["counts"]["rejected_specimens"]["invalid_required_value_or_unit"],1)

    def test_read_snapshot_is_consistent_if_database_changes_mid_audit(self):
        from unittest.mock import patch
        from tools.mimic_iv.importer import open_readonly
        self.populate()
        self.db.execute("PRAGMA journal_mode=WAL").fetchone()
        changed = []
        def connected(path):
            reader = open_readonly(path)
            def on_sql(sql):
                if "FROM selected s JOIN lab_events" in sql and not changed:
                    with closing(sqlite3.connect(path)) as writer:
                        writer.execute("UPDATE lab_events SET valuenum=55 WHERE hadm_id=101 AND specimen_id=1 AND itemid=50818")
                        writer.commit()
                    changed.append(True)
            reader.set_trace_callback(on_sql)
            return reader
        with patch("tools.mimic_iv.arterial.open_readonly", side_effect=connected):
            first = self.audit()
        self.assertEqual(changed,[True])
        self.assertEqual(first["measurements"]["pco2"]["summary"]["median"],39)
        second = self.audit()
        self.assertEqual(second["measurements"]["pco2"]["summary"]["median"],42.5)

    def test_imported_synthetic_csv_round_trip_and_provenance(self):
        import csv
        import gzip
        from tools.mimic_iv.importer import SPECS, fields_for, build_database
        from tools.mimic_iv.arterial import arterial_panel_audit
        root = Path(self.temp.name) / "source"
        target = Path(self.temp.name) / "imported.sqlite3"
        rows = {table: [] for table, _, _ in SPECS.values()}
        rows["diagnosis_dictionary"] = [{"icd_code":"J189","icd_version":10,"long_title":"Synthetic fixture"}]
        rows["microbiology_events"] = [{"microevent_id":1,"subject_id":1,"hadm_id":101}]
        rows["icu_stays"] = [{"stay_id":1,"subject_id":1,"hadm_id":101}]
        rows["chart_items"] = [{"itemid":1,"label":"Synthetic vital"}]
        rows["chart_events"] = [{"subject_id":1,"hadm_id":101,"stay_id":1,"itemid":1,"charttime":AT,"valuenum":80}]
        rows["lab_items"] = [{"itemid":item,"label":label,"fluid":"Blood","category":"Blood Gas"}
                             for item,label in ITEMS.items()]
        for n in range(1,4):
            rows["patients"].append({"subject_id":n,"gender":"F"})
            rows["admissions"].append({"subject_id":n,"hadm_id":100+n,"admittime":"2150-01-01 06:00:00"})
            rows["diagnoses"].append({"subject_id":n,"hadm_id":100+n,"seq_num":1,"icd_code":"J189","icd_version":10})
            for k,(item,value,unit,text) in enumerate(((52033,"","", "ART."),(50820,7.3+.1*n,"units",""),
                    (50818,35+n,"mm Hg",""),(50821,70+5*n,"mm Hg",""),(50816,21,"%",""))):
                rows["lab_events"].append({"labevent_id":100*n+k,"subject_id":n,"hadm_id":100+n,
                    "specimen_id":n,"itemid":item,"charttime":AT,"valuenum":value,"valueuom":unit,"value":text})
        manifest = {"dataset":"Synthetic arterial source","version":"fixture","doi":"fixture",
                    "base_url":"https://example.invalid/","license":"fixture","files":{}}
        for relative,(table,spec,_) in SPECS.items():
            path = root / relative
            path.parent.mkdir(parents=True,exist_ok=True)
            with gzip.open(path,"wt",encoding="utf-8",newline="") as stream:
                writer=csv.DictWriter(stream,fieldnames=[name for name,_ in fields_for(spec)])
                writer.writeheader(); writer.writerows(rows[table])
            manifest["files"][relative]=hashlib.sha256(path.read_bytes()).hexdigest()
        build_database(root,target,manifest=manifest)
        result=arterial_panel_audit(target,((10,"J18"),))
        self.assertEqual(result["source"]["dataset"],"Synthetic arterial source")
        self.assertEqual(len(result["source_files"]),4)
        self.assertEqual(result["counts"]["eligible_admissions"],3)
        self.assertEqual(result["measurements"]["po2"]["summary"],{"min":75,"median":80,"max":85})
        self.assertEqual(result["oxygen_context"]["oxygen_percent_at_21"],3)
        self.assertTrue(result["oxygen_context"]["room_air_not_verified"])
