import copy
import math
import unittest

import pulse_v22_bridge as bridge


class PulseBridgeTests(unittest.TestCase):
    def test_supported_mapping_and_binding(self):
        m = {"iron_deficiency": .65, "chronic_inflammation": .65}
        plan = bridge.make_plan(m, {}, {k: 2160 for k in m}, "female")
        bridge.validate_plan(plan)
        self.assertGreater(plan["conditions"]["anemia_reduction"], 0)
        self.assertEqual(plan["unmapped_mechanisms"], [])
        corrupted = copy.deepcopy(plan)
        corrupted["target"]["heart_rate"] += 1
        with self.assertRaises(ValueError):
            bridge.validate_plan(corrupted)
        corrupted["sha256"] = bridge.fingerprint({k: v for k, v in corrupted.items() if k != "sha256"})
        corrupted["conditions"]["anemia_reduction"] /= 2
        corrupted["sha256"] = bridge.fingerprint({k: v for k, v in corrupted.items() if k != "sha256"})
        with self.assertRaises(ValueError):
            bridge.validate_plan(corrupted)

    def test_partial_mapping_requires_opt_in(self):
        m = {"chronic_nephropathy": .8}
        with self.assertRaisesRegex(ValueError, "unmapped"):
            bridge.make_plan(m, {}, {"chronic_nephropathy": 8760}, "female")
        plan = bridge.make_plan(m, {}, {"chronic_nephropathy": 8760}, "female", allow_partial=True)
        bridge.validate_plan(plan)
        self.assertEqual(plan["unmapped_mechanisms"], ["chronic_nephropathy"])
        self.assertEqual(plan["conditions"], {})
        with self.assertRaisesRegex(ValueError, "sex"):
            bridge.make_plan({}, {}, {}, "male")

    def test_native_decoding_units_and_missing_values(self):
        row = [0] + [1.0] * len(bridge.SIGNALS)
        decoded = bridge.decode_signals(row)
        self.assertEqual(decoded["arterial_saturation"]["value"], 100)
        self.assertEqual(decoded["haemoglobin"]["value"], .01)
        self.assertEqual(decoded["creatinine"]["value"], 88.4)
        row[1] = math.nan
        self.assertEqual(bridge.decode_signals(row)["heart_rate"]["status"], "unavailable")
        with self.assertRaises(ValueError):
            bridge.decode_signals([1] + row[1:])

    def test_systolic_mapping_requires_explicit_loss_acceptance(self):
        mechanisms = {"systolic_dysfunction": .8}
        durations = {"systolic_dysfunction": 48}
        with self.assertRaisesRegex(ValueError, "partially mapped"):
            bridge.make_plan(mechanisms, {}, durations, "female")
        plan = bridge.make_plan(mechanisms, {}, durations, "female", allow_partial=True)
        bridge.validate_plan(plan)
        self.assertEqual(plan["partial_mechanisms"], ["systolic_dysfunction"])
        self.assertTrue(plan["conditions"]["chronic_ventricular_systolic_dysfunction"])


if __name__ == "__main__":
    unittest.main()
