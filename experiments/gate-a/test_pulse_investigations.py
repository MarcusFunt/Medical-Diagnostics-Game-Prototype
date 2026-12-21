"""Gate A lifecycle tests, plus opt-in checks against the pinned native build."""
from contextlib import closing
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import struct
import tempfile
import unittest
from unittest.mock import patch

from authority import SQLiteAuthority, _canonical_json
from port import Actor, Command
from pulse_adapter import NativePulseRuntime, PhysiologyError
import pulse_conditions
import pulse_investigations as traces
import pulse_laboratory as lab
from workers import StubWorker

ACTOR = Actor("local-learner", "learner")
OTHER = Actor("other", "learner")
INSTALL = os.environ.get("GAME_PULSE_INSTALL")


class FakeSession:
    def __init__(self, source=0, condition_id=None):
        self.source_ms = source
        self.condition_id = condition_id
        self.values = [72, 120, 78, 14]
        self.samples = {}

    def advance(self, target, event=None):
        self.source_ms = target // 20 * 20

    def snapshot(self):
        return str(self.source_ms).encode()


class FakeRuntime:
    def verify_available(self):
        return True

    def open(self, blob=None, source_ms=0, condition_id=None):
        return FakeSession(source_ms, condition_id)

    def open_condition(self, condition_id):
        return FakeSession(condition_id=condition_id)

    def read_trace(self, blob, source_ms, vitals, end_ms, end_vitals, trace_id):
        assert blob == str(source_ms).encode() and end_ms == source_ms + 4000
        return [[100 + 20 * math.sin(i / 10)] for i in range(200)]


