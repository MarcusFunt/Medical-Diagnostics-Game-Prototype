"""End-to-end checks for the bounded clinical ECG and urinalysis models."""
from contextlib import closing
from copy import deepcopy
from pathlib import Path
import hashlib
import struct
import tempfile
import unittest
from unittest.mock import patch

from authority import SQLiteAuthority
from port import Actor, Command
import clinical_cases as clinical
import clinical_ecg as ecg
import clinical_laboratory as lab
import patient_state as patient
from waveform_adapters import AdapterUnavailable


class ClinicalMultimodalTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "game.sqlite3"
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.actor = Actor("multimodal-learner")
        self.serial = 0

    def send(self, target, revision, kind, payload):
        self.serial += 1
        return self.authority.execute(self.actor, Command(f"multi-{self.serial}", target, revision, kind, payload))

    def start(self, seed, version=patient.MULTIMODAL_MODEL):
        if version == patient.MULTIMODAL_MODEL:
            result = self.send("catalog", None, "generate_clinical_case", {"seed": seed})
            case_id = result.data["case_id"]
        else:
            case = clinical.make_case(seed, version)
            with closing(self.authority._connect()) as con, con:
                state = self.authority._load_state(con)
                state["cases"][case["case_id"]] = case
                self.authority._save_state(con, state)
            case_id = case["case_id"]
        play = f"multimodal-play-{self.serial}"
        result = self.send("case:" + case_id, None, "start_playthrough", {"playthrough_id": play})
        self.assertEqual(result.status, "committed")
        return play

    def view(self, play):
        view = self.authority.project(self.actor, play)
        self.assertNotEqual(view.status, "restore_blocked")
        return view

    def act(self, play, kind, payload):
        return self.send(play, self.view(play).revision, kind, payload)

    def order(self, play, test):
        result = self.act(play, "order_clinical_investigation", {"test_id": test})
        self.assertEqual(result.status, "committed")
        return result.data["order_id"]

    def wait(self, play, ms):
        self.assertEqual(self.act(play, "wait", {"duration_ms": ms}).status, "committed")

    def private(self, play):
        with closing(self.authority._connect()) as con:
            return self.authority._load_state(con)["plays"][play]

    def test_renal_and_metabolic_cases_share_measurements_and_history(self):
        for seed, depleted, hyper in ((3, True, False), (4, False, True), (5, True, True)):
            with self.subTest(seed=seed):
                model = clinical.make_case(seed)["clinical_model"]
                values = patient.values_at(model, 0)
                v = lambda key: values["state." + key]["value"]
                self.assertEqual(v("urine_glucose") != "negative", hyper)
                self.assertEqual(v("glucose") > 7.8, hyper)
                self.assertEqual(v("urea_nitrogen") > 20, depleted)
                self.assertEqual(v("systolic_pressure") < 110, depleted)
                urine, _ = clinical.report(model, 0, "urinalysis")
                self.assertEqual(urine["measurements"][0]["value"], v("urine_specific_gravity"))
                self.assertEqual(urine["qualitative"][0]["value"], v("urine_glucose"))
                self.assertEqual(v("urine_ketones"), "negative")
                _, answer, _ = clinical.answer(model, "Are you thirsty?", "thirst")
                self.assertIn("thirstier", answer)
                self.assertEqual(set(clinical.diagnoses(model)),
                    ({"volume_depletion"} if depleted else set()) | ({"hyperglycemia"} if hyper else set()))

    def test_waveform_is_bound_released_and_recovered(self):
        play = self.start(5)
        order = self.order(play, "ecg")
        self.order(play, "urinalysis")
        self.order(play, "chemistry")
        self.wait(play, 300000)
        captured = deepcopy(self.private(play)["clinical"]["orders"][order]["capture"])
        artifact_id = captured["manifest"]["artifact_id"]
        self.assertEqual(self.authority.read_waveform(self.actor, play, artifact_id).status, "unavailable")
        self.assertEqual(self.authority.read_waveform(Actor("other"), play, artifact_id).status, "forbidden")
        self.assertEqual(self.view(play).data["clinical"]["evidence"], [])
        self.wait(play, 1500000)
        evidence = self.view(play).data["clinical"]["evidence"]
        signal = next(e for e in evidence if "artifact" in e["body"])
        urine = next(e for e in evidence if "qualitative" in e["body"])
        self.assertEqual(signal["body"]["artifact"]["artifact_id"], artifact_id)
        self.assertEqual(urine["body"]["qualitative"][0]["value"], "2+")
        self.assertEqual(signal["acquisition"]["method"], ecg.METHOD)
        self.assertEqual(signal["source_ms"], 300000)
        first = self.authority.read_waveform(self.actor, play, artifact_id)
        self.assertEqual(first.status, "available")
        self.assertEqual(first.artifact["manifest"]["shape"], [5000, 12])
        self.assertEqual(first.artifact["manifest"]["sampling"]["sample_rate_hz"], 500)
        self.assertEqual(len(first.artifact["data"]), 5000 * 12 * 4)
        self.assertEqual(hashlib.sha256(first.artifact["data"]).hexdigest(), first.artifact["manifest"]["sha256"])
        self.assertTrue(any(abs(x[0]) > .1 for x in struct.iter_unpack("<f", first.artifact["data"])))
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.assertEqual(self.view(play).data["clinical"]["evidence"], evidence)
        self.assertEqual(self.authority.read_waveform(self.actor, play, artifact_id).artifact, first.artifact)
        self.assertEqual(self.private(play)["clinical"]["orders"][order]["capture"], captured)
        self.order(play, "ecg")
        self.wait(play, 900000)
        signals = [e for e in self.view(play).data["clinical"]["evidence"] if "artifact" in e["body"]]
        self.assertEqual(len(signals), 2)
        self.assertNotEqual(signals[0]["body"]["artifact"]["artifact_id"], signals[1]["body"]["artifact"]["artifact_id"])

    def test_rate_and_rhythm_are_checked_and_used_by_generator(self):
        models = [clinical.make_case(seed)["clinical_model"] for seed in (0, 3)]
        snapshots = [patient.snapshot(model, "play", "case", 300000, 0) for model in models]
        with patch.object(ecg, "generator_rows", wraps=ecg.generator_rows) as generate:
            captures = [ecg.capture(source, "order") for source in snapshots]
        rates = [source["values"]["state.heart_rate"]["value"] for source in snapshots]
        self.assertNotEqual(rates[0], rates[1])
        self.assertEqual([call.args for call in generate.call_args_list], [(0, rates[0]), (3, rates[1])])
        self.assertNotEqual(captures[0][1], captures[1][1])
        bad = deepcopy(snapshots[0])
        bad["values"]["state.rhythm"]["value"] = "atrial_fibrillation"
        from contracts.platform_v1 import canonical_sha256
        bad["sha256"] = canonical_sha256({k: v for k, v in bad.items() if k != "sha256"})
        with self.assertRaises(ValueError):
            ecg.capture(bad, "order")

    def test_failed_signal_provider_releases_no_evidence_and_can_retry(self):
        play = self.start(3)
        self.order(play, "ecg")
        with patch.object(ecg, "generator_rows", side_effect=AdapterUnavailable("offline")):
            self.wait(play, 900000)
        view = self.view(play).data["clinical"]
        self.assertEqual(view["orders"][0]["status"], "unavailable")
        self.assertEqual(view["evidence"], [])
        self.order(play, "ecg")

    def test_corrupted_blob_and_mismatched_metadata_block_restore(self):
        for index, corruption in enumerate(("blob", "manifest", "source")):
            with self.subTest(corruption=corruption):
                play = self.start(3 + 6 * index)
                order = self.order(play, "ecg")
                self.wait(play, 900000)
                with closing(self.authority._connect()) as con, con:
                    state = self.authority._load_state(con)
                    p = state["plays"][play]
                    captured = p["clinical"]["orders"][order]["capture"]
                    if corruption == "blob":
                        con.execute("UPDATE waveform_blobs SET payload=? WHERE sha256=?",
                                    (b"bad", captured["manifest"]["sha256"]))
                    elif corruption == "manifest":
                        captured["manifest"]["channels"][0]["scale"] = 2
                    else:
                        captured["acquisition"]["patient_snapshot_sha256"] = "0" * 64
                    self.authority._update_continuation(p)
                    self.authority._save_state(con, state)
                self.assertEqual(self.authority.project(self.actor, play).status, "restore_blocked")

    def test_urine_inputs_and_older_cases_fail_closed(self):
        source = patient.snapshot(clinical.make_case(4)["clinical_model"], "play", "case", 0, 0)
        for key, _ in lab.URINE_QUALITATIVE:
            for change in ({"status": "unknown"}, {"owner": "other"}, {"unit": "mmol/L"}, {"value": "invented"}):
                values = deepcopy(source["values"])
                values["state." + key].update(change)
                with self.assertRaises(ValueError):
                    lab.measure(values, "female", panel="urinalysis", model_version=patient.MULTIMODAL_MODEL)
        for version in (patient.MODEL, patient.LAB_MODEL):
            play = self.start(0, version)
            ids = {i["id"] for i in self.view(play).data["clinical"]["investigations"]}
            self.assertNotIn("urinalysis", ids)
            self.assertEqual(self.act(play, "order_clinical_investigation", {"test_id": "urinalysis"}).status,
                             "invalid_command")
            self.assertNotIn("ultrasound", ids)
            self.assertEqual(self.act(play, "order_clinical_investigation", {"test_id": "ultrasound"}).status,
                             "invalid_command")

    def test_evidence_support_requires_multiple_findings(self):
        play = self.start(5)
        self.act(play, "ask_patient", {"question": "Have you been drinking enough and passing urine?"})
        self.act(play, "clinical_examine", {"exam_id": "general"})
        self.order(play, "chemistry")
        self.order(play, "urinalysis")
        self.wait(play, 1800000)
        evidence = self.view(play).data["clinical"]["evidence"]
        submit = {"leading_diagnosis": "volume_depletion", "differential": ["volume_depletion"],
                  "concurrent_diagnoses": ["hyperglycemia"], "evidence_ids": [e["id"] for e in evidence]}
        result = self.act(play, "submit_diagnosis", submit)
        self.assertEqual(result.status, "committed")
        debrief = self.view(play).data["debrief"]
        self.assertEqual(debrief["dimensions"]["evidence_binding"]["status"], "supported")


if __name__ == "__main__":
    unittest.main()
