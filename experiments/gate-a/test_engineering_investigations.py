"""Release, replay and corruption checks for fictional multimodal fixtures."""
import base64
from contextlib import closing
from copy import deepcopy
import hashlib
import importlib.util
import os
from pathlib import Path
import sqlite3
import struct
import tempfile
import unittest
from unittest.mock import patch

from contracts.platform_v1 import require_valid
from contracts.provider import waveform_artifact_id
from engineering_investigations import SPECS, phantom_bytes, signal_rows
from provider_dispatch import WaveformDispatchers
from artifact_store import verify_artifact

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("multimodal_backend", ROOT / "experiments/playable-slice/backend.py")
backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backend)


class InvestigationFlow(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"GAME_PULSE_INSTALL": ""})
        env.start()
        self.addCleanup(env.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        old_db = backend.DB
        backend.DB = Path(self.temp.name) / "player.sqlite3"
        self.addCleanup(setattr, backend, "DB", old_db)
        self.db = backend.handle({"op": "bootstrap", "view": "workspace"})["database_id"]
        self.play = backend.handle({"op": "start", "case_id": "Fixture-A", "provider_configuration": "investigations-1",
            "command_id": "a6176271-77df-47b6-a153-18e9d6806809", "database_id": self.db})["playthrough_id"]

    def action(self, kind, payload, revision, cid):
        return backend.handle({"op": "command", "playthrough_id": self.play, "kind": kind, "payload": payload,
                               "expected_revision": revision, "command_id": cid, "database_id": self.db})

    def test_release_all_modalities_reopen_and_cite(self):
        for revision, name in enumerate(SPECS):
            result = self.action("order_platform_investigation", {"order_id": "order-" + name,
                "investigation_id": name, "version": "1"}, revision, "cmd-" + name)
            self.assertEqual(result["receipt"]["status"], "committed")
            self.assertEqual(result["projection"]["data"]["platform"]["artifacts"], [])
        result = self.action("wait", {"duration_ms": 10000}, 4, "release")
        self.assertEqual(result["receipt"]["status"], "committed")
        artifacts = result["projection"]["data"]["platform"]["artifacts"]
        self.assertEqual(len(artifacts), 4)
        ids = []
        for artifact in artifacts:
            require_valid("PublicArtifact", artifact)
            ids.append(artifact["artifact_id"])
            is_volume = artifact["format"] == "u16le-volume"
            op = "volume" if is_volume else "waveform"
            packet = backend.handle({"op": op, "playthrough_id": self.play, "artifact_id": artifact["artifact_id"]})
            self.assertEqual(packet["status"], "available")
            data = base64.b64decode(packet["data_base64"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), artifact["sha256"])
            if is_volume:
                self.assertEqual(artifact["shape"], [16, 64, 64])
                self.assertEqual(artifact["spatial"]["spacing_mm"], [2, 1, 1])
                self.assertEqual(data, phantom_bytes(7))
                self.assertEqual(backend.handle({"op": "waveform", "playthrough_id": self.play,
                    "artifact_id": artifact["artifact_id"]})["status"], "unavailable")
            else:
                self.assertIn("annotations", artifact)
            self.assertNotIn("provenance_id", artifact)
        payload = {"leading_diagnosis": "DX-A", "differential": ["DX-A"], "evidence_ids": ids}
        submitted = self.action("submit_diagnosis", payload, 5, "submit")
        self.assertEqual(submitted["receipt"]["status"], "committed")
        evidence = submitted["projection"]["data"]["submission"]["platform_evidence"]
        self.assertEqual({e["kind"] for e in evidence}, {"volume", "waveform"})
        reopened = backend.handle({"op": "bootstrap", "view": "workspace", "playthrough_id": self.play})
        self.assertEqual(reopened["projection"]["data"]["submission"]["platform_evidence"], evidence)
        self.assertTrue(self.action("submit_diagnosis", payload, 5, "submit")["receipt"]["replayed"])

    def test_private_corrupt_and_wrong_format_are_blocked(self):
        self.action("order_platform_investigation", {"order_id": "image", "investigation_id": "engineering_image_stack",
                    "version": "1"}, 0, "order")
        self.action("wait", {"duration_ms": 1000}, 1, "capture")
        result = self.action("wait", {"duration_ms": 2000}, 2, "release")
        artifact = result["projection"]["data"]["platform"]["artifacts"][0]
        with closing(sqlite3.connect(backend.DB)) as con, con:
            con.execute("UPDATE volume_blobs SET payload=?", (b"bad",))
        self.assertEqual(backend.handle({"op": "volume", "playthrough_id": self.play,
            "artifact_id": artifact["artifact_id"]})["status"], "corrupt_artifact")
        denied = self.action("submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"],
            "evidence_ids": [artifact["artifact_id"]]}, 3, "submit")
        self.assertEqual(denied["receipt"]["status"], "corrupt_artifact")
        self.assertEqual(denied["projection"]["revision"], 3)

    def test_transaction_failure_and_retry(self):
        self.action("order_platform_investigation", {"order_id": "image", "investigation_id": "engineering_image_stack",
                    "version": "1"}, 0, "order")
        with closing(sqlite3.connect(backend.DB)) as con, con:
            con.execute("CREATE TRIGGER fail_update BEFORE UPDATE ON authority_state BEGIN SELECT RAISE(ABORT,'fault'); END")
        result = self.action("wait", {"duration_ms": 3000}, 1, "release")
        self.assertEqual(result["receipt"]["status"], "storage_failed")
        with closing(sqlite3.connect(backend.DB)) as con, con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM volume_blobs").fetchone()[0], 0)
            con.execute("DROP TRIGGER fail_update")
        self.assertEqual(self.action("wait", {"duration_ms": 3000}, 1, "release")["receipt"]["status"], "committed")


class InvestigationContracts(unittest.TestCase):
    def test_reject_geometry_markers_and_cross_source_substitution(self):
        d = WaveformDispatchers().for_configuration("investigations-1")
        state = d.provider.propose_advance(d.provider.initialize(d.profile, 7), 10000)
        for name in SPECS:
            req, _, artifacts = d.acquire(state, d.definition(name, "1"), "play", 1, "order")
            manifest, data = next(iter(artifacts.values()))
            verify_artifact(manifest, data)
            bad = deepcopy(manifest)
            if name == "engineering_image_stack":
                bad["spatial"]["spacing_mm"][0] = 3
            else:
                bad["annotations"][0]["label"] = "Substituted"
            bad["artifact_id"] = waveform_artifact_id(bad)
            with self.assertRaises(ValueError):
                d.provider.validate_artifacts(d.definition(name, "1"), req, {bad["artifact_id"]: bad})
            with self.assertRaises(ValueError):
                verify_artifact(manifest, data[:-1])

    def test_spiro_flow_is_volume_derivative_and_seeded_signals_are_repeatable(self):
        rows = signal_rows("engineering_spirometry", 7)
        for i in range(1, len(rows) - 1):
            derivative = (rows[i+1][0] - rows[i-1][0]) / .02
            self.assertAlmostEqual(derivative, rows[i][1], delta=.001)
        for name in ("engineering_eeg", "engineering_emg"):
            self.assertEqual(signal_rows(name, 7), signal_rows(name, 7))
            self.assertNotEqual(signal_rows(name, 7), signal_rows(name, 8))