class TraceFlow:
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = Path(self.tmp.name) / "authority.sqlite3"
        self.runtime = self.make_runtime()
        self.a = self.open()
        self.assertEqual(self.a.execute(ACTOR, Command("gen", "catalog", None, "generate_case",
            {"case_id": "Fixture-A", "mandatory_evidence": True})).status, "committed")
        self.assertEqual(self.a.execute(ACTOR, Command("start", "case:Fixture-A", None, "start_playthrough",
            {"playthrough_id": "p", "pulse_condition": "copd"})).status, "committed")

    def open(self):
        return SQLiteAuthority(self.db, worker=StubWorker(auto_prepare=True), physiology=self.runtime,
                               player_safe=True, demo_release=True)

    def projection(self):
        return self.a.project(ACTOR, "p")

    def cmd(self, kind, payload, cid, revision=None):
        return self.a.execute(ACTOR, Command(cid, "p", self.projection().revision if revision is None else revision,
                                             kind, payload))

    def order(self, trace_id="pulse-arterial-pressure-v1", order_id="trace-1"):
        return self.cmd("order_pulse_trace", {"order_id": order_id, "trace_id": trace_id}, order_id)

    def wait(self, ms, cid, revision=None):
        return self.cmd("wait", {"duration_ms": ms}, cid, revision)

    def state(self):
        return self.projection().data["pulse_investigations"]

    def test_release_replay_evidence_and_reload(self):
        self.assertEqual(self.state()["condition"]["id"], "copd")
        self.assertEqual(self.a.execute(OTHER, Command("bad", "p", 0, "order_pulse_trace",
            {"order_id": "trace-1", "trace_id": "pulse-arterial-pressure-v1"})).status, "forbidden")
        self.assertEqual(self.order().status, "committed")
        self.assertEqual(self.order("pulse-capnography-v1", "trace-2").status, "committed")
        self.assertEqual(self.order(traces.DOPPLER_TRACE, "trace-3").status, "committed")
        self.assertEqual(self.wait(4000, "capture").status, "committed")
        for order in self.state()["orders"]:
            self.assertEqual(order["status"], "processing")
            self.assertNotIn("artifact", order)
        self.a = self.open()
        revision = self.projection().revision
        self.assertEqual(self.wait(1000, "release", revision).status, "committed")
        released = self.state()["orders"]
        self.assertTrue(all(o["status"] == "released" for o in released))
        ids = [o["artifact"]["artifact_id"] for o in released]
        for order in released:
            artifact = order["artifact"]
            access = self.a.read_waveform(ACTOR, "p", artifact["artifact_id"])
            self.assertEqual(access.status, "available")
            self.assertEqual(len(access.artifact["data"]), 800)
            self.assertEqual(hashlib.sha256(access.artifact["data"]).hexdigest(), artifact["sha256"])
            samples = struct.unpack("<200f", access.artifact["data"])
            self.assertGreater(max(samples) - min(samples), 0.01)
            self.assertEqual(artifact["sampling"]["sample_rate_hz"], 50)
            self.assertEqual(self.a.read_waveform(OTHER, "p", artifact["artifact_id"]).status, "forbidden")
        self.assertTrue(self.wait(1000, "release", revision).replayed)
        self.assertEqual(self.cmd("open_platform_artifact", {"artifact_id": ids[0]}, "view").status, "committed")
        submit = {"leading_diagnosis": "DX-A", "differential": ["DX-A"], "evidence_ids": ids}
        self.assertEqual(self.cmd("submit_diagnosis", submit, "submit").status, "committed")
        self.a = self.open()
        with closing(sqlite3.connect(self.db)) as db:
            play = json.loads(db.execute("SELECT payload FROM authority_state").fetchone()[0])["plays"]["p"]
        self.assertEqual([e["artifact_id"] for e in play["submission"]["pulse_evidence"]], ids)
        self.assertEqual(play["submission"]["cited_artifact_ids"], ids)
        self.assertEqual(self.state()["orders"], released)

    def test_cancellation_rejection_and_corrupt_origin(self):
        self.assertEqual(self.order("unknown").status, "unsupported_investigation")
        self.assertEqual(self.order().status, "committed")
        self.assertEqual(self.cmd("submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"],
            "evidence_ids": ["wav-unknown"]}, "bad-submit").status, "invalid_command")
        with closing(sqlite3.connect(self.db, isolation_level=None)) as db:
            db.execute("UPDATE pulse_trace_origins SET snapshot=?", (b"corrupt",))
        self.assertEqual(self.wait(5000, "blocked").status, "restore_blocked")
        self.assertEqual(self.projection().data["continuation_status"], "restore_blocked")

    def test_failed_release_rolls_back_and_retries(self):
        self.order()
        before = self.projection()
        with closing(sqlite3.connect(self.db, isolation_level=None)) as db:
            db.execute("CREATE TRIGGER reject_receipt BEFORE INSERT ON command_receipts BEGIN SELECT RAISE(ABORT,'fault'); END")
        self.assertEqual(self.wait(5000, "retry").status, "storage_failed")
        self.assertEqual(self.projection().revision, before.revision)
        self.assertEqual(self.state()["orders"][0]["status"], "ordered")
        with closing(sqlite3.connect(self.db, isolation_level=None)) as db:
            db.execute("DROP TRIGGER reject_receipt")
        self.assertEqual(self.wait(5000, "retry").status, "committed")
        self.assertEqual(self.state()["orders"][0]["status"], "released")

    def test_submission_cancels_pending(self):
        self.order()
        self.wait(4000, "capture")
        self.assertEqual(self.cmd("submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"]},
                                  "submit").status, "committed")
        self.assertEqual(self.state()["orders"][0]["status"], "cancelled")
        self.assertNotIn("artifact", self.state()["orders"][0])

    def test_partitioned_capture_replays_from_order_checkpoint(self):
        self.assertEqual(self.wait(19, "offset").status, "committed")
        self.assertEqual(self.order("pulse-capnography-v1").status, "committed")
        self.assertEqual(self.wait(1001, "partial").status, "committed")
        self.a = self.open()
        self.assertEqual(self.wait(3999, "complete").status, "committed")
        self.assertEqual(self.state()["orders"][0]["status"], "released")


class FakeTraceFlow(TraceFlow, unittest.TestCase):
    def make_runtime(self):
        return FakeRuntime()

    def test_missing_native_signal_is_unavailable(self):
        self.order()
        with patch.object(self.runtime, "read_trace", side_effect=traces.PulseSignalUnavailable):
            self.assertEqual(self.wait(5000, "missing").status, "committed")
        self.assertEqual(self.state()["orders"][0]["status"], "unavailable")
        self.assertNotIn("artifact", self.state()["orders"][0])


