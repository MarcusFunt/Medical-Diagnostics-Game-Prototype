from pathlib import Path
import tempfile
import unittest
from authority import SQLiteAuthority
from port import Actor,Command
import autoimmune_pathology as immune
import autoimmune_catalog as catalog
import autoimmune_population as population
import clinical_cases as cases

class AutoimmuneGameplayTests(unittest.TestCase):
    def test_release_restore_grade(self):
        indices=[0,next(i for i,r in enumerate(immune.ROWS) if r[0]=="nmdar"),
                 next(i for i,r in enumerate(immune.ROWS) if r[0]=="coeliac_iga_low"),
                 len(immune.ROWS)+len(immune.CONTROLS)-1]
        for seed in indices:
            with self.subTest(seed=seed),tempfile.TemporaryDirectory() as temp:
                path=Path(temp)/"immune.sqlite3"
                auth=SQLiteAuthority(path,player_safe=True)
                actor=Actor("learner")
                serial=0
                def send(target,revision,kind,payload):
                    nonlocal serial
                    serial+=1
                    result=auth.execute(actor,Command(str(serial),target,revision,kind,payload))
                    self.assertIn(result.status,{"committed","case_exists"},result)
                    return result
                generated=send("catalog",None,"generate_clinical_case",{"seed":seed,"model_version":population.VERSION})
                play="immune-"+str(seed)
                send("case:"+generated.data["case_id"],None,"start_playthrough",{"playthrough_id":play})
                def command(kind,payload):
                    return send(play,auth.project(actor,play).revision,kind,payload)
                model=cases.make_case(seed,population.VERSION)["clinical_model"]
                anchor=model["phenotype"]["anchor"] or "ana"
                command("clinical_examine",{"exam_id":"immune_focused_exam"})
                for panel in ("ai_organ_context","ai_single_"+anchor):
                    command("order_clinical_investigation",{"test_id":panel})
                command("wait",{"duration_ms":86400000})
                before=auth.project(actor,play)
                items=before.data["clinical"]["evidence"]
                evidence=[e for e in items if e["kind"] in {"investigation","examination"}]
                self.assertEqual(len(evidence),3)
                auth=SQLiteAuthority(path,player_safe=True)
                self.assertEqual(before,auth.project(actor,play))
                truth=cases.diagnoses(model)[0]
                command("submit_diagnosis",{"leading_diagnosis":truth,"differential":[truth],
                       "concurrent_diagnoses":[],"evidence_ids":[e["id"] for e in evidence]})
                debrief=auth.project(actor,play).data["debrief"]
                self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"],"correct")
                self.assertEqual(debrief["dimensions"]["evidence_binding"]["status"],"supported")

if __name__=="__main__":unittest.main()
