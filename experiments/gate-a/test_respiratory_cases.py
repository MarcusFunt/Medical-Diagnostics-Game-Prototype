"""Playable versioned respiratory assessment acceptance tests."""
import copy
from pathlib import Path
import tempfile
import unittest

import clinical_cases as clinical
import patient_state as patient
import clinical_laboratory as lab
import respiratory_population as population
from authority import SQLiteAuthority
from port import Actor, Command

VERSION = "adult-respiratory-v8"


class RespiratoryCaseTests(unittest.TestCase):
    def make(self, seed):
        return clinical.make_case(seed, VERSION)

    def test_pinned_case_and_separate_exam_radiograph(self):
        discordant = 0
        for seed in range(120):
            model = self.make(seed)["clinical_model"]
            self.assertEqual(self.make(seed), self.make(seed))
            self.assertEqual(model["infection"], seed % 3 in (0, 2))
            self.assertEqual(model["asthma"], seed % 3 in (1, 2))
            vals = patient.values_at(model, 0)
            expected = population.trajectory(model, 0)
            for key, value in expected.items():
                self.assertEqual(vals["state." + key]["value"], value)
            exam, _ = clinical.exam(model, 0, "respiratory")
            xray, _ = clinical.report(model, 0, "chest_xray")
            focal = "Focal inspiratory crackles at the right base." in exam["findings"]
            opacity = "Right lower-zone air-space opacity." in xray["findings"]
            self.assertEqual(focal, model["phenotype"]["focal_exam"])
            self.assertEqual(opacity, model["phenotype"]["radiographic_opacity"])
            self.assertEqual("Diffuse expiratory wheeze." in exam["findings"], model["phenotype"]["current_wheeze"])
            discordant += focal != opacity
        self.assertGreater(discordant, 0)
        model = self.make(2)["clinical_model"]
        changed = copy.deepcopy(model)
        changed["phenotype"]["prior_wheeze"] = int(changed["phenotype"]["prior_wheeze"])
        with self.assertRaises(ValueError):
            patient.values_at(changed, 0)
        with self.assertRaises(ValueError):
            patient.values_at({**model, "asthma": False}, 0)

    def test_version_scoped_wheeze_and_unknown_history(self):
        model = self.make(2)["clinical_model"]
        self.assertEqual(clinical.classify_many("Have you noticed wheezing?", VERSION), ["breath"])
        self.assertEqual(clinical.classify_many("Have you noticed wheezing?"), ["unknown"])
        question = "Have you had spells of wheezing before? Have you felt feverish? Do you have kidney disease?"
        topics = clinical.classify_many(question, VERSION)
        refs, text, _, _ = clinical.answer_many(model, question, topics)
        self.assertIn("history", refs)
        self.assertIn("fever", refs)
        self.assertIn("spells of wheezing", text)
        self.assertIn("I'm not sure about that.", text)
        refs, text, _, _ = clinical.answer_many(model, "Have you previously had kidney disease?", ["history"])
        self.assertEqual(refs, [])
        self.assertEqual(text, "I'm not sure about that.")

    def encounter(self, seed, check):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "game.sqlite3"
            authority = SQLiteAuthority(path, player_safe=True)
            actor = Actor("respiratory-learner")
            serial = 0
            def command(target, revision, kind, payload):
                nonlocal serial
                serial += 1
                receipt = authority.execute(actor, Command(f"respiratory-{serial}", target, revision, kind, payload))
                self.assertEqual(receipt.status, "committed", receipt)
                return receipt
            generation = command("catalog", None, "generate_clinical_case", {"seed": seed, "model_version": VERSION})
            command("case:" + generation.data["case_id"], None, "start_playthrough", {"playthrough_id": "respiratory"})
            def view():
                return authority.project(actor, "respiratory")
            def act(kind, payload):
                return command("respiratory", view().revision, kind, payload)
            def restore():
                nonlocal authority
                authority = SQLiteAuthority(path, player_safe=True)
                return view()
            check(view, act, restore)

    def test_captured_abg_ecg_history_and_both_causes(self):
        def check(view, act, restore):
            model = self.make(2)["clinical_model"]
            act("ask_patient", {"question": "Have you had spells of wheezing before? Have you been coughing?"})
            act("clinical_examine", {"exam_id": "respiratory"})
            for test_id in ("abg", "chemistry", "cbc", "crp", "ecg", "chest_xray"):
                act("order_clinical_investigation", {"test_id": test_id})
            act("wait", {"duration_ms": 1800000})
            prior = view().data
            expected = patient.values_at(model, 300000)
            for panel in ("abg", "chemistry", "crp"):
                report = next(e for e in prior["clinical"]["evidence"] if e["label"] == clinical.INVESTIGATIONS[panel]["label"])
                self.assertEqual(report["body"]["measurements"],
                                 lab.measure(expected, model["sex"], panel=panel, model_version=VERSION)["measurements"])
                self.assertEqual(report["acquisition"]["source_ms"], 300000)
            ecg = next(e for e in prior["clinical"]["evidence"] if e["label"] == "12-lead ECG report")
            self.assertTrue(any(f'at {expected["state.heart_rate"]["value"]} /min.' in f for f in ecg["body"]["findings"]))
            self.assertEqual(restore().data, prior)
            act("submit_diagnosis", {"leading_diagnosis": "pneumonia", "differential": ["pneumonia"],
                "concurrent_diagnoses": ["asthma"], "evidence_ids": [e["id"] for e in prior["clinical"]["evidence"]]})
            feedback = view().data["debrief"]
            self.assertEqual(feedback["rubric_version"], "adult-respiratory-rubric/1")
            dims = feedback["dimensions"]
            self.assertEqual(dims["diagnostic_accuracy"]["status"], "correct")
            self.assertEqual(dims["evidence_binding"]["status"], "supported")
            self.assertEqual(restore().data["debrief"], feedback)
        self.encounter(2, check)

    def test_gases_are_not_cause_evidence(self):
        def check(view, act, restore):
            act("order_clinical_investigation", {"test_id": "abg"})
            act("wait", {"duration_ms": 1800000})
            act("submit_diagnosis", {"leading_diagnosis": "asthma", "differential": ["asthma"],
                "evidence_ids": [e["id"] for e in view().data["clinical"]["evidence"]]})
            dims = view().data["debrief"]["dimensions"]
            self.assertEqual(dims["diagnostic_accuracy"]["status"], "correct")
            self.assertEqual(dims["evidence_binding"]["status"], "insufficient")
            self.assertIn("asthma", dims["evidence_binding"]["missing_diagnoses"])
        self.encounter(1, check)

    def test_unsupported_wrong_pneumonia(self):
        def check(view, act, restore):
            act("ask_patient", {"question": "Have you had spells of wheezing before? Have you been coughing?"})
            act("clinical_examine", {"exam_id": "respiratory"})
            act("order_clinical_investigation", {"test_id": "chest_xray"})
            act("wait", {"duration_ms": 1800000})
            act("submit_diagnosis", {"leading_diagnosis": "pneumonia", "differential": ["pneumonia"],
                "evidence_ids": [e["id"] for e in view().data["clinical"]["evidence"]]})
            dims = view().data["debrief"]["dimensions"]
            self.assertEqual(dims["diagnostic_accuracy"]["status"], "incorrect")
            self.assertEqual(dims["evidence_binding"]["status"], "insufficient")
            self.assertIn("asthma", dims["evidence_binding"]["supported_diagnoses"])
        self.encounter(1, check)

    def test_repeat_blood_gas_keeps_first_capture_immutable(self):
        def check(view, act, restore):
            model = self.make(2)["clinical_model"]
            act("order_clinical_investigation", {"test_id": "abg"})
            act("wait", {"duration_ms": 1800000})
            first = next(e for e in view().data["clinical"]["evidence"] if e["label"] == "Arterial blood gas")
            for _ in range(3):
                act("wait", {"duration_ms": 7200000})
            act("order_clinical_investigation", {"test_id": "abg"})
            act("wait", {"duration_ms": 1800000})
            results = [e for e in view().data["clinical"]["evidence"] if e["label"] == "Arterial blood gas"]
            self.assertEqual(len(results), 2)
            self.assertEqual(results[0], first)
            self.assertNotEqual(results[1]["body"]["measurements"], first["body"]["measurements"])
            expected = lab.measure(patient.values_at(model, results[1]["source_ms"]), model["sex"], panel="abg", model_version=VERSION)
            self.assertEqual(results[1]["body"]["measurements"], expected["measurements"])
            self.assertEqual(restore().data["clinical"]["evidence"][-2:], results)
        self.encounter(2, check)

    def test_discordant_findings_and_no_hidden_support(self):
        self.assertEqual(clinical.respiratory_evidence_roles({
            "kind": "examination", "body": {"findings": "Diffuse expiratory wheeze."},
            "supports": ["asthma"], "roles": ["diffuse_wheeze"]}), set())
        def check(view, act, restore):
            act("ask_patient", {"question": "Have you had spells of wheezing before?"})
            act("clinical_examine", {"exam_id": "respiratory"})
            act("submit_diagnosis", {"leading_diagnosis": "asthma", "differential": ["asthma"],
                "evidence_ids": [e["id"] for e in view().data["clinical"]["evidence"]]})
            dims = view().data["debrief"]["dimensions"]
            self.assertEqual(dims["diagnostic_accuracy"]["status"], "correct")
            self.assertEqual(dims["evidence_binding"]["status"], "insufficient")
            self.assertTrue(any("current diffuse" in f for f in dims["evidence_binding"]["missing_findings"]))
        self.encounter(4, check)
