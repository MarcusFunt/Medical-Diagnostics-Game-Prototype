"""New legacy-model submissions must not borrow the reference diagnosis's evidence."""
from contextlib import closing
from pathlib import Path
import tempfile
import unittest
from authority import SQLiteAuthority
from port import Actor,Command
import clinical_cases as clinical
import patient_state as patient

class LegacyRubricTests(unittest.TestCase):
    def run_legacy(self,version,label, *, restore_old=False):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"fixture.sqlite3"
            authority=SQLiteAuthority(path,player_safe=True)
            actor=Actor("synthetic-learner");serial=0
            def send(target,revision,kind,payload):
                nonlocal serial
                serial+=1
                receipt=authority.execute(actor,Command(f"legacy-{serial}",target,revision,kind,payload))
                self.assertEqual(receipt.status,"committed")
                return receipt
            seed=next(s for s in range(100) if clinical.diagnoses(clinical.make_case(s,version)["clinical_model"])==["iron_deficiency_anemia"])
            case=send("catalog",None,"generate_clinical_case",{"seed":seed,"model_version":version})
            send("case:"+case.data["case_id"],None,"start_playthrough",{"playthrough_id":"synthetic-play"})
            def act(kind,payload):
                p=authority.project(actor,"synthetic-play")
                return send("synthetic-play",p.revision,kind,payload)
            for panel in ("cbc","ferritin"):
                act("order_clinical_investigation",{"test_id":panel})
            act("wait",{"duration_ms":3600000})
            ids=[e["id"] for e in authority.project(actor,"synthetic-play").data["clinical"]["evidence"]]
            act("submit_diagnosis",{"leading_diagnosis":label,"differential":[label],"evidence_ids":ids})
            debrief=authority.project(actor,"synthetic-play").data["debrief"]
            self.assertEqual(debrief["rubric_version"],"adult-dyspnoea-rubric/2")
            binding=debrief["dimensions"]["evidence_binding"]
            self.assertEqual(binding["status"],"supported" if label=="iron_deficiency_anemia" else "insufficient")
            self.assertEqual(binding["missing_diagnoses"],[] if label=="iron_deficiency_anemia" else [label])
            self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"],"correct" if label=="iron_deficiency_anemia" else "incorrect")
            self.assertEqual(SQLiteAuthority(path,player_safe=True).project(actor,"synthetic-play").data["debrief"],debrief)
            if restore_old:
                with closing(authority._connect()) as con,con:
                    state=authority._load_state(con)
                    play=state["plays"]["synthetic-play"]
                    play["submission"].pop("rubric_version")
                    play["debrief"]=clinical.grade(play,play["submission"])
                    authority._update_continuation(play)
                    authority._save_state(con,state)
                    old=play["debrief"]
                self.assertEqual(old["rubric_version"],"adult-dyspnoea-rubric-v1")
                self.assertEqual(old["dimensions"]["evidence_binding"]["status"],"supported")
                self.assertEqual(SQLiteAuthority(path,player_safe=True).project(actor,"synthetic-play").data["debrief"],old)
    def test_wrong_label_never_borrows_reference_support(self):
        for version in (patient.MODEL,patient.LAB_MODEL):
            with self.subTest(version=version):self.run_legacy(version,"pneumonia",restore_old=True)
    def test_correct_label_retains_supported_visible_evidence(self):
        for version in (patient.MODEL,patient.LAB_MODEL):
            with self.subTest(version=version):self.run_legacy(version,"iron_deficiency_anemia")
if __name__=="__main__":unittest.main()
