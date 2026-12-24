"""Acceptance tests for seeded, heterogeneous fictional anaemia profiles."""
from pathlib import Path
import tempfile
import unittest

import clinical_cases as clinical
import patient_state as patient
import clinical_laboratory as laboratory
from authority import SQLiteAuthority
from port import Actor, Command


VERSION = "adult-pathology-v5"


class AnaemiaPopulationTest(unittest.TestCase):
    def make(self, seed):
        try:
            return clinical.make_case(seed, VERSION)
        except ValueError as exc:
            self.fail(f"Versioned varied anaemia profile not available: {exc}")

    def test_population_is_reproducible_coherent_and_not_perfectly_separated(self):
        groups = {0: [], 1: [], 2: []}
        for seed in range(240):
            case = self.make(seed)
            self.assertEqual(case, self.make(seed))
            model = case["clinical_model"]
            values = patient.values_at(model, 0)
            self.assertEqual(values, patient.values_at(model, 7200000))
            read = lambda k: values["state." + k]["value"]
            hb = read("haemoglobin")
            self.assertLess(hb, 120 if model["sex"] == "female" else 130)
            self.assertGreater(hb, 60)
            self.assertAlmostEqual(read("haematocrit"), read("red_cells") * read("mcv") / 10, delta=.06)
            self.assertAlmostEqual(read("mch"), hb / read("red_cells"), delta=.06)
            self.assertAlmostEqual(read("mchc"), hb * 100 / read("haematocrit"), delta=.06)
            self.assertAlmostEqual(read("transferrin_saturation"),
                                   100 * read("serum_iron") / (25.1 * read("transferrin")), delta=.06)
            self.assertEqual(model["iron_deficiency"], seed % 3 in (0, 2))
            self.assertEqual(model["anemia_of_inflammation"], seed % 3 in (1, 2))
            groups[seed % 3].append({"hb": hb, "ferritin": read("ferritin"),
                "stfr": read("soluble_transferrin_receptor"), "crp": read("crp"),
                "mcv": read("mcv"), "selection": model["pathologies"]})
        for group in groups.values():
            self.assertGreater(len({x["hb"] for x in group}), 12)
            self.assertGreater(len({x["mcv"] for x in group}), 12)
        # Overlap is a design/teaching acceptance property, not a population fit.
        for group in groups.values():
            self.assertTrue(any(x["stfr"] <= 2.2 for x in group))
            self.assertTrue(any(x["stfr"] > 2.2 for x in group))
        self.assertTrue(any(30 <= x["ferritin"] <= 150 for x in groups[2]))
        self.assertGreater(len({tuple(x["selection"].values()) for x in groups[2]}), 30)

    def test_demographics_and_crp_do_not_encode_the_hidden_pattern(self):
        groups = {i: {"ages": set(), "crp": []} for i in range(3)}
        for seed in range(600):
            model = self.make(seed)["clinical_model"]
            group = groups[seed % 3]
            group["ages"].add(model["age"])
            group["crp"].append(patient.values_at(model, 0)["state.crp"]["value"])
        # A previous modular age formula accidentally encoded the diagnosis.
        for group in groups.values():
            self.assertEqual({age % 3 for age in group["ages"]}, {0, 1, 2})
            self.assertGreater(len(group["ages"]), 30)
        for group in (groups[1], groups[2]):
            self.assertLess(min(group["crp"]), max(groups[0]["crp"]))

    def test_persisted_profiles_are_versioned_and_tampering_is_rejected(self):
        model = self.make(8)["clinical_model"]
        self.assertNotEqual(self.make(8)["case_id"], clinical.make_case(8, patient.COMPOSED_MODEL)["case_id"])
        self.assertIn("phenotype", model)
        with self.assertRaises(ValueError):
            patient.values_at({**model, "phenotype": {}}, 0)
        altered_age = 31 if model["age"] != 31 else 32
        with self.assertRaises(ValueError):
            patient.values_at({**model, "age": altered_age}, 0)
        altered = dict(model["pathologies"])
        key = next(iter(altered))
        altered[key] = .123
        with self.assertRaises(ValueError):
            patient.values_at({**model, "pathologies": altered}, 0)

    def test_history_is_not_a_perfect_switch_and_remains_grounded(self):
        answers = {0: set(), 1: set(), 2: set()}
        for seed in range(120):
            model = self.make(seed)["clinical_model"]
            refs, text, _, _ = clinical.answer_many(model, "Have you had joint pain?", ["history"])
            self.assertEqual(refs, ["history"])
            answers[seed % 3].add(text)
            refs, text, _, _ = clinical.answer_many(model, "Have you had kidney disease?", ["history"])
            self.assertEqual(refs, [])
            self.assertEqual(text, "I'm not sure about that.")
        self.assertGreater(len(answers[1]), 1)
        self.assertGreater(len(answers[2]), 1)
        self.assertTrue(answers[0] & answers[1])

    def test_actual_encounter_release_and_recovery(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "game.sqlite3"
            authority = SQLiteAuthority(path, player_safe=True)
            actor = Actor("varied-learner")
            serial = 0
            def command(target, revision, kind, payload):
                nonlocal serial
                serial += 1
                result = authority.execute(actor, Command(f"varied-{serial}", target, revision, kind, payload))
                self.assertEqual(result.status, "committed", result)
                return result
            generation = command("catalog", None, "generate_clinical_case", {"seed": 8, "model_version": VERSION})
            command("case:" + generation.data["case_id"], None, "start_playthrough", {"playthrough_id": "varied"})
            def view():
                return authority.project(actor, "varied")
            public = view().data["clinical"]
            self.assertNotIn("pathologies", public)
            self.assertNotIn("phenotype", public)
            self.assertIn("iron_studies", {x["id"] for x in public["investigations"]})
            for panel in ("cbc", "iron_studies", "crp", "soluble_transferrin_receptor"):
                command("varied", view().revision, "order_clinical_investigation", {"test_id": panel})
            command("varied", view().revision, "wait", {"duration_ms": 7200000})
            prior = view().data
            model = self.make(8)["clinical_model"]
            expected = laboratory.measure(patient.values_at(model, 300000), model["sex"],
                                          panel="iron_studies", model_version=VERSION)
            iron_study = next(e for e in prior["clinical"]["evidence"] if e["label"] == "Iron studies")
            self.assertEqual(iron_study["body"]["measurements"], expected["measurements"])
            authority = SQLiteAuthority(path, player_safe=True)
            self.assertEqual(view().data, prior)
            command("varied", view().revision, "submit_diagnosis", {"leading_diagnosis": "anemia_unspecified",
                    "differential": ["anemia_unspecified"], "evidence_ids": [e["id"] for e in prior["clinical"]["evidence"]
                    if e["label"] == "Full blood count"]})
            self.assertEqual(view().data["debrief"]["dimensions"]["diagnostic_accuracy"]["status"], "appropriate_uncertainty")
            self.assertEqual(view().data["debrief"]["dimensions"]["evidence_binding"]["status"], "supported")
