"""Shared patient and full blood count integration through Gate A."""
from contextlib import closing
from copy import deepcopy
import json
from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from contracts.platform_v1 import canonical_sha256
from port import Actor, Command
import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient

LEARNER = Actor("shared-patient-learner")


class SharedPatientTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Path(self.tmp.name) / "game.sqlite3"
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.serial = 0

    def tearDown(self):
        self.tmp.cleanup()

    def send(self, target, revision, kind, payload, command_id=None):
        self.serial += 1
        return self.authority.execute(LEARNER, Command(command_id or f"command-{self.serial}",
            target, revision, kind, payload))

    def start(self, seed):
        created = self.send("catalog", None, "generate_clinical_case", {"seed": seed})
        self.assertIn(created.status, {"committed", "case_exists"})
        play = f"play-{self.serial}"
        result = self.send("case:" + created.data["case_id"], None, "start_playthrough",
                           {"playthrough_id": play})
        self.assertEqual(result.status, "committed")
        return play

    def view(self, play):
        view = self.authority.project(LEARNER, play)
        self.assertNotEqual(view.status, "restore_blocked")
        return view

    def act(self, play, kind, payload, command_id=None):
        return self.send(play, self.view(play).revision, kind, payload, command_id)

    def private(self, play):
        with closing(self.authority._connect()) as con:
            return self.authority._load_state(con)["plays"][play]

    def edit_private(self, play, change):
        with closing(self.authority._connect()) as con, con:
            state = self.authority._load_state(con)
            change(state["plays"][play])
            # Recalculate the outer checksum to exercise the inner checks.
            self.authority._update_continuation(state["plays"][play])
            self.authority._save_state(con, state)

    def test_snapshot_drives_vitals_examination_and_patient_report(self):
        for seed in range(3):
            with self.subTest(seed=seed):
                play = self.start(seed)
                initial = self.private(play)["shared_patient"]
                self.assertEqual(initial["schema"], patient.SCHEMA)
                self.assertEqual(initial["revision"], 0)
                self.assertEqual(initial["sha256"], canonical_sha256(
                    {k: v for k, v in initial.items() if k != "sha256"}))
                self.assertEqual(self.act(play, "clinical_examine", {"exam_id": "general"}).status, "committed")
                self.assertEqual(self.act(play, "ask_patient", {"question": "Have you been tired?"}).status, "committed")
                view = self.view(play).data["clinical"]
                self.assertEqual(view["evidence"][0]["body"]["vitals"], view["current_vitals"])
                self.assertEqual(view["evidence"][1]["body"]["answer"], initial["knowledge"]["fatigue"]["text"])
                self.assertEqual(self.act(play, "wait", {"duration_ms": 7200000}).status, "committed")
                later = self.private(play)["shared_patient"]
                self.assertEqual(later["clinical_time_ms"], 7200000)
                self.assertEqual(later["revision"], self.view(play).revision)
                self.assertEqual(self.view(play).data["clinical"]["current_vitals"],
                    clinical.vitals(patient.legacy_values(later["values"])))
                if seed != 1:
                    self.assertNotEqual(initial["values"]["state.heart_rate"], later["values"]["state.heart_rate"])
                public = json.dumps(self.view(play).data["clinical"])
                for private in ("shared_patient", "state.haemoglobin", "patient_snapshot_sha256", '"conditions"'):
                    self.assertNotIn(private, public)

    def test_cbc_capture_release_recovery_and_repeat(self):
        play = self.start(2)
        first = self.act(play, "order_clinical_investigation", {"test_id": "cbc"}, "first-order")
        self.assertEqual(first.status, "committed")
        retry = self.send(play, 0, "order_clinical_investigation", {"test_id": "cbc"}, "first-order")
        self.assertTrue(retry.replayed)
        self.assertEqual(self.act(play, "order_clinical_investigation", {"test_id": "cbc"}).status, "order_pending")
        self.act(play, "wait", {"duration_ms": 299999})
        self.assertEqual(self.view(play).data["clinical"]["evidence"], [])
        self.act(play, "wait", {"duration_ms": 1})
        order_id = first.data["order_id"]
        private = self.private(play)
        capture = private["clinical"]["orders"][order_id]["capture"]
        metadata = capture["acquisition"]
        source = patient.snapshot(private["_private_case"]["clinical_model"], play, private["case_version_id"],
                                  300000, metadata["source_revision"])
        self.assertEqual(metadata["patient_snapshot_sha256"], source["sha256"])
        self.assertEqual(capture["body"], lab.measure(source["values"], source["profile"]["sex"]))
        self.assertEqual(self.view(play).data["clinical"]["evidence"], [])
        self.assertNotIn(metadata["acquisition_id"], json.dumps(self.view(play).data["clinical"]))
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.assertEqual(self.view(play).data["clinical"]["orders"][0]["status"], "processing")
        self.act(play, "wait", {"duration_ms": 600000})
        evidence = self.view(play).data["clinical"]["evidence"][0]
        self.assertEqual(evidence["body"], capture["body"])
        self.assertEqual(evidence["acquisition"], lab.public_acquisition(metadata))
        self.assertEqual((evidence["source_ms"], evidence["at_ms"]), (300000, 900000))
        self.assertNotIn("patient_snapshot_sha256", json.dumps(evidence))
        self.assertNotIn("supports", evidence)
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.assertEqual(self.view(play).data["clinical"]["evidence"][0], evidence)
        self.assertEqual(self.act(play, "wait", {"duration_ms": 7200000}).status, "committed")
        self.assertEqual(self.view(play).data["clinical"]["evidence"][0], evidence)
        self.act(play, "order_clinical_investigation", {"test_id": "cbc"})
        self.act(play, "wait", {"duration_ms": 900000})
        second = self.view(play).data["clinical"]["evidence"][1]
        self.assertNotEqual(second["acquisition"]["acquisition_id"], evidence["acquisition"]["acquisition_id"])
        self.assertGreater(second["source_ms"], evidence["source_ms"])
        self.assertEqual(second["body"], evidence["body"])

    def test_submission_closes_pending_cbc_without_exposing_capture(self):
        play = self.start(1)
        self.act(play, "order_clinical_investigation", {"test_id": "cbc"})
        self.act(play, "wait", {"duration_ms": 300000})
        result = self.act(play, "submit_diagnosis", {"leading_diagnosis": "iron_deficiency_anemia",
            "differential": ["iron_deficiency_anemia"], "evidence_ids": []})
        self.assertEqual(result.status, "committed")
        view = self.view(play)
        self.assertEqual(view.data["clinical"]["orders"][0]["status"], "closed_at_submission")
        self.assertEqual(view.data["clinical"]["evidence"], [])
        self.assertEqual(self.act(play, "wait", {"duration_ms": 900000}).status, "encounter_complete")
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.assertEqual(self.view(play).data["clinical"]["evidence"], [])

    def test_corrupted_patient_or_capture_blocks_recovery(self):
        for corruption in ("patient", "sample", "event"):
            with self.subTest(corruption=corruption):
                play = self.start(2)
                self.act(play, "order_clinical_investigation", {"test_id": "cbc"})
                self.act(play, "wait", {"duration_ms": 300000})
                def corrupt(p):
                    order = next(iter(p["clinical"]["orders"].values()))
                    if corruption == "patient":
                        p["shared_patient"]["values"]["state.haemoglobin"]["value"] += 1
                    elif corruption == "sample":
                        order["capture"]["body"]["measurements"][0]["value"] += 1
                    else:
                        event = next(e for e in p["events"] if e["kind"] == "clinical_investigation_captured")
                        event["payload"]["sha256"] = "0" * 64
                self.edit_private(play, corrupt)
                self.authority = SQLiteAuthority(self.db, player_safe=True)
                self.assertEqual(self.authority.project(LEARNER, play).status, "restore_blocked")
                self.assertEqual(self.send(play, 2, "wait", {"duration_ms": 1}).status, "restore_blocked")

    def test_legacy_encounters_remain_readable_and_keep_legacy_workflow(self):
        case = clinical.make_case(0, patient.MODEL)
        with closing(self.authority._connect()) as con, con:
            state = self.authority._load_state(con)
            state["cases"][case["case_id"]] = case
            self.authority._save_state(con, state)
        play = "legacy-play"
        result = self.send("case:" + case["case_id"], None, "start_playthrough", {"playthrough_id": play})
        self.assertEqual(result.status, "committed")
        self.edit_private(play, lambda p: p.pop("shared_patient"))
        self.assertEqual(self.act(play, "order_clinical_investigation", {"test_id": "cbc"}).status, "committed")
        self.assertEqual(self.act(play, "wait", {"duration_ms": 900000}).status, "committed")
        evidence = self.view(play).data["clinical"]["evidence"][0]
        self.assertNotIn("acquisition", evidence)
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.assertEqual(self.view(play).data["clinical"]["evidence"][0], evidence)

    def test_lab_rejects_missing_units_values_owners_and_changed_snapshot(self):
        model = clinical.make_case(2)["clinical_model"]
        original = patient.snapshot(model, "p", "case-version", 0, 0)
        for field, value in (("unit", "mg/L"), ("status", "unknown"), ("owner", "other"),
                             ("value", float("nan")), ("value", True)):
            with self.subTest(field=field, value=value):
                values = deepcopy(original["values"])
                values["state.haemoglobin"][field] = value
                with self.assertRaises(ValueError):
                    lab.measure(values, "female")
        changed = deepcopy(original)
        changed["values"]["state.haemoglobin"]["value"] += 1
        with self.assertRaises(ValueError):
            lab.capture(changed, "order-1")

    def test_haemoglobin_role_uses_the_measurement(self):
        body = {"measurements": [{"name": "Haemoglobin", "unit": "g/L", "value": 119}]}
        self.assertEqual(lab.evidence_roles(body, "female"), ["low_haemoglobin"])
        body["measurements"][0]["value"] = 120
        self.assertEqual(lab.evidence_roles(body, "female"), [])
        self.assertEqual(lab.evidence_roles(body, "male"), ["low_haemoglobin"])


if __name__ == "__main__":
    unittest.main()
