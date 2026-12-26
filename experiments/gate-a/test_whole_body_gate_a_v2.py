"""End-to-end whole-body Gate A acceptance checks."""
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor, Command
import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient
import whole_body_cases as whole


class WholeBodyAuthorityTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "whole-body.sqlite3"
        self.auth = SQLiteAuthority(self.path, player_safe=True)
        self.actor = Actor("fictional-learner")
        self.serial = 0

    def send(self, target, revision, kind, payload):
        self.serial += 1
        receipt = self.auth.execute(self.actor, Command(str(self.serial), target, revision, kind, payload))
        self.assertIn(receipt.status, {"committed", "case_exists"} if kind == "generate_clinical_case" else {"committed"}, receipt)
        return receipt

    def view(self):
        return self.auth.project(self.actor, self.play)

    def command(self, kind, payload):
        return self.send(self.play, self.view().revision, kind, payload)

    def test_five_cases_history_exam_capture_release_submission_and_restore(self):
        panels = (
            ("cbc", "iron_studies", "crp"),
            ("cbc", "chemistry"),
            ("bnp", "echo_measurements", "chemistry"),
            ("chemistry", "abg"),
            ("cbc", "chemistry", "nutritional_vitamin_markers", "nutritional_functional_markers"),
        )
        for seed in range(5):
            with self.subTest(seed=seed):
                model = whole.profile(seed, whole.VERSION_V2)
                generated = self.send("catalog", None, "generate_clinical_case",
                                      {"seed": seed, "model_version": whole.VERSION_V2})
                self.play = "whole-body-" + str(seed)
                self.send("case:" + generated.data["case_id"], None, "start_playthrough",
                          {"playthrough_id": self.play})
                self.command("ask_patient", {"question": "What is your past medical history?"})
                self.command("ask_patient", {"question": "Are you tired and short of breath?"})
                for exam in whole.EXAMS:
                    self.command("clinical_examine", {"exam_id": exam})
                for panel in panels[seed]:
                    self.command("order_clinical_investigation", {"test_id": panel})
                self.command("wait", {"duration_ms": 300000})
                self.assertFalse(any(e["kind"] == "investigation" for e in self.view().data["clinical"]["evidence"]))
                self.command("wait", {"duration_ms": 7200000})
                evidence = self.view().data["clinical"]["evidence"]
                reports = [e for e in evidence if e["kind"] == "investigation"]
                self.assertEqual(len(reports), len(panels[seed]))
                for report in reports:
                    self.assertEqual(report["source_ms"], 300000)
                    panel = report["acquisition"]["method"].split(":")[-1]
                    source = patient.snapshot(model, self.play, "case", report["source_ms"], 0)
                    self.assertEqual(report["body"], lab.measure(source["values"], model["sex"],
                                     panel=panel, model_version=whole.VERSION_V2))
                before = self.view()
                self.auth = SQLiteAuthority(self.path, player_safe=True)
                self.assertEqual(before, self.view())
                truth = sorted(whole.truth(model))
                self.command("submit_diagnosis", {"leading_diagnosis": truth[0], "differential": [truth[0]],
                             "concurrent_diagnoses": truth[1:], "evidence_ids": [e["id"] for e in evidence]})
                debrief = self.view().data["debrief"]
                self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"], "correct")
                self.assertEqual(debrief["dimensions"]["evidence_binding"]["status"], "supported")
                self.assertEqual(debrief["dimensions"]["test_selection"]["status"], "core_released")
                before = self.view()
                self.auth = SQLiteAuthority(self.path, player_safe=True)
                self.assertEqual(before, self.view())

    def test_recovery_rejects_rehashed_observation_fabrication(self):
        from contextlib import closing
        for kind in ("interview", "examination", "laboratory"):
            with self.subTest(kind=kind):
                created = self.send("catalog", None, "generate_clinical_case",
                                    {"seed": 1, "model_version": whole.VERSION_V2})
                self.play = "corruption-" + kind
                self.send("case:" + created.data["case_id"], None, "start_playthrough",
                          {"playthrough_id": self.play})
                if kind == "interview":
                    self.command("ask_patient", {"question": "What is your past medical history?"})
                elif kind == "examination":
                    self.command("clinical_examine", {"exam_id": "general"})
                else:
                    self.command("order_clinical_investigation", {"test_id": "cbc"})
                    self.command("wait", {"duration_ms": 900000})
                with closing(self.auth._connect()) as db, db:
                    state = self.auth._load_state(db)
                    play = state["plays"][self.play]
                    item = play["clinical"]["evidence"][0]
                    if kind == "interview":
                        item["body"]["answer"] = "I have no medical history."
                        play["dialogue_history"][0]["answer"] = item["body"]["answer"]
                    elif kind == "examination":
                        item["body"]["findings"][0] = "Fabricated finding."
                    else:
                        item["body"]["measurements"][0]["value"] += 1
                    item["sha256"] = clinical.digest({k: v for k, v in item.items()
                                                       if k not in ("sha256", "supports", "roles")})
                    if kind == "examination":
                        event = next(e for e in play["events"] if e["kind"] == "clinical_examination_recorded")
                        event["payload"]["sha256"] = item["sha256"]
                    self.auth._update_continuation(play)
                    self.auth._save_state(db, state)
                self.auth = SQLiteAuthority(self.path, player_safe=True)
                self.assertEqual(self.view().status, "restore_blocked")

    def test_wrong_and_uncited_conclusions_remain_unsupported(self):
        for leading, expected in (("heart_failure", "incorrect"),
                                  ("chronic_kidney_disease", "partial")):
            created = self.send("catalog", None, "generate_clinical_case",
                                {"seed": 1, "model_version": whole.VERSION_V2})
            self.play = "uncited-" + leading
            self.send("case:" + created.data["case_id"], None, "start_playthrough",
                      {"playthrough_id": self.play})
            self.command("submit_diagnosis", {"leading_diagnosis": leading, "differential": [leading],
                         "concurrent_diagnoses": [], "evidence_ids": []})
            dimensions = self.view().data["debrief"]["dimensions"]
            self.assertEqual(dimensions["diagnostic_accuracy"]["status"], expected)
            self.assertEqual(dimensions["evidence_binding"]["status"], "none_cited")

    def test_paired_markers_require_compatible_collection_times(self):
        def item(name, value, unit, time):
            return {"kind": "investigation", "source_ms": time,
                    "body": {"measurements": [{"name": name, "value": value, "unit": unit}]}}
        b12 = item("Vitamin B12", 100, "pmol/L", 0)
        mma = item("Methylmalonic acid", .8, "umol/L", 900000)
        self.assertIn("paired_cobalamin", whole.roles_for([b12, mma], "female"))
        mma["source_ms"] += 1
        self.assertNotIn("paired_cobalamin", whole.roles_for([b12, mma], "female"))

    def test_roles_do_not_reward_uncited_or_wrong_unit_results(self):
        items = [{"kind": "investigation", "body": {"measurements": [
            {"name": "Vitamin B12", "value": 90, "unit": "pg/mL"},
            {"name": "Methylmalonic acid", "value": .8, "unit": "umol/L"}]}}]
        self.assertEqual(whole.roles_for(items, "female"), {"high_mma"})


    def test_a_save_survives_a_correction_to_the_physiology(self):
        """The five patterns run on the live graph, so their saves store values.

        Recomputing a patient on load made every save a hostage to the model:
        a three per cent change to one quantity turned a finished encounter
        into `restore_blocked`. The values are stored with the case and
        verified through their own hash chain instead.
        """
        from test_whole_body_retirement import corrected_live_model

        generated = self.send("catalog", None, "generate_clinical_case",
                              {"seed": 2, "model_version": whole.VERSION_V2})
        self.play = "whole-body-stored"
        self.send("case:" + generated.data["case_id"], None, "start_playthrough",
                  {"playthrough_id": self.play})
        self.command("order_clinical_investigation", {"test_id": "cbc"})
        self.command("wait", {"duration_ms": 7200000})
        released = [e for e in self.view().data["clinical"]["evidence"]
                    if e["kind"] == "investigation"]
        self.assertEqual(len(released), 1)
        before = self.view()
        with corrected_live_model(1.03):
            self.auth = SQLiteAuthority(self.path, player_safe=True)
            self.assertEqual(self.view().status, before.status)
            self.assertEqual([e for e in self.view().data["clinical"]["evidence"]
                              if e["kind"] == "investigation"], released)
            # The encounter also carries on rather than only reopening.
            self.command("clinical_examine", {"exam_id": "general"})

    def test_a_tampered_save_is_still_refused(self):
        from contextlib import closing

        generated = self.send("catalog", None, "generate_clinical_case",
                              {"seed": 3, "model_version": whole.VERSION_V2})
        self.play = "whole-body-tamper"
        self.send("case:" + generated.data["case_id"], None, "start_playthrough",
                  {"playthrough_id": self.play})
        self.command("order_clinical_investigation", {"test_id": "cbc"})
        self.command("wait", {"duration_ms": 7200000})
        with closing(self.auth._connect()) as connection:
            connection.execute("BEGIN")
            play = self.auth._load_state(connection)["plays"][self.play]
        play["shared_patient"]["values"]["state.wb_haemoglobin"]["value"] = 42.0
        with self.assertRaises(ValueError):
            patient.validate(play)
        order_id, order = next(iter(play["clinical"]["orders"].items()))
        play["shared_patient"] = patient.snapshot(
            play["_private_case"]["clinical_model"], play["playthrough_id"],
            play["case_version_id"], play["elapsed_ms"], play["revision"])
        order["capture"]["body"]["measurements"][0]["value"] = 42.0
        with self.assertRaises(ValueError):
            lab.validate_capture(play, order_id, order)


if __name__ == "__main__":
    unittest.main()
