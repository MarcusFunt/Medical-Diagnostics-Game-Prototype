"""End-to-end local adapter tests for the opt-in engineering workspace."""
import base64
import hashlib
import importlib.util
import json
import os
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("workspace_backend", ROOT / "experiments/playable-slice/backend.py")
backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backend)


class WorkspaceProviderTests(unittest.TestCase):
    def setUp(self):
        pulse = patch.dict(os.environ, {"GAME_PULSE_INSTALL": ""})
        pulse.start()
        self.addCleanup(pulse.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        old_db = backend.DB
        backend.DB = Path(self.temp.name) / "workspace.sqlite3"
        self.addCleanup(setattr, backend, "DB", old_db)
        self.boot = backend.handle({"op": "bootstrap", "view": "workspace"})
        self.db = self.boot["database_id"]

    def start(self, config="waveform-1", command_id="a6176271-77df-47b6-a153-18e9d6806809"):
        req = {"op": "start", "case_id": "Fixture-A", "command_id": command_id, "database_id": self.db}
        if config is not None:
            req["provider_configuration"] = config
        return backend.handle(req)

    def action(self, play, kind, payload, revision, command_id):
        return backend.handle({"op": "command", "playthrough_id": play, "kind": kind, "payload": payload,
                               "expected_revision": revision, "command_id": command_id, "database_id": self.db})

    def test_workspace_releases_views_and_binds_a_persisted_waveform(self):
        self.assertIn("engineering_waveform", [d["investigation_id"] for d in self.boot["platform_catalog"]])
        started = self.start()
        self.assertEqual(started["status"], "committed")
        play = started["playthrough_id"]
        self.assertEqual(started["projection"]["data"]["platform"]["artifacts"], [])
        order = self.action(play, "order_platform_investigation",
                            {"order_id": "wave-1", "investigation_id": "engineering_waveform", "version": "1"}, 0, "order")
        self.assertEqual(order["receipt"]["status"], "committed")
        waiting = self.action(play, "wait", {"duration_ms": 1000}, 1, "capture")
        self.assertEqual(waiting["projection"]["data"]["platform"]["artifacts"], [])
        released = self.action(play, "wait", {"duration_ms": 2000}, 2, "release")
        platform = released["projection"]["data"]["platform"]
        artifact = platform["artifacts"][0]
        self.assertEqual(platform["orders"][0]["artifact_ids"], [artifact["artifact_id"]])
        self.assertEqual(backend.handle({"op": "waveform", "playthrough_id": play, "artifact_id": artifact["artifact_id"]})["status"], "available")
        payload = backend.handle({"op": "waveform", "playthrough_id": play, "artifact_id": artifact["artifact_id"]})
        self.assertEqual(hashlib.sha256(base64.b64decode(payload["data_base64"])).hexdigest(), artifact["sha256"])
        opened = self.action(play, "open_platform_artifact", {"artifact_id": artifact["artifact_id"]}, 3, "open")
        self.assertEqual(opened["receipt"]["status"], "committed")
        submitted = self.action(play, "submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"],
                                "evidence_ids": [artifact["artifact_id"]]}, 4, "submit")
        self.assertEqual(submitted["receipt"]["status"], "committed")
        data = submitted["projection"]["data"]
        self.assertEqual(data["submission"]["cited_artifact_ids"], [artifact["artifact_id"]])
        self.assertEqual(data["submission"]["platform_evidence"][0]["sha256"], artifact["sha256"])
        self.assertEqual(data["debrief"]["key_evidence"][0]["artifact_id"], artifact["artifact_id"])
        reopened = backend.handle({"op": "bootstrap", "view": "workspace", "playthrough_id": play})
        self.assertEqual(reopened["projection"]["data"]["submission"], data["submission"])
        replay = self.action(play, "submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"],
                             "evidence_ids": [artifact["artifact_id"]]}, 4, "submit")
        self.assertTrue(replay["receipt"]["replayed"])
        self.assertEqual(replay["projection"]["revision"], 5)

    def test_legacy_start_remains_separate_and_invalid_configuration_is_rejected(self):
        self.assertEqual(self.start("unknown")["status"], "invalid_command")
        legacy = self.start(None)
        self.assertEqual(legacy["status"], "committed")
        self.assertNotIn("platform", legacy["projection"]["data"])
        self.assertEqual(self.action(legacy["playthrough_id"], "order_platform_investigation",
                         {"order_id": "x", "investigation_id": "engineering_waveform", "version": "1"}, 0, "x")["receipt"]["status"], "unsupported_command")

    def test_unreleased_or_foreign_artifacts_cannot_be_cited(self):
        play = self.start()["playthrough_id"]
        self.action(play, "order_platform_investigation",
                    {"order_id": "wave", "investigation_id": "engineering_waveform", "version": "1"}, 0, "order")
        self.action(play, "wait", {"duration_ms": 1000}, 1, "capture")
        bad = self.action(play, "submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"],
                           "evidence_ids": ["art-unreleased"]}, 2, "bad")
        self.assertEqual(bad["receipt"]["status"], "invalid_command")
        self.assertEqual(bad["projection"]["revision"], 2)
        submitted = self.action(play, "submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"],
                                "evidence_ids": []}, 2, "submit")
        self.assertEqual(submitted["projection"]["data"]["platform"]["artifacts"], [])
        self.assertEqual(submitted["projection"]["data"]["platform"]["orders"][0]["status"], "cancelled")

    def test_corrupt_blob_blocks_read_and_submission_without_changing_revision(self):
        play = self.start()["playthrough_id"]
        self.action(play, "order_platform_investigation",
                    {"order_id": "wave", "investigation_id": "engineering_waveform", "version": "1"}, 0, "order")
        released = self.action(play, "wait", {"duration_ms": 3000}, 1, "release")
        artifact = released["projection"]["data"]["platform"]["artifacts"][0]
        with closing(sqlite3.connect(backend.DB)) as con, con:
            con.execute("UPDATE waveform_blobs SET payload=?", (b"damaged",))
        self.assertEqual(backend.handle({"op": "waveform", "playthrough_id": play, "artifact_id": artifact["artifact_id"]})["status"], "corrupt_artifact")
        denied = self.action(play, "submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"],
                             "evidence_ids": [artifact["artifact_id"]]}, 2, "submit")
        self.assertEqual(denied["receipt"]["status"], "corrupt_artifact")
        self.assertEqual(denied["projection"]["revision"], 2)

    def test_foreign_released_artifact_cannot_be_read_or_cited(self):
        first = self.start()["playthrough_id"]
        second = self.start(command_id="cce702e3-841c-4c80-a412-53d202f0beaa")["playthrough_id"]
        self.action(first, "order_platform_investigation",
                    {"order_id": "wave", "investigation_id": "engineering_waveform", "version": "1"}, 0, "order")
        released = self.action(first, "wait", {"duration_ms": 3000}, 1, "release")
        artifact_id = released["projection"]["data"]["platform"]["artifacts"][0]["artifact_id"]
        self.assertEqual(backend.handle({"op": "waveform", "playthrough_id": second,
                                        "artifact_id": artifact_id})["status"], "unavailable")
        denied = self.action(second, "submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"],
                             "evidence_ids": [artifact_id]}, 0, "submit")
        self.assertEqual(denied["receipt"]["status"], "invalid_command")
        self.assertEqual(denied["projection"]["revision"], 0)

    def test_blocked_replay_does_not_duplicate_a_committed_command(self):
        play = self.start()["playthrough_id"]
        self.action(play, "order_platform_investigation",
                    {"order_id": "wave", "investigation_id": "engineering_waveform", "version": "1"}, 0, "order")
        committed = self.action(play, "wait", {"duration_ms": 3000}, 1, "lost")
        self.assertEqual(committed["receipt"]["status"], "committed")
        with closing(sqlite3.connect(backend.DB)) as con, con:
            row = con.execute("SELECT payload FROM authority_state").fetchone()
            state = json.loads(row[0])
            state["plays"][play]["continuation"]["integrity_sha256"] = "0" * 64
            con.execute("UPDATE authority_state SET payload=?", (json.dumps(state),))
        replay = self.action(play, "wait", {"duration_ms": 3000}, 1, "lost")
        self.assertEqual(replay["receipt"]["status"], "restore_blocked")
        with closing(sqlite3.connect(backend.DB)) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM command_receipts WHERE scope=? AND command_id=?",
                                         (play, "lost")).fetchone()[0], 1)


if __name__ == "__main__":
    unittest.main()
