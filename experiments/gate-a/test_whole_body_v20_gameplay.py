"""Playable acceptance for each v20 case pattern and both iron histories."""
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor, Command
import whole_body_cases as whole


class V20GameplayTests(unittest.TestCase):
    def test_patterns_release_grade_and_restore(self):
        panels = (("cbc", "iron_studies", "crp"), ("cbc", "chemistry"),
                  ("bnp", "echo_measurements", "chemistry"), ("chemistry", "abg"),
                  ("cbc", "chemistry", "nutritional_vitamin_markers",
                   "nutritional_functional_markers"))
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "v20.sqlite3"
            auth = SQLiteAuthority(path, player_safe=True)
            actor = Actor("learner")
            serial = 0

            def send(target, revision, kind, payload):
                nonlocal serial
                serial += 1
                receipt = auth.execute(actor, Command(str(serial), target, revision, kind, payload))
                self.assertIn(receipt.status, {"committed", "case_exists"}, receipt)
                return receipt

            for seed in range(6):
                with self.subTest(seed=seed):
                    model = whole.profile(seed, whole.VERSION_V3)
                    generated = send("catalog", None, "generate_clinical_case",
                                     {"seed": seed, "model_version": whole.VERSION_V3})
                    play = "v20-" + str(seed)
                    send("case:" + generated.data["case_id"], None, "start_playthrough",
                         {"playthrough_id": play})
                    def command(kind, payload):
                        send(play, auth.project(actor, play).revision, kind, payload)
                    command("ask_patient", {"question": "What is your past medical history?"})
                    for panel in panels[seed % 5]:
                        command("order_clinical_investigation", {"test_id": panel})
                    command("wait", {"duration_ms": 7200000})
                    before = auth.project(actor, play)
                    evidence = before.data["clinical"]["evidence"]
                    self.assertEqual(len([e for e in evidence if e["kind"] == "investigation"]),
                                     len(panels[seed % 5]))
                    auth = SQLiteAuthority(path, player_safe=True)
                    self.assertEqual(auth.project(actor, play), before)
                    truth = sorted(whole.truth(model))
                    command("submit_diagnosis", {"leading_diagnosis": truth[0],
                        "differential": [truth[0]], "concurrent_diagnoses": truth[1:],
                        "evidence_ids": [e["id"] for e in evidence]})
                    debrief = auth.project(actor, play).data["debrief"]
                    self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"], "correct")
                    self.assertEqual(debrief["dimensions"]["evidence_binding"]["status"], "supported")
                    self.assertEqual(debrief["dimensions"]["test_selection"]["status"], "core_released")


if __name__ == "__main__":
    unittest.main()