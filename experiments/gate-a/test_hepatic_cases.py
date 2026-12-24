"""Playable fictional hepatobiliary family and scoped interview vocabulary."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor,Command
import hepatic_clinical as hepatic
import hepatic_population as population
import hepatic_pathology as mechanism
import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient

VERSION="adult-hepatic-v12"


class ModelDouble:
    supports_compound=True
    def __init__(self,result):
        self.result=result
        self.calls=[]
    def complete(self,purpose,context):
        self.calls.append((purpose,deepcopy(context)))
        return self.result


class HepaticCaseTests(unittest.TestCase):
    def open(self,seed,version=VERSION,model=None):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"game.sqlite"
        self.a=SQLiteAuthority(self.path,player_safe=True,luna=model)
        self.actor=Actor("hepatic-learner")
        self.serial=0
        self.case=clinical.make_case(seed,version)
        self.send("catalog",None,"generate_clinical_case",{"seed":seed,"model_version":version})
        self.send("case:"+self.case["case_id"],None,"start_playthrough",{"playthrough_id":"hepatic"})
    def send(self,target,revision,kind,payload,expected="committed"):
        self.serial+=1
        r=self.a.execute(self.actor,Command("hepatic-"+str(self.serial),target,revision,kind,payload))
        self.assertEqual(r.status,expected,r)
        return r
    def view(self):
        return self.a.project(self.actor,"hepatic")
    def act(self,kind,payload,expected="committed"):
        return self.send("hepatic",self.view().revision,kind,payload,expected)
    def private(self):
        with closing(self.a._connect()) as con:
            return deepcopy(self.a._load_state(con)["plays"]["hepatic"])

    def test_scoped_capabilities_and_pinned_phenotype(self):
        for seed in range(3):
            model=clinical.make_case(seed,VERSION)["clinical_model"]
            self.assertEqual(model["phenotype"],population.profile(seed)["phenotype"])
            self.assertEqual(tuple(clinical.investigations_for(model)),("liver_enzymes","bilirubin_fractionation"))
            self.assertEqual(tuple(clinical.examinations_for(model)),("general","abdomen"))
            for key in ("state.inr","state.albumin","state.bilirubin_clearance_fraction","state.arterial_ph"):
                self.assertNotIn(key,patient.values_at(model,0))
            changed=deepcopy(model);changed["phenotype"]["itch_report"]=not changed["phenotype"]["itch_report"]
            with self.assertRaises(ValueError):
                patient.values_at(changed,0)
        self.open(2)
        self.act("order_clinical_investigation",{"test_id":"cbc"},"invalid_command")
        self.act("clinical_examine",{"exam_id":"cardiovascular"},"invalid_command")
        unavailable=self.view().data["clinical"]["unavailable_modalities"]
        self.assertTrue(any("INR" in d["label"] for d in unavailable))
        self.act("ask_patient",{"question":"Have you been diagnosed with viral hepatitis?"})
        self.assertEqual(self.view().data["dialogue_history"][-1]["answer"],"I'm not sure about that.")

    def test_version_scoped_compound_interview_and_model_results(self):
        self.assertNotIn("itch",clinical.topic_ids())
        self.assertIn("itch",clinical.topic_ids(VERSION))
        model=clinical.make_case(2,VERSION)["clinical_model"]
        question="Have you had itching and dark urine and pale stools?"
        expected=["itch","dark_urine","pale_stool"]
        self.assertEqual(clinical.classify_many(question,VERSION),expected)
        self.open(2)
        self.act("ask_patient",{"question":question})
        turn=self.view().data["dialogue_history"][-1]
        self.assertEqual(turn["fact_refs"],expected)
        reports=population.symptom_report(model)
        for key in expected:
            self.assertIn(reports[key],turn["answer"])
        fake=ModelDouble({"status":"success","topic_ids":["pale_stool","itch","dark_urine"]})
        self.a.luna=fake
        self.act("ask_patient",{"question":question,"use_model":True})
        self.assertEqual(self.view().data["dialogue_history"][-1]["fact_refs"],expected)
        self.assertEqual(len(fake.calls),1)
        self.assertEqual(set(fake.calls[0][1]),{"question","topics"})
        self.assertEqual(fake.calls[0][1]["topics"],clinical.topic_ids(VERSION))
        self.open(0,patient.MULTIMODAL_MODEL,model=fake)
        self.act("ask_patient",{"question":"Have you had itching?","use_model":True},"dialogue_blocked")
        self.assertEqual(self.view().revision,0)
        self.assertEqual(fake.calls[-1][1]["topics"],clinical.topic_ids())

    def candidate(self):
        for seed in range(2,900,3):
            model=clinical.make_case(seed,VERSION)["clinical_model"]
            v=population.trajectory(model,300000)
            if (v["alt"]>40 and v["liver_r_ratio"]>=2 and v["alp"]>120 and v["ggt"]>48
                    and v["total_bilirubin"]>17 and v["direct_bilirubin"]>v["total_bilirubin"]/2):
                return seed
        self.fail("no synthetic marker combination")

    def test_acquisitions_grading_and_restore_match_released_body(self):
        self.open(self.candidate())
        orders={panel:self.act("order_clinical_investigation",{"test_id":panel}).data["order_id"]
                for panel in ("liver_enzymes","bilirubin_fractionation")}
        self.act("wait",{"duration_ms":3600000})
        private=self.private()
        expected_methods={"liver_enzymes":"authored-liver-enzymes/1",
                          "bilirubin_fractionation":"authored-bilirubin-fractionation/1"}
        for panel,order in orders.items():
            cap=private["clinical"]["orders"][order]["capture"]
            self.assertEqual(cap["acquisition"]["method"],expected_methods[panel])
            self.assertEqual(cap["acquisition"]["source_ms"],300000)
        evidence=self.view().data["clinical"]["evidence"]
        self.assertEqual(len(evidence),2)
        e,b=(dict((m["name"],m["value"]) for m in item["body"]["measurements"]) for item in evidence)
        self.assertAlmostEqual(e["ALT/ALP R ratio"],(e["ALT"]/40)/(e["Alkaline phosphatase"]/120),delta=.0051)
        self.assertAlmostEqual(b["Direct bilirubin"]+b["Indirect bilirubin"],b["Total bilirubin"],delta=.051)
        self.a=SQLiteAuthority(self.path,player_safe=True)
        self.assertEqual(self.view().data["clinical"]["evidence"],evidence)
        self.act("submit_diagnosis",{"leading_diagnosis":mechanism.CELLULAR,"differential":[mechanism.CELLULAR],
                 "concurrent_diagnoses":[mechanism.EXCRETION],"evidence_ids":[e["id"] for e in evidence]})
        grade=self.view().data["debrief"]
        self.assertEqual(grade["dimensions"]["diagnostic_accuracy"]["status"],"correct")
        self.assertEqual(grade["dimensions"]["evidence_binding"]["status"],"supported")
        self.a=SQLiteAuthority(self.path,player_safe=True)
        self.assertEqual(self.view().data["debrief"],grade)


if __name__=="__main__":
    unittest.main()
