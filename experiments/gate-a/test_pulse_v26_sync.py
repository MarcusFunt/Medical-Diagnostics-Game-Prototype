import os
from pathlib import Path
import unittest
import pulse_v26_sync as pulse
import whole_body_cases as whole

class PulsePulmonaryTests(unittest.TestCase):
    def test_strict_and_partial(self):
        for index in range(9):
            candidates = (whole.profile(seed, whole.VERSION_V9) for seed in range(index, 100, 9))
            model = next(m for m in candidates if m["patient_spec"]["constitution"]["age_years"] <= 65)
            with self.assertRaisesRegex(ValueError, "Pulse mechanisms"):
                pulse.plan_for_case(model)
            plan = pulse.plan_for_case(model, True)
            self.assertTrue(plan["unmapped_mechanisms"])
            pulse.bridge.validate_plan(plan["native_plan"])
            self.assertEqual(plan["case_sha256"], pulse.bridge.fingerprint(model))

    def test_reject_modified_and_older(self):
        m = whole.profile(0, whole.VERSION_V9)
        m["patient_spec"]["disease"]["mechanisms"]["low_vq_mismatch"] = .1
        for bad in (m, whole.profile(0, whole.VERSION_V8), None):
            with self.assertRaises(ValueError):
                pulse.plan_for_case(bad, True)

    def test_native_age_limit(self):
        with self.assertRaisesRegex(ValueError, "up to 65 years"):
            pulse.plan_for_case(whole.profile(4, whole.VERSION_V9), True)

    @unittest.skipUnless(os.environ.get("GAME_PULSE_V26_NATIVE") == "1", "opt-in native Pulse")
    def test_native_clock_resume(self):
        model = whole.profile(31, whole.VERSION_V9)
        install = Path(os.environ["GAME_PULSE_INSTALL"])
        first = pulse.advance_isolated(model, 1000, install, allow_partial=True)
        second = pulse.advance_isolated(model, 2000, install, first["checkpoint"], True)
        self.assertEqual(second["source_time_ms"], 2000)
        self.assertIn("pulmonary_vascular_obstruction", second["unmapped_mechanisms"])
        with self.assertRaises(ValueError):
            pulse.advance_isolated(whole.profile(0, whole.VERSION_V9), 2000, install, first["checkpoint"], True)

if __name__ == "__main__":
    unittest.main()
