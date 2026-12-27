from pathlib import Path
import os
import tempfile
import unittest

from authority import SQLiteAuthority
from port import Actor, Command
import pulse_v23_encounter as encounter
import whole_body_cases as whole


class EncounterSyncTests(unittest.TestCase):
    def test_read_only_snapshot_and_bound_steps(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "game.sqlite3"
            auth = SQLiteAuthority(path, player_safe=True)
            actor = Actor("learner")

            def send(target, revision, kind, payload, serial):
                receipt = auth.execute(actor, Command(str(serial), target, revision, kind, payload))
                self.assertEqual(receipt.status, "committed", receipt)
                return receipt

            case = send("catalog", None, "generate_clinical_case",
                        {"seed": 0, "model_version": whole.VERSION_V6}, 1)
            send("case:" + case.data["case_id"], None, "start_playthrough", {"playthrough_id": "test-play"}, 2)
            send("test-play", 0, "wait", {"duration_ms": 120005}, 3)
            snapshot = encounter.read_encounter(path, "test-play")
            self.assertEqual(snapshot["observed_time_ms"], 120005)
            revision = auth.project(actor, "test-play").revision

            def fake(model, target, install, previous, partial):
                row = [target // 20 * .02] + [1.0] * len(encounter.sync.bridge.SIGNALS) + [8.907, 122.04]
                plan = encounter.sync.plan_for_case(model, partial)
                c = encounter.sync.seal(encounter.sync.bridge.fingerprint(model), plan["sha256"],
                                        partial, target, row, b"test")
                return {"checkpoint": c}

            first, a = encounter.sync_step(snapshot, "unused", allow_partial=False, advance=fake)
            self.assertEqual(a["remaining_ms"], 60005)
            second, b = encounter.sync_step(snapshot, "unused", first, False, fake)
            self.assertEqual(b["remaining_ms"], 5)
            third, c = encounter.sync_step(snapshot, "unused", second, False, fake)
            self.assertEqual(c["remaining_ms"], 0)
            self.assertEqual(third["continuation"]["source_time_ms"], 120000)
            self.assertEqual(auth.project(actor, "test-play").revision, revision)
            for changed in ({**snapshot, "playthrough_id": "other"},
                            {**snapshot, "revision": 0},
                            {**snapshot, "observed_time_ms": 120006}):
                with self.assertRaises(ValueError):
                    encounter.validate(first, changed, False)
            with self.assertRaises(ValueError):
                encounter.read_encounter(path, "missing")
            with self.assertRaises(FileNotFoundError):
                encounter.read_encounter(Path(td) / "missing.sqlite3", "test-play")

    @unittest.skipUnless(os.environ.get("GAME_PULSE_V23_NATIVE") == "1", "native Pulse opt-in")
    def test_native_saved_encounter(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td) / "game.sqlite3"
            auth = SQLiteAuthority(path, player_safe=True)
            actor = Actor("learner")
            def send(target, revision, kind, payload, serial):
                receipt = auth.execute(actor, Command(str(serial), target, revision, kind, payload))
                self.assertEqual(receipt.status, "committed", receipt)
                return receipt
            case = send("catalog", None, "generate_clinical_case",
                        {"seed": 0, "model_version": whole.VERSION_V6}, 1)
            send("case:" + case.data["case_id"], None, "start_playthrough", {"playthrough_id": "native-play"}, 2)
            send("native-play", 0, "wait", {"duration_ms": 1025}, 3)
            snapshot = encounter.read_encounter(path, "native-play")
            checkpoint, result = encounter.sync_step(snapshot, os.environ["GAME_PULSE_INSTALL"])
            self.assertEqual(result["remaining_ms"], 0)
            self.assertEqual(result["source_time_ms"], 1020)
            self.assertEqual(result["native"]["lactate"]["status"], "available")
            encounter.validate(checkpoint, snapshot, False)
            self.assertEqual(auth.project(actor, "native-play").revision, snapshot["revision"])


if __name__ == "__main__":
    unittest.main()
