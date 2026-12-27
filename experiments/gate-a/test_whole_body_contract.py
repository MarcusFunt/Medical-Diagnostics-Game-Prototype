"""Pinned whole-body inputs and shared observation contract checks."""
import unittest
import clinical_cases as clinical
import clinical_generation as generation
import clinical_laboratory as lab
import patient_state as patient
import whole_body_cases as whole
from body_spec import Constitution, DiseaseLoad, PatientSpec


class WholeBodyContractTests(unittest.TestCase):
    def test_supported_whole_body_snapshot_fingerprints(self):
        expected = ['fd3928dda295652212fac03bdb58690f31a6e16e6b5eb7045fcdd199e68cf577', '6b0fc6ec3adc74b06d0cd66a8c56d53fc0f4ad49fe0549e8d33321ba84c7e03a', '28dce9de71557ede71c84b6cc15a3e73b9f433c493c8ce237c7dd589b2f4cda6', '92e9aab48b0bc9bf2f8d44a4f31f21599ca910deeb277836c747f491dac2dc67', '276c51427f62f48dd1a8685ffc497867bedfa58b0de8ac46d854c2243839074b']
        actual = [patient.snapshot(whole.profile(i, whole.VERSION_V2), 'play', 'case', 300000, 3)['sha256'] for i in range(5)]
        self.assertEqual(actual, expected)

    def test_pinned_inputs_and_old_capabilities(self):
        mechanisms = {"iron_deficiency": .8}
        baselines = {"baseline_haemoglobin": 140}
        exposures = {"pack_years": 2}
        spec = PatientSpec(Constitution(42, "female", 165, 68, baselines),
                           DiseaseLoad(mechanisms), exposures)
        mechanisms.clear()
        baselines.clear()
        exposures.clear()
        self.assertEqual(spec.disease.mechanisms["iron_deficiency"], .8)
        self.assertEqual(spec.constitution.baselines["baseline_haemoglobin"], 140)
        self.assertEqual(spec.exposures["pack_years"], 2)
        for mapping in (spec.disease.mechanisms, spec.constitution.baselines, spec.exposures):
            with self.assertRaises(TypeError):
                mapping["x"] = 1
        # The original graph is retired and cannot be restored.
        self.assertNotIn(whole.VERSION, {route.model_version for route in generation.ROUTES.values()})
        self.assertNotIn(whole.VERSION, patient.SUPPORTED_MODELS)
        with self.assertRaises(ValueError):
            clinical.make_case(0, whole.VERSION)
        old = clinical.make_case(0, patient.MULTIMODAL_MODEL)["clinical_model"]
        self.assertNotIn("state.wb_haemoglobin", patient.values_at(old, 0))
        self.assertNotIn("nutritional_vitamin_markers", clinical.investigations_for(old))

    def test_all_panels_use_same_graph_at_source_time(self):
        for seed in range(50):
            model = clinical.make_case(seed, whole.VERSION_V2)["clinical_model"]
            snapshot = patient.snapshot(model, "play", "case", 300000, 3)
            raw = whole.evaluate(model, 300000)
            for key, value in whole.unpack(snapshot["values"], patient.OWNER).items():
                self.assertEqual(value, raw[key])
            for panel in whole.PANEL_MAP:
                with self.subTest(seed=seed, panel=panel):
                    report, _ = clinical.report(model, 300000, panel, snapshot)
                    capture = lab.capture(snapshot, "order", panel)
                    self.assertEqual(capture["body"], report)
                    self.assertEqual(capture["acquisition"]["patient_snapshot_sha256"], snapshot["sha256"])
            for exam in whole.EXAMS:
                self.assertEqual(clinical.exam(model, 300000, exam, snapshot),
                                 whole.examine(snapshot["values"], exam, patient.OWNER))

    def test_whole_body_interview_topics_are_version_scoped(self):
        model = whole.profile(2)
        question = "Have your ankles been swollen? Are you tired?"
        topics = clinical.classify_many(question, whole.VERSION_V2)
        self.assertIn("swelling", topics)
        refs, text, _, _ = clinical.answer_many(model, question, topics)
        self.assertIn("swelling", refs)
        self.assertIn("swelling around my ankles", text)
        self.assertNotIn("swelling", clinical.topic_ids(patient.MULTIMODAL_MODEL))

    def test_kinetic_state_changes_without_rewriting_collected_samples(self):
        model = whole.profile(3)
        first = patient.snapshot(model, "play", "case", 300000, 1)
        later = patient.snapshot(model, "play", "case", 21600000, 2)
        captured = lab.capture(first, "early", "abg")
        self.assertNotEqual(first["values"]["state.wb_bicarbonate"],
                            later["values"]["state.wb_bicarbonate"])
        self.assertNotEqual(captured["body"], lab.capture(later, "late", "abg")["body"])
        self.assertEqual(captured, lab.capture(first, "early", "abg"))

    def test_mechanistic_directions_and_pinned_model(self):
        values = [whole.evaluate(whole.profile(seed), 0) for seed in range(5)]
        self.assertLess(values[0]["ferritin"], 15)
        self.assertGreater(values[0]["c_reactive_protein"], 5)
        self.assertLess(values[1]["erythropoietin_drive"], 1)
        self.assertGreater(values[1]["creatinine"], 110)
        self.assertLess(values[2]["renal_perfusion_factor"], 1)
        self.assertLess(values[2]["ejection_fraction"], 45)
        self.assertGreater(values[2]["creatinine"], 110)
        self.assertLess(values[3]["bicarbonate"], 22)
        self.assertGreater(values[3]["arterial_pco2"], 1.5 * values[3]["bicarbonate"] + 10)
        self.assertLess(values[4]["serum_b12"], 160)
        self.assertGreater(values[4]["mma"], .4)
        self.assertGreater(values[4]["creatinine"], 110)
        model = whole.profile(0)
        model["patient_spec"]["disease"]["mechanisms"]["iron_deficiency"] = .1
        with self.assertRaises(ValueError):
            patient.values_at(model, 0)


if __name__ == "__main__":
    unittest.main()
