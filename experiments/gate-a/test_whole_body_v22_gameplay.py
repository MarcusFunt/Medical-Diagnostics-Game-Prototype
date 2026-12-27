from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor, Command
import patient_state
import pulse_v22_bridge as bridge
import whole_body_cases as whole


class QuantitativeGameplayTests(unittest.TestCase):
    def test_version_isolation_and_case_bound_mapping(self):
        old = whole.profile(0, whole.VERSION_V4)
        new = whole.profile(0, whole.VERSION_V5)
        old_values = whole.state_values(old, 0, patient_state.OWNER)
        new_values = whole.state_values(new, 0, patient_state.OWNER)
        self.assertEqual(old_values, {k: new_values[k] for k in old_values})
        self.assertFalse(set(whole.QUANT_PANELS) & set(patient_state.case_capabilities(whole.VERSION_V4).managed_panels))
        plan = bridge.plan_for_case(new)
        bridge.validate_plan(plan)
        self.assertEqual(plan["source"]["case_sha256"], bridge.fingerprint(new))
        self.assertNotEqual(plan["sha256"], bridge.plan_for_case(new, 3600000)["sha256"])
        with self.assertRaises(ValueError):
            bridge.plan_for_case(old)
        with self.assertRaisesRegex(ValueError, "unmapped"):
            bridge.plan_for_case(whole.profile(1, whole.VERSION_V5))

    def test_quantities_release_and_restore(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "v22.sqlite3"
            auth = SQLiteAuthority(path, player_safe=True)
            actor = Actor("learner")
            serial = 0

            def send(target, revision, kind, payload):
                nonlocal serial
                serial += 1
                receipt = auth.execute(actor, Command(str(serial), target, revision, kind, payload))
                self.assertIn(receipt.status, {"committed", "case_exists"}, receipt)
                return receipt

            generated = send("catalog", None, "generate_clinical_case",
                             {"seed": 0, "model_version": whole.VERSION_V5})
            play = "quant-v22"
            send("case:" + generated.data["case_id"], None, "start_playthrough", {"playthrough_id": play})

            def command(kind, payload):
                return send(play, auth.project(actor, play).revision, kind, payload)

            for panel in whole.QUANT_PANELS:
                command("order_clinical_investigation", {"test_id": panel})
            command("wait", {"duration_ms": 1800000})
            before = auth.project(actor, play)
            evidence = [e for e in before.data["clinical"]["evidence"] if e["kind"] == "investigation"]
            self.assertEqual(len(evidence), len(whole.QUANT_PANELS))
            auth = SQLiteAuthority(path, player_safe=True)
            self.assertEqual(before, auth.project(actor, play))
            for e in evidence:
                self.assertTrue(e["body"]["measurements"])
            damaged = dict(whole.state_values(whole.profile(0, whole.VERSION_V5), 0, patient_state.OWNER))
            key = "state.wb_calc_oxygen_delivery"
            damaged[key] = {**damaged[key], "unit": "wrong"}
            with self.assertRaises(ValueError):
                whole.measure(damaged, "female", "oxygen_transport", patient_state.OWNER)


if __name__ == "__main__":
    unittest.main()
