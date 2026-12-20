"""Lifecycle, integrity and calibration checks for extended engineering fixtures."""
import base64
from contextlib import closing
from copy import deepcopy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from advanced_investigations import ADVANCED, advanced_rows, cine_bytes
from artifact_store import verify_artifact
from contracts.platform_v1 import validate
from contracts.provider import validate_provider_result, waveform_artifact_id
from provider_dispatch import WaveformDispatchers

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("advanced_backend", ROOT / "experiments/playable-slice/backend.py")
backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backend)


class AdvancedFlow(unittest.TestCase):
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
        self.play = backend.handle({"op": "start", "case_id": "Fixture-A", "provider_configuration": "investigations-2",
            "command_id": "a6176271-77df-47b6-a153-18e9d6806809", "database_id": self.db})["playthrough_id"]

    def action(self, kind, payload, revision, cid):
        return backend.handle({"op": "command", "playthrough_id": self.play, "kind": kind, "payload": payload,
                               "expected_revision": revision, "command_id": cid, "database_id": self.db})

    def test_release_reopen_submit_and_replay_all_new_investigations(self):
        for revision, name in enumerate(ADVANCED):
            response = self.action("order_platform_investigation", {"order_id": "order-" + name,
                "investigation_id": name, "version": "1"}, revision, "cmd-" + name)
            self.assertEqual(response["receipt"]["status"], "committed")
            self.assertEqual(response["projection"]["data"]["platform"]["artifacts"], [])
        response = self.action("wait", {"duration_ms": 10000}, 4, "release")
        self.assertEqual(response["receipt"]["status"], "committed")
        artifacts = response["projection"]["data"]["platform"]["artifacts"]
        self.assertEqual(len(artifacts), 4)
        ids = []
        for artifact in artifacts:
            self.assertFalse(validate("PublicArtifact", artifact))
            ids.append(artifact["artifact_id"])
            cine = artifact["format"] == "u16le-cine"
            op = "cine" if cine else "waveform"
            packet = backend.handle({"op": op, "playthrough_id": self.play, "artifact_id": artifact["artifact_id"]})
            self.assertEqual(packet["status"], "available")
            data = base64.b64decode(packet["data_base64"])
            self.assertEqual(hashlib.sha256(data).hexdigest(), artifact["sha256"])
            if cine:
                self.assertEqual(data, cine_bytes(7))
                self.assertEqual(artifact["cine"]["start_ms"] + 20 * 100, artifact["acquired_at_ms"])
                self.assertEqual(backend.handle({"op": "volume", "playthrough_id": self.play,
                    "artifact_id": artifact["artifact_id"]})["status"], "unavailable")
            else:
                self.assertTrue(artifact["annotations"])
            self.assertNotIn("provenance_id", artifact)
        payload = {"leading_diagnosis": "DX-A", "differential": ["DX-A"], "evidence_ids": ids}
        submitted = self.action("submit_diagnosis", payload, 5, "submit")
        self.assertEqual(submitted["receipt"]["status"], "committed")
        evidence = submitted["projection"]["data"]["submission"]["platform_evidence"]
        self.assertEqual({e["kind"] for e in evidence}, {"cine", "waveform"})
        reopened = backend.handle({"op": "bootstrap", "view": "workspace", "playthrough_id": self.play})
        self.assertEqual(reopened["projection"]["data"]["submission"]["platform_evidence"], evidence)
        self.assertTrue(self.action("submit_diagnosis", payload, 5, "submit")["receipt"]["replayed"])

    def test_cine_rollback_corruption_and_wrong_format(self):
        self.action("order_platform_investigation", {"order_id": "cine", "investigation_id": "engineering_ultrasound_cine",
                    "version": "1"}, 0, "order")
        with closing(sqlite3.connect(backend.DB)) as con, con:
            con.execute("CREATE TRIGGER fail_update BEFORE UPDATE ON authority_state BEGIN SELECT RAISE(ABORT,'fault'); END")
        response = self.action("wait", {"duration_ms": 4000}, 1, "release")
        self.assertEqual(response["receipt"]["status"], "storage_failed")
        with closing(sqlite3.connect(backend.DB)) as con, con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM cine_blobs").fetchone()[0], 0)
            con.execute("DROP TRIGGER fail_update")
        response = self.action("wait", {"duration_ms": 4000}, 1, "release")
        artifact = response["projection"]["data"]["platform"]["artifacts"][0]
        self.assertEqual(backend.handle({"op": "waveform", "playthrough_id": self.play,
            "artifact_id": artifact["artifact_id"]})["status"], "unavailable")
        with closing(sqlite3.connect(backend.DB)) as con, con:
            con.execute("UPDATE cine_blobs SET payload=?", (b"bad",))
        self.assertEqual(backend.handle({"op": "cine", "playthrough_id": self.play,
            "artifact_id": artifact["artifact_id"]})["status"], "corrupt_artifact")
        denied = self.action("submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"],
            "evidence_ids": [artifact["artifact_id"]]}, 2, "submit")
        self.assertEqual(denied["receipt"]["status"], "corrupt_artifact")
        self.assertEqual(denied["projection"]["revision"], 2)


class AdvancedContracts(unittest.TestCase):
    def test_repeatability_binding_and_metadata_substitution(self):
        dispatcher = WaveformDispatchers().for_configuration("investigations-2")
        state = dispatcher.provider.propose_advance(dispatcher.provider.initialize(dispatcher.profile, 7), 10000)
        for name in ADVANCED:
            with self.subTest(name=name):
                req, _, artifacts = dispatcher.acquire(state, dispatcher.definition(name, "1"), "play", 1, "order")
                manifest, data = next(iter(artifacts.values()))
                verify_artifact(manifest, data)
                _, _, repeat = dispatcher.acquire(state, dispatcher.definition(name, "1"), "play", 1, "order")
                self.assertEqual(artifacts, repeat)
                bad = deepcopy(manifest)
                if "cine" in bad:
                    bad["cine"]["pixel_spacing_mm"][0] = 2
                else:
                    bad["annotations"][0]["label"] = "Substitution"
                bad["artifact_id"] = waveform_artifact_id(bad)
                with self.assertRaises(ValueError):
                    dispatcher.provider.validate_artifacts(dispatcher.definition(name, "1"), req, {bad["artifact_id"]: bad})
                with self.assertRaises(ValueError):
                    verify_artifact(manifest, data[:-1])

    def test_cine_geometry_and_signal_units(self):
        self.assertNotEqual(cine_bytes(7), cine_bytes(8))
        for name in ("engineering_doppler", "engineering_capnography", "engineering_evoked_potential"):
            self.assertEqual(advanced_rows(name, 7), advanced_rows(name, 7))
        self.assertTrue(any(row[0] < 0 for row in advanced_rows("engineering_doppler", 7)))
        self.assertTrue(all(row[0] >= 0 for row in advanced_rows("engineering_capnography", 7)))

    def test_portable_cine_vector(self):
        vector = json.loads((ROOT / "fixtures/engineering/cine-contract-v1.json").read_text())
        validate_provider_result(vector["result"], vector["request"], vector["manifest"], vector["definition"], vector["artifacts"])
        artifact = next(iter(vector["artifacts"].values()))
        self.assertFalse(validate("ArtifactManifest", artifact))
        for field in ("start_ms", "frame_interval_ms"):
            bad = deepcopy(artifact)
            bad["cine"][field] += 1
            self.assertTrue(validate("ArtifactManifest", bad))
