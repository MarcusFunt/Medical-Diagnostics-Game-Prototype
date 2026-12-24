"""Acceptance tests for the separate acute metabolic teaching model."""
from pathlib import Path
import tempfile
import unittest

import clinical_cases as clinical
import patient_state as patient
import clinical_laboratory as lab
from authority import SQLiteAuthority
from port import Actor, Command

VERSION = "adult-metabolic-v6"


class MetabolicCaseTest(unittest.TestCase):
    def make(self, seed):
        try:
            return clinical.make_case(seed, VERSION)
        except ValueError as exc:
            self.fail(f"Versioned metabolic case is unavailable: {exc}")

    def test_seeded_profiles_are_coherent_and_demographics_not_pattern_encoded(self):
        ages = [set(), set(), set()]
        for seed in range(300):
            case = self.make(seed)
            self.assertEqual(case, self.make(seed))
            model = case["clinical_model"]
            initial = patient.values_at(model, 0)
            final = patient.values_at(model, 21600000)
            self.assertEqual(final, patient.values_at(model, 28800000))
            def value(state, name):
                return state["state." + name]["value"]
            self.assertEqual(model["volume_depletion"], seed % 3 in (0, 2))
            self.assertEqual(model["hyperglycemia"], seed % 3 in (1, 2))
            self.assertEqual(value(initial, "volume_status"), "depleted" if model["volume_depletion"] else "normal")
            self.assertEqual(value(initial, "urine_glucose") == "negative", not model["hyperglycemia"])
            self.assertEqual(value(final, "urine_ketones"), "negative")
            self.assertGreaterEqual(value(final, "heart_rate"), value(initial, "heart_rate"))
            self.assertGreater(value(final, "urea_nitrogen"), value(initial, "urea_nitrogen"))
            self.assertLessEqual(value(final, "systolic_pressure"), value(initial, "systolic_pressure"))
            self.assertGreater(value(final, "systolic_pressure"), value(final, "diastolic_pressure"))
            self.assertEqual(value(initial, "glucose"), value(final, "glucose"))
            self.assertAlmostEqual(value(final, "haematocrit"), value(final, "red_cells") * value(final, "mcv") / 10, delta=.06)
            self.assertAlmostEqual(value(final, "mch"), value(final, "haemoglobin") / value(final, "red_cells"), delta=.06)
            self.assertAlmostEqual(value(final, "mchc"), value(final, "haemoglobin") * 100 / value(final, "haematocrit"), delta=.06)
            if model["volume_depletion"]:
                self.assertGreater(value(final, "haemoglobin"), value(initial, "haemoglobin"))
            ages[seed % 3].add(model["age"])
        for group in ages:
            self.assertEqual({age % 3 for age in group}, {0, 1, 2})
            self.assertGreater(len(group), 30)

    def test_urea_is_not_a_perfect_surrogate_for_primary_volume_deficit(self):
        groups = [[], [], []]
        for seed in range(600):
            model = self.make(seed)["clinical_model"]
            groups[seed % 3].append(patient.values_at(model, 0)["state.urea_nitrogen"]["value"])
        self.assertLess(min(groups[0]), max(groups[1]))
        self.assertLess(min(groups[2]), max(groups[1]))

    def test_legacy_and_pinned_profile_integrity(self):
        model = self.make(8)["clinical_model"]
        self.assertNotEqual(self.make(8)["case_id"], clinical.make_case(8, patient.MULTIMODAL_MODEL)["case_id"])
        self.assertIn("pathologies", model)
        with self.assertRaises(ValueError):
            patient.values_at({**model, "phenotype": {}}, 0)
        with self.assertRaises(ValueError):
            patient.values_at({**model, "volume_depletion": False}, 0)
        altered = dict(model["pathologies"]); altered[next(iter(altered))] = .123
        with self.assertRaises(ValueError):
            patient.values_at({**model, "pathologies": altered}, 0)

    def encounter(self, seed, check):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "game.sqlite3"
            authority = SQLiteAuthority(path, player_safe=True)
            actor = Actor("metabolic-learner")
            serial = 0
            def command(target, revision, kind, payload):
                nonlocal serial
                serial += 1
                result = authority.execute(actor, Command(f"metabolic-{serial}", target, revision, kind, payload))
                self.assertEqual(result.status, "committed", result)
                return result
            generation = command("catalog", None, "generate_clinical_case", {"seed": seed, "model_version": VERSION})
            command("case:" + generation.data["case_id"], None, "start_playthrough", {"playthrough_id": "metabolic"})
            def view():
                return authority.project(actor, "metabolic")
            def act(kind, payload):
                return command("metabolic", view().revision, kind, payload)
            def restore():
                nonlocal authority
                authority = SQLiteAuthority(path, player_safe=True)
                return view()
            check(view, act, restore)

    def test_timed_released_workup_is_immutable_and_repeat_acquisition_changes(self):
        def check(view, act, restore):
            model = self.make(2)["clinical_model"]
            public = view().data["clinical"]
            self.assertNotIn("pathologies", public)
            self.assertNotIn("phenotype", public)
            view_initial = public["current_vitals"]
            act("ask_patient", {"question": "Have you had trouble keeping up with fluids?"})
            act("clinical_examine", {"exam_id": "general"})
            for panel in ("cbc", "chemistry", "urinalysis", "ecg"):
                act("order_clinical_investigation", {"test_id": panel})
            act("wait", {"duration_ms": 1800000})
            prior = view().data
            first = next(e for e in prior["clinical"]["evidence"] if e["label"] == "Chemistry panel")
            expected = lab.measure(patient.values_at(model, 300000), model["sex"], panel="chemistry", model_version=VERSION)
            self.assertEqual(first["body"]["measurements"], expected["measurements"])
            self.assertEqual(first["acquisition"]["source_ms"], 300000)
            ecg = next(e for e in prior["clinical"]["evidence"] if e["label"] == "12-lead ECG report")
            self.assertEqual(ecg["body"]["artifact"]["shape"], [5000, 12])
            rate = patient.values_at(model, 300000)["state.heart_rate"]["value"]
            self.assertTrue(any(f"at {rate} /min." in finding for finding in ecg["body"]["findings"]))
            self.assertEqual(ecg["acquisition"]["source_ms"], 300000)
            self.assertEqual(restore().data, prior)
            for _ in range(3):
                act("wait", {"duration_ms": 7200000})
            self.assertNotEqual(view().data["clinical"]["current_vitals"], view_initial)
            act("order_clinical_investigation", {"test_id": "chemistry"})
            act("wait", {"duration_ms": 1800000})
            results = [e for e in view().data["clinical"]["evidence"] if e["label"] == "Chemistry panel"]
            self.assertEqual(results[0], first)
            self.assertNotEqual(results[1]["acquisition"]["acquisition_id"], first["acquisition"]["acquisition_id"])
            self.assertNotEqual(results[1]["body"]["measurements"], first["body"]["measurements"])
            after = view().data
            self.assertEqual(restore().data, after)
        self.encounter(2, check)

    def test_wrong_claim_cannot_borrow_renal_or_glucose_evidence(self):
        def check(view, act, restore):
            for panel in ("chemistry", "urinalysis"):
                act("order_clinical_investigation", {"test_id": panel})
            act("wait", {"duration_ms": 1800000})
            cited = [e["id"] for e in view().data["clinical"]["evidence"]]
            act("submit_diagnosis", {"leading_diagnosis": "pneumonia",
                "differential": ["pneumonia"], "evidence_ids": cited})
            debrief = view().data["debrief"]
            self.assertEqual(debrief["rubric_version"], "adult-metabolic-rubric/1")
            dims = debrief["dimensions"]
            self.assertEqual(dims["diagnostic_accuracy"]["status"], "incorrect")
            self.assertEqual(dims["evidence_binding"]["status"], "insufficient")
            self.assertEqual(dims["evidence_binding"]["missing_diagnoses"], ["pneumonia"])
            self.assertTrue(any("pneumonia" in item.lower() and "pathway" in item.lower()
                                for item in dims["evidence_binding"]["missing_findings"]))
            self.assertIn("hyperglycemia", dims["evidence_binding"]["supported_diagnoses"])
            self.assertEqual(restore().data["debrief"], debrief)
        self.encounter(1, check)

    def test_cause_not_claimed_with_incomplete_workup(self):
        def check(view, act, restore):
            act("order_clinical_investigation", {"test_id": "chemistry"})
            act("wait", {"duration_ms": 1800000})
            cited = [e["id"] for e in view().data["clinical"]["evidence"]]
            act("submit_diagnosis", {"leading_diagnosis": "hyperglycemia",
                "differential": ["hyperglycemia"], "evidence_ids": cited})
            dims = view().data["debrief"]["dimensions"]
            self.assertEqual(dims["diagnostic_accuracy"]["status"], "correct")
            self.assertEqual(dims["evidence_binding"]["status"], "insufficient")
            self.assertIn("urinalysis", dims["test_selection"]["missing_released"])
            binding = dims["evidence_binding"]
            self.assertTrue(any("urine glucose" in item.lower() for item in binding["missing_findings"]))
            self.assertTrue(any("blood glucose" in item.lower() for item in binding["cited_findings"]))
            self.assertFalse(any("blood glucose" in item.lower() for item in binding["missing_findings"]))
        self.encounter(1, check)
