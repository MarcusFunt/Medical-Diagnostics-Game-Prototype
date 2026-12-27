import copy
import os
import unittest

import pulse_v23_sync as sync
import whole_body_cases as whole


class ContinuationContractTests(unittest.TestCase):
    def setUp(self):
        self.model = whole.profile(0, whole.VERSION_V6)
        self.plan = sync.plan_for_case(self.model)
        row = [1.02] + [1.0] * len(sync.bridge.SIGNALS) + [8.907, 122.04]
        self.checkpoint = sync.seal(sync.bridge.fingerprint(self.model), self.plan["sha256"],
                                    False, 1025, row, b"fictional native state")

    def test_clock_binding_and_corruption(self):
        self.assertEqual(sync.validate(self.checkpoint, self.model, self.plan, False), b"fictional native state")
        self.assertEqual(self.checkpoint["source_time_ms"], 1020)
        self.assertEqual(self.checkpoint["remainder_ms"], 5)
        for key, value in (("state_b64", "AAAA"), ("gate_time_ms", 1040),
                           ("source_time_ms", 1000), ("engine_pin", "other"),
                           ("case_sha256", "0" * 64)):
            broken = copy.deepcopy(self.checkpoint)
            broken[key] = value
            broken["sha256"] = sync.bridge.fingerprint({k: v for k, v in broken.items() if k != "sha256"})
            with self.assertRaises(ValueError, msg=key):
                sync.validate(broken, self.model, self.plan, False)
        with self.assertRaises(ValueError):
            sync.validate(self.checkpoint, whole.profile(1, whole.VERSION_V6), self.plan, False)

    def test_partial_mapping_and_invalid_intervals(self):
        with self.assertRaisesRegex(ValueError, "unmapped"):
            sync.plan_for_case(whole.profile(3, whole.VERSION_V6))
        plan = sync.plan_for_case(whole.profile(3, whole.VERSION_V6), True)
        self.assertIn("lactic_acidosis", plan["unmapped_mechanisms"])
        with self.assertRaisesRegex(ValueError, "interval"):
            sync.native_advance(self.model, 1000, "unused", self.checkpoint)
        with self.assertRaisesRegex(ValueError, "interval"):
            sync.native_advance(self.model, 61000, "unused")

    def test_native_substance_conversions(self):
        decoded = sync.decode_at(self.checkpoint["row"], 1020)
        self.assertAlmostEqual(decoded["lactate"]["value"], 1)
        self.assertAlmostEqual(decoded["bicarbonate"]["value"], 20)
        self.assertEqual(decoded["lactate"]["unit"], "mmol/L")

    def test_partial_plans_across_generated_cases(self):
        adjusted = 0
        for seed in range(60):
            plan = sync.plan_for_case(whole.profile(seed, whole.VERSION_V6), True)
            sync.bridge.validate_plan(plan["native_plan"])
            adjusted += bool(plan["mapping_adjustments"])
            for item in plan["mapping_adjustments"].values():
                self.assertLess(item["to"], item["from"])
            if plan["mapping_adjustments"]:
                self.assertTrue(plan["partial_mechanisms"])
        self.assertGreater(adjusted, 0)


@unittest.skipUnless(os.environ.get("GAME_PULSE_V23_NATIVE") == "1", "native Pulse opt-in")
class NativeContinuationTests(unittest.TestCase):
    def test_resume_matches_uninterrupted_and_preserves_clock(self):
        model = whole.profile(0, whole.VERSION_V6)
        install = os.environ["GAME_PULSE_INSTALL"]
        first = sync.advance_isolated(model, 1025, install)
        resumed = sync.advance_isolated(model, 2029, install, first["checkpoint"])
        continuous = sync.advance_isolated(model, 2029, install)
        self.assertEqual((resumed["source_time_ms"], resumed["remainder_ms"]), (2020, 9))
        self.assertEqual([s["source_time_ms"] for s in resumed["samples"]], [2000])
        for key, signal in resumed["native"].items():
            self.assertEqual(signal["status"], "available", key)
            self.assertAlmostEqual(signal["value"], continuous["native"][key]["value"], delta=1e-5, msg=key)
            self.assertEqual(resumed["comparison"][key]["unit"], signal["unit"])
        mixed = sync.advance_isolated(whole.profile(3, whole.VERSION_V6), 1025, install, allow_partial=True)
        self.assertIn("lactic_acidosis", mixed["unmapped_mechanisms"])
        self.assertEqual(mixed["native"]["lactate"]["status"], "available")
        self.assertGreater(mixed["comparison"]["lactate"]["model"], mixed["native"]["lactate"]["value"] + 1)
        print("Pulse v23 continuation accepted at 2020 ms", flush=True)


if __name__ == "__main__":
    unittest.main()
