"""Fictional two-draw serial audit fixtures; no patient records."""
import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from tools.mimic_iv.importer import create_schema, SCHEMA_VERSION
from platform_tests.test_mimic_paired_audit import CBC,CHEM

BASE="2150-01-01 08:00:00"
FOLLOW="2150-01-01 14:00:00"

class SerialPanelAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"fixture.sqlite3"
        self.db=sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        create_schema(self.db)
        self.db.executemany("INSERT INTO metadata VALUES (?,?)",[
            ("schema_version",SCHEMA_VERSION),("dataset","Synthetic engineering fixture"),
            ("dataset_version","test"),("doi","fixture"),("license","fixture")])
        self.db.executemany("INSERT INTO lab_items VALUES (?,?,?,?)",[
            (item,label,"Blood",category) for panel,category in ((CBC,"Hematology"),(CHEM,"Chemistry"))
            for item,(label,_,_) in panel.items()])
        self.serial=0
    def admission(self,hadm,subject,at="2150-01-01 06:00:00"):
        self.db.execute("INSERT INTO admissions(subject_id,hadm_id,admittime) VALUES (?,?,?)",(subject,hadm,at))
    def panel(self,hadm,subject,specimen,time=BASE,hb=11,missing=(),mchc_unit="g/dL"):
        for item,(_,unit,value) in CBC.items():
            if item in missing:continue
            self.serial+=1
            if item==51222:value=hb
            if item==51249:unit=mchc_unit
            self.db.execute("""INSERT INTO lab_events
                (labevent_id,subject_id,hadm_id,specimen_id,itemid,charttime,value,valuenum,valueuom)
                VALUES (?,?,?,?,?,?,?,?,?)""",(self.serial,subject,hadm,specimen,item,time,None,value,unit))
    def audit(self,baseline_hours=24,min_gap_hours=6,max_gap_hours=24):
        self.db.commit()
        self.assertIsNotNone(importlib.util.find_spec("tools.mimic_iv.serial"),"serial paired panel module not implemented")
        from tools.mimic_iv.serial import serial_panel_audit
        return serial_panel_audit(self.path,"cbc",baseline_hours=baseline_hours,
                                  min_gap_hours=min_gap_hours,max_gap_hours=max_gap_hours)

    def test_selects_first_eligible_same_admission_draw_and_one_pair_per_subject(self):
        for i in range(10):
            h=11000+i;s=22000+i
            self.admission(h,s)
            self.panel(h,s,33000+3*i,hb=10)
            # Too early; must not choose.
            self.panel(h,s,33001+3*i,time="2150-01-01 10:00:00",hb=20)
            self.panel(h,s,33002+3*i,time=FOLLOW,hb=10+i/2)
        self.admission(11100,22000,at="2150-01-02 06:00:00")
        self.panel(11100,22000,33900,time="2150-01-02 08:00:00",hb=10)
        self.panel(11100,22000,33901,time="2150-01-02 14:00:00",hb=40)
        r=self.audit()
        self.assertEqual(r["counts"]["eligible_admissions"],11)
        self.assertEqual(r["counts"]["selected_subjects"],10)
        m=r["measurements"]["hemoglobin"]
        self.assertEqual(m["paired_n"],10)
        self.assertEqual(m["baseline"]["median"],10)
        self.assertEqual(m["followup"]["median"],12.25)
        self.assertEqual(m["delta"]["median"],2.25)
        self.assertEqual(m["delta"]["max"],4.5)
        self.assertEqual(r["elapsed_hours"]["median"],6)
        payload=json.dumps(r)
        for marker in ("22000","33000","2150-01-01"):
            self.assertNotIn(marker,payload)

    def test_pair_never_crosses_admission_and_ties_rejected(self):
        self.admission(11200,22200)
        self.panel(11200,22200,33200,time=BASE)
        self.admission(11201,22200)
        self.panel(11201,22200,33201,time=FOLLOW)
        self.admission(11202,22202)
        self.panel(11202,22202,33202,time=BASE)
        self.panel(11202,22202,33203,time=BASE)
        self.panel(11202,22202,33204,time=FOLLOW)
        self.admission(11203,22203)
        self.panel(11203,22203,33205,time=BASE)
        self.panel(11203,22203,33206,time=FOLLOW)
        self.panel(11203,22203,33207,time=FOLLOW)
        r=self.audit()
        self.assertEqual(r["counts"]["selected_subjects"],0)
        self.assertEqual(r["counts"]["ambiguous_baseline_admissions"],1)
        self.assertEqual(r["counts"]["ambiguous_followup_admissions"],1)
        self.assertEqual(r["counts"]["admissions_without_eligible_followup"],2)

    def test_optional_requires_both_draws_and_small_groups_are_suppressed(self):
        self.admission(11300,22300)
        self.panel(11300,22300,33300,mchc_unit="%")
        self.panel(11300,22300,33301,time=FOLLOW,missing=(51277,))
        r=self.audit()
        self.assertEqual(r["counts"]["selected_subjects"],1)
        self.assertEqual(r["measurements"]["hemoglobin"]["paired_n"],1)
        self.assertIsNone(r["measurements"]["hemoglobin"]["delta"])
        self.assertIsNone(r["elapsed_hours"])
        self.assertEqual(r["measurements"]["mchc"]["paired_n"],0)
        self.assertEqual(r["measurements"]["rdw"]["paired_n"],0)
        self.assertEqual(r["measurements"]["rdw"]["baseline_only_n"],1)
        self.assertEqual(r["measurements"]["mchc"]["followup_only_n"],1)

    def test_invalid_followup_window_fails_closed(self):
        for args in ((0,6,24),(24,0,24),(24,25,24),(150,6,24),(24,True,24)):
            with self.subTest(args=args):
                with self.assertRaises(ValueError):self.audit(*args)

    def test_serial_cli_exclusive_aggregate_output(self):
        import subprocess
        import sys
        self.admission(11400,22400)
        self.panel(11400,22400,33400)
        self.panel(11400,22400,33401,time=FOLLOW)
        self.db.commit()
        target=Path(self.temp.name)/"serial.json"
        args=[sys.executable,"-m","tools.mimic_iv","serial-audit","--database",str(self.path),
              "--panel","cbc","--output",str(target)]
        first=subprocess.run(args,capture_output=True,text=True)
        self.assertEqual(first.returncode,0,first.stderr)
        content=target.read_bytes()
        self.assertEqual(json.loads(content)["counts"]["selected_subjects"],1)
        self.assertNotIn(b"22400",content)
        repeated=subprocess.run(args,capture_output=True,text=True)
        self.assertNotEqual(repeated.returncode,0)
        self.assertEqual(target.read_bytes(),content)

    def test_timing_bounds_and_negative_paired_delta(self):
        for i in range(10):
            self.admission(11500+i,22500+i)
            self.panel(11500+i,22500+i,33500+3*i,hb=15)
            self.panel(11500+i,22500+i,33501+3*i,time="2150-01-02 08:00:00",hb=11)
            self.panel(11500+i,22500+i,33502+3*i,time="2150-01-03 08:00:00",hb=50)
        r=self.audit(baseline_hours=24,min_gap_hours=6,max_gap_hours=24)
        self.assertEqual(r["counts"]["selected_subjects"],10)
        self.assertEqual(r["elapsed_hours"]["median"],24)
        self.assertEqual(r["measurements"]["hemoglobin"]["delta"]["median"],-4)
