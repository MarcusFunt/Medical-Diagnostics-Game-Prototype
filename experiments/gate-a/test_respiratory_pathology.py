"""Mechanism-only respiratory model acceptance tests."""
import itertools
import math
import unittest


class RespiratoryMechanismTests(unittest.TestCase):
    def module(self):
        import respiratory_pathology
        return respiratory_pathology

    def test_reference_conditions_and_dissociation_equation(self):
        m = self.module()
        v = m.evaluate({}).values
        self.assertAlmostEqual(v["effective_ventilation_ratio"], 1)
        self.assertAlmostEqual(v["arterial_pco2"], 40)
        self.assertAlmostEqual(v["alveolar_po2"], .21 * (760 - 47) - 40 / .8)
        self.assertAlmostEqual(v["arterial_po2"], v["alveolar_po2"] - 9)
        self.assertAlmostEqual(m.reference_saturation(26.6), 49.4, delta=.2)
        self.assertAlmostEqual(m.reference_saturation(60), 90.6, delta=.3)
        self.assertAlmostEqual(m.reference_saturation(100), 97.7, delta=.2)
        self.assertAlmostEqual(v["arterial_ph"], 6.1 + math.log10(24 / (.03 * 40)))

    def test_obstruction_and_mismatch_are_distinct_axes(self):
        m = self.module()
        selection = {m.OBSTRUCTION: .7}
        lower = m.evaluate(selection, {"mismatch_gain": .6}).values
        higher = m.evaluate(selection, {"mismatch_gain": 1.1}).values
        self.assertEqual(lower["arterial_pco2"], higher["arterial_pco2"])
        self.assertGreater(lower["arterial_po2"], higher["arterial_po2"])
        self.assertGreater(lower["arterial_saturation"], higher["arterial_saturation"])
        limited = m.evaluate(selection, {"reserve": .65}).values
        retained = m.evaluate(selection, {"reserve": 1.35}).values
        self.assertEqual(limited["aa_gradient"], retained["aa_gradient"])
        self.assertGreater(limited["arterial_pco2"], retained["arterial_pco2"])
        self.assertLess(limited["arterial_ph"], retained["arterial_ph"])

    def test_both_pathways_contribute_to_same_bounded_mismatch(self):
        m = self.module()
        infection = m.evaluate({m.INFECTION: .7}).values
        obstruction = m.evaluate({m.OBSTRUCTION: .8}).values
        combined = m.evaluate({m.INFECTION: .7, m.OBSTRUCTION: .8}).values
        self.assertGreater(combined["aa_gradient"], max(infection["aa_gradient"], obstruction["aa_gradient"]))
        self.assertLess(combined["mismatch_index"], 1)
        self.assertEqual(m.evaluate({m.OBSTRUCTION: .8, m.INFECTION: .7}).values, combined)
        self.assertGreater(combined["respiratory_rate"], max(infection["respiratory_rate"], obstruction["respiratory_rate"]))

    def test_boundaries_and_report_identities(self):
        m = self.module()
        for i, o, gain, drive, reserve, pco2, gradient in itertools.product(
                (0, .5, 1), (0, .5, 1), (.55, 1.15), (.55, 1.15), (.65, 1.35), (35, 45), (5, 14)):
            selection = {k: v for k, v in ((m.INFECTION, i), (m.OBSTRUCTION, o)) if v}
            baseline = {"mismatch_gain": gain, "drive_gain": drive, "reserve": reserve,
                        "baseline_pco2": pco2, "baseline_gradient": gradient}
            v = m.evaluate(selection, baseline).values
            observed = m.observations(selection, baseline)
            self.assertGreater(v["arterial_po2"], 35)
            self.assertLess(v["arterial_po2"], v["alveolar_po2"])
            self.assertAlmostEqual(observed["arterial_ph"],
                6.1 + math.log10(observed["arterial_bicarbonate"] / (.03 * observed["arterial_pco2"])), delta=.00051)
            self.assertAlmostEqual(observed["serum_total_co2"],
                observed["arterial_bicarbonate"] + .03 * observed["arterial_pco2"], delta=.051)
            self.assertAlmostEqual(observed["arterial_saturation"],
                m.reference_saturation(observed["arterial_po2"]), delta=.051)
            self.assertEqual(observed["oxygen_saturation"], round(observed["arterial_saturation"]))
            self.assertGreater(observed["respiratory_rate"], 0)

    def test_invalid_inputs_fail_closed(self):
        m = self.module()
        for selection, baseline in [
            ({m.INFECTION: True}, {}), ({m.OBSTRUCTION: 0}, {}),
            ({m.OBSTRUCTION: float("inf")}, {}), ({"other": .5}, {}),
            ({}, {"reserve": 0}), ({}, {"reserve": True}), ({}, {"reserve": 10**1000}),
            ({}, {"mismatch_gain": float("nan")}), ({}, {"unknown": 1}), ({}, []),
        ]:
            with self.subTest(selection=str(selection)[:60], baseline=str(baseline)[:60]):
                with self.assertRaises(ValueError):
                    m.evaluate(selection, baseline)
        for value in (0, -1, True, float("inf"), float("nan"), 10**1000):
            with self.assertRaises(ValueError):
                m.reference_saturation(value)

    def test_effort_does_not_guarantee_effective_ventilation(self):
        m = self.module()
        selected = {m.OBSTRUCTION: .9}
        limited = m.evaluate(selected, {"reserve": .65, "drive_gain": .55}).values
        retained = m.evaluate(selected, {"reserve": 1.35, "drive_gain": .55}).values
        self.assertGreater(limited["arterial_pco2"], retained["arterial_pco2"])
        self.assertGreaterEqual(limited["respiratory_rate"], retained["respiratory_rate"])
        self.assertLess(limited["effective_ventilation_ratio"], retained["effective_ventilation_ratio"])
        self.assertGreater(limited["respiratory_rate"], m.VARIABLES["baseline_respiratory_rate"].baseline)
        for overrides in ({"reserve": None}, {"obstruction_drive": .5}, {"baseline_gradient": 0}):
            with self.assertRaises(ValueError):
                m.evaluate({}, overrides)
