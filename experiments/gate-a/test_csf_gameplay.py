from pathlib import Path
import tempfile
import unittest
from authority import SQLiteAuthority
from port import Actor,Command
import csf_population as population
import clinical_cases as cases

class CSFGameplayTests(unittest.TestCase):
    def test_release_restore_grade(self):
        for seed in (0,10,12,16,18,19,21):
            with self.subTest(seed=seed),tempfile.TemporaryDirectory() as temp:
                path=Path(temp)/"csf.sqlite3"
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
                play="csf-"+str(seed)
                send("case:"+generated.data["case_id"],None,"start_playthrough",{"playthrough_id":play})
                def command(kind,payload):
                    return send(play,auth.project(actor,play).revision,kind,payload)
                model=cases.make_case(seed,population.VERSION)["clinical_model"]
                command("clinical_examine",{"exam_id":"csf_neuro_exam"})
                panels=["csf_cells","csf_chemistry"]
                if seed in (10,12,21):panels.append("csf_intrathecal")
                if seed==12:panels.append("csf_neural")
                if seed==18:panels.append("csf_pressure")
                for panel in panels:command("order_clinical_investigation",{"test_id":panel})
                command("wait",{"duration_ms":86400000})
                before=auth.project(actor,play)
                evidence=[e for e in before.data["clinical"]["evidence"] if e["kind"] in {"investigation","examination"}]
                self.assertEqual(len(evidence),1+len(panels))
                auth=SQLiteAuthority(path,player_safe=True)
                self.assertEqual(before,auth.project(actor,play))
                truth=cases.diagnoses(model)[0]
                command("submit_diagnosis",{"leading_diagnosis":truth,"differential":[truth],
                       "concurrent_diagnoses":[],"evidence_ids":[e["id"] for e in evidence]})
                debrief=auth.project(actor,play).data["debrief"]
                self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"],"correct")
                self.assertEqual(debrief["dimensions"]["evidence_binding"]["status"],"supported")

if __name__=="__main__":unittest.main()
