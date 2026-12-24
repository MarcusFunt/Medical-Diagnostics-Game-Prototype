"""Integration tests for the fictional, bounded clinical case workflow."""
import json
from contextlib import closing
import tempfile
import unittest
from pathlib import Path

from authority import SQLiteAuthority
from port import Actor, Command
from luna import LunaStub
import clinical_cases as clinical

LEARNER = Actor("learner")


class ClinicalCasesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "game.sqlite3"
        self.model = LunaStub()
        self.authority = SQLiteAuthority(self.db, luna=self.model, player_safe=True)
        self.serial = 0

    def tearDown(self):
        self.temp.cleanup()

    def send(self, target, revision, kind, payload, command_id=None):
        self.serial += 1
        return self.authority.execute(LEARNER, Command(command_id or f"c-{self.serial}", target, revision, kind, payload))

    def start(self, seed):
        created = self.send("catalog", None, "generate_clinical_case", {"seed": seed})
        self.assertIn(created.status, ("committed", "case_exists"))
        case_id = created.data["case_id"]
        play_id = f"play-{self.serial}"
        started = self.send("case:" + case_id, None, "start_playthrough", {"playthrough_id": play_id})
        self.assertEqual(started.status, "committed")
        return play_id

    def projection(self, play):
        result = self.authority.project(LEARNER, play)
        self.assertNotEqual(result.status, "restore_blocked")
        return result

    def act(self, play, kind, payload, **kw):
        revision = self.projection(play).revision
        return self.send(play, revision, kind, payload, **kw)

    def test_seeded_case_model_and_public_boundary(self):
        for seed in range(3):
            self.assertEqual(clinical.make_case(seed), clinical.make_case(seed))
            play = self.start(seed)
            view = self.projection(play).data["clinical"]
            self.assertEqual(view["presentation"]["chief_complaint"], "Shortness of breath and tiredness")
            raw = json.dumps(view)
            for private in ("clinical_model", "iron_deficiency", "focal_opacity", "supports", "roles", "reference_diagnoses"):
                # The public list contains diagnosis labels, but never case-specific truth.
                if private == "iron_deficiency":
                    self.assertNotIn('"iron_deficiency":', raw)
                else:
                    self.assertNotIn(private, raw)
            self.assertEqual(view["evidence"], [])
        self.assertEqual(len(self.authority.project(LEARNER, "catalog").data["clinical_cases"]), 3)
        self.assertEqual(self.send("catalog", None, "generate_clinical_case", {"seed": True}).status, "invalid_command")

    def test_infection_anemia_and_comorbidity_are_consistent(self):
        for seed, expected in ((0, {"pneumonia"}), (1, {"iron_deficiency_anemia"}),
                               (2, {"pneumonia", "iron_deficiency_anemia"})):
            with self.subTest(seed=seed):
                model = clinical.make_case(seed)["clinical_model"]
                self.assertEqual(set(clinical.diagnoses(model)), expected)
                state = clinical.state_at(model, 0)
                cbc, _ = clinical.report(model, 0, "cbc")
                ferritin, _ = clinical.report(model, 0, "ferritin")
                xray, _ = clinical.report(model, 0, "chest_xray")
                self.assertEqual(cbc["measurements"][0]["value"], state["haemoglobin"])
                self.assertEqual(ferritin["measurements"][0]["value"], state["ferritin"])
                self.assertEqual("Right lower-zone air-space opacity." in xray["findings"], model["infection"])
                self.assertEqual(state["haemoglobin"] < 120, model["iron_deficiency"])
                self.assertEqual(state["ferritin"] < 15, model["iron_deficiency"])
                _, cough, _ = clinical.answer(model, "Do you have a cough?")
                self.assertEqual("I've had a cough" in cough, model["infection"])
                _, fatigue, _ = clinical.answer(model, "Have you been tired?")
                self.assertEqual("several weeks" in fatigue, model["iron_deficiency"])
                signs, _ = clinical.exam(model, 0, "respiratory")
                self.assertEqual("Focal inspiratory crackles" in " ".join(signs["findings"]), model["infection"])

    def test_release_timing_and_recovery(self):
        play = self.start(2)
        ordered = self.act(play, "order_clinical_investigation", {"test_id": "cbc"}, command_id="order-once")
        self.assertEqual(ordered.status, "committed")
        replay = self.send(play, 0, "order_clinical_investigation", {"test_id": "cbc"}, command_id="order-once")
        self.assertTrue(replay.replayed)
        self.assertEqual(self.act(play, "order_clinical_investigation", {"test_id": "cbc"}).status, "order_pending")
        self.act(play, "wait", {"duration_ms": 300000})
        view = self.projection(play)
        self.assertEqual(view.data["clinical"]["orders"][0]["status"], "processing")
        self.assertEqual(view.data["clinical"]["evidence"], [])
        # The public committed timestamp is not the private capture payload.
        public_order=view.data["clinical"]["orders"][0]
        self.assertEqual(public_order["captured_at_ms"],300000)
        self.assertEqual(public_order["capture_kind"],"laboratory_sample")
        self.assertNotIn("capture",public_order)
        self.assertNotIn("body",public_order)
        self.assertNotIn("acquisition",public_order)
        self.assertNotIn("evidence_id",public_order)
        self.authority = SQLiteAuthority(self.db, luna=self.model, player_safe=True)
        self.assertEqual(self.projection(play).revision, view.revision)
        self.act(play, "wait", {"duration_ms": 600000})
        evidence = self.projection(play).data["clinical"]["evidence"]
        self.assertEqual(len(evidence), 1)
        self.assertEqual((evidence[0]["source_ms"], evidence[0]["at_ms"]), (300000, 900000))
        self.assertNotIn("supports", evidence[0])
        self.assertNotIn("roles", evidence[0])
        stale = self.send(play, 0, "clinical_examine", {"exam_id": "general"})
        self.assertEqual(stale.status, "revision_conflict")
        other = self.start(0)
        self.assertEqual(self.act(other, "submit_diagnosis", {
            "leading_diagnosis": "pneumonia", "differential": ["pneumonia"],
            "evidence_ids": [evidence[0]["id"]],
        }).status, "invalid_command")

    def test_grading_uses_released_evidence_and_concurrent_diagnoses(self):
        play = self.start(2)
        self.act(play, "ask_patient", {"question": "Have you had a cough?"})
        self.act(play, "clinical_examine", {"exam_id": "respiratory"})
        for test in ("cbc", "ferritin", "chest_xray"):
            self.act(play, "order_clinical_investigation", {"test_id": test})
        self.act(play, "wait", {"duration_ms": 3600000})
        evidence = self.projection(play).data["clinical"]["evidence"]
        payload = {"leading_diagnosis": "pneumonia", "differential": ["pneumonia", "viral_respiratory_infection"],
                   "concurrent_diagnoses": ["iron_deficiency_anemia"], "evidence_ids": [e["id"] for e in evidence],
                   "reasoning": "Focal opacity and low haemoglobin and ferritin."}
        self.assertEqual(self.act(play, "submit_diagnosis", payload).status, "committed")
        view = self.projection(play)
        d = view.data["debrief"]
        self.assertEqual(d["dimensions"]["diagnostic_accuracy"]["status"], "correct")
        self.assertEqual(d["dimensions"]["test_selection"]["status"], "core_released")
        self.assertEqual(d["dimensions"]["evidence_binding"]["status"], "supported")
        self.assertEqual(d["dimensions"]["reasoning"]["status"], "recorded_unassessed")
        self.assertEqual(set(d["reference_diagnoses"]), {"pneumonia", "iron_deficiency_anemia"})
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.assertEqual(self.projection(play).data["debrief"], d)
        self.assertEqual(self.act(play, "wait", {"duration_ms": 1000}).status, "encounter_complete")

    def test_incomplete_evidence_and_submission_cutoff(self):
        play = self.start(1)
        self.act(play, "order_clinical_investigation", {"test_id": "cbc"})
        self.act(play, "order_clinical_investigation", {"test_id": "ferritin"})
        self.act(play, "wait", {"duration_ms": 900000})
        evidence = self.projection(play).data["clinical"]["evidence"]
        payload = {"leading_diagnosis": "iron_deficiency_anemia", "differential": ["iron_deficiency_anemia"],
                   "evidence_ids": [e["id"] for e in evidence]}
        self.act(play, "submit_diagnosis", payload)
        view = self.projection(play)
        self.assertEqual(view.data["debrief"]["dimensions"]["evidence_binding"]["status"], "insufficient")
        self.assertEqual(view.data["debrief"]["dimensions"]["test_selection"]["missing_released"], ["ferritin"])
        self.assertEqual(view.data["clinical"]["orders"][1]["status"], "closed_at_submission")
        self.assertEqual(len(view.data["clinical"]["evidence"]), 1)

    def test_model_selection_is_optional_and_blocked_output_cannot_commit(self):
        play = self.start(0)
        self.assertEqual(self.act(play, "ask_patient", {"question": "Any fever?", "use_model": True}).status, "committed")
        self.assertEqual(self.model.requests[-1]["purpose"], "clinical_dialogue")
        self.assertNotIn("clinical_model", json.dumps(self.model.requests[-1]))
        self.model.complete = lambda *_: {"status": "success", "topic_id": "invented"}
        rev = self.projection(play).revision
        self.assertEqual(self.act(play, "ask_patient", {"question": "Any fever?", "use_model": True}).status, "dialogue_blocked")
        self.assertEqual(self.projection(play).revision, rev)
        self.assertEqual(self.act(play, "ask_patient", {"question": "Any fever?"}).status, "committed")

    def test_invalid_commands_and_corrupt_state_are_rejected(self):
        play = self.start(0)
        self.assertEqual(self.act(play, "clinical_examine", {"exam_id": "missing"}).status, "invalid_command")
        self.assertEqual(self.act(play, "order_tests", {"items": []}).status, "unsupported_command")
        self.assertEqual(self.act(play, "submit_diagnosis", {"leading_diagnosis": "pneumonia",
            "differential": ["pneumonia"], "evidence_ids": ["unknown"]}).status, "invalid_command")
        self.act(play, "clinical_examine", {"exam_id": "respiratory"})
        with closing(self.authority._connect()) as con, con:
            state = self.authority._load_state(con)
            state["plays"][play]["clinical"]["evidence"][0]["body"]["findings"] = ["altered"]
            self.authority._save_state(con, state)
        self.assertEqual(self.authority.project(LEARNER, play).status, "restore_blocked")


if __name__ == "__main__":
    unittest.main()
