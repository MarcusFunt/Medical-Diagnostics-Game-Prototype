"""Regression coverage for grounded history and versioned clinical feedback."""
from contextlib import closing
from pathlib import Path
import tempfile
import unittest

import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient
from authority import SQLiteAuthority
from port import Actor, Command


class ClinicalGroundingTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "game.sqlite3"
        self.actor = Actor("learner")
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.serial = 0

    def send(self, target, revision, kind, payload):
        self.serial += 1
        return self.authority.execute(self.actor, Command(
            "grounding-" + str(self.serial), target, revision, kind, payload))

    def view(self, play):
        result = self.authority.project(self.actor, play)
        self.assertNotEqual(result.status, "restore_blocked")
        return result

    def act(self, play, kind, payload):
        return self.send(play, self.view(play).revision, kind, payload)

    def start(self, seed, version=patient.MULTIMODAL_MODEL):
        created = self.send("catalog", None, "generate_clinical_case", {"seed": seed, "model_version": version})
        self.assertIn(created.status, ("committed", "case_exists"))
        play = "play-" + str(self.serial)
        started = self.send("case:" + created.data["case_id"], None, "start_playthrough",
                            {"playthrough_id": play})
        self.assertEqual(started.status, "committed")
        return play

    def collect(self, play, tests, wait_ms=3600000):
        for test in tests:
            self.assertEqual(self.act(play, "order_clinical_investigation", {"test_id": test}).status, "committed")
        self.assertEqual(self.act(play, "wait", {"duration_ms": wait_ms}).status, "committed")
        return [e["id"] for e in self.view(play).data["clinical"]["evidence"]]

    def submit(self, play, leading, cited, concurrent=()):
        result = self.act(play, "submit_diagnosis", {"leading_diagnosis": leading, "differential": [leading],
            "concurrent_diagnoses": list(concurrent), "evidence_ids": cited})
        self.assertEqual(result.status, "committed")
        return self.view(play).data["debrief"]

    def test_unrelated_history_never_returns_or_scores_inflammatory_symptoms(self):
        for question in ("Have you previously had kidney disease?", "Have you previously had cancer?",
                         "Have you previously been diagnosed with diabetes?", "Do you have asthma?"):
            with self.subTest(question=question):
                play = self.start(1, patient.COMPOSED_MODEL)
                self.assertEqual(self.act(play, "ask_patient", {"question": question}).status, "committed")
                evidence = self.view(play).data["clinical"]["evidence"][0]
                self.assertEqual(evidence["body"]["answer"], "I'm not sure about that.")
                self.assertEqual(evidence["supports"] if "supports" in evidence else [], [])
                cited = [evidence["id"], *self.collect(play, ("cbc", "iron_studies", "crp"))]
                # The duplicate interview ID is removed before submission.
                cited = list(dict.fromkeys(cited))
                dimensions = self.submit(play, "anemia_of_inflammation", cited)["dimensions"]
                self.assertEqual(dimensions["evidence_binding"]["status"], "insufficient")

    def test_joint_history_and_mixed_questions_remain_available(self):
        play = self.start(1, patient.COMPOSED_MODEL)
        result = self.act(play, "ask_patient", {
            "question": "Have you had joint pain or morning stiffness?"})
        self.assertEqual(result.status, "committed")
        self.assertIn("painful, stiff joints", self.view(play).data["clinical"]["evidence"][0]["body"]["answer"])
        mixed = self.act(play, "ask_patient", {
            "question": "Have you previously had kidney disease or joint pain?"})
        self.assertEqual(mixed.status, "committed")
        answer = self.view(play).data["clinical"]["evidence"][-1]["body"]["answer"]
        self.assertIn("painful, stiff joints", answer)
        self.assertIn("I'm not sure about that.", answer)

    def test_legacy_history_does_not_invent_specific_disease(self):
        model = clinical.make_case(1)["clinical_model"]
        refs, text, supports, roles = clinical.answer_many(model, "Have you previously had kidney disease?", ["history"])
        self.assertEqual((refs, text, supports, roles), ([], "I'm not sure about that.", [], []))
        self.assertIn("asthma", clinical.answer_many(model, "Do you have asthma?", ["history"])[1])

    def test_v3_wrong_diagnosis_cannot_borrow_reference_evidence(self):
        play = self.start(1)
        cited = self.collect(play, ("cbc", "ferritin"))
        debrief = self.submit(play, "pneumonia", cited)
        self.assertEqual(debrief["rubric_version"], "adult-acute-rubric-v3")
        self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"], "incorrect")
        binding = debrief["dimensions"]["evidence_binding"]
        self.assertEqual(binding["status"], "insufficient")
        self.assertEqual(binding["missing_diagnoses"], ["pneumonia"])
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.assertEqual(self.view(play).data["debrief"], debrief)

    def test_v3_incomplete_and_partial_evidence(self):
        play = self.start(1)
        cited = self.collect(play, ("cbc",), 900000)
        binding = self.submit(play, "iron_deficiency_anemia", cited)["dimensions"]["evidence_binding"]
        self.assertEqual(binding["status"], "insufficient")
        self.assertEqual(binding["missing_diagnoses"], ["iron_deficiency_anemia"])
        play = self.start(2)
        cited = self.collect(play, ("cbc", "ferritin"))
        binding = self.submit(play, "iron_deficiency_anemia", cited, ("pneumonia",))["dimensions"]["evidence_binding"]
        self.assertEqual(binding["status"], "partial")
        self.assertEqual(binding["missing_diagnoses"], ["pneumonia"])
        play = self.start(1)
        self.assertEqual(self.submit(play, "iron_deficiency_anemia", [])["dimensions"]["evidence_binding"]["status"],
                         "none_cited")

    def test_borderline_measurements_do_not_invent_evidence_roles(self):
        for value, expected in ((119.9, ["low_haemoglobin"]), (120, []), (120.1, [])):
            with self.subTest(value=value):
                body = {"measurements": [{"name": "Haemoglobin", "unit": "g/L", "value": value}]}
                self.assertEqual(lab.evidence_roles(body, "female", "cbc"), expected)
        for value, expected in ((29.9, ["low_ferritin"]), (30, []), (30.1, [])):
            with self.subTest(value=value):
                body = {"measurements": [{"name": "Ferritin", "unit": "µg/L", "value": value}]}
                self.assertEqual(lab.evidence_roles(body, "female", "ferritin"), expected)

    def test_v3_roles_follow_visible_values_even_when_saved_tags_disagree(self):
        item = {"kind": "investigation", "label": "Serum ferritin", "roles": ["low_iron_stores"],
                "body": {"measurements": []}}
        for value, expected in ((29.9, {"low_iron_stores"}), (30, set()), (30.1, set())):
            with self.subTest(value=value):
                item["body"]["measurements"] = [{"name": "Ferritin", "unit": "µg/L", "value": value}]
                self.assertEqual(clinical.acute_evidence_roles(item, "female"), expected)
        item["body"]["measurements"][0]["unit"] = "mg/L"
        self.assertEqual(clinical.acute_evidence_roles(item, "female"), set())
        item["label"] = "Full blood count"
        item["body"]["measurements"] = []
        self.assertEqual(clinical.acute_evidence_roles(item, "female"), set())

    def test_v3_broad_anaemia_can_be_supported_without_proven_cause(self):
        play = self.start(1)
        cited = self.collect(play, ("cbc",), 900000)
        debrief = self.submit(play, "anemia_unspecified", cited)
        self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"], "appropriate_uncertainty")
        self.assertEqual(debrief["dimensions"]["evidence_binding"]["status"], "supported")

    def test_older_completed_rubric_remains_readable(self):
        play = self.start(1)
        cited = self.collect(play, ("cbc", "ferritin"))
        self.submit(play, "pneumonia", cited)
        # Reconstruct a pre-change v3 completion with no saved rubric marker.
        with closing(self.authority._connect()) as con, con:
            state = self.authority._load_state(con)
            saved = state["plays"][play]
            saved["submission"].pop("rubric_version")
            saved["debrief"] = clinical.grade(saved, saved["submission"])
            self.authority._update_continuation(saved)
            self.authority._save_state(con, state)
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        restored = self.view(play).data["debrief"]
        self.assertEqual(restored["rubric_version"], "adult-acute-rubric-v2")
        self.assertEqual(restored["dimensions"]["evidence_binding"]["status"], "supported")


if __name__ == "__main__":
    unittest.main()