@unittest.skipUnless(INSTALL, "set GAME_PULSE_INSTALL for pinned native trace tests")
class NativeTraceFlow(TraceFlow, unittest.TestCase):
    def make_runtime(self):
        return NativePulseRuntime(INSTALL)

    def test_doppler_estimate_matches_native_outflow(self):
        from pulse.cdm.engine import SEDataRequest as R, SEDataRequestManager as M
        from pulse.cdm.scalars import VolumePerTimeUnit as V
        session = self.runtime.open_condition("copd")
        blob, initial_values = session.snapshot(), list(session.values)
        session.advance(4000)
        samples = self.runtime.read_trace(blob, 0, initial_values, 4000, session.values, traces.DOPPLER_TRACE)
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as td:
            path = Path(td) / "state.bin"
            path.write_bytes(blob)
            engine = self.runtime.engine_cls()
            engine.log_to_console(False)
            engine.set_log_filename(str(Path(td) / "native.log"))
            request = R.create_liquid_compartment_request("LeftHeart", "Outflow", V.mL_Per_s)
            self.assertTrue(engine.serialize_from_file(str(path), M([request])))
            for sample in samples[:10]:
                native_flow = float(engine.pull_data()[1])
                self.assertAlmostEqual(sample[0], native_flow / 3.0, places=7)
                self.assertTrue(engine.advance_time())
            del engine
        self.assertGreater(max(row[0] for row in samples) - min(row[0] for row in samples), 1)

    def test_each_condition_and_hemodynamics(self):
        gases = {}
        for spec in pulse_conditions.catalog():
            condition = spec["id"]
            session = self.runtime.open_condition(condition)
            self.assertEqual(session.condition_id, condition)
            self.assertEqual(session.source_ms, 0)
            self.assertTrue(all(math.isfinite(v) for v in session.values))
            session.advance(30000)
            blob = session.snapshot()
            self.assertGreater(len(blob), 1000)
            gas = lab.read_native(self.runtime, blob, session.source_ms, session.values, "pulse-gas-v1")
            gases[condition] = next(row["value"] for row in gas if row["code"] == "arterial-oxygen-pressure")
            self.assertIsNotNone(gases[condition])
            initial_values = list(session.values)
            session.advance(34000)
            for trace_id in traces.SPECS:
                samples = self.runtime.read_trace(blob, 30000, initial_values, 34000, session.values, trace_id)
                self.assertEqual(len(samples), 200)
                self.assertTrue(all(math.isfinite(row[0]) and row[0] >= 0 for row in samples))
        self.assertNotAlmostEqual(gases["pneumonia"], gases["ards"], places=2)
        self.assertEqual(self.cmd("order_pulse_laboratory", {"order_id": "hemo", "panel_id": "pulse-hemodynamics-v1"},
                                  "hemo").status, "committed")
        self.assertEqual(self.wait(3000, "hemo-release").status, "committed")
        observations = self.projection().data["laboratory"]["orders"][0]["observations"]
        self.assertTrue(any(o["code"] == "mean-arterial-pressure" and o["status"] == "available" for o in observations))


class ConditionDescriptors(unittest.TestCase):
    def test_trace_calibration_and_missing_values(self):
        self.assertEqual(traces.trace_value(traces.DOPPLER_TRACE, 300), 100)
        self.assertEqual(traces.trace_value("pulse-capnography-v1", 42), 42)
        for value in (float("nan"), float("inf"), -1, 3001):
            with self.assertRaises(traces.PulseSignalUnavailable):
                traces.trace_value(traces.DOPPLER_TRACE, value)
        with self.assertRaises(ValueError):
            traces.trace_value("unknown", 1)

    def test_catalog_and_state_integrity(self):
        profiles, states = pulse_conditions.descriptors()
        self.assertEqual(set(profiles), {"copd", "pneumonia", "ards", "anemia", "systolic-dysfunction", "dehydration", "fibrosis", "renal-stenosis"})
        with self.assertRaises(ValueError):
            pulse_conditions.descriptor("../../outside")
        for key in states:
            path = pulse_conditions.ROOT / "states" / (key + ".bin")
            if path.exists():
                self.assertEqual(hashlib.sha256(pulse_conditions.load_state(key)).hexdigest(), states[key]["sha256"])
