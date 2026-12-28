import math
import random
import unittest
import body_model_v28 as body
import body_model_v27 as previous
import whole_body_cases as whole
import whole_body_v28_cases as cases

def state(m, d):
    return body.evaluate(m, {}, d)[0].values

class RenalAcidTests(unittest.TestCase):
    def test_patterns_and_charge_balance(self):
        samples = []
        for seed in range(7):
            model = whole.profile(seed, whole.VERSION_V11)
            samples.append(whole.evaluate(model, 0))
        gi, distal, proximal, resistance, mixed, renal, early = samples
        self.assertGreater(gi["renal_ammonium_excretion"], distal["renal_ammonium_excretion"])
        self.assertGreater(distal["renal_urine_ph"], 5.5)
        self.assertGreater(proximal["renal_bicarbonate_excretion"], 5)
        self.assertGreater(resistance["potassium"], 5.2)
        self.assertLess(resistance["renal_ammonium_excretion"], 40)
        self.assertLess(gi["renal_urine_anion_gap"], 0)
        self.assertGreater(distal["renal_urine_anion_gap"], 0)
        for v in samples:
            self.assertAlmostEqual(v["respiratory_expected_steady_hco3"],
                                   previous.expected_hco3(v["arterial_pco2"], True))
            self.assertAlmostEqual(v["renal_net_acid_excretion"], v["renal_ammonium_excretion"]+
                v["renal_titratable_acid"]-v["renal_bicarbonate_excretion"])
            self.assertAlmostEqual(v["renal_urine_ammonium"]*v["renal_urine_volume"], v["renal_ammonium_excretion"])
            self.assertAlmostEqual(v["renal_urine_anion_gap"], v["renal_urine_sodium"]+
                v["renal_urine_potassium"]-v["renal_urine_chloride"])
        self.assertGreater(gi["renal_ammonium_excretion"], early["renal_ammonium_excretion"])

    def test_published_uag_group_mean_anchors(self):
        # Batlle et al., NEJM 1988, doi:10.1056/NEJM198803103181002.
        # Broad engineering checks against group means, not patient validation.
        for seed, mean in ((0, -20), (1, 23), (3, 30)):
            v = whole.evaluate(whole.profile(seed, whole.VERSION_V11), 0)
            self.assertLess(abs(v["renal_urine_anion_gap"]-mean), 12)

    def test_cause_specific_timing(self):
        m = {"distal_acidification_defect": .9, "gastrointestinal_alkali_loss": .7}
        a = state(m, {"distal_acidification_defect": 240, "gastrointestinal_alkali_loss": 2})
        b = state(m, {"distal_acidification_defect": 240, "gastrointestinal_alkali_loss": 240})
        self.assertGreater(b["renal_ammonium_excretion"], a["renal_ammonium_excretion"])
        self.assertAlmostEqual(a["renal_urine_ph"], b["renal_urine_ph"], places=5)

    def test_case_evidence_and_version_isolation(self):
        for seed in range(35):
            model = whole.profile(seed, whole.VERSION_V11)
            values = whole.state_values(model, 0, "clinical")
            items = [{"kind":"investigation", "source_ms":0,
                      "body":whole.measure(values, model["sex"], panel, "clinical")}
                     for panel in cases.REQUIRED[model["scenario"]]]
            roles = cases.roles_for(items)
            for label in whole.truth(model):
                with self.subTest(seed=seed, label=label):
                    self.assertTrue(all(roles & options for _,options in cases.PATHWAYS[label]), roles)
        self.assertNotIn("renal_acid_excretion", whole.panels_for(whole.VERSION_V10))
        bad = [{"kind":"investigation","source_ms":0,"body":{"measurements":[
            {"name":"Estimated daily urinary ammonium","unit":"mmol/L","value":2}]}}]
        self.assertFalse(cases.roles_for(bad))

    def test_finite_mixed_and_invalid(self):
        rng = random.Random(28)
        keys = ["distal_acidification_defect", "proximal_bicarbonate_wasting",
                "collecting_duct_aldosterone_resistance", "gastrointestinal_alkali_loss",
                "chronic_nephropathy", "acute_tubular_injury", "lactic_acidosis",
                "ketoacidosis", "primary_adrenal_insufficiency", "primary_hyperventilation"]
        for _ in range(60):
            m = {k:rng.uniform(.01, 1) for k in rng.sample(keys, rng.randint(1, len(keys)))}
            d = {k:rng.choice((0, .1, 2, 24, 240, 8760)) for k in m}
            v = state(m,d)
            self.assertTrue(all(math.isfinite(x) for x in v.values()))
            for k, spec in body.PUBLIC.items():
                self.assertTrue(spec.minimum-1e-8 <= v[k] <= spec.maximum+1e-8, (k,v[k]))
        for severity, age in ((True, 1), (0, 1), (math.nan, 1), (.5, -1), (.5, math.inf)):
            with self.assertRaises(ValueError):
                state({"distal_acidification_defect":severity}, {"distal_acidification_defect":age})

if __name__ == "__main__":
    unittest.main()
