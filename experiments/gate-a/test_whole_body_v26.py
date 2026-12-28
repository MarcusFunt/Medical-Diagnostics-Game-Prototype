"""Pulmonary physiology, evidence and numerical consistency tests."""
import math
import random
import unittest
import body_model_v26 as body
import whole_body_cases as whole
import whole_body_v26_cases as cases

def state(mechanisms, durations=None, fio2=.21):
    return body.evaluate(mechanisms, {}, durations if durations is not None else
                         {k:48 for k in mechanisms}, fio2)[0].values

class PulmonaryTests(unittest.TestCase):
    def test_alveolar_gas_equation_and_pressure_balance(self):
        for fio in (.21, .4, 1):
            v = state({}, fio2=fio)
            pa = fio*713-v["arterial_pco2"]*(fio+(1-fio)/.8)
            self.assertAlmostEqual(v["alveolar_po2"], pa)
            self.assertAlmostEqual(v["pulmonary_aa_gradient"], max(0, pa-v["arterial_po2"]))
            self.assertAlmostEqual(v["pulmonary_pf_ratio"], v["arterial_po2"]/fio)

    def test_content_mixing_and_oxygen_response(self):
        cap, p50, hb, shunt = 180, 26.8, 145, .3
        po2 = body.mixed_arterial_po2(cap, shunt, p50, hb)
        venous = p50*(.7/.3)**(1/2.7)
        expected = (1-shunt)*body.oxygen_content(cap,p50,hb)+shunt*body.oxygen_content(venous,p50,hb)
        self.assertAlmostEqual(body.oxygen_content(po2,p50,hb), expected, places=8)
        m1, m2 = {"low_vq_mismatch":.85}, {"intrapulmonary_shunt":.85}
        v1, v2 = state(m1, fio2=1), state(m2, fio2=1)
        self.assertGreater(v1["arterial_po2"], v2["arterial_po2"]+100)
        self.assertLess(state(m2)["arterial_po2"], v2["arterial_po2"])

    def test_dead_space_and_ventilation(self):
        v = state({"increased_alveolar_dead_space": .85})
        self.assertGreater(v["arterial_pco2"], 45)
        self.assertGreater(v["enghoff_fraction"], .5)
        self.assertAlmostEqual(v["enghoff_fraction"],
                               (v["arterial_pco2"]-v["mixed_expired_pco2"])/v["arterial_pco2"])
        weak = state({"respiratory_muscle_weakness": .9})
        self.assertGreater(weak["arterial_pco2"], 50)
        self.assertLess(weak["pulmonary_aa_gradient"], 30)

    def test_independent_onsets_and_mixed_effects(self):
        m = {"low_vq_mismatch":.8, "respiratory_muscle_weakness":.9}
        early = state(m, {"low_vq_mismatch":24, "respiratory_muscle_weakness":0})
        late = state(m, {"low_vq_mismatch":24, "respiratory_muscle_weakness":240})
        self.assertGreater(late["arterial_pco2"], early["arterial_pco2"])
        self.assertGreater(late["pulmonary_aa_gradient"], 30)
        self.assertLess(late["arterial_ph"], early["arterial_ph"])

    def test_invalid_inputs(self):
        for fio in (0, .2, 1.01, math.nan, True):
            with self.assertRaises(ValueError):
                state({}, fio2=fio)
        for m,d in (({"low_vq_mismatch": 0}, {"low_vq_mismatch": 2}),
                    ({"low_vq_mismatch": math.inf}, {"low_vq_mismatch": 2}),
                    ({"low_vq_mismatch": .5}, {}), ({"unknown": .5}, {"unknown": 2})):
            with self.assertRaises(ValueError):
                state(m,d)

    def test_patterns_and_units_across_variations(self):
        for seed in range(len(cases.SCENARIOS)*5):
            model = whole.profile(seed, whole.VERSION_V9)
            values = whole.state_values(model, 0, "clinical")
            items = [{"kind":"investigation", "source_ms":0,
                      "body":whole.measure(values,model["sex"],p,"clinical")}
                     for p in cases.REQUIRED[model["scenario"]]]
            roles = cases.roles_for(items)
            for diagnosis in whole.truth(model):
                with self.subTest(seed=seed, diagnosis=diagnosis):
                    self.assertTrue(all(roles & alternatives for _,alternatives in cases.PATHWAYS[diagnosis]))

    def test_missing_units_and_older_versions(self):
        self.assertNotIn("pulmonary_gas_exchange", whole.panels_for(whole.VERSION_V8))
        model = whole.profile(0, whole.VERSION_V9)
        values = whole.state_values(model, 0, "clinical")
        values["state.wb_pulmonary_aa_gradient"]["unit"] = "wrong"
        with self.assertRaises(ValueError):
            whole.measure(values, model["sex"], "pulmonary_gas_exchange", "clinical")
        self.assertFalse(cases.roles_for([{"kind":"investigation","source_ms":0,
            "body":{"measurements":[{"name":"PaCO2","unit":"wrong","value":70}]}}]))

    def test_mixed_history_finite(self):
        import body_model_v24, body_model_v25
        import body_model_v18
        keys = [*body.TAU_H, *body_model_v24.COMPONENTS, *body_model_v25.TAU_H, *body_model_v18.MECHANISMS]
        rng = random.Random(2613)
        for _ in range(50):
            m = {k:rng.uniform(.01,1) for k in rng.sample(keys,rng.randint(1,5))}
            d = {k:rng.choice((0,.1,24,240,8760)) for k in m}
            v = state(m,d,rng.choice((.21,.4,1)))
            self.assertTrue(all(math.isfinite(x) for x in v.values()))
            self.assertLessEqual(v["arterial_po2"], v["alveolar_po2"]+1e-8)

if __name__ == "__main__":
    unittest.main()
