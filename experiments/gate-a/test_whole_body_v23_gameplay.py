from pathlib import Path
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor, Command
import patient_state
import whole_body_cases as whole


class TrajectoryGameplayTests(unittest.TestCase):
    def test_version_isolation_and_measurement_binding(self):
        old = whole.profile(0, whole.VERSION_V5)
        new = whole.profile(0, whole.VERSION_V6)
        a = whole.state_values(old, 0, patient_state.OWNER)
        b = whole.state_values(new, 0, patient_state.OWNER)
        self.assertEqual(a, {k: b[k] for k in a})
        self.assertNotIn("lactate_kinetics", whole.panels_for(whole.VERSION_V5))
        self.assertIn("lactate_kinetics", whole.panels_for(whole.VERSION_V6))
        b["state.wb_calc_lactate_net_rate"]["unit"] = "wrong"
        with self.assertRaises(ValueError):
            whole.measure(b, "female", "lactate_kinetics", patient_state.OWNER)

    def test_release_and_restore(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "v23.sqlite3"
            auth = SQLiteAuthority(path, player_safe=True)
            actor = Actor("learner")
            serial = 0

            def send(target, revision, kind, payload):
                nonlocal serial
                serial += 1
                receipt = auth.execute(actor, Command(str(serial), target, revision, kind, payload))
                self.assertIn(receipt.status, {"committed", "case_exists"}, receipt)
                return receipt

            case = send("catalog", None, "generate_clinical_case",
                        {"seed": 3, "model_version": whole.VERSION_V6})
            play = "trajectory-v23"
            send("case:" + case.data["case_id"], None, "start_playthrough", {"playthrough_id": play})

            def command(kind, payload):
                return send(play, auth.project(actor, play).revision, kind, payload)

            command("order_clinical_investigation", {"test_id": "lactate_kinetics"})
            command("wait", {"duration_ms": 1800000})
            before = auth.project(actor, play)
            evidence = [e for e in before.data["clinical"]["evidence"] if e["kind"] == "investigation"]
            self.assertEqual(len(evidence), 1)
            self.assertEqual(len(evidence[0]["body"]["measurements"]), 3)
            auth = SQLiteAuthority(path, player_safe=True)
            self.assertEqual(before, auth.project(actor, play))
            self.assertLess(whole.evaluate(whole.profile(3, whole.VERSION_V6), 0)["lactate"],
                            whole.evaluate(whole.profile(3, whole.VERSION_V6), 1800000)["lactate"])


if __name__ == "__main__":
    unittest.main()
