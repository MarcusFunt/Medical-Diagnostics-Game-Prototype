"""Bounded fictional metabolic acid-base mechanism regressions."""
import itertools
import math
import unittest


class AcidBaseMechanismTests(unittest.TestCase):
    def module(self):
        import acid_base_pathology
        return acid_base_pathology

    def test_baseline_and_algebra(self):
        m = self.module()
        v = m.evaluate({}).values
        self.assertAlmostEqual(v["acid_burden"], 0)
        self.assertAlmostEqual(v["arterial_bicarbonate"], v["baseline_bicarbonate"])
        self.assertAlmostEqual(v["arterial_pco2"], v["baseline_pco2"])
        self.assertAlmostEqual(v["anion_gap"], v["sodium"] - v["chloride"] - v["serum_total_co2"])
        self.assertAlmostEqual(v["corrected_anion_gap"], v["anion_gap"] + .25 * (40-v["albumin"]))
        self.assertAlmostEqual(v["arterial_ph"], 6.1+math.log10(v["arterial_bicarbonate"]/(.03*v["arterial_pco2"])))

    def test_independent_contributions_and_overlapping_lactate(self):
        m = self.module()
        ketotic = m.evaluate({m.KETOTIC: .8}, {"secondary_lactate_response": 2.8}).values
        lactate = m.evaluate({m.LACTATE: .6}).values
        combined = m.evaluate({m.KETOTIC: .8, m.LACTATE: .6}, {"secondary_lactate_response": 2.8}).values
        self.assertGreater(ketotic["beta_hydroxybutyrate"], lactate["beta_hydroxybutyrate"])
        self.assertGreater(ketotic["lactate"], ketotic["baseline_lactate"])
        self.assertGreater(combined["acid_burden"], max(ketotic["acid_burden"], lactate["acid_burden"]))
        self.assertLess(combined["arterial_bicarbonate"], min(ketotic["arterial_bicarbonate"], lactate["arterial_bicarbonate"]))
        self.assertLess(combined["arterial_pco2"], ketotic["arterial_pco2"])
        self.assertEqual(combined["beta_hydroxybutyrate"], ketotic["beta_hydroxybutyrate"])
        self.assertAlmostEqual(ketotic["lactate_drive"], 0)

    def test_ketone_concentration_not_a_unique_acidemia_or_gap_value(self):
        m = self.module()
        selected = {m.KETOTIC: .8}
        lower = m.evaluate(selected, {"ketone_acid_scale": .65, "albumin": 30, "gap_retention": .55}).values
        higher = m.evaluate(selected, {"ketone_acid_scale": 1.35, "albumin": 42, "gap_retention": 1.1}).values
        self.assertEqual(lower["beta_hydroxybutyrate"], higher["beta_hydroxybutyrate"])
        self.assertGreater(lower["arterial_ph"], higher["arterial_ph"])
        self.assertLess(lower["anion_gap"], higher["anion_gap"])
        # Holding acid response fixed preserves pH while albumin changes the gap.
        normal = m.evaluate(selected, {"albumin": 40}).values
        low_albumin = m.evaluate(selected, {"albumin": 26}).values
        self.assertEqual(normal["arterial_ph"], low_albumin["arterial_ph"])
        self.assertLess(low_albumin["anion_gap"], normal["anion_gap"])
        self.assertAlmostEqual(low_albumin["corrected_anion_gap"], normal["corrected_anion_gap"])

    def test_corner_grid_and_rounded_measurement_identities(self):
        m = self.module()
        for k,l,ka,la,secondary,gap,albumin in itertools.product((0,.5,1),(0,.5,1),
                (.65,1.35),(.65,1.1),(0,3),(.55,1.1),(26,45)):
            selection = {key:v for key,v in ((m.KETOTIC,k),(m.LACTATE,l)) if v}
            baseline={"ketone_acid_scale":ka,"lactate_acid_scale":la,"secondary_lactate_response":secondary,
                      "gap_retention":gap,"albumin":albumin}
            v=m.evaluate(selection,baseline).values
            s=m.observations(selection,baseline)
            self.assertGreater(v["arterial_bicarbonate"], 0)
            self.assertLessEqual(v["arterial_pco2"], v["baseline_pco2"])
            self.assertAlmostEqual(s["arterial_ph"], 6.1+math.log10(s["arterial_bicarbonate"]/(.03*s["arterial_pco2"])), delta=.00051)
            self.assertAlmostEqual(s["serum_total_co2"], s["arterial_bicarbonate"]+.03*s["arterial_pco2"], delta=.051)
            self.assertAlmostEqual(s["anion_gap"], s["sodium"]-s["chloride"]-s["serum_total_co2"], delta=.051)
            self.assertAlmostEqual(s["corrected_anion_gap"], s["anion_gap"]+.25*(40-s["albumin"]), delta=.051)
            self.assertAlmostEqual(s["total_protein"], s["albumin"]+round(v["globulin"],1), delta=.11)
            self.assertGreater(s["arterial_po2"],0)
            self.assertEqual(s["oxygen_saturation"],round(s["arterial_saturation"]))

    def test_invalid_inputs_fail_closed(self):
        m = self.module()
        for selection,baseline in [({m.KETOTIC:True},{}),({m.LACTATE:0},{}),({"unknown":.5},{}),
                ({m.KETOTIC:float("inf")},{}),({},{"albumin":True}),({},{"albumin":10**1000}),
                ({},{"gap_retention":0}),({},{"ketone_drive":.1}),({},{"baseline_pco2":None}),({},[])]:
            with self.assertRaises(ValueError):
                m.evaluate(selection,baseline)

    def test_high_lactate_can_coexist_with_low_observed_gap(self):
        m = self.module()
        selected = {m.LACTATE:.95}
        v = m.evaluate(selected, {"albumin":26,"baseline_gap":8,"gap_retention":.55,
                                   "lactate_acid_scale":1.1,"other_acid_response":2,
                                   "baseline_bicarbonate":23}).values
        self.assertGreater(v["lactate"],4)
        self.assertLess(v["arterial_bicarbonate"],20)
        self.assertLess(v["anion_gap"],12)
        self.assertGreater(v["corrected_anion_gap"],v["anion_gap"])
        # Lactate is an observed metabolite, not proof of hypoxia.
        self.assertGreater(v["arterial_po2"],85)
