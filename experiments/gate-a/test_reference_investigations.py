"""Public simulated derivatives remain bounded, attributed and replayable."""
import base64
from contextlib import closing
from copy import deepcopy
import hashlib
import importlib.util
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from contracts.platform_v1 import validate
from contracts.provider import waveform_artifact_id
from provider_dispatch import WaveformDispatchers
from reference_investigations import SPECS_BY_ID, read_reference
import reference_sources

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("reference_backend", ROOT / "experiments/playable-slice/backend.py")
backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backend)


class ReferenceContracts(unittest.TestCase):
    def test_pins_catalog_and_source_rights(self):
        sources = reference_sources.catalog()
        self.assertEqual({s["id"] for s in sources if s["availability"] == "Bundled derivative"}, {"fecgsyn", "cirs", "ptb-xl"})
        for spec in SPECS_BY_ID.values():
            data = read_reference(spec)
            self.assertEqual(hashlib.sha256(data).hexdigest(), spec["sha256"])
            with tempfile.TemporaryDirectory() as td:
                (Path(td) / spec["file"]).write_bytes(data[:-1] + bytes([data[-1] ^ 1]))
                with self.assertRaises(ValueError):
                    read_reference(spec, Path(td))

    def test_ultrasound_grid_matches_known_simulated_scatterers(self):
        import struct
        spec = SPECS_BY_ID["reference_cirs_ultrasound"]
        pixels = struct.unpack("<" + "H" * (181 * 141), read_reference(spec))
        # Source phantom scatterers at these positions are local image maxima.
        for x_mm, z_mm in ((-15, 7), (-10, 9), (-5, 11)):
            column, row = round((x_mm + 35) / .5), round((z_mm - 5) / .5)
            center = pixels[row * 141 + column]
            self.assertGreater(center, 1000)
            self.assertEqual(center, max(pixels[r * 141 + c]
                for r in range(row - 1, row + 2) for c in range(column - 1, column + 2)))

    def test_calibration_and_metadata_substitution_rejected(self):
        dispatcher = WaveformDispatchers().for_configuration("reference-data-1")
        state = dispatcher.provider.propose_advance(dispatcher.provider.initialize(dispatcher.profile, 7), 10000)
        for name in SPECS_BY_ID:
            with self.subTest(name=name):
                definition = dispatcher.definition(name, "1")
                request, _, artifacts = dispatcher.acquire(state, definition, "play", 1, "order")
                manifest, data = next(iter(artifacts.values()))
                self.assertEqual(hashlib.sha256(data).hexdigest(), SPECS_BY_ID[name]["sha256"])
                changed = deepcopy(manifest)
                changed["channels"][0]["scale"] = 2
                changed["artifact_id"] = waveform_artifact_id(changed)
                with self.assertRaises(ValueError):
                    dispatcher.provider.validate_artifacts(definition, request, {changed["artifact_id"]: changed})


class ReferenceFlow(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"GAME_PULSE_INSTALL": ""})
        env.start()
        self.addCleanup(env.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        old_db = backend.DB
        backend.DB = Path(self.temp.name) / "authority.sqlite3"
        self.addCleanup(setattr, backend, "DB", old_db)
        boot = backend.handle({"op": "bootstrap", "view": "workspace"})
        self.db = boot["database_id"]
        self.assertEqual(len(boot["reference_sources"]), 7)
        start = backend.handle({"op": "start", "case_id": "Fixture-A", "provider_configuration": "reference-data-1",
            "command_id": "7ef7a2c2-f9d4-40b5-8ac1-f0fc4e4cb754", "database_id": self.db})
        self.assertEqual(start["status"], "committed")
        self.play = start["playthrough_id"]

    def action(self, kind, payload, revision, cid):
        return backend.handle({"op": "command", "playthrough_id": self.play, "kind": kind, "payload": payload,
                               "expected_revision": revision, "command_id": cid, "database_id": self.db})

    def test_release_reload_cite_and_retry(self):
        for revision, name in enumerate(SPECS_BY_ID):
            response = self.action("order_platform_investigation", {"order_id": "order-" + name,
                "investigation_id": name, "version": "1"}, revision, "cmd-" + name)
            self.assertEqual(response["receipt"]["status"], "committed")
            self.assertEqual(response["projection"]["data"]["platform"]["artifacts"], [])
        response = self.action("wait", {"duration_ms": 7000}, 2, "release")
        self.assertEqual(response["receipt"]["status"], "committed")
        artifacts = response["projection"]["data"]["platform"]["artifacts"]
        self.assertEqual(len(artifacts), 2)
        ids = []
        for artifact in artifacts:
            self.assertFalse(validate("PublicArtifact", artifact))
            op = "volume" if artifact["format"] == "u16le-volume" else "waveform"
            packet = backend.handle({"op": op, "playthrough_id": self.play, "artifact_id": artifact["artifact_id"]})
            self.assertEqual(packet["status"], "available")
            self.assertEqual(hashlib.sha256(base64.b64decode(packet["data_base64"])).hexdigest(), artifact["sha256"])
            ids.append(artifact["artifact_id"])
        reopened = backend.handle({"op": "bootstrap", "view": "workspace", "playthrough_id": self.play})
        self.assertEqual(reopened["projection"]["data"]["platform"]["artifacts"], artifacts)
        payload = {"leading_diagnosis": "DX-A", "differential": ["DX-A"], "evidence_ids": ids}
        submitted = self.action("submit_diagnosis", payload, 3, "submit")
        self.assertEqual(submitted["receipt"]["status"], "committed")
        evidence = submitted["projection"]["data"]["submission"]["platform_evidence"]
        self.assertEqual({e["artifact_id"] for e in evidence}, set(ids))
        self.assertTrue(self.action("submit_diagnosis", payload, 3, "submit")["receipt"]["replayed"])

    def test_corrupted_persisted_reference_blocks_evidence(self):
        self.action("order_platform_investigation", {"order_id": "order", "investigation_id": "reference_fecgsyn",
                    "version": "1"}, 0, "order")
        response = self.action("wait", {"duration_ms": 7000}, 1, "release")
        artifact = response["projection"]["data"]["platform"]["artifacts"][0]
        with closing(sqlite3.connect(backend.DB)) as con, con:
            con.execute("UPDATE waveform_blobs SET payload=?", (b"corrupt",))
        self.assertEqual(backend.handle({"op": "waveform", "playthrough_id": self.play,
            "artifact_id": artifact["artifact_id"]})["status"], "corrupt_artifact")
        denied = self.action("submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"],
            "evidence_ids": [artifact["artifact_id"]]}, 2, "submit")
        self.assertNotEqual(denied["receipt"]["status"], "committed")


if __name__ == "__main__":
    unittest.main()
