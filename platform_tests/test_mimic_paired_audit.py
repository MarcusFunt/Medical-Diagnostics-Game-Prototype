"""Offline fictional fixtures for same-draw paired panel and aggregate audit."""
from contextlib import closing
import importlib.util
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest

from tools.mimic_iv.importer import create_schema, SCHEMA_VERSION

CBC={
51222:("Hemoglobin","g/dL",11),51221:("Hematocrit","%",33),
51279:("Red Blood Cells","m/uL",4),51250:("MCV","fL",80),
51301:("White Blood Cells","K/uL",8),51265:("Platelet Count","K/uL",200),
51248:("MCH","pg",27),51249:("MCHC","g/dL",33),51277:("RDW","%",12),
}
CHEM={
50983:("Sodium","mEq/L",140),50971:("Potassium","mEq/L",4),
50902:("Chloride","mEq/L",103),50882:("Bicarbonate","mEq/L",24),
50912:("Creatinine","mg/dL",1),51006:("Urea Nitrogen","mg/dL",20),
50931:("Glucose","mg/dL",100),50868:("Anion Gap","mEq/L",13),
50862:("Albumin","g/dL",4),
}
AT="2150-01-01 08:00:00"

class PairedPanelAuditTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"fictional.sqlite3"
        self.db=sqlite3.connect(self.path)
        self.addCleanup(self.db.close)
        create_schema(self.db)
        self.db.executemany("INSERT INTO metadata VALUES (?,?)",[
            ("schema_version",SCHEMA_VERSION),("dataset","Synthetic engineering fixture"),
            ("dataset_version","test"),("doi","fixture"),("license","fixture")])
        self.db.executemany("INSERT INTO lab_items VALUES (?,?,?,?)",[
            (i,label,"Blood",category) for panel,category in ((CBC,"Hematology"),(CHEM,"Chemistry"))
            for i,(label,_,_) in panel.items()])
        self.serial=0

    def admission(self,hadm,subject,code="D509",at="2150-01-01 06:00:00"):
        self.db.execute("INSERT INTO admissions(subject_id,hadm_id,admittime) VALUES (?,?,?)",(subject,hadm,at))
        self.db.execute("INSERT INTO diagnoses(subject_id,hadm_id,seq_num,icd_code,icd_version) VALUES (?,?,?,?,?)",
                        (subject,hadm,1,code,10))

    def event(self,hadm,subject,specimen,item,value,unit,time=AT):
        self.serial+=1
        self.db.execute("""INSERT INTO lab_events
            (labevent_id,subject_id,hadm_id,specimen_id,itemid,charttime,value,valuenum,valueuom)
            VALUES (?,?,?,?,?,?,?,?,?)""",(self.serial,subject,hadm,specimen,item,time,None,value,unit))

    def panel(self,hadm,subject,specimen,table=CBC,time=AT,changes=None,missing=()):
        for item,(_,unit,value) in table.items():
            if item in missing:continue
            val,u,t=(changes or {}).get(item,(value,unit,time))
            self.event(hadm,subject,specimen,item,val,u,t)

    def audit(self,kind="cbc",prefixes=(),hours=24):
        self.db.commit()
        self.assertIsNotNone(importlib.util.find_spec("tools.mimic_iv.paired"),"paired audit module not implemented")
        from tools.mimic_iv.paired import paired_panel_audit
        return paired_panel_audit(self.path,kind,prefixes,hours=hours)

    def test_strict_draw_matching_and_subject_independence(self):
        for i in range(10):
            self.admission(10001+i,20001+i)
            self.panel(10001+i,20001+i,30001+i,changes={51222:(8+i/2,"g/dL",AT)})
        # One repeat subject with later complete admission and different result.
        self.admission(10021,20001,at="2150-01-02 06:00:00")
        self.panel(10021,20001,30021,time="2150-01-02 08:00:00",
                   changes={51222:(50,"g/dL","2150-01-02 08:00:00")})
        # Required item mismatch, wrong subject, missing specimen and wrong units.
        self.admission(10031,20031)
        self.panel(10031,20031,30031,changes={51250:(80,"fL","2150-01-01 08:01:00")})
        self.admission(10032,20032)
        self.panel(10032,20032,30032,changes={51222:(11,"g/L",AT)})
        self.admission(10033,20033)
        self.panel(10033,29999,30033)
        self.admission(10034,20034)
        self.panel(10034,20034,None)
        self.admission(10035,20035)
        self.panel(10035,20035,30035)
        self.event(10035,20035,30035,51222,17,"g/dL")
        self.admission(10036,20036)
        self.panel(10036,20036,30036)
        self.panel(10036,20036,30037)
        result=self.audit()
        c=result["counts"]
        self.assertEqual(c["cohort_admissions"],17)
        self.assertEqual(c["cohort_subjects"],16)
        self.assertEqual(c["eligible_admissions"],11)
        self.assertEqual(c["selected_subjects"],10)
        self.assertEqual(c["ambiguous_first_admissions"],1)
        self.assertEqual(c["rejected_specimens"],{
            "duplicate_required_item":1,"invalid_required_value_or_unit":1,"mismatched_required_time":1})
        self.assertEqual(c["excluded_events"],{"missing_specimen_id":9,"wrong_subject":9})
        hb=result["measurements"]["hemoglobin"]
        self.assertEqual(hb["n"],10)
        self.assertEqual(hb["summary"]["median"],10.25)
        self.assertEqual(hb["summary"]["max"],12.5)
        payload=json.dumps(result)
        for marker in ("20001","30001","2150-01-01","subject_id","specimen_id","hadm_id"):
            # Exclusion reason missing_specimen_id is an aggregate field, not a row identifier.
            if marker == "specimen_id":continue
            self.assertNotIn(marker,payload)

    def test_optional_missing_duplicate_mismatch_and_small_group_suppression(self):
        self.admission(10101,20101,"D509")
        self.panel(10101,20101,30101,missing=(51277,),changes={
            51249:(33,"%",AT),51248:(27,"pg","2150-01-01 08:01:00")})
        result=self.audit(prefixes=((10,"D50"),))
        self.assertEqual(result["counts"]["selected_subjects"],1)
        self.assertIsNone(result["measurements"]["hemoglobin"]["summary"])
        self.assertTrue(all(x["correlation"] is None for x in result["paired_measurements"]))
        self.assertEqual(result["optional_quality"]["rdw"],{"missing":1})
        self.assertEqual(result["optional_quality"]["mch"],{"mismatched_time":1})
        self.assertEqual(result["optional_quality"]["mchc"],{"invalid_value_or_unit":1})
        self.assertEqual(result["measurements"]["mchc"]["n"],0)
        self.assertIsNone(result["measurements"]["mchc"]["summary"])

    def test_chemistry_requires_same_specimen_and_coded_scope(self):
        self.admission(10201,20201,"N179")
        self.panel(10201,20201,30201,CHEM,missing=(50912,))
        self.event(10201,20201,30202,50912,1,"mg/dL")
        self.admission(10202,20202,"D509")
        self.panel(10202,20202,30203,CHEM)
        result=self.audit("chemistry",prefixes=((10,"N17"),))
        self.assertEqual(result["counts"]["cohort_admissions"],1)
        self.assertEqual(result["counts"]["selected_subjects"],0)
        self.assertEqual(result["counts"]["rejected_specimens"]["missing_required_item"],2)

    def test_incompatible_dictionary_is_rejected(self):
        self.db.execute("UPDATE lab_items SET fluid='Urine' WHERE itemid=51222")
        with self.assertRaisesRegex(ValueError,"dictionary"):
            self.audit()

    def test_invalid_scope_is_rejected(self):
        for kind,prefixes,hours in (("future",(),24),("cbc",((10,"D%"),),24),("cbc",(),0),("cbc",(),True)):
            with self.subTest(kind=kind,prefixes=prefixes,hours=hours):
                with self.assertRaises(ValueError):
                    self.audit(kind,prefixes,hours)

    def test_cross_admission_specimen_identity_collision_is_rejected(self):
        self.admission(10501,20501)
        self.admission(10502,20502)
        self.panel(10501,20501,39999)
        self.panel(10502,20502,39999)
        result=self.audit()
        self.assertEqual(result["counts"]["selected_subjects"],0)
        self.assertEqual(result["counts"]["rejected_specimens"],{"ambiguous_specimen_identity":2})

    def test_subject_tied_earliest_complete_panel_is_excluded(self):
        self.admission(10301,20301)
        self.admission(10302,20301)
        self.panel(10301,20301,30301)
        self.panel(10302,20301,30302)
        result=self.audit()
        self.assertEqual(result["counts"]["eligible_admissions"],2)
        self.assertEqual(result["counts"]["eligible_subjects"],1)
        self.assertEqual(result["counts"]["ambiguous_first_subjects"],1)
        self.assertEqual(result["counts"]["selected_subjects"],0)

    def test_actual_paired_correlation_and_constant_suppression(self):
        for i in range(10):
            self.admission(11000+i,21000+i)
            self.panel(11000+i,21000+i,31000+i,changes={
                51222:(8+i/2,"g/dL",AT),51221:(24+1.5*i,"%",AT)})
        result=self.audit()
        paired={(x["left"],x["right"]):x for x in result["paired_measurements"]}
        self.assertEqual(paired[("hemoglobin","hematocrit")]["correlation"],1.0)
        self.assertEqual(paired[("hemoglobin","mcv")]["n"],10)
        self.assertIsNone(paired[("hemoglobin","mcv")]["correlation"])

    def test_cli_writes_new_aggregate_without_overwrite(self):
        import subprocess
        import sys
        self.admission(10601,20601)
        self.panel(10601,20601,30601)
        self.db.commit()
        target=Path(self.temp.name)/"aggregate.json"
        args=[sys.executable,"-m","tools.mimic_iv","paired-audit","--database",str(self.path),
              "--panel","cbc","--output",str(target)]
        response=subprocess.run(args,capture_output=True,text=True)
        self.assertEqual(response.returncode,0,response.stderr)
        content=target.read_bytes()
        self.assertEqual(json.loads(content)["counts"]["selected_subjects"],1)
        self.assertNotIn(b"20601",content)
        repeated=subprocess.run(args,capture_output=True,text=True)
        self.assertNotEqual(repeated.returncode,0)
        self.assertEqual(target.read_bytes(),content)

    def test_outside_window_duplicate_does_not_make_specimen_look_unique(self):
        self.admission(10701,20701)
        self.panel(10701,20701,30701)
        # Repeated observation on the same specimen outside admission window:
        # filtering it out first must not manufacture a unique draw.
        self.event(10701,20701,30701,51222,17,"g/dL","2150-01-03 08:00:00")
        result=self.audit()
        self.assertEqual(result["counts"]["selected_subjects"],0)
        self.assertEqual(result["counts"]["rejected_specimens"],{"duplicate_required_item":1})
        self.assertEqual(result["counts"]["excluded_events"],{"outside_window":1})

    def test_invalid_times_and_duplicate_optional_are_not_promoted(self):
        self.admission(10801,20801)
        self.panel(10801,20801,30801,changes={51222:(11,"g/dL","not-a-time")})
        self.admission(10802,20802)
        self.panel(10802,20802,30802)
        self.event(10802,20802,30802,51248,29,"pg")
        result=self.audit()
        self.assertEqual(result["counts"]["selected_subjects"],1)
        self.assertEqual(result["counts"]["excluded_events"],{"invalid_event_time":1})
        self.assertEqual(result["counts"]["rejected_specimens"],{"mismatched_required_time":1})
        self.assertEqual(result["optional_quality"]["mch"],{"duplicate":1})
        self.assertEqual(result["measurements"]["mch"]["n"],0)
