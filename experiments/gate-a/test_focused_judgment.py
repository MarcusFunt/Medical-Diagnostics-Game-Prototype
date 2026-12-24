"""Focused judgment routes preserve old reference cases and allow evidence-bound deferral."""
import unittest
import clinical_cases as clinical
import clinical_generation as generation
import clinical_laboratory as lab
import patient_state as patient
from test_case_capabilities import fingerprint
from clinical_rubric_audit import run_case
from authority import SQLiteAuthority
from port import Actor,Command
import tempfile
from pathlib import Path

FORMATS={"adrenal":patient.ADRENAL_MODEL,"thyroid":patient.THYROID_MODEL,"nutrition":patient.NUTRITION_MODEL}

class FocusedJudgmentTests(unittest.TestCase):
    def test_explicit_new_route_only_changes_protocol_not_latent_profile(self):
        for name,family in FORMATS.items():
            v=f"focused-judgment/{name}/1"
            self.assertEqual(generation.ROUTES[f"new-judgment-{name}"].payload(123),{"seed":123,"practice_version":v})
            self.assertEqual(clinical.practice_families(v),(family,))
            for seed in range(10):
                old=clinical.make_case(seed,family);new=clinical.make_practice_case(seed,v)
                self.assertEqual(old["clinical_model"],new["clinical_model"])
                self.assertNotEqual(old["case_version_id"],new["case_version_id"])
                self.assertEqual(clinical.diagnosis_catalog_for(new["clinical_model"],v),{**clinical.diagnosis_catalog_for(old["clinical_model"]),clinical.DEFER:clinical.DEFER_LABEL})
                self.assertNotIn(clinical.DEFER,clinical.diagnosis_catalog_for(old["clinical_model"]))
                self.assertIn(v,lab.VARIATION_PRACTICE_VERSIONS)
                self.assertFalse(clinical.shared_practice_menu(new))
                self.assertIn("Focused",clinical.public_case(new)["label"])

    def test_pinned_protocol_acquisitions(self):
        expected={"adrenal":"70cad3d29271cb8e4531d87360282af14c583ade9015364caf70df20eb0417a8",
                  "thyroid":"599e661c861901c15ffc159df24fada85b60ffca6e3af0cdc8d9499729628e6a",
                  "nutrition":"39897a6a6d40a3cb3824140cab85013a96da5d92d707f0b1b43982f8dd2d341d"}
        for name,value in expected.items():
            v=f"focused-judgment/{name}/1"
            self.assertEqual(fingerprint([clinical.make_practice_case(s,v) for s in range(10)]),value)

    def test_real_authority_audit_preserves_evidence_bound_refusal(self):
        for name,(ambiguous,supported) in {"adrenal":(0,6),"thyroid":(3,0),"nutrition":(0,1)}.items():
            v=f"focused-judgment/{name}/1"
            for seed,status in [(ambiguous,"appropriate_uncertainty"),(supported,"incorrect")]:
                row=run_case(v,seed,comprehensive_history=True)
                self.assertFalse(row["issues"],row)
                self.assertEqual(row["deferral_status"],status,row)
                self.assertFalse(row["wrong_label_outside_focused_catalog"],row)
                self.assertEqual(row["wrong_with_evidence"]["accuracy"],"incorrect",row)

    def test_committed_deferral_cites_released_evidence_and_restores(self):
        for name,seed in [("adrenal",0),("thyroid",3),("nutrition",0)]:
            for cite in (False,True):
                with self.subTest(name=name,cite=cite),tempfile.TemporaryDirectory() as td:
                    v=f"focused-judgment/{name}/1";path=Path(td)/"fixture.sqlite3"
                    a=SQLiteAuthority(path,player_safe=True);actor=Actor("synthetic-rubric-learner");n=0
                    def send(target,revision,k,p,expected="committed"):
                        nonlocal n
                        n+=1;r=a.execute(actor,Command(f"audit-{n}",target,revision,k,p));self.assertEqual(r.status,expected,r);return r
                    g=send("catalog",None,"generate_clinical_case",{"seed":seed,"practice_version":v})
                    send("case:"+g.data["case_id"],None,"start_playthrough",{"playthrough_id":"synthetic-play"})
                    def view():return a.project(actor,"synthetic-play")
                    def act(k,p,expected="committed"):return send("synthetic-play",view().revision,k,p,expected)
                    initial=view();model=clinical.make_practice_case(seed,v)["clinical_model"]
                    self.assertEqual(initial.data["clinical"]["presentation"]["practice_version"],v)
                    self.assertEqual({e["id"] for e in initial.data["clinical"]["investigations"]},set(clinical.investigations_for(model)))
                    act("ask_patient",{"question":"What brings you in today?"})
                    for exam in clinical.examinations_for(model):act("clinical_examine",{"exam_id":exam})
                    for panel in clinical.investigations_for(model):act("order_clinical_investigation",{"test_id":panel})
                    act("wait",{"duration_ms":7200000})
                    act("ask_patient",{"question":"Any cough, fever, chest pain, shortness of breath, fatigue, phlegm, bleeding, urination, thirst, fluid intake, diet, medications, smoking, previous conditions, travel, when did it start, and what brings you in?"})
                    questions={"adrenal":["Have you had nausea, confusion, weight loss, skin darkening or salt cravings?"],"thyroid":["Have you felt unusually hot or cold, had weight changes, palpitations, bowel changes, trouble sleeping or concentrating?","Have you had a separate recent illness or tremor in your hands?"],"nutrition":["Have you had tingling in your hands or feet, trouble with balance, difficulty concentrating, or a sore tongue?"]}
                    for q in questions[name]:act("ask_patient",{"question":q})
                    ids=[e["id"] for e in view().data["clinical"]["evidence"]] if cite else []
                    act("submit_diagnosis",{"leading_diagnosis":clinical.DEFER,"differential":[clinical.DEFER,"pneumonia"],"evidence_ids":ids},"invalid_command")
                    act("submit_diagnosis",{"leading_diagnosis":clinical.DEFER,"differential":[clinical.DEFER],"evidence_ids":ids})
                    completed=view();self.assertEqual(completed.data["debrief"]["dimensions"]["diagnostic_accuracy"]["status"],"appropriate_uncertainty" if cite else "incorrect")
                    self.assertEqual(SQLiteAuthority(path,player_safe=True).project(actor,"synthetic-play"),completed)

if __name__=="__main__":unittest.main()
