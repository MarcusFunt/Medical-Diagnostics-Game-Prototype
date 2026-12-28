import math
import random
import unittest

import body_model_v27 as body
import whole_body_cases as whole
import whole_body_v27_cases as cases

def state(m, d):
    return body.evaluate(m, {}, d)[0].values

class RespiratoryAcidBaseTests(unittest.TestCase):
    def test_reference_slopes_and_bounds(self):
        self.assertAlmostEqual(body.expected_hco3(60, True), 24+20*.476)
        self.assertAlmostEqual(body.expected_hco3(30, True), 24-10*.41)
        self.assertAlmostEqual(body.expected_hco3(60, False), 26)
        self.assertAlmostEqual(body.expected_hco3(30, False), 22)
        self.assertEqual(body.expected_hco3(100, True), body.expected_hco3(70, True))

    def test_cascade_and_renal_reserve(self):
        self.assertEqual(body.renal_fraction(0, 24), 0)
        self.assertLess(body.renal_fraction(1, 24), body.renal_fraction(24, 24))
        self.assertGreater(body.renal_fraction(240, 24), .99)
        for mechanism, sign in (("respiratory_muscle_weakness", 1), ("primary_hyperventilation", -1)):
            m = {mechanism: .95}
            early = 24 if sign > 0 else 2
            acute, chronic = state(m, {mechanism: early}), state(m, {mechanism: 240})
            self.assertGreater(sign*(chronic["bicarbonate"]-acute["bicarbonate"]), 0)
            self.assertLess(abs(chronic["arterial_ph"]-7.4), abs(acute["arterial_ph"]-7.4))
            for v in (acute, chronic):
                self.assertAlmostEqual(v["arterial_ph"], 6.1+math.log10(v["bicarbonate"]/(.0301*v["arterial_pco2"])))
        m = {"respiratory_muscle_weakness": .95, "chronic_nephropathy": .9}
        impaired = state(m, {k:240 for k in m})
        intact = state({"respiratory_muscle_weakness": .95}, {"respiratory_muscle_weakness": 240})
        self.assertLess(impaired["bicarbonate"], intact["bicarbonate"])

    def test_steady_state_against_isolated_reference(self):
        for mechanism in ("respiratory_muscle_weakness", "primary_hyperventilation"):
            v = state({mechanism:.95}, {mechanism:480})
            reference = body.expected_hco3(v["arterial_pco2"], True)
            self.assertLess(abs(v["bicarbonate"]-reference), 2)

    def test_mixed_histories_and_ownership(self):
        for seed in range(len(cases.SCENARIOS)*5):
            model = whole.profile(seed, whole.VERSION_V10)
            values = whole.state_values(model, 0, "clinical")
            items = [{"kind":"investigation", "source_ms":0,
                      "body":whole.measure(values, model["sex"], panel, "clinical")}
                     for panel in cases.REQUIRED[model["scenario"]]]
            roles = cases.roles_for(items)
            for label in whole.truth(model):
                with self.subTest(seed=seed, label=label):
                    self.assertTrue(all(roles & options for _,options in cases.PATHWAYS[label]), roles)
        self.assertNotIn("respiratory_acid_base", whole.panels_for(whole.VERSION_V9))
        bad = [{"kind":"investigation","source_ms":0,"body":{"measurements":[
            {"name":"PaCO2","unit":"kPa","value":70}]}}]
        self.assertFalse(cases.roles_for(bad))

    def test_finite_and_invalid(self):
        rng = random.Random(271)
        keys = ["primary_hyperventilation", "respiratory_muscle_weakness",
                "increased_alveolar_dead_space", "pulmonary_vascular_obstruction",
                "lactic_acidosis", "chronic_nephropathy"]
        for _ in range(30):
            m = {k:rng.uniform(.01, 1) for k in rng.sample(keys, rng.randint(1, len(keys)))}
            d = {k:rng.choice((0, .1, 2, 24, 240, 8760)) for k in m}
            v = state(m,d)
            self.assertTrue(all(math.isfinite(x) for x in v.values()))
            self.assertTrue(4 <= v["bicarbonate"] <= 48)
        for severity, age in ((True, 1), (0, 1), (math.nan, 1), (.5, -1), (.5, math.inf)):
            with self.assertRaises(ValueError):
                state({"primary_hyperventilation":severity}, {"primary_hyperventilation":age})

if __name__ == "__main__":
    unittest.main()
