"""Composition rules and the anaemia cases through the real Gate A authority."""
from contextlib import closing
from copy import deepcopy
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest

import anaemia_pathology as anaemia
import clinical_cases as clinical
import clinical_laboratory as lab
import patient_state as patient
from authority import SQLiteAuthority
from pathology_composition import Component, Effect, Rule, Variable, compose
from port import Actor, Command


class CompositionTest(unittest.TestCase):
    def test_components_combine_without_order_dependence(self):
        iron, inflammation = anaemia.IRON, anaemia.INFLAMMATION
        first = anaemia.evaluate({iron: .9, inflammation: .8})
        second = compose({inflammation: .8, iron: .9}, dict(reversed(list(anaemia.VARIABLES.items()))),
                         dict(reversed(list(anaemia.COMPONENTS.items()))), tuple(reversed(anaemia.RULES)))
        self.assertEqual(first.values, second.values)
        self.assertAlmostEqual(first.values["available_iron"], .1 * (1 - .65 * .8))
        self.assertEqual(first.contributions["iron_stores"], ((iron, -.9),))
        self.assertLess(first.values["marrow_drive"], anaemia.evaluate({iron: .9}).values["marrow_drive"])
        self.assertEqual(anaemia.evaluate({}).values["marrow_drive"], 1)
        with self.assertRaises(TypeError):
            first.values["iron_stores"] = 1

    def test_multiple_components_can_affect_the_same_variable(self):
        variables = {"x": Variable("g/L", 0, 10, 5)}
        components = {"a": Component((Effect("x", "g/L", -2),)),
                      "b": Component((Effect("x", "g/L", 3),))}
        result = compose({"b": .5, "a": 1}, variables, components, ())
        self.assertEqual(result.values["x"], 4.5)
        self.assertEqual(result.contributions["x"], (("a", -2), ("b", 1.5)))

    def test_invalid_inputs_units_bounds_and_rules_fail_closed(self):
        for selection in ({"missing": 1}, {anaemia.IRON: 0}, {anaemia.IRON: -1},
                          {anaemia.IRON: 1.01}, {anaemia.IRON: float("nan")}, {anaemia.IRON: True}):
            with self.subTest(selection=selection), self.assertRaises(ValueError):
                anaemia.evaluate(selection)
        variables = {"x": Variable("g/L", 0, 10, 5), "y": Variable("g/L", 0, 10)}
        rules = (Rule("y", ("x",), "g/L", lambda v: v["x"]),)
        for effects in ((Effect("x", "mg/L", 1),), (Effect("y", "g/L", 1),),
                        (Effect("x", "g/L", 9),), (Effect("x", "g/L", 1), Effect("x", "g/L", 1))):
            with self.subTest(effects=effects), self.assertRaises(ValueError):
                compose({"a": 1}, variables, {"a": Component(effects)}, rules)
        with self.assertRaises(ValueError):
            compose({}, variables, {}, rules + rules)
        with self.assertRaises(ValueError):
            compose({}, variables, {}, ())
        with self.assertRaises(ValueError):
            compose({}, {"a": Variable("1", 0, 1), "b": Variable("1", 0, 1)}, {}, (
                Rule("a", ("b",), "1", lambda v: v["b"]),
                Rule("b", ("a",), "1", lambda v: v["a"])))
        with self.assertRaises(ValueError):
            compose({}, variables, {}, (replace(rules[0], unit="mg/L"),))

    def test_anaemia_profiles_have_coherent_overlapping_results(self):
        for seed in range(15):
            with self.subTest(seed=seed):
                model = clinical.make_case(seed, patient.COMPOSED_MODEL)["clinical_model"]
                values = patient.values_at(model, 0)
                v = lambda name: values["state." + name]["value"]
                is_iron = seed % 3 in (0, 2)
                is_inflamed = seed % 3 in (1, 2)
                self.assertEqual(model["iron_deficiency"], is_iron)
                self.assertEqual(model["anemia_of_inflammation"], is_inflamed)
                self.assertLess(v("haemoglobin"), 120 if model["sex"] == "female" else 130)
                self.assertLess(v("transferrin_saturation"), 20)
                self.assertEqual(v("crp") > 5, is_inflamed)
                self.assertEqual(v("soluble_transferrin_receptor") > 2.2, is_iron)
                self.assertEqual(v("ferritin") < 30, is_iron and not is_inflamed)
                self.assertAlmostEqual(v("haematocrit"), v("red_cells") * v("mcv") / 10, delta=.06)
                self.assertAlmostEqual(v("mch"), v("haemoglobin") / v("red_cells"), delta=.06)
                self.assertAlmostEqual(v("transferrin_saturation"),
                                       100 * v("serum_iron") / (25.1 * v("transferrin")), delta=.06)
                self.assertEqual(values, patient.values_at(model, 7200000))
                studies = lab.measure(values, model["sex"], panel="iron_studies", model_version=patient.COMPOSED_MODEL)
                self.assertEqual(studies["measurements"][0]["value"], v("ferritin"))
                self.assertEqual(studies["measurements"][3]["value"], v("transferrin_saturation"))

    def test_tampered_model_and_units_are_rejected(self):
        model = clinical.make_case(2, patient.COMPOSED_MODEL)["clinical_model"]
        for changed in ({**model, "iron_deficiency": False}, {**model, "pathologies": {"unknown": 1}},
                        {**model, "anemia_of_inflammation": False}):
            with self.assertRaises(ValueError):
                patient.values_at(changed, 0)
        values = patient.values_at(model, 0)
        values["state.serum_iron"]["unit"] = "mg/dL"
        with self.assertRaises(ValueError):
            lab.measure(values, model["sex"], panel="iron_studies", model_version=patient.COMPOSED_MODEL)
        self.assertFalse(lab.managed("iron_studies", patient.MULTIMODAL_MODEL))


class AnaemiaEncounterTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "game.sqlite3"
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.actor = Actor("anaemia-learner")
        self.serial = 0

    def send(self, target, revision, kind, payload):
        self.serial += 1
        return self.authority.execute(self.actor, Command(f"anaemia-{self.serial}", target, revision, kind, payload))

    def view(self, play):
        result = self.authority.project(self.actor, play)
        self.assertNotEqual(result.status, "restore_blocked")
        return result

    def act(self, play, kind, payload):
        result = self.send(play, self.view(play).revision, kind, payload)
        self.assertEqual(result.status, "committed", result)
        return result

    def start(self, seed):
        created = self.send("catalog", None, "generate_clinical_case",
                            {"seed": seed, "model_version": patient.COMPOSED_MODEL})
        self.assertIn(created.status, ("committed", "case_exists"))
        play = f"anaemia-play-{self.serial}"
        result = self.send("case:" + created.data["case_id"], None, "start_playthrough", {"playthrough_id": play})
        self.assertEqual(result.status, "committed")
        return play

    def test_all_profiles_complete_with_evidence_and_recover(self):
        for seed in range(3):
            with self.subTest(seed=seed):
                play = self.start(seed)
                public = self.view(play).data["clinical"]
                self.assertIn("iron_studies", {x["id"] for x in public["investigations"]})
                self.assertNotIn("pathologies", public)
                self.act(play, "ask_patient", {"question": "Have you had joint pain or morning stiffness?"})
                for test_id in ("cbc", "iron_studies", "crp", "soluble_transferrin_receptor"):
                    self.act(play, "order_clinical_investigation", {"test_id": test_id})
                self.act(play, "wait", {"duration_ms": 300000})
                self.assertEqual(len(self.view(play).data["clinical"]["evidence"]), 1)
                self.act(play, "wait", {"duration_ms": 6900000})
                before = self.view(play)
                evidence = before.data["clinical"]["evidence"]
                self.assertEqual(len(evidence), 5)
                for item in evidence[1:]:
                    self.assertIn("acquisition", item)
                self.authority = SQLiteAuthority(self.db, player_safe=True)
                self.assertEqual(self.view(play).data, before.data)
                truth = clinical.diagnoses(clinical.make_case(seed, patient.COMPOSED_MODEL)["clinical_model"])
                result = self.act(play, "submit_diagnosis", {
                    "leading_diagnosis": truth[0], "differential": [truth[0]],
                    "concurrent_diagnoses": truth[1:], "evidence_ids": [e["id"] for e in evidence],
                    "reasoning": "Interpret iron studies together with inflammatory history."})
                debrief = self.view(play).data["debrief"]
                self.assertEqual(debrief["dimensions"]["diagnostic_accuracy"]["status"], "correct")
                self.assertEqual(debrief["dimensions"]["evidence_binding"]["status"], "supported")
                self.assertEqual(set(debrief["reference_diagnoses"]), set(truth))

    def test_mixed_case_needs_evidence_for_both_conditions(self):
        play = self.start(2)
        self.act(play, "order_clinical_investigation", {"test_id": "cbc"})
        self.act(play, "wait", {"duration_ms": 900000})
        evidence = self.view(play).data["clinical"]["evidence"]
        self.act(play, "submit_diagnosis", {"leading_diagnosis": "iron_deficiency_anemia",
            "differential": ["iron_deficiency_anemia"], "concurrent_diagnoses": ["anemia_of_inflammation"],
            "evidence_ids": [evidence[0]["id"]]})
        dimensions = self.view(play).data["debrief"]["dimensions"]
        self.assertEqual(dimensions["diagnostic_accuracy"]["status"], "correct")
        self.assertEqual(dimensions["evidence_binding"]["status"], "insufficient")
        self.assertEqual(dimensions["evidence_binding"]["supported_diagnoses"], ["anemia_unspecified"])

    def test_unspecified_anaemia_can_be_appropriate_with_limited_evidence(self):
        play = self.start(2)
        self.act(play, "order_clinical_investigation", {"test_id": "cbc"})
        self.act(play, "wait", {"duration_ms": 900000})
        evidence = self.view(play).data["clinical"]["evidence"]
        self.act(play, "submit_diagnosis", {"leading_diagnosis": "anemia_unspecified",
            "differential": ["anemia_unspecified"], "evidence_ids": [evidence[0]["id"]]})
        dimensions = self.view(play).data["debrief"]["dimensions"]
        self.assertEqual(dimensions["diagnostic_accuracy"]["status"], "appropriate_uncertainty")
        self.assertEqual(dimensions["evidence_binding"]["status"], "supported")

    def test_composed_ecg_remains_bound_to_snapshot(self):
        play = self.start(1)
        self.act(play, "order_clinical_investigation", {"test_id": "ecg"})
        self.act(play, "wait", {"duration_ms": 900000})
        evidence = self.view(play).data["clinical"]["evidence"]
        self.assertEqual(evidence[0]["body"]["artifact"]["shape"], [5000, 12])
        self.authority = SQLiteAuthority(self.db, player_safe=True)
        self.assertEqual(self.view(play).data["clinical"]["evidence"], evidence)

    def test_capture_is_bound_and_tampering_blocks_restore(self):
        play = self.start(2)
        order = self.act(play, "order_clinical_investigation", {"test_id": "iron_studies"}).data["order_id"]
        self.act(play, "wait", {"duration_ms": 300000})
        with closing(self.authority._connect()) as con, con:
            state = self.authority._load_state(con)
            p = state["plays"][play]
            capture = p["clinical"]["orders"][order]["capture"]
            original = deepcopy(capture)
            capture["body"]["measurements"][0]["value"] += 1
            self.authority._update_continuation(p)
            self.authority._save_state(con, state)
        self.assertNotEqual(capture["body"], original["body"])
        self.assertEqual(self.authority.project(self.actor, play).status, "restore_blocked")

    def test_history_does_not_invent_unmodeled_findings(self):
        composed = clinical.make_case(1, patient.COMPOSED_MODEL)["clinical_model"]
        refs, text, _, roles = clinical.answer_many(composed, "Do you have asthma?", ["history"])
        self.assertEqual(refs, [])
        self.assertEqual(text, "I'm not sure about that.")
        self.assertEqual(roles, [])
        refs, text, _, roles = clinical.answer_many(composed, "Have you had joint pain?", ["history"])
        self.assertEqual(refs, ["history"])
        self.assertIn("painful, stiff joints", text)
        self.assertIn("chronic_inflammatory_history", roles)
        legacy = clinical.make_case(0)["clinical_model"]
        refs, text, _, _ = clinical.answer_many(legacy, "Have you had joint pain?", ["history"])
        self.assertEqual(refs, [])
        self.assertEqual(text, "I'm not sure about that.")

    def test_versions_remain_separate_and_invalid_generation_is_rejected(self):
        legacy = clinical.make_case(2, patient.MULTIMODAL_MODEL)
        composed = clinical.make_case(2, patient.COMPOSED_MODEL)
        self.assertNotEqual(legacy["case_id"], composed["case_id"])
        self.assertEqual(self.send("catalog", None, "generate_clinical_case",
            {"seed": 0, "model_version": "unknown/1"}).status, "invalid_command")
        play = self.start(0)
        self.assertEqual(self.act(play, "ask_patient", {"question": "Do you have morning stiffness?"}).status, "committed")


if __name__ == "__main__":
    unittest.main()
