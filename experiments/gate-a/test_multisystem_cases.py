"""Versioned chronic/acute combination acceptance tests."""
import copy
from pathlib import Path
import tempfile
import unittest

import anaemia_population
import anaemia_pathology as anaemia
import acute_pathology as acute
import clinical_cases as clinical
import patient_state as patient
import clinical_laboratory as lab
from authority import SQLiteAuthority
from port import Actor, Command

VERSION = "adult-multisystem-v7"


class MultisystemTests(unittest.TestCase):
    def make(self, seed):
        return clinical.make_case(seed, VERSION)

    def test_population_combines_both_mechanisms_and_preserves_identities(self):
        groups = [set() for _ in range(6)]
        masked = 0
        for seed in range(360):
            case = self.make(seed)
            self.assertEqual(case, self.make(seed))
            model = case["clinical_model"]
            chronic = {k: v for k, v in model["pathologies"].items() if k in (anaemia.IRON, anaemia.INFLAMMATION)}
            chronic_values = anaemia_population.observations(chronic, model["phenotype"]["chronic"], model["sex"])
            start = patient.values_at(model, 0)
            end = patient.values_at(model, 21600000)
            self.assertEqual(end, patient.values_at(model, 28800000))
            value = lambda state, name: state["state." + name]["value"]
            self.assertEqual(model["iron_deficiency"], seed % 3 in (0, 2))
            self.assertEqual(model["anemia_of_inflammation"], seed % 3 in (1, 2))
            self.assertEqual(model["volume_depletion"], seed % 6 < 3)
            self.assertEqual(model["hyperglycemia"], seed % 6 >= 3)
            self.assertEqual(len(clinical.diagnoses(model)), len(model["pathologies"]))
            self.assertEqual(value(end, "mcv"), chronic_values["mcv"])
            self.assertGreaterEqual(value(start, "haemoglobin"), chronic_values["haemoglobin"])
            self.assertGreaterEqual(value(end, "haemoglobin"), value(start, "haemoglobin"))
            self.assertGreater(value(start, "heart_rate"), chronic_values["heart_rate"])
            self.assertGreaterEqual(value(end, "heart_rate"), value(start, "heart_rate"))
            self.assertGreater(value(end, "urea_nitrogen"), value(start, "urea_nitrogen"))
            self.assertEqual(value(start, "urine_glucose") == "negative", not model["hyperglycemia"])
            self.assertAlmostEqual(value(end, "haematocrit"), value(end, "red_cells") * value(end, "mcv") / 10, delta=.06)
            self.assertAlmostEqual(value(end, "mch"), value(end, "haemoglobin") / value(end, "red_cells"), delta=.06)
            self.assertAlmostEqual(value(end, "mchc"), value(end, "haemoglobin") * 100 / value(end, "haematocrit"), delta=.06)
            self.assertAlmostEqual(value(end, "transferrin_saturation"),
                                   100 * value(end, "serum_iron") / (25.1 * value(end, "transferrin")), delta=.06)
            self.assertGreater(value(end, "systolic_pressure"), value(end, "diastolic_pressure"))
            groups[seed % 6].add(model["age"])
            masked += value(end, "haemoglobin") >= (120 if model["sex"] == "female" else 130)
        self.assertTrue(all(len(ages) > 20 for ages in groups))
        self.assertGreater(masked, 0, "Hemoconcentration should sometimes mask baseline low Hb.")

    def test_pinned_profile_and_model_versions(self):
        model = self.make(8)["clinical_model"]
        self.assertNotEqual(self.make(8)["case_id"], clinical.make_case(8, patient.METABOLIC_MODEL)["case_id"])
        self.assertNotEqual(self.make(8)["case_id"], clinical.make_case(8, patient.VARIED_MODEL)["case_id"])
        changed = copy.deepcopy(model)
        changed["phenotype"]["chronic"]["joint_history"] = int(changed["phenotype"]["chronic"]["joint_history"])
        with self.assertRaises(ValueError):
            patient.values_at(changed, 0)
        changed = copy.deepcopy(model)
        changed["phenotype"]["acute"]["glucose"] += .01
        with self.assertRaises(ValueError):
            patient.values_at(changed, 0)
        changed = {**model, "hyperglycemia": not model["hyperglycemia"]}
        with self.assertRaises(ValueError):
            patient.values_at(changed, 0)
        # Entire legal seed range is valid.
        patient.values_at(self.make(2**31 - 1)["clinical_model"], 0)

    def test_history_combines_long_and_recent_symptoms_without_hallucinating(self):
        model = self.make(3)["clinical_model"]
        reports = patient.knowledge_for(model)
        self.assertIn("weeks", reports["fatigue"]["text"])
        self.assertIn("frequently", reports["presenting"]["text"])
        self.assertIn("days", reports["onset"]["text"])
        refs, text, _, _ = clinical.answer_many(model, "Have you had kidney disease?", ["history"])
        self.assertEqual(refs, [])
        self.assertEqual(text, "I'm not sure about that.")
        _, text, _, _ = clinical.answer_many(model, "Have you had joint pain? Are you thirsty?", ["history", "thirst"])
        self.assertIn(reports["history"]["text"], text)
        self.assertIn(reports["thirst"]["text"], text)

    def encounter(self, seed, check):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "game.sqlite3"
            authority = SQLiteAuthority(path, player_safe=True)
            actor = Actor("mixed-learner")
            serial = 0
            def command(target, revision, kind, payload):
                nonlocal serial
                serial += 1
                result = authority.execute(actor, Command(f"multi-{serial}", target, revision, kind, payload))
                self.assertEqual(result.status, "committed", result)
                return result
            generation = command("catalog", None, "generate_clinical_case", {"seed": seed, "model_version": VERSION})
            command("case:" + generation.data["case_id"], None, "start_playthrough", {"playthrough_id": "multi"})
            def view():
                return authority.project(actor, "multi")
            def act(kind, payload):
                return command("multi", view().revision, kind, payload)
            def restore():
                nonlocal authority
                authority = SQLiteAuthority(path, player_safe=True)
                return view()
            check(view, act, restore)

    def test_timed_shared_capture_and_wrong_diagnosis_feedback(self):
        def check(view, act, restore):
            model = self.make(5)["clinical_model"]
            public = view().data["clinical"]
            self.assertNotIn("phenotype", public)
            self.assertNotIn("pathologies", public)
            for panel in ("cbc", "chemistry", "iron_studies", "crp", "urinalysis", "ecg"):
                act("order_clinical_investigation", {"test_id": panel})
            act("wait", {"duration_ms": 7200000})
            prior = view().data
            expected = lab.measure(patient.values_at(model, 300000), model["sex"],
                                   panel="iron_studies", model_version=VERSION)
            iron = next(e for e in prior["clinical"]["evidence"] if e["label"] == "Iron studies")
            self.assertEqual(iron["body"]["measurements"], expected["measurements"])
            ecg = next(e for e in prior["clinical"]["evidence"] if e["label"] == "12-lead ECG report")
            rate = patient.values_at(model, 300000)["state.heart_rate"]["value"]
            self.assertTrue(any(f"at {rate} /min." in finding for finding in ecg["body"]["findings"]))
            self.assertEqual(restore().data, prior)
            act("submit_diagnosis", {"leading_diagnosis": "pneumonia", "differential": ["pneumonia"],
                "evidence_ids": [e["id"] for e in prior["clinical"]["evidence"]]})
            debrief = view().data["debrief"]
            self.assertEqual(debrief["rubric_version"], "adult-multisystem-rubric/1")
            dims = debrief["dimensions"]
            self.assertEqual(dims["diagnostic_accuracy"]["status"], "incorrect")
            self.assertEqual(dims["evidence_binding"]["status"], "insufficient")
            self.assertIn("hyperglycemia", dims["evidence_binding"]["supported_diagnoses"])
            self.assertIn("pneumonia", dims["evidence_binding"]["missing_diagnoses"])
            self.assertEqual(restore().data["debrief"], debrief)
        self.encounter(5, check)

    def test_acute_only_evidence_cannot_prove_chronic_cause(self):
        def check(view, act, restore):
            for panel in ("chemistry", "urinalysis"):
                act("order_clinical_investigation", {"test_id": panel})
            act("wait", {"duration_ms": 1800000})
            cited = [e["id"] for e in view().data["clinical"]["evidence"]]
            act("submit_diagnosis", {"leading_diagnosis": "hyperglycemia",
                "differential": ["hyperglycemia"], "concurrent_diagnoses": ["iron_deficiency_anemia"],
                "evidence_ids": cited})
            dims = view().data["debrief"]["dimensions"]
            self.assertEqual(dims["diagnostic_accuracy"]["status"], "correct")
            self.assertEqual(dims["evidence_binding"]["status"], "partial")
            self.assertIn("iron_deficiency_anemia", dims["evidence_binding"]["missing_diagnoses"])
            self.assertIn("cbc", dims["test_selection"]["missing_released"])
            self.assertIn("hyperglycemia", dims["evidence_binding"]["supported_diagnoses"])
        self.encounter(3, check)

    def test_strict_visible_panel_validation(self):
        model = self.make(268)["clinical_model"]
        body = lab.measure(patient.values_at(model, 300000), model["sex"], panel="cbc", model_version=VERSION)
        item = {"kind": "investigation", "label": "Full blood count", "body": body,
                "roles": ["low_haemoglobin", "raised_crp"], "supports": ["iron_deficiency_anemia"]}
        self.assertEqual(clinical.multisystem_evidence_roles(item, model["sex"]), {"cbc_captured"})
        bad = copy.deepcopy(item)
        bad["body"]["measurements"][0]["unit"] = "kg"
        self.assertEqual(clinical.multisystem_evidence_roles(bad, model["sex"]), set())
        bad = copy.deepcopy(item)
        bad["body"]["measurements"][-1] = bad["body"]["measurements"][0]
        self.assertEqual(clinical.multisystem_evidence_roles(bad, model["sex"]), set())
        bad = copy.deepcopy(item)
        bad["body"]["measurements"][0]["value"] = float("nan")
        self.assertEqual(clinical.multisystem_evidence_roles(bad, model["sex"]), set())

    def test_masked_anaemia_earns_bounded_uncertainty_not_full_diagnosis(self):
        def check(view, act, restore):
            for panel in ("cbc", "chemistry", "urinalysis"):
                act("order_clinical_investigation", {"test_id": panel})
            act("wait", {"duration_ms": 1800000})
            cited = [e["id"] for e in view().data["clinical"]["evidence"]]
            act("submit_diagnosis", {"leading_diagnosis": "hyperglycemia",
                "differential": ["hyperglycemia"], "evidence_ids": cited})
            debrief = view().data["debrief"]
            self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"], "appropriate_uncertainty")
            self.assertIn("anemia_of_inflammation", debrief["reference_diagnoses"])
            self.assertEqual(debrief["dimensions"]["evidence_binding"]["status"], "supported")
            self.assertIn("latent chronic", debrief["uncertainty"]["cause"])
            self.assertEqual(restore().data["debrief"], debrief)
        self.encounter(268, check)

    def test_all_three_causes_can_be_submitted_and_replayed(self):
        def check(view, act, restore):
            act("submit_diagnosis", {"leading_diagnosis": "iron_deficiency_anemia",
                "differential": ["iron_deficiency_anemia"],
                "concurrent_diagnoses": ["anemia_of_inflammation", "hyperglycemia"], "evidence_ids": []})
            debrief = view().data["debrief"]
            self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"], "correct")
            self.assertEqual(debrief["dimensions"]["evidence_binding"]["status"], "none_cited")
            self.assertEqual(set(debrief["reference_diagnoses"]), {"iron_deficiency_anemia", "anemia_of_inflammation", "hyperglycemia"})
            self.assertEqual(restore().data["debrief"], debrief)
        self.encounter(5, check)
