"""Explicit, evidence-aware diagnostic deferral in a new fictional practice protocol."""
from pathlib import Path
from contextlib import closing
import tempfile
import unittest
from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import patient_state as patient

VERSION="mixed-practice/6"
DEFER="unresolved_assessment"

class JudgmentPracticeTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/"game.sqlite3";self.actor=Actor("synthetic-learner")
        self.auth=SQLiteAuthority(self.path,player_safe=True);self.serial=0
    def send(self,target,revision,kind,payload):
        self.serial+=1
        return self.auth.execute(self.actor,Command(str(self.serial),target,revision,kind,payload))
    def open(self,seed,version=VERSION):
        self.case=clinical.make_practice_case(seed,version)
        gen=self.send("catalog",None,"generate_clinical_case",{"seed":seed,"practice_version":version})
        self.assertIn(gen.status,("committed","case_exists"))
        self.play="synthetic-"+str(self.serial)
        self.assertEqual(self.send("case:"+gen.data["case_id"],None,"start_playthrough",{"playthrough_id":self.play}).status,"committed")
    def view(self):return self.auth.project(self.actor,self.play)
    def act(self,kind,payload,expected="committed"):
        result=self.send(self.play,self.view().revision,kind,payload)
        self.assertEqual(result.status,expected)
        return result
    def collect(self,*,history=True,exams=True):
        model=self.case["clinical_model"]
        if history:
            self.act("ask_patient",{"question":"What brings you in today?"})
            self.act("ask_patient",{"question":"Any cough, fever, shortness of breath, fatigue, phlegm, bleeding, thirst, fluid intake, medications or previous conditions?"})
        if exams:
            for exam in clinical.examinations_for(model): self.act("clinical_examine",{"exam_id":exam})
        for panel in clinical.investigations_for(model):self.act("order_clinical_investigation",{"test_id":panel})
        self.act("wait",{"duration_ms":7200000})
        return [e["id"] for e in self.view().data["clinical"]["evidence"]]
    def defer(self,ids,extra=(),expected="committed"):
        result=self.act("submit_diagnosis",{"leading_diagnosis":DEFER,"differential":[DEFER],
            "concurrent_diagnoses":list(extra),"evidence_ids":ids},expected)
        if expected=="committed":
            return self.view().data["debrief"]
    def test_new_route_only_and_replay_stable(self):
        for seed in range(100):
            a=clinical.make_practice_case(seed,"mixed-practice/5")
            b=clinical.make_practice_case(seed,VERSION)
            self.assertEqual(a["clinical_model"],b["clinical_model"])
            self.assertNotEqual(a["case_version_id"],b["case_version_id"])
            self.assertEqual(b,clinical.make_practice_case(seed,VERSION))
            self.assertNotIn(DEFER,clinical.diagnosis_catalog_for(a["clinical_model"],a["practice_version"]))
            self.assertIn(DEFER,clinical.diagnosis_catalog_for(b["clinical_model"],b["practice_version"]))
    def test_empty_workup_does_not_reward_deferral_and_no_concurrent_choice(self):
        self.open(22);self.defer([],("pneumonia",),expected="invalid_command")
        d=self.defer([])
        self.assertNotEqual(d["dimensions"]["diagnostic_accuracy"]["status"],"appropriate_uncertainty")
        self.assertEqual(d["dimensions"]["evidence_binding"]["status"],"none_cited")
    def test_labs_alone_do_not_justify_deferral_without_history_and_exams(self):
        self.open(22);ids=self.collect(history=False,exams=False)
        d=self.defer(ids)
        self.assertNotEqual(d["dimensions"]["diagnostic_accuracy"]["status"],"appropriate_uncertainty")
        self.assertTrue(d["dimensions"]["diagnostic_accuracy"]["missing_cited_examinations"])
        self.assertEqual(d["dimensions"]["diagnostic_accuracy"]["grounded_history_topics"],0)
    def test_no_deferral_in_saved_earlier_protocol(self):
        self.open(22,"mixed-practice/5")
        self.defer([],expected="invalid_command")
    def test_deferral_is_safe_in_every_family_and_preserves_no_citation(self):
        for family in clinical.practice_families(VERSION):
            with self.subTest(family=family):
                seed=next(s for s in range(500) if clinical.make_practice_case(s,VERSION)["clinical_model"]["version"]==family)
                self.open(seed)
                d=self.defer([])
                self.assertEqual(d["dimensions"]["evidence_binding"]["status"],"none_cited")
                self.assertNotEqual(d["dimensions"]["diagnostic_accuracy"]["status"],"appropriate_uncertainty")
                self.assertEqual(SQLiteAuthority(self.path,player_safe=True).project(self.actor,self.play).data["debrief"],d)
    def test_deferral_can_be_reasonable_but_cannot_ignore_support(self):
        # The exact seeds are fixed authored fictional scenarios, not clinical data.
        self.open(22);ids=self.collect()
        d=self.defer(ids)
        self.assertEqual(d["dimensions"]["diagnostic_accuracy"]["status"],"appropriate_uncertainty")
        self.assertEqual(d["dimensions"]["evidence_binding"]["status"],"not_assessed")
        self.assertEqual(SQLiteAuthority(self.path,player_safe=True).project(self.actor,self.play).data["debrief"],d)
        with closing(self.auth._connect()) as con:
            saved=self.auth._load_state(con)["plays"][self.play]
        tampered={**saved["submission"],"concurrent_diagnoses":["pneumonia"]}
        with self.assertRaises(ValueError):clinical.grade(saved,tampered)
        self.open(24);ids=self.collect()
        d=self.defer(ids)
        self.assertNotEqual(d["dimensions"]["diagnostic_accuracy"]["status"],"appropriate_uncertainty")
        self.assertTrue(d["dimensions"]["diagnostic_accuracy"]["available_supported_conclusions"])
        self.open(24);ids=self.collect()
        d=self.defer(ids[:1])
        self.assertEqual(d["dimensions"]["diagnostic_accuracy"]["status"],"incorrect")
        self.assertTrue(d["dimensions"]["diagnostic_accuracy"]["available_supported_conclusions"])
if __name__=="__main__":unittest.main()
