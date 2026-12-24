"""Nine-family version-pinned practice and new measured panels."""
from collections import Counter
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import clinical_laboratory as lab
import measurement_uncertainty as noise
import patient_state as patient
import hepatic_pathology as hepatic

VERSION="mixed-practice/4"


class ComprehensivePracticeTests(unittest.TestCase):
    def seed_for(self,family):
        return next(seed for seed in range(500) if clinical.make_practice_case(seed,VERSION)["clinical_model"]["version"]==family)
    def open(self,family):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"game.sqlite"
        self.a=SQLiteAuthority(self.path,player_safe=True)
        self.actor=Actor("comprehensive-learner")
        self.serial=0
        seed=self.seed_for(family)
        self.case=clinical.make_practice_case(seed,VERSION)
        self.send("catalog",None,"generate_clinical_case",{"seed":seed,"practice_version":VERSION})
        self.send("case:"+self.case["case_id"],None,"start_playthrough",{"playthrough_id":"practice"})
    def send(self,target,revision,kind,payload,expected="committed"):
        self.serial+=1
        r=self.a.execute(self.actor,Command("practice4-"+str(self.serial),target,revision,kind,payload))
        self.assertEqual(r.status,expected,r)
        return r
    def view(self):
        return self.a.project(self.actor,"practice")
    def act(self,kind,payload,expected="committed"):
        return self.send("practice",self.view().revision,kind,payload,expected)

    def test_comprehensive_seed_families_and_old_versions_unchanged(self):
        counts=Counter()
        for seed in range(1800):
            q=clinical.make_practice_case(seed,VERSION)
            counts[q["clinical_model"]["version"]]+=1
            self.assertEqual(q,clinical.make_practice_case(seed,VERSION))
            if seed<30:
                for old in ("mixed-practice/1","mixed-practice/2","mixed-practice/3"):
                    self.assertNotEqual(q["case_id"],clinical.make_practice_case(seed,old)["case_id"])
        self.assertEqual(set(counts),set(clinical.EXPANDED_PRACTICE_FAMILIES)|{
            patient.CARDIAC_MODEL,patient.HEPATIC_MODEL,patient.CARDIORENAL_MODEL})
        self.assertTrue(all(140<n<260 for n in counts.values()),counts)
        self.assertNotIn(patient.CARDIORENAL_MODEL,clinical.EXPANDED_PRACTICE_FAMILIES)

    def test_new_measurements_bind_actual_rounded_values_and_keep_ideal_unchanged(self):
        for family,panels in ((patient.CARDIAC_MODEL,("bnp",)),
                              (patient.HEPATIC_MODEL,("liver_enzymes","bilirubin_fractionation")),
                              (patient.CARDIORENAL_MODEL,("bnp","renal_function"))):
            changed=0
            seeds=[s for s in range(500) if clinical.make_practice_case(s,VERSION)["clinical_model"]["version"]==family][:30]
            for seed in seeds:
                case=clinical.make_practice_case(seed,VERSION);model=case["clinical_model"]
                snap=patient.snapshot(model,"p",case["case_version_id"],300000,2)
                for panel in panels:
                    ideal=lab.measure(snap["values"],model["sex"],panel=panel,model_version=family)
                    original=deepcopy(ideal)
                    key=noise.AcquisitionKey("p",case["case_version_id"],"order-"+panel,300000)
                    measured=noise.measure(ideal,panel,family,key)
                    self.assertEqual(ideal,original)
                    self.assertEqual(measured,noise.measure(ideal,panel,family,key))
                    m={e["name"]:e["value"] for e in measured["measurements"]}
                    if panel=="liver_enzymes":
                        self.assertAlmostEqual(m["ALT/ALP R ratio"],(m["ALT"]/40)/(m["Alkaline phosphatase"]/120),delta=.0051)
                    if panel=="bilirubin_fractionation":
                        self.assertAlmostEqual(m["Direct bilirubin"]+m["Indirect bilirubin"],m["Total bilirubin"],delta=.051)
                    changed+=ideal["measurements"]!=measured["measurements"]
                    stored=lab.capture(snap,"order-"+panel,panel,protocol=lab.measurement_protocol(case,panel))
                    self.assertEqual(stored["body"],measured)
            self.assertGreater(changed,0)

    def test_new_panels_restore_and_cross_family_choices_are_safe(self):
        for family,panels in ((patient.CARDIAC_MODEL,("bnp","echo_measurements")),
                              (patient.HEPATIC_MODEL,("liver_enzymes","bilirubin_fractionation")),
                              (patient.CARDIORENAL_MODEL,("renal_function","bnp","urine_sediment"))):
            self.open(family)
            projection=self.view().data["clinical"]
            self.assertEqual(projection["presentation"]["model_version"],VERSION)
            self.assertTrue({"hepatocellular_injury","systolic_pump_impairment","cardiac_associated_renal_impairment",
                              "acute_tubular_injury","ketotic_acidosis"} <= {x["id"] for x in projection["diagnosis_catalog"]})
            for panel in panels:
                self.act("order_clinical_investigation",{"test_id":panel})
            self.act("wait",{"duration_ms":3600000})
            evidence=self.view().data["clinical"]["evidence"]
            managed=[e for e in evidence if "acquisition" in e]
            self.assertTrue(managed)
            self.assertTrue(all(e["acquisition"]["method"].startswith("fictional-lab-variation/1:") for e in managed))
            self.a=SQLiteAuthority(self.path,player_safe=True)
            self.assertEqual(self.view().data["clinical"]["evidence"],evidence)
            wrong="cardiac_associated_renal_impairment" if family==patient.HEPATIC_MODEL else hepatic.CELLULAR
            self.act("submit_diagnosis",{"leading_diagnosis":wrong,"differential":[wrong],
                 "evidence_ids":[e["id"] for e in evidence]})
            after=self.view()
            self.assertEqual(after.data["debrief"]["dimensions"]["diagnostic_accuracy"]["status"],"incorrect")
            self.assertEqual(after.data["clinical"]["presentation"]["model_version"],family)

    def test_older_families_accept_union_choices_without_borrowed_support(self):
        for family in clinical.EXPANDED_PRACTICE_FAMILIES:
            self.open(family)
            self.act("submit_diagnosis",{"leading_diagnosis":hepatic.CELLULAR,
                 "differential":[hepatic.CELLULAR],"evidence_ids":[]})
            dimensions=self.view().data["debrief"]["dimensions"]
            self.assertEqual(dimensions["diagnostic_accuracy"]["status"],"incorrect")
            self.assertEqual(dimensions["evidence_binding"]["status"],"none_cited")


if __name__=="__main__":
    unittest.main()
