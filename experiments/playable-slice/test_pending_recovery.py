"""Exercise database-bound command retries with a temporary local database."""
from contextlib import closing
from pathlib import Path
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

import backend


class PendingRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "pending.sqlite3"
        self.addCleanup(patch.stopall)
        patch.object(backend, "DB", self.db).start()
        patch.dict(os.environ, {"GAME_PULSE_INSTALL": ""}).start()
        self.database_id = backend.handle({"op": "bootstrap"})["database_id"]

    def state(self):
        with closing(sqlite3.connect(self.db)) as con:
            return tuple(con.execute("SELECT * FROM " + table).fetchall()
                         for table in ("authority_state", "command_receipts", "local_sessions"))

    def test_lost_start_and_action_replay_once(self):
        start = {"op": "start", "database_id": self.database_id, "case_id": "Fixture-A",
                 "command_id": "4f28e33d-67ae-4ed8-a3ce-3211b0ea5152"}
        first = backend.handle(start)
        self.assertEqual(first["status"], "committed")
        before = self.state()
        self.assertEqual(backend.handle(start), first)
        self.assertEqual(self.state(), before)
        action = {"op": "command", "database_id": self.database_id, "playthrough_id": first["playthrough_id"],
                  "kind": "wait", "payload": {"duration_ms": 1000}, "expected_revision": first["projection"]["revision"],
                  "command_id": "4f28e33d-67ae-4ed8-a3ce-3211b0ea5153"}
        # A request lost before reaching the server is sent once on retry.
        committed = backend.handle(action)
        self.assertEqual(committed["receipt"]["status"], "committed")
        before = self.state()
        # A response lost after commit reuses the same receipt and state.
        replay = backend.handle(action)
        self.assertTrue(replay["receipt"]["replayed"])
        self.assertEqual(replay["projection"], committed["projection"])
        self.assertEqual(self.state(), before)

    def test_wrong_or_missing_database_id_never_dispatches(self):
        before = self.state()
        for op in ("start", "command"):
            for identity in (None, "b" * 32):
                with self.subTest(op=op, identity=identity), patch.object(backend, "ensure_fixture") as ensure:
                    self.assertEqual(backend.handle({"op": op, "database_id": identity})["status"], "database_mismatch")
                    ensure.assert_not_called()
                    self.assertEqual(self.state(), before)

    def test_identity_change_between_precheck_and_transaction_is_blocked(self):
        start = {"op": "start", "database_id": self.database_id, "case_id": "Fixture-A",
                 "command_id": "4f28e33d-67ae-4ed8-a3ce-3211b0ea5152"}
        first = backend.handle(start)
        with closing(sqlite3.connect(self.db)) as con:
            con.execute("UPDATE local_database_identity SET instance_id=?", ("b" * 32,))
            con.commit()
        before = self.state()
        action = {"op": "command", "database_id": self.database_id, "playthrough_id": first["playthrough_id"],
                  "kind": "wait", "payload": {"duration_ms": 1000}, "expected_revision": first["projection"]["revision"],
                  "command_id": "4f28e33d-67ae-4ed8-a3ce-3211b0ea5153"}
        # Simulate the identity changing after the adapter's initial check.
        with patch.object(backend, "database_identity", return_value=self.database_id):
            for request in (start, action):
                self.assertEqual(backend.handle(request)["status"], "database_mismatch")
        self.assertEqual(self.state(), before)


if __name__ == "__main__":
    unittest.main()
