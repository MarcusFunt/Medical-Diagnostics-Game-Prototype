"""Fictional aggregate fixtures. Never compare or approve a real patient record."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import unittest

import clinical_population_audit as audit
import clinical_reference_comparison as compare
import patient_state as patient
from tools.mimic_iv.paired import PANELS

ROOT=Path(__file__).resolve().parents[2] if Path(__file__).parent.name=="gate-a" else Path.cwd()
REPORT_HASH="a"*64

def source_fixture(kind="cbc"):
    manifest=json.loads((ROOT/"tools/mimic_iv/manifest.json").read_text())
    fields={**PANELS[kind]["required"],**PANELS[kind]["optional"]}
    stats={}
    for key,(_,_,unit) in fields.items():
        stats[key]={"unit":unit,"n":12,"missing":0,"minimum_summary_subjects":10,
                    "summary":{"min":9,"p25":10,"median":11,"p75":12,"max":13}}
    if kind=="chemistry":
        for key,value in (("glucose",180.1559),("creatinine",1.131179)):
            stats[key]["summary"]={x:value for x in ("min","p25","median","p75","max")}
    paths=["hosp/admissions.csv.gz","hosp/diagnoses_icd.csv.gz","hosp/d_labitems.csv.gz","hosp/labevents.csv.gz"]
    return {"schema":"mimic-paired-panel-audit/1",
            "source":{"dataset":manifest["dataset"],"dataset_version":manifest["version"],
                      "doi":manifest["doi"],"license":manifest["license"]},
            "source_files":[{"path":p,"sha256":manifest["files"][p],"rows":100} for p in paths],
            "cohort":{"panel":kind,"hours_after_admission":24,"icd_prefixes":[],"all_admissions":True},
            "counts":{"cohort_admissions":20,"cohort_subjects":12,"selected_subjects":12},
            "measurements":stats}

class ReferenceDraftTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fictional=audit.audit([patient.VARIED_MODEL,patient.METABOLIC_MODEL],seed_count=30,times_ms=(0,7200000))

    def draft(self,source,version=None,time_ms=0):
        self.assertIsNotNone(importlib.util.find_spec("clinical_reference_draft"),"reference draft generator not implemented")
        from clinical_reference_draft import make_draft
        return make_draft(self.fictional,source,REPORT_HASH,version=version or patient.VARIED_MODEL,time_ms=time_ms)

    def test_explicit_cbc_units_and_review_gate(self):
        manifest,inventory=self.draft(source_fixture())
        self.assertTrue(manifest["mappings"])
        self.assertEqual(inventory["source_report_sha256"],REPORT_HASH)
        self.assertTrue(all(not row["review"]["approved"] for row in manifest["mappings"]))
        self.assertTrue(all(row["selection"]["version"]==patient.VARIED_MODEL and row["selection"]["time_ms"]==0 for row in manifest["mappings"]))
        hb=[m for m in manifest["mappings"] if m["selection"]["name"]=="Haemoglobin"]
        self.assertTrue(hb)
        self.assertTrue(all(m["reference"]["median"]==110 and m["reference"]["unit"]=="g/L" for m in hb))
        self.assertIn("red_cells",inventory["blocked_source_fields"])
        self.assertIn("rdw",inventory["blocked_source_fields"])
        report=compare.compare(self.fictional,manifest)
        self.assertTrue(all(row["status"]=="not_comparable" and row["reason"]=="explicit_mapping_review_required"
                            for row in report["comparisons"]))

    def test_chemistry_conversion_and_non_equivalent_exclusions(self):
        manifest,inventory=self.draft(source_fixture("chemistry"),patient.METABOLIC_MODEL)
        by_name={m["selection"]["name"]:m["reference"] for m in manifest["mappings"]}
        self.assertAlmostEqual(by_name["Glucose"]["median"],10,places=6)
        self.assertAlmostEqual(by_name["Creatinine"]["median"],100,places=6)
        self.assertEqual(by_name["Sodium"]["median"],11)
        self.assertEqual(by_name["Albumin"]["median"],110)
        self.assertNotIn("Serum total CO2",by_name)
        self.assertIn("bicarbonate",inventory["blocked_source_fields"])
        self.assertIn("anion_gap",inventory["blocked_source_fields"])

    def test_bad_provenance_units_or_summary_are_rejected(self):
        for change in (
                lambda x:x["source_files"][0].update(sha256="0"*64),
                lambda x:x["measurements"]["hemoglobin"].update(unit="g/L"),
                lambda x:x["measurements"]["hemoglobin"]["summary"].update(p25=99),
                lambda x:x["source"].update(dataset_version="wrong"),
                lambda x:x["measurements"]["hemoglobin"].update(n=13)):
            source=source_fixture()
            change(source)
            with self.assertRaises(ValueError):self.draft(source)

    def test_small_subject_summary_cannot_be_promoted(self):
        source=source_fixture()
        source["measurements"]["mchc"].update(n=9,missing=3,summary=None)
        manifest,inventory=self.draft(source)
        self.assertIn("mchc",inventory["blocked_source_fields"])
        self.assertFalse(any(m["selection"]["name"]=="MCHC" for m in manifest["mappings"]))
        source["measurements"]["mchc"]["summary"]={"min":1,"p25":1,"median":1,"p75":1,"max":1}
        with self.assertRaises(ValueError):self.draft(source)

    def test_unavailable_version_or_time_does_not_fall_back(self):
        with self.assertRaises(ValueError):self.draft(source_fixture(),"unknown")
        with self.assertRaises(ValueError):self.draft(source_fixture(),time_ms=300000)

    def test_cli_binds_source_bytes_and_refuses_overwrite(self):
        import hashlib
        import subprocess
        import sys
        import tempfile
        with tempfile.TemporaryDirectory() as td:
            td=Path(td)
            source_path=td/"source.json"
            audit_path=td/"audit.json"
            output=td/"mapping.json"
            inventory=td/"inventory.json"
            source_path.write_text(json.dumps(source_fixture()),encoding="utf-8")
            audit_path.write_text(json.dumps(self.fictional),encoding="utf-8")
            args=[sys.executable,str(Path(__file__).with_name("clinical_reference_draft.py")),
                  "--audit",str(audit_path),"--paired",str(source_path),"--version",patient.VARIED_MODEL,
                  "--time-ms","0","--output",str(output),"--inventory",str(inventory)]
            first=subprocess.run(args,cwd=ROOT,capture_output=True,text=True)
            self.assertEqual(first.returncode,0,first.stderr)
            manifest_bytes=output.read_bytes()
            info=json.loads(inventory.read_bytes())
            self.assertEqual(info["source_report_sha256"],hashlib.sha256(source_path.read_bytes()).hexdigest())
            self.assertTrue(all(not row["review"]["approved"] for row in json.loads(manifest_bytes)["mappings"]))
            second=subprocess.run(args,cwd=ROOT,capture_output=True,text=True)
            self.assertNotEqual(second.returncode,0)
            self.assertEqual(output.read_bytes(),manifest_bytes)
