import math
import unittest
import body_model_v25 as body
import whole_body_cases as whole
import whole_body_v25_cases as cases


def state(mechanisms, durations=None):
    if durations is None:
        durations = {k:720 for k in mechanisms}
    return body.evaluate(mechanisms, {}, durations)[0].values


class LeukocyteTests(unittest.TestCase):
    def test_counts_conserve_total_and_fraction(self):
        for mechanisms in ({}, {"neutrophil_production_loss": .98},
                {"eosinophil_expansion": .85, "neutrophil_production_loss": .98},
                {"leukocyte_production_loss": .95, "lymphocyte_expansion": .85}):
            v = state(mechanisms)
            self.assertAlmostEqual(v["white_cells"], sum(v[k] for k in body.MARKERS))
            self.assertAlmostEqual(v["neutrophil_fraction"]*v["white_cells"], v["neutrophil_absolute"])
            self.assertTrue(all(0 <= v[k] <= 60 for k in body.MARKERS))

    def test_selective_and_multilineage_changes(self):
        healthy = state({})
        neut = state({"neutrophil_production_loss": .98})
        broad = state({"leukocyte_production_loss": .95})
        self.assertLess(neut["neutrophil_absolute"], 1.5)
        self.assertAlmostEqual(neut["lymphocyte_absolute"], healthy["lymphocyte_absolute"])
        self.assertLess(broad["neutrophil_absolute"], 1.5)
        self.assertLess(broad["lymphocyte_absolute"], 1)
        self.assertGreater(state({"eosinophil_expansion": .85})["eosinophil_absolute"], .5)
        self.assertGreater(state({"monocyte_expansion": .85})["monocyte_absolute"], 1)
        self.assertGreater(state({"lymphocyte_expansion": .85})["lymphocyte_absolute"], 4)

    def test_independent_onsets(self):
        m = {"neutrophil_production_loss": .98, "eosinophil_expansion": .85}
        early = state(m, {"neutrophil_production_loss": 720, "eosinophil_expansion": 0})
        late = state(m, {"neutrophil_production_loss": 720, "eosinophil_expansion": 720})
        self.assertAlmostEqual(early["neutrophil_absolute"], late["neutrophil_absolute"])
        self.assertGreater(late["eosinophil_absolute"], early["eosinophil_absolute"])

    def test_bad_inputs(self):
        for m,d in (({"neutrophil_production_loss": math.inf}, {"neutrophil_production_loss": 1}),
                    ({"eosinophil_expansion": .5}, {}), ({"unknown": .5}, {"unknown": 1}),
                    ({"lymphocyte_expansion": .5}, {"lymphocyte_expansion": -1})):
            with self.assertRaises(ValueError):
                state(m,d)

    def test_all_patterns_observable(self):
        for seed in range(len(cases.SCENARIOS)*5):
            model = whole.profile(seed, whole.VERSION_V8)
            values = whole.state_values(model, 0, "clinical")
            panels = ("leukocyte_differential", "cbc")
            evidence = [{"kind": "investigation", "source_ms": 0,
                         "body": whole.measure(values, model["sex"], p, "clinical")} for p in panels]
            roles = cases.roles_for(evidence)
            for diagnosis in whole.truth(model):
                with self.subTest(seed=seed, diagnosis=diagnosis):
                    self.assertTrue(all(roles & alternatives for _, alternatives in cases.PATHWAYS[diagnosis]))

    def test_independent_baseline_comparison_is_descriptive(self):
        import leukocyte_reference_audit as reference
        report = reference.audit()
        self.assertEqual(set(report["measurements"]), set(reference.REFERENCE))
        self.assertIsNone(report["measurements"]["lymphocyte_absolute"]["cohort_interval"])
        for row in report["measurements"].values():
            self.assertAlmostEqual(row["difference_from_median"], row["model"]-row["cohort_median"])

    def test_mixed_history_bounds(self):
        import random
        import body_model_v18 as legacy
        import body_model_v24 as extended
        rng = random.Random(92173)
        keys = list(legacy.MECHANISMS) + list(extended.COMPONENTS) + list(body.TAU_H)
        for _ in range(40):
            mechanisms = {k:rng.uniform(.01, 1) for k in rng.sample(keys, rng.randint(1, 5))}
            durations = {k:rng.choice((0, .01, 1, 24, 240, 2160, 87600)) for k in mechanisms}
            values = state(mechanisms, durations)
            self.assertTrue(all(math.isfinite(x) for x in values.values()))
            self.assertAlmostEqual(values["white_cells"], sum(values[k] for k in body.MARKERS))

    def test_previous_versions_do_not_offer_new_panel(self):
        self.assertNotIn("leukocyte_differential", whole.panels_for(whole.VERSION_V7))
        old = whole.state_values(whole.profile(0, whole.VERSION_V7), 0, "clinical")
        self.assertNotIn("state.wb_neutrophil_absolute", old)
        new = whole.state_values(whole.profile(0, whole.VERSION_V8), 0, "clinical")
        new["state.wb_neutrophil_absolute"]["unit"] = "wrong"
        with self.assertRaises(ValueError):
            whole.measure(new, "female", "leukocyte_differential", "clinical")


if __name__ == "__main__":
    unittest.main()
