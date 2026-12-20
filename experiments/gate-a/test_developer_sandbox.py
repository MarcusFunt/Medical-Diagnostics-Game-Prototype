import json
import os
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest
import uuid
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

from developer_sandbox import DeveloperSandbox, distinct_database
from port import Actor

DEV = Actor("local-developer", "developer")


class DeveloperSandboxTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.player = Path(self.tmp.name) / "player.sqlite3"
        self.path = Path(self.tmp.name) / "developer.sqlite3"
        self.store = DeveloperSandbox(self.path, self.player)
        self.initial = self.read()

    def read(self):
        return self.store.handle(DEV, {"op": "read"})

    def request(self, kind, payload, state=None, cid=None):
        state = state or self.read()
        return {"op": "command", "database_id": state["database_id"], "expected_revision": state["revision"],
                "command_id": cid or str(uuid.uuid4()), "kind": kind, "payload": payload}

    def command(self, kind, payload):
        return self.store.handle(DEV, self.request(kind, payload))

    def test_authorization_and_separation(self):
        for actor in (Actor("local-developer"), Actor("other", "developer"), Actor("authority", "authority")):
            self.assertEqual(self.store.handle(actor, {"op": "read"})["status"], "forbidden")
        self.assertFalse(self.player.exists())
        with self.assertRaises(ValueError):
            distinct_database(self.player, self.player)
        self.player.write_bytes(b"untouched")
        alias = self.player.with_name("alias.sqlite3")
        try:
            os.link(self.player, alias)
        except OSError:
            pass
        else:
            with self.assertRaises(ValueError):
                distinct_database(alias, self.player)
        self.assertEqual(self.player.read_bytes(), b"untouched")

    def test_checkpoint_restore_replay_and_model_selection(self):
        point = self.command("checkpoint", {"label": "Before"})
        self.assertEqual(point["status"], "committed")
        change = self.command("set_parameters", {"parameters": {"heart_rate": {"unit": "1/min", "value": 90}}})
        self.assertEqual(change["status"], "committed")
        self.assertEqual(self.command("advance", {"duration_ms": 2000})["status"], "committed")
        request = self.request("restore", {"id": point["checkpoint_id"]})
        self.assertEqual(self.store.handle(DEV, request)["status"], "committed")
        before = self.read()
        self.assertEqual(before["parameters"], self.initial["parameters"])
        self.assertEqual(before["time_ms"], 0)
        self.assertGreater(before["revision"], self.initial["revision"])
        self.assertTrue(self.store.handle(DEV, request)["replayed"])
        self.assertEqual(self.read(), before)
        self.assertEqual(self.command("select_model", {"configuration_id": "respiratory-1"})["status"], "committed")
        self.assertEqual(set(self.read()["parameters"]), {"respiratory_rate"})
        self.store = DeveloperSandbox(self.path, self.player)
        self.assertEqual(self.read()["configuration_id"], "respiratory-1")

    def test_foreign_database_is_not_modified(self):
        foreign = self.path.with_name("another.sqlite3")
        with closing(sqlite3.connect(foreign, isolation_level=None)) as db:
            db.execute("CREATE TABLE player_data (value TEXT)")
            db.execute("INSERT INTO player_data VALUES ('preserve')")
        store = DeveloperSandbox(foreign, self.player)
        self.assertEqual(store.handle(DEV, {"op": "read"})["status"], "developer_database_unrecognized")
        with closing(sqlite3.connect(foreign)) as db:
            self.assertEqual(db.execute("SELECT value FROM player_data").fetchone()[0], "preserve")
            self.assertEqual([r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")], ["player_data"])
        partial = self.path.with_name("partial.sqlite3")
        with closing(sqlite3.connect(partial, isolation_level=None)) as db:
            db.execute("CREATE TABLE sandbox_state (singleton INTEGER)")
        self.assertEqual(DeveloperSandbox(partial, self.player).handle(DEV, {"op": "read"})["status"],
                         "developer_database_unrecognized")

    def test_private_bridge_runs_from_server_directory(self):
        bridge = Path(__file__).resolve().parents[1] / "playable-slice" / "developer-backend.py"
        env = {**os.environ, "GAME_DB_PATH": str(self.player), "GAME_DEVELOPER_DB_PATH": str(self.path)}
        env.pop("PYTHONPATH", None)
        result = subprocess.run([sys.executable, "-B", str(bridge)], cwd=bridge.parent, env=env,
            input='{"op":"read"}\n', text=True, capture_output=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(json.loads(result.stdout)["data"]["database_id"], self.initial["database_id"])

    def test_bounds_units_pressure_and_stale_revisions(self):
        for params in ({"heart_rate": {"unit": "wrong", "value": 80}},
                       {"heart_rate": {"unit": "1/min", "value": 999}},
                       {"heart_rate": {"unit": "1/min", "value": True}},
                       {"systolic_pressure": {"unit": "mm[Hg]", "value": 50}},
                       {"unknown": {"unit": "1/min", "value": 10}}):
            self.assertEqual(self.command("set_parameters", {"parameters": params})["status"], "invalid_parameters")
        for duration in (-1, 0, True, 900001):
            self.assertEqual(self.command("advance", {"duration_ms": duration})["status"], "invalid_time")
        first = self.request("advance", {"duration_ms": 1000}, self.initial)
        second = self.request("advance", {"duration_ms": 2000}, self.initial)
        with ThreadPoolExecutor(2) as pool:
            outcomes = list(pool.map(lambda req: self.store.handle(DEV, req)["status"], (first, second)))
        self.assertCountEqual(outcomes, ["committed", "revision_conflict"])
        altered = {**first, "payload": {"duration_ms": 1}}
        if outcomes[0] == "committed":
            self.assertEqual(self.store.handle(DEV, altered)["status"], "idempotency_conflict")
        mismatch = {**self.request("advance", {"duration_ms": 1}), "database_id": "0" * 32}
        self.assertEqual(self.store.handle(DEV, mismatch)["status"], "database_mismatch")

    def test_corruption_and_recovery(self):
        point = self.command("checkpoint", {"label": "Safe"})
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            db.execute("UPDATE sandbox_state SET snapshot='{}'")
        state = self.read()
        self.assertEqual(state["status"], "restore_blocked")
        self.assertEqual(self.command("advance", {"duration_ms": 1})["status"], "restore_blocked")
        self.assertEqual(self.command("restore", {"id": point["checkpoint_id"]})["status"], "committed")
        self.assertEqual(self.read()["status"], "ok")
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            db.execute("UPDATE sandbox_checkpoints SET snapshot='{}'")
        self.assertEqual(self.read()["checkpoints"][0]["status"], "restore_blocked")
        self.assertEqual(self.command("restore", {"id": point["checkpoint_id"]})["status"], "restore_blocked")

    def test_missing_state_does_not_reinitialize_database(self):
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            db.execute("DELETE FROM sandbox_state")
        self.assertEqual(self.read()["status"], "restore_blocked")
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM sandbox_state").fetchone()[0], 0)

    def test_failed_write_rolls_back_state_checkpoint_and_receipt(self):
        req = self.request("checkpoint", {"label": "Interrupted"})
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            db.execute("CREATE TRIGGER reject_receipt BEFORE INSERT ON sandbox_commands "
                       "BEGIN SELECT RAISE(ABORT,'fault'); END")
        self.assertEqual(self.store.handle(DEV, req)["status"], "storage_failed")
        self.assertEqual(self.read(), self.initial)
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            db.execute("DROP TRIGGER reject_receipt")
        self.assertEqual(self.store.handle(DEV, req)["status"], "committed")


if __name__ == "__main__":
    unittest.main()
