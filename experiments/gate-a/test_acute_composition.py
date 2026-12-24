"""Mechanism-only acceptance tests; no new clinical case is enabled by these tests."""
import importlib
import unittest


class AcuteCompositionTest(unittest.TestCase):
    def module(self):
        try:
            return importlib.import_module("acute_pathology")
        except ModuleNotFoundError as exc:
            self.fail(f"Reusable acute composition is unavailable: {exc}")

    def test_isolated_and_combined_mechanisms(self):
        model = self.module()
        baseline = model.evaluate({}).values
        volume = model.evaluate({model.VOLUME: .75}).values
        glucose = model.evaluate({model.GLUCOSE: .80}).values
        mixed = model.evaluate({model.VOLUME: .75, model.GLUCOSE: .80}).values
        self.assertEqual(baseline["fluid_deficit"], 0)
        self.assertEqual(baseline["renal_perfusion"], 1)
        self.assertEqual(volume["glucose"], baseline["glucose"])
        self.assertEqual(volume["osmotic_loss"], 0)
        self.assertGreater(glucose["osmotic_loss"], 0)
        self.assertGreater(glucose["fluid_deficit"], 0)
        self.assertEqual(mixed["glucose"], glucose["glucose"])
        self.assertGreater(mixed["fluid_deficit"], max(volume["fluid_deficit"], glucose["fluid_deficit"]))
        self.assertLess(mixed["renal_perfusion"], min(volume["renal_perfusion"], glucose["renal_perfusion"]))
        self.assertGreater(mixed["creatinine_delta"], volume["creatinine_delta"])
        self.assertGreater(mixed["pulse_delta"], volume["pulse_delta"])
        self.assertLess(mixed["systolic_delta"], volume["systolic_delta"])
        self.assertEqual(mixed, model.evaluate({model.GLUCOSE: .80, model.VOLUME: .75}).values)

    def test_bounded_monotonic_mechanisms(self):
        model = self.module()
        prior = None
        for severity in range(1, 21):
            x = severity / 20
            values = model.evaluate({model.VOLUME: x, model.GLUCOSE: x}).values
            self.assertTrue(0 <= values["fluid_deficit"] <= 1)
            self.assertTrue(0 <= values["renal_perfusion"] <= 1)
            if prior is not None:
                self.assertGreater(values["glucose"], prior["glucose"])
                self.assertGreater(values["fluid_deficit"], prior["fluid_deficit"])
                self.assertLess(values["renal_perfusion"], prior["renal_perfusion"])
            prior = values

    def test_explicit_baseline_and_invalid_profiles(self):
        model = self.module()
        self.assertEqual(model.evaluate({}, baseline_glucose=4.8).values["glucose"], 4.8)
        self.assertEqual(model.evaluate({}, baseline_glucose=6.2).values["glucose"], 6.2)
        for selection in ({"unknown": .5}, {model.VOLUME: True}, {model.GLUCOSE: 1.1}):
            with self.assertRaises(ValueError):
                model.evaluate(selection)
        for baseline in (False, float("nan"), 0, 20, "5.2"):
            with self.assertRaises(ValueError):
                model.evaluate({}, baseline_glucose=baseline)

    def test_extreme_baseline_fails_closed(self):
        model = self.module()
        with self.assertRaises(ValueError):
            model.evaluate({}, baseline_glucose=10**1000)

    def test_extreme_severity_fails_closed(self):
        model = self.module()
        with self.assertRaises(ValueError):
            model.evaluate({model.VOLUME: 10**1000})

    def test_invalid_projected_pressure_fails_closed(self):
        model = self.module()
        baseline = {"heart_rate": 78, "systolic_pressure": 100, "diastolic_pressure": 99,
                    "creatinine": 74, "urea_nitrogen": 13, "glucose": 5.2,
                    "urine_specific_gravity": 1.012}
        with self.assertRaises(ValueError):
            model.observations({model.VOLUME: 1}, baseline)

    def test_observations_share_derived_state_and_require_complete_baseline(self):
        model = self.module()
        baseline = {"heart_rate": 78, "systolic_pressure": 122, "diastolic_pressure": 75,
                    "creatinine": 74, "urea_nitrogen": 13, "glucose": 5.2,
                    "urine_specific_gravity": 1.012}
        selection = {model.VOLUME: .8, model.GLUCOSE: .9}
        values = model.evaluate(selection, baseline_glucose=baseline["glucose"]).values
        observations = model.observations(selection, baseline)
        self.assertEqual(observations["glucose"], round(values["glucose"], 2))
        self.assertEqual(observations["creatinine"], round(baseline["creatinine"] + values["creatinine_delta"], 1))
        self.assertGreater(observations["heart_rate"], baseline["heart_rate"])
        self.assertGreater(observations["urine_specific_gravity"], baseline["urine_specific_gravity"])
        self.assertIn(observations["urine_glucose"], ("1+", "2+", "3+"))
        no_glucose = model.observations({model.VOLUME: .8}, baseline)
        self.assertEqual(no_glucose["urine_glucose"], "negative")
        self.assertEqual(no_glucose["glucose"], baseline["glucose"])
        invalid = dict(baseline); del invalid["creatinine"]
        with self.assertRaises(ValueError):
            model.observations(selection, invalid)
