"""Real, fictional waveform adapters through Gate A and the workspace API."""
import base64
from contextlib import closing
from copy import deepcopy
import hashlib
import importlib.util
import json
import math
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from contracts.provider import waveform_artifact_id
from provider_dispatch import WaveformDispatchers
from waveform_adapters import (AdapterUnavailable, CODES, LEADS, generator_rows,
                               wfdb_available, wfdb_rows)

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("adapter_workspace_backend", ROOT / "experiments/playable-slice/backend.py")
backend = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backend)


def require_wfdb(test):
    if not wfdb_available():
        if os.environ.get("GAME_WFDB_PYTHON"):
            test.fail("Configured WFDB runtime does not match the reviewed source")
        test.skipTest("Reviewed optional WFDB runtime is not installed")


@unittest.skipUnless(shutil.which("node"), "Node is required for the generator")
class WaveformAdapterTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {"GAME_PULSE_INSTALL": ""})
        env.start()
        self.addCleanup(env.stop)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        old_db = backend.DB
        backend.DB = Path(self.temp.name) / "adapter.sqlite3"
        self.addCleanup(setattr, backend, "DB", old_db)
        self.boot = backend.handle({"op": "bootstrap", "view": "workspace"})
        self.db = self.boot["database_id"]

    def start(self, configuration="waveform-adapters-1", suffix="1"):
        return backend.handle({"op": "start", "case_id": "Fixture-A", "provider_configuration": configuration,
            "command_id": "a6176271-77df-47b6-a153-18e9d680680" + suffix, "database_id": self.db})

    def action(self, play, kind, payload, revision, command_id):
        return backend.handle({"op": "command", "playthrough_id": play, "kind": kind, "payload": payload,
                               "expected_revision": revision, "command_id": command_id, "database_id": self.db})

    def order(self, play, investigation, revision=0, order_id="order"):
        return self.action(play, "order_platform_investigation", {"order_id": order_id,
            "investigation_id": investigation, "version": "1"}, revision, "cmd-" + order_id)

    def waveform(self, play, artifact):
        return backend.handle({"op": "waveform", "playthrough_id": play, "artifact_id": artifact})

    def test_generator_seed_shape_calibration_and_upstream_channel_order(self):
        a, b = generator_rows(7, 75), generator_rows(7, 75)
        self.assertEqual(a, b)
        self.assertNotEqual(a, generator_rows(8, 75))
        self.assertEqual(generator_rows(0, 75), generator_rows(1, 75))
        self.assertEqual((len(a), len(a[0])), (5000, 12))
        self.assertTrue(all(math.isfinite(v) for row in a for v in row))
        self.assertEqual(LEADS, ("I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6"))
        with self.assertRaises(AdapterUnavailable):
            generator_rows(-1, 75)

    def test_generated_waveform_gate_release_recovery_and_submission(self):
        started = self.start()
        self.assertEqual(started["status"], "committed")
        play = started["playthrough_id"]
        self.assertEqual(started["projection"]["data"]["platform_configuration"], "waveform-adapters-1")
        self.assertEqual(self.order(play, "engineering_generated_leads")["receipt"]["status"], "committed")
        captured = self.action(play, "wait", {"duration_ms": 10000}, 1, "capture")
        self.assertEqual(captured["projection"]["data"]["platform"]["artifacts"], [])
        released = self.action(play, "wait", {"duration_ms": 2000}, 2, "release")
        artifact = released["projection"]["data"]["platform"]["artifacts"][0]
        self.assertEqual(artifact["shape"], [5000, 12])
        self.assertEqual(artifact["sampling"], {"sample_rate_hz": 500, "start_ms": 0, "duration_ms": 10000})
        self.assertEqual([c["code"] for c in artifact["channels"]], list(CODES))
        packet = self.waveform(play, artifact["artifact_id"])
        self.assertEqual(packet["status"], "available")
        data = base64.b64decode(packet["data_base64"])
        self.assertEqual(len(data), 240000)
        self.assertEqual(hashlib.sha256(data).hexdigest(), artifact["sha256"])
        opened = self.action(play, "open_platform_artifact", {"artifact_id": artifact["artifact_id"]}, 3, "open")
        self.assertEqual(opened["receipt"]["status"], "committed")
        payload = {"leading_diagnosis": "DX-A", "differential": ["DX-A"], "evidence_ids": [artifact["artifact_id"]]}
        submitted = self.action(play, "submit_diagnosis", payload, 4, "submit")
        evidence = submitted["projection"]["data"]["submission"]["platform_evidence"][0]
        self.assertEqual((evidence["sha256"], evidence["provenance_id"], evidence["provider_version"]),
                         (artifact["sha256"], "prov-lead-generator", "1"))
        reopened = backend.handle({"op": "bootstrap", "view": "workspace", "playthrough_id": play})
        self.assertEqual(reopened["projection"]["data"]["submission"], submitted["projection"]["data"]["submission"])
        replay = self.action(play, "submit_diagnosis", payload, 4, "submit")
        self.assertTrue(replay["receipt"]["replayed"])
        self.assertEqual(replay["projection"]["revision"], 5)

    def test_wfdb_physical_read_and_fixed_record_release(self):
        require_wfdb(self)
        rows = wfdb_rows()
        self.assertEqual((len(rows), len(rows[0])), (100, 2))
        for i, (a, b) in enumerate(rows):
            self.assertAlmostEqual(a, math.sin(i * 2 * math.pi / 100), delta=0.00004)
            self.assertAlmostEqual(b, 0.6 * math.cos(i * 2 * math.pi / 100), delta=0.00004)
        self.assertIn("engineering_recorded_leads", [r["investigation_id"] for r in self.boot["platform_catalog"]])
        play = self.start()["playthrough_id"]
        self.order(play, "engineering_recorded_leads")
        result = self.action(play, "wait", {"duration_ms": 3000}, 1, "release")
        artifact = result["projection"]["data"]["platform"]["artifacts"][0]
        self.assertEqual(artifact["shape"], [100, 2])
        self.assertEqual(artifact["sha256"], "e61fb10151e0fe95a45329545f5f9079dc1e287406003ed856766b85c5cf2b6d")
        # A released record can be recovered without starting the external reader again.
        with patch.dict(os.environ, {"GAME_WFDB_PYTHON": "missing-wfdb-python"}):
            self.assertFalse(wfdb_available())
            self.assertEqual(self.waveform(play, artifact["artifact_id"])["status"], "available")
            restored = backend.handle({"op": "bootstrap", "view": "workspace", "playthrough_id": play})
            self.assertEqual(restored["projection"]["data"]["platform"]["artifacts"][0], artifact)

    def test_wfdb_reader_preserves_uniform_channels_and_rejects_bad_sources(self):
        require_wfdb(self)
        # Run in the isolated reviewed environment, without importing WFDB here.
        code = """
import hashlib, pathlib, struct, sys, tempfile
sys.path.insert(0, sys.argv[1])
from wfdb_worker import checked_wfdb, read_verified_record
wfdb = checked_wfdb()
import numpy as np
with tempfile.TemporaryDirectory() as directory:
    root = pathlib.Path(directory)
    source = np.column_stack((np.arange(20) / 10, np.arange(20) / 20, np.arange(20) / 2))
    wfdb.wrsamp("fixture", fs=200, units=["mV", "mV", "uV"], sig_name=["A", "B", "C"],
                p_signal=source, fmt=["16"] * 3, write_dir=directory)
    header = (root / "fixture.hea").read_bytes()
    data = (root / "fixture.dat").read_bytes()
def digest(header, data):
    return hashlib.sha256(header + bytes(1) + data).hexdigest()
args = dict(header=header, data=data, sha256=digest(header, data), record_name="fixture",
            channels=[("A", "mV"), ("B", "mV"), ("C", "uV")], sample_rate_hz=200, frames=20)
payload = read_verified_record(wfdb, **args)
values = np.array(list(struct.iter_unpack("<fff", payload)))
assert values.shape == (20, 3) and np.max(np.abs(values - source)) < 0.001
for changes in ({"sha256": "0" * 64}, {"sample_rate_hz": 100}, {"record_name": "../fixture"},
                {"channels": [("A", "mV"), ("B", "mV"), ("C", "mV")]}):
    try:
        read_verified_record(wfdb, **{**args, **changes})
    except ValueError:
        pass
    else:
        raise AssertionError(changes)
bad = header.replace(b"fixture.dat", b"../other.dat")
try:
    read_verified_record(wfdb, **{**args, "header": bad, "sha256": digest(bad, data)})
except ValueError:
    pass
else:
    raise AssertionError("external data reference")
"""
        from waveform_adapters import _wfdb_command
        python = _wfdb_command("--probe")[0]
        subprocess.run([python, "-I", "-c", code, str(Path(__file__).parent / "adapters")],
                       check=True, capture_output=True, timeout=30)

    def test_missing_runtime_is_bound_unavailable_and_does_not_block_recovery(self):
        with patch.dict(os.environ, {"GAME_WFDB_PYTHON": "missing-wfdb-python"}):
            play = self.start()["playthrough_id"]
            self.order(play, "engineering_recorded_leads")
            result = self.action(play, "wait", {"duration_ms": 3000}, 1, "release")
            platform = result["projection"]["data"]["platform"]
            self.assertEqual(platform["orders"][0]["status"], "unavailable")
            self.assertEqual(platform["artifacts"], [])
            self.assertEqual(self.action(play, "wait", {"duration_ms": 1}, 2, "continue")["receipt"]["status"], "committed")

    def test_source_calibration_and_provenance_cannot_be_substituted(self):
        dispatch = WaveformDispatchers().for_configuration("waveform-adapters-1")
        state = dispatch.provider.propose_advance(dispatch.provider.initialize(dispatch.profile, 7), 10000)
        definition = dispatch.definition("engineering_generated_leads", "1")
        request, _, artifacts = dispatch.acquire(state, definition, "encounter", 1, "order")
        manifest = next(iter(artifacts.values()))[0]
        for field in ("provenance", "calibration", "order", "sampling"):
            bad = deepcopy(manifest)
            if field == "provenance":
                bad["provenance_id"] = "prov-other"
            elif field == "calibration":
                bad["channels"][0]["scale"] = 2
            elif field == "order":
                bad["channels"][0], bad["channels"][1] = bad["channels"][1], bad["channels"][0]
            else:
                bad["sampling"]["start_ms"] = 1
            bad["artifact_id"] = waveform_artifact_id(bad)
            with self.assertRaises(ValueError, msg=field):
                dispatch.provider.validate_artifacts(definition, request, {bad["artifact_id"]: bad})

    def test_atomic_write_retry_corruption_and_configuration_isolation(self):
        play = self.start()["playthrough_id"]
        legacy = self.start("waveform-1", "2")["playthrough_id"]
        self.assertEqual(self.order(legacy, "engineering_generated_leads")["receipt"]["status"], "unsupported_investigation")
        self.assertEqual(self.order(play, "engineering_waveform")["receipt"]["status"], "unsupported_investigation")
        self.order(play, "engineering_generated_leads")
        with closing(sqlite3.connect(backend.DB)) as con, con:
            con.execute("CREATE TRIGGER fail_update BEFORE UPDATE ON authority_state BEGIN SELECT RAISE(ABORT,'fault'); END")
        result = self.action(play, "wait", {"duration_ms": 12000}, 1, "release")
        self.assertEqual(result["receipt"]["status"], "storage_failed")
        with closing(sqlite3.connect(backend.DB)) as con, con:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM waveform_blobs").fetchone()[0], 0)
            con.execute("DROP TRIGGER fail_update")
        result = self.action(play, "wait", {"duration_ms": 12000}, 1, "release")
        self.assertEqual(result["receipt"]["status"], "committed")
        artifact = result["projection"]["data"]["platform"]["artifacts"][0]
        self.assertEqual(self.waveform(legacy, artifact["artifact_id"])["status"], "unavailable")
        stale = self.action(play, "wait", {"duration_ms": 1}, 1, "stale")
        self.assertEqual(stale["receipt"]["status"], "revision_conflict")
        with closing(sqlite3.connect(backend.DB)) as con, con:
            con.execute("UPDATE waveform_blobs SET payload=?", (struct.pack("<f", 0),))
        self.assertEqual(self.waveform(play, artifact["artifact_id"])["status"], "corrupt_artifact")
        denied = self.action(play, "submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"],
            "evidence_ids": [artifact["artifact_id"]]}, 2, "submit")
        self.assertEqual(denied["receipt"]["status"], "corrupt_artifact")


if __name__ == "__main__":
    unittest.main()
