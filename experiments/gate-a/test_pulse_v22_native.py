"""Opt-in native acceptance. Set GAME_PULSE_V22_NATIVE=1 and GAME_PULSE_INSTALL."""
import os
import unittest

import pulse_v22_bridge as bridge
import whole_body_cases as whole


@unittest.skipUnless(os.environ.get("GAME_PULSE_V22_NATIVE") == "1", "native Pulse opt-in")
class NativePulseV22Tests(unittest.TestCase):
    def test_native_healthy_anaemia_pneumonia_and_systolic_mapping(self):
        install = os.environ["GAME_PULSE_INSTALL"]
        plans = [
            bridge.make_plan({}, {}, {}, "female"),
            bridge.plan_for_case(whole.profile(0, whole.VERSION_V5)),
            bridge.make_plan({"pneumonic_consolidation": .45, "iron_deficiency": .55}, {},
                             {"pneumonic_consolidation": 48, "iron_deficiency": 2160}, "female"),
            bridge.plan_for_case(whole.profile(2, whole.VERSION_V5), allow_partial=True),
        ]
        results = []
        for plan in plans:
            result = bridge.run_isolated(plan, install)
            self.assertEqual(result["plan_sha256"], plan["sha256"])
            self.assertEqual(result["partial_mechanisms"], plan["partial_mechanisms"])
            self.assertEqual(result["unmapped_mechanisms"], plan["unmapped_mechanisms"])
            self.assertTrue(all(x["status"] == "available" for x in result["native"].values()))
            results.append(result["native"])
        self.assertLess(results[1]["haemoglobin"]["value"], results[0]["haemoglobin"]["value"])
        self.assertLess(results[2]["arterial_po2"]["value"], results[0]["arterial_po2"]["value"])
        print("Pulse v22 native snapshots:", [
            {k: round(v[k]["value"], 3) for k in ("haemoglobin", "arterial_po2", "creatinine")}
            for v in results], flush=True)


if __name__ == "__main__":
    unittest.main()
