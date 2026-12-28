from pathlib import Path
import tempfile
import unittest
from authority import SQLiteAuthority
from port import Actor, Command
import whole_body_cases as whole
import whole_body_v27_cases as cases

class RespiratoryAcidBaseGameplay(unittest.TestCase):
    def test_release_restore_grade(self):
        for seed in range(len(cases.SCENARIOS)):
            with self.subTest(seed=seed), tempfile.TemporaryDirectory() as temp:
                path = Path(temp)/"acid-base.sqlite3"
                auth = SQLiteAuthority(path, player_safe=True)
                actor = Actor("learner")
                serial = 0
                def send(target, revision, kind, payload):
                    nonlocal serial
                    serial += 1
                    result = auth.execute(actor, Command(str(serial), target, revision, kind, payload))
                    self.assertIn(result.status, {"committed", "case_exists"}, result)
                    return result
                generated = send("catalog", None, "generate_clinical_case", {"seed":seed, "model_version":whole.VERSION_V10})
                play = "acid-base-"+str(seed)
                send("case:"+generated.data["case_id"], None, "start_playthrough", {"playthrough_id":play})
                def command(kind,payload):
                    return send(play, auth.project(actor,play).revision, kind, payload)
                for panel in (*cases.REQUIRED[seed], "respiratory_acid_base"):
                    command("order_clinical_investigation", {"test_id":panel})
                command("wait", {"duration_ms":1800000})
                before = auth.project(actor,play)
                evidence = [e for e in before.data["clinical"]["evidence"] if e["kind"] == "investigation"]
                self.assertEqual(len(evidence), len(cases.REQUIRED[seed])+1)
                auth = SQLiteAuthority(path, player_safe=True)
                self.assertEqual(before, auth.project(actor,play))
                truth = sorted(whole.truth(whole.profile(seed,whole.VERSION_V10)))
                command("submit_diagnosis", {"leading_diagnosis":truth[0], "differential":[truth[0]],
                        "concurrent_diagnoses":truth[1:], "evidence_ids":[e["id"] for e in evidence]})
                debrief = auth.project(actor,play).data["debrief"]
                self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"], "correct")
                self.assertEqual(debrief["dimensions"]["evidence_binding"]["status"], "supported")

if __name__ == "__main__":
    unittest.main()
