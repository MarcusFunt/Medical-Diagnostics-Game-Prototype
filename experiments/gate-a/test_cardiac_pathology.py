"""Bounded fictional ventricular dynamics and observable relationships."""
import math
import random
import unittest

import cardiac_pathology as cardiac


class CardiacPathologyTest(unittest.TestCase):
    def test_systolic_and_filling_impairments_are_independent(self):
        normal=cardiac.evaluate({}).values
        pump=cardiac.evaluate({cardiac.SYSTOLIC:.8}).values
        filling=cardiac.evaluate({cardiac.FILLING:.8}).values
        both=cardiac.evaluate({cardiac.SYSTOLIC:.8,cardiac.FILLING:.8}).values
        self.assertAlmostEqual(normal["ejection_fraction"],normal["baseline_ef"])
        self.assertLess(pump["ejection_fraction"],normal["ejection_fraction"])
        self.assertAlmostEqual(filling["ejection_fraction"],normal["ejection_fraction"])
        self.assertGreater(filling["filling_pressure_proxy"],normal["filling_pressure_proxy"])
        self.assertGreater(both["filling_pressure_proxy"],max(pump["filling_pressure_proxy"],filling["filling_pressure_proxy"]))
        self.assertAlmostEqual(both["ejection_fraction"],pump["ejection_fraction"])
        self.assertEqual(both,cardiac.evaluate({cardiac.FILLING:.8,cardiac.SYSTOLIC:.8}).values)

    def test_volume_ejection_and_output_share_actual_rounded_values(self):
        for selected in ({},{cardiac.SYSTOLIC:1},{cardiac.FILLING:1},{cardiac.SYSTOLIC:1,cardiac.FILLING:1}):
            v=cardiac.observations(selected)
            self.assertAlmostEqual(v["stroke_volume"],v["ventricular_edv"]-v["ventricular_esv"],delta=.051)
            self.assertAlmostEqual(v["ejection_fraction"],100*v["stroke_volume"]/v["ventricular_edv"],delta=.051)
            self.assertAlmostEqual(v["cardiac_output"],v["heart_rate"]*v["stroke_volume"]/1000,delta=.0051)
            self.assertNotIn("filling_pressure_proxy",v)
            self.assertNotIn("congestion_index",v)

    def test_congestion_does_not_force_hypoxemia_or_low_ef(self):
        affected={cardiac.FILLING:.9}
        preserved=cardiac.evaluate(affected,{"oxygen_sensitivity":0,"baseline_oxygen_saturation":97}).values
        susceptible=cardiac.evaluate(affected,{"oxygen_sensitivity":1.2,"baseline_oxygen_saturation":97}).values
        self.assertGreater(preserved["congestion_index"],0)
        self.assertEqual(preserved["oxygen_saturation"],97)
        self.assertLess(susceptible["oxygen_saturation"],preserved["oxygen_saturation"])
        self.assertEqual(preserved["ejection_fraction"],susceptible["ejection_fraction"])
        self.assertEqual(preserved["filling_pressure_proxy"],susceptible["filling_pressure_proxy"])

    def test_bnp_is_not_a_perfect_hidden_diagnosis_switch(self):
        high_background=cardiac.evaluate({},{"baseline_bnp":75,"bnp_background":90}).values
        low_response=cardiac.evaluate({cardiac.FILLING:.55},{"baseline_bnp":15,"bnp_background":0,
            "bnp_gain":.35,"filling_gain":.65,"congestion_gain":.6}).values
        self.assertGreater(high_background["bnp"],low_response["bnp"])
        self.assertGreater(low_response["filling_pressure_proxy"],low_response["baseline_filling_pressure"])
        self.assertGreater(low_response["bnp"],low_response["baseline_bnp"])

    def test_invalid_selection_and_baselines_fail_closed(self):
        for selection,baseline in (({"unknown":.5},{}),({cardiac.FILLING:True},{}),
                                   ({cardiac.SYSTOLIC:1.1},{}),({},{"baseline_ef":0}),
                                   ({},{"baseline_edv":None}),({},{"cardiac_output":5}),
                                   ({},{"baseline_bnp":float("inf")}),({},{"baseline_bnp":10**400})):
            with self.subTest(selection=selection,baseline=baseline),self.assertRaises(ValueError):
                cardiac.evaluate(selection,baseline)

    def test_corner_and_seeded_profile_envelopes(self):
        rng=random.Random(7418)
        for i in range(1200):
            baseline={k:rng.uniform(cardiac.VARIABLES[k].minimum,cardiac.VARIABLES[k].maximum)
                      for k in sorted(cardiac.BASELINE_KEYS)}
            selection={key:rng.uniform(.25,1) for key in
                ((cardiac.SYSTOLIC,), (cardiac.FILLING,), (cardiac.SYSTOLIC,cardiac.FILLING))[i%3]}
            v=cardiac.evaluate(selection,baseline).values
            self.assertTrue(all(math.isfinite(x) for x in v.values()))
            self.assertGreater(v["ventricular_edv"],v["ventricular_esv"])
            self.assertGreater(v["stroke_volume"],0)
            self.assertGreater(v["systolic_pressure"],v["diastolic_pressure"])
            self.assertTrue(0<v["ejection_fraction"]<1)
            self.assertAlmostEqual(v["cardiac_output"],v["heart_rate"]*v["stroke_volume"]/1000)
        for high in (False,True):
            b={k:(cardiac.VARIABLES[k].maximum if high else cardiac.VARIABLES[k].minimum)
               for k in sorted(cardiac.BASELINE_KEYS)}
            for selected in ({},{cardiac.SYSTOLIC:1},{cardiac.FILLING:1},{cardiac.SYSTOLIC:1,cardiac.FILLING:1}):
                v=cardiac.evaluate(selected,b).values
                self.assertTrue(all(math.isfinite(x) for x in v.values()))


if __name__=="__main__":
    unittest.main()
