import os
from pathlib import Path
import unittest
import pulse_v28_sync as pulse
import whole_body_cases as whole

class PulseRenalAcidTests(unittest.TestCase):
    def test_strict_partial_and_identity(self):
        for index in range(7):
            candidates = (whole.profile(s, whole.VERSION_V11) for s in range(index, 100, 7))
            model = next(m for m in candidates if m["patient_spec"]["constitution"]["age_years"] <= 65)
            plan = pulse.plan_for_case(model, True)
            if plan["unmapped_mechanisms"] or plan["partial_mechanisms"]:
                with self.assertRaisesRegex(ValueError, "Pulse mechanisms"):
                    pulse.plan_for_case(model)
            else:
                pulse.plan_for_case(model)
            pulse.bridge.validate_plan(plan["native_plan"])
            self.assertEqual(plan["case_sha256"], pulse.bridge.fingerprint(model))
        with self.assertRaisesRegex(ValueError, "up to 65"):
            pulse.plan_for_case(whole.profile(4, whole.VERSION_V11), True)
        with self.assertRaises(ValueError):
            pulse.plan_for_case(whole.profile(0, whole.VERSION_V10), True)

    @unittest.skipUnless(os.environ.get("GAME_PULSE_V28_NATIVE") == "1", "opt-in native Pulse")
    def test_native_clock_resume(self):
        model = whole.profile(1, whole.VERSION_V11)
        install = Path(os.environ["GAME_PULSE_INSTALL"])
        first = pulse.advance_isolated(model, 1000, install, allow_partial=True)
        second = pulse.advance_isolated(model, 2000, install, first["checkpoint"], True)
        self.assertEqual(second["source_time_ms"], 2000)
        self.assertIn("distal_acidification_defect", second["unmapped_mechanisms"])
        with self.assertRaises(ValueError):
            pulse.advance_isolated(whole.profile(3, whole.VERSION_V11), 2000, install, first["checkpoint"], True)

if __name__ == "__main__":
    unittest.main()
