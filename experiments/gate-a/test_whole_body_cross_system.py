"""Cross-system projections of the five pinned fictional whole-body scenarios."""
import unittest
from pathlib import Path
import tempfile

from authority import SQLiteAuthority
from port import Actor, Command
import body_observations_v16 as observations
import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient
import whole_body_cases as whole


class CrossSystemConsistencyTests(unittest.TestCase):
    def test_all_modalities_use_the_same_state_at_each_time(self):
        for seed in range(5):
            model = clinical.make_case(seed, whole.VERSION_V2)["clinical_model"]
            for time_ms in (0, 300000, 7200000):
                with self.subTest(seed=seed, time_ms=time_ms):
                    snapshot = patient.snapshot(model, "cross-system", "case", time_ms, 0)
                    raw = whole.evaluate(model, time_ms)
                    self.assertEqual(whole.unpack(snapshot["values"], patient.OWNER),
                                     {key: raw[key] for key in whole.KEYS})
                    for topic in observations.TOPIC_IDS:
                        if topic not in clinical.topic_ids(whole.VERSION_V2):
                            continue
                        symptom = observations.symptom_report(raw, topic)
                        fact = snapshot["knowledge"][topic]
                        _, answer, _ = clinical.answer(model, topic, topic, snapshot)
                        self.assertEqual(answer, fact["text"])
                        self.assertEqual(fact["source"], "patient_report")
                        # Reported symptom polarity must agree with the shared state.
                        if topic == "urination" and symptom["present"]:
                            expected = ("I've been passing urine less than usual." if raw["symptom_polyuria"] == 0
                                        else whole._SYMPTOM_TEXT[topic][1])
                        else:
                            expected = whole._SYMPTOM_TEXT[topic][int(symptom["present"])]
                        self.assertEqual(answer, expected)
                    for exam in whole.EXAMS:
                        report, _ = clinical.exam(model, time_ms, exam, snapshot)
                        expected = observations.examination(raw, exam)
                        findings = [name.replace("_", " ").capitalize() + ": " + str(value) + "."
                                    for name, value in expected.items()]
                        self.assertEqual(report["findings"], findings)
                        if exam == "general":
                            self.assertEqual(report["vitals"], {
                                "temperature_c": round(raw["temperature"], 1),
                                "respiratory_rate": round(raw["respiratory_rate"]),
                                "spo2_percent": round(raw["pulse_oximetry"]),
                                "heart_rate": round(raw["heart_rate"]),
                                "blood_pressure": f'{round(raw["systolic_pressure"])}/{round(raw["diastolic_pressure"])}',
                            })
                    for panel in whole.PANEL_MAP:
                        report, _ = clinical.report(model, time_ms, panel, snapshot)
                        expected = []
                        for key, label, unit, decimals, reference in whole.panel_entries(panel):
                            if isinstance(reference, dict):
                                reference = reference[model["sex"]]
                            value = observations.quantity(raw, key)
                            expected.append({"name": label, "unit": unit, "reference": reference,
                                             "value": round(value, decimals) if decimals else round(value)})
                        self.assertEqual(report["measurements"], expected)

    def test_renal_history_is_not_invented_for_other_scenarios(self):
        for seed in range(5):
            model = clinical.make_case(seed, whole.VERSION_V2)["clinical_model"]
            snapshot = patient.snapshot(model, "history-check", "case", 0, 0)
            _, answer, _ = clinical.answer(model, "What is your past medical history?", "history", snapshot)
            established = bool(model["patient_spec"]["exposures"].get("established_kidney_disease"))
            self.assertEqual("told I have long-term kidney problems" in answer, established)

    def test_submitted_evidence_replays_at_its_recorded_source_time(self):
        panels = (
            ("cbc", "iron_studies", "crp"), ("cbc", "chemistry"),
            ("bnp", "echo_measurements", "chemistry"), ("chemistry", "abg"),
            ("cbc", "chemistry", "nutritional_vitamin_markers", "nutritional_functional_markers"),
        )
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "cross-system.sqlite3"
            authority = SQLiteAuthority(path, player_safe=True)
            actor = Actor("fictional-learner")
            serial = 0

            def send(target, revision, kind, payload):
                nonlocal serial
                serial += 1
                result = authority.execute(actor, Command(str(serial), target, revision, kind, payload))
                self.assertIn(result.status, {"committed", "case_exists"}, result)
                return result

            for seed in range(5):
                with self.subTest(seed=seed):
                    model = clinical.make_case(seed, whole.VERSION_V2)["clinical_model"]
                    created = send("catalog", None, "generate_clinical_case",
                                   {"seed": seed, "model_version": whole.VERSION_V2})
                    play = "cross-system-" + str(seed)
                    send("case:" + created.data["case_id"], None, "start_playthrough",
                         {"playthrough_id": play})

                    def view():
                        return authority.project(actor, play)

                    def command(kind, payload):
                        return send(play, view().revision, kind, payload)

                    question = "Are you tired and short of breath?"
                    command("ask_patient", {"question": "What is your past medical history?"})
                    command("ask_patient", {"question": question})
                    command("clinical_examine", {"exam_id": "general"})
                    for panel in panels[seed]:
                        command("order_clinical_investigation", {"test_id": panel})
                    command("wait", {"duration_ms": 7200000})
                    evidence = view().data["clinical"]["evidence"]
                    for item in evidence:
                        snapshot = patient.snapshot(model, play, "case", item["source_ms"], 0)
                        if item["kind"] == "interview":
                            asked = item["body"]["question"]
                            topics = clinical.classify_many(asked, model["version"])
                            _, answer, _, _ = clinical.answer_many(model, asked, topics, snapshot)
                            self.assertEqual(item["body"]["answer"], answer)
                        elif item["kind"] == "examination":
                            body, _ = clinical.exam(model, item["source_ms"], "general", snapshot)
                            self.assertEqual(item["body"], body)
                        elif item["kind"] == "investigation":
                            panel = item["acquisition"]["method"].split(":")[-1]
                            body = lab.measure(snapshot["values"], model["sex"], panel=panel,
                                               model_version=whole.VERSION_V2)
                            self.assertEqual(item["body"], body)
                        else:
                            self.fail("Unexpected evidence kind: " + item["kind"])
                        self.assertEqual(item["sha256"], clinical.digest(
                            {k: v for k, v in item.items() if k != "sha256"}))
                    truth = sorted(whole.truth(model))
                    command("submit_diagnosis", {"leading_diagnosis": truth[0], "differential": [truth[0]],
                            "concurrent_diagnoses": truth[1:], "evidence_ids": [e["id"] for e in evidence]})
                    before = view()
                    self.assertEqual(before.data["debrief"]["dimensions"]["evidence_binding"]["status"], "supported")
                    authority = SQLiteAuthority(path, player_safe=True)
                    self.assertEqual(before, view())


if __name__ == "__main__":
    unittest.main()
