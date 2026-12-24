"""Regression cases for evidence-specific anaemia feedback."""
import copy
from contextlib import closing
from pathlib import Path
import tempfile
import unittest

import clinical_cases as clinical
import patient_state as patient
from authority import SQLiteAuthority
from port import Actor, Command


class AnaemiaRubricTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.db = Path(temporary.name) / "game.sqlite3"
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.actor = Actor("rubric-learner")
        self.sequence = 0

    def send(self, target, revision, kind, payload):
        self.sequence += 1
        result = self.authority.execute(self.actor, Command(
            f"rubric-{self.sequence}", target, revision, kind, payload))
        self.assertIn(result.status, ("committed", "case_exists"), result)
        return result

    def start(self, seed):
        created = self.send("catalog", None, "generate_clinical_case",
                            {"seed": seed, "model_version": patient.COMPOSED_MODEL})
        play = f"play-{self.sequence}"
        self.send("case:" + created.data["case_id"], None, "start_playthrough",
                  {"playthrough_id": play})
        return play

    def view(self, play):
        result = self.authority.project(self.actor, play)
        self.assertNotEqual(result.status, "restore_blocked")
        return result

    def act(self, play, kind, payload):
        return self.send(play, self.view(play).revision, kind, payload)

    def collect(self, play, panels, wait=3600000):
        for panel in panels:
            self.act(play, "order_clinical_investigation", {"test_id": panel})
        self.act(play, "wait", {"duration_ms": wait})
        return [e["id"] for e in self.view(play).data["clinical"]["evidence"]]

    def submit(self, play, leading, cited, concurrent=()):
        self.act(play, "submit_diagnosis", {"leading_diagnosis": leading,
                 "differential": [leading], "concurrent_diagnoses": list(concurrent),
                 "evidence_ids": cited})
        return self.view(play).data["debrief"]

    def test_wrong_claim_is_listed_even_if_reference_evidence_is_complete(self):
        play = self.start(0)
        cited = self.collect(play, ("cbc", "iron_studies"))
        debrief = self.submit(play, "pneumonia", cited)
        self.assertEqual(debrief["rubric_version"], "adult-anaemia-composition-rubric/2")
        binding = debrief["dimensions"]["evidence_binding"]
        self.assertEqual(binding["status"], "insufficient")
        self.assertIn("iron_deficiency_anemia", binding["supported_diagnoses"])
        self.assertEqual(binding["missing_diagnoses"], ["pneumonia"])

    def test_cbc_alone_is_not_complete_etiological_workup(self):
        play = self.start(2)
        cited = self.collect(play, ("cbc",), 900000)
        debrief = self.submit(play, "iron_deficiency_anemia", cited, ("anemia_of_inflammation",))
        self.assertEqual(debrief["dimensions"]["test_selection"]["status"], "incomplete")
        self.assertIn("iron_studies", debrief["dimensions"]["test_selection"]["missing_released"])
        self.assertIn("crp", debrief["dimensions"]["test_selection"]["missing_released"])

    def test_mixed_workup_and_supported_claims_are_distinct(self):
        play = self.start(2)
        self.act(play, "ask_patient", {"question": "Have you had joint pain or morning stiffness?"})
        cited = self.collect(play, ("cbc", "iron_studies", "crp"))
        debrief = self.submit(play, "iron_deficiency_anemia", cited, ("anemia_of_inflammation",))
        self.assertEqual(debrief["dimensions"]["test_selection"]["status"], "incomplete")
        self.assertIn("soluble_transferrin_receptor", debrief["dimensions"]["test_selection"]["missing_released"])
        self.assertEqual(debrief["dimensions"]["evidence_binding"]["status"], "partial")
        self.assertEqual(debrief["dimensions"]["evidence_binding"]["missing_diagnoses"],
                         ["iron_deficiency_anemia"])

    def test_visible_results_not_internal_roles_determine_new_feedback(self):
        play = self.start(0)
        cited = self.collect(play, ("cbc", "iron_studies"))
        self.submit(play, "iron_deficiency_anemia", cited)
        with closing(self.authority._connect()) as con:
            saved = copy.deepcopy(self.authority._load_state(con)["plays"][play])
        # Unit test the grading projection independently of the persistence guard:
        # obsolete tags must not override a visible observation in new rubrics.
        for item in saved["clinical"]["evidence"]:
            if item["label"] == "Iron studies":
                for m in item["body"]["measurements"]:
                    if m["name"] == "Ferritin":
                        m["value"] = 100
                self.assertIn("low_ferritin", item["roles"])
        grading = clinical.grade(saved, saved["submission"])
        self.assertEqual(grading["dimensions"]["evidence_binding"]["status"], "insufficient")

    def test_original_rubric_remains_recoverable(self):
        play = self.start(0)
        cited = self.collect(play, ("cbc", "iron_studies"))
        self.submit(play, "pneumonia", cited)
        with closing(self.authority._connect()) as con, con:
            state = self.authority._load_state(con)
            saved = state["plays"][play]
            saved["submission"].pop("rubric_version", None)
            saved["debrief"] = clinical.grade(saved, saved["submission"])
            self.assertEqual(saved["debrief"]["rubric_version"], "adult-anaemia-composition-rubric/1")
            self.assertEqual(saved["debrief"]["dimensions"]["evidence_binding"]["missing_diagnoses"], [])
            self.authority._update_continuation(saved)
            self.authority._save_state(con, state)
            expected = copy.deepcopy(saved["debrief"])
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.assertEqual(self.view(play).data["debrief"], expected)
