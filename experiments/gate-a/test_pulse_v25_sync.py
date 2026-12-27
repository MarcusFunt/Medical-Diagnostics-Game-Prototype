import os
from pathlib import Path
import unittest

import pulse_v25_sync as pulse
import whole_body_cases as whole


class PulseExtendedTests(unittest.TestCase):
    def test_strict_and_partial_mapping(self):
        for seed in range(11):
            model = whole.profile(seed, whole.VERSION_V8)
            with self.assertRaisesRegex(ValueError, "Pulse mechanisms"):
                pulse.plan_for_case(model)
            plan = pulse.plan_for_case(model, True)
            self.assertTrue(plan["unmapped_mechanisms"])
            self.assertEqual(plan["case_sha256"], pulse.bridge.fingerprint(model))
            pulse.bridge.validate_plan(plan["native_plan"])
            self.assertFalse(set(plan["native_plan"]["mechanisms"]) & set(pulse.body.TAU_H))

    def test_altered_cases_and_other_versions_are_rejected(self):
        model = whole.profile(0, whole.VERSION_V8)
        model["patient_spec"]["disease"]["mechanisms"]["neutrophil_production_loss"] = .1
        for bad in (model, whole.profile(0, whole.VERSION_V6), None):
            with self.assertRaises(ValueError):
                pulse.plan_for_case(bad, True)

    @unittest.skipUnless(os.environ.get("GAME_PULSE_V25_NATIVE") == "1", "opt-in native Pulse")
    def test_native_clock_and_resume(self):
        model = whole.profile(1, whole.VERSION_V8)
        install = Path(os.environ["GAME_PULSE_INSTALL"])
        first = pulse.advance_isolated(model, 1000, install, allow_partial=True)
        later = pulse.advance_isolated(model, 2000, install, first["checkpoint"], True)
        self.assertEqual(later["source_time_ms"], 2000)
        self.assertIn("neutrophil_consumption", later["unmapped_mechanisms"])
        self.assertIn("heart_rate", later["comparison"])
        with self.assertRaises(ValueError):
            pulse.advance_isolated(whole.profile(2, whole.VERSION_V8), 2000, install, first["checkpoint"], True)


if __name__ == "__main__":
    unittest.main()
