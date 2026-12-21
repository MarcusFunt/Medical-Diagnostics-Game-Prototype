"""Native-aligned samples and read-only previews, including evidence boundaries."""
from contextlib import closing
import math
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch

from authority import SQLiteAuthority
from port import Actor, Command
from pulse_adapter import NativePulseRuntime
import pulse_cardio as cardio
import pulse_investigations as traces
from workers import StubWorker

INSTALL = os.environ.get("GAME_PULSE_INSTALL")


class FakeRuntime:
    def verify_available(self):
        return True

    def open(self, blob=None, source_ms=0, condition_id=None):
        from test_pulse_investigations import FakeSession
        return FakeSession(source_ms, condition_id)

    def open_condition(self, condition):
        from test_pulse_investigations import FakeSession
        return FakeSession(condition_id=condition)

    def read_trace(self, blob, source_ms, vitals, end_ms, end_vitals, trace_id):
        return [[100 + math.sin(i / 10), math.sin(i / 10), 72, 0] for i in range(200)]


class CardioTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "db.sqlite3"
        self.runtime = FakeRuntime()
        self.actor = Actor("learner", "learner")
        self.a = self.open()
        self.cmd("generate", "catalog", None, "generate_case", {"case_id": "Fixture-A", "mandatory_evidence": True})
        self.cmd("start", "case:Fixture-A", None, "start_playthrough", {"playthrough_id": "play", "pulse_condition": "copd"})

    def open(self):
        return SQLiteAuthority(self.db, worker=StubWorker(auto_prepare=True), physiology=self.runtime,
                               player_safe=True, demo_release=True)

    def cmd(self, ident, target, revision, kind, payload):
        return self.a.execute(self.actor, Command(ident, target, revision, kind, payload))

    def test_preview_is_revision_bound_authorized_and_not_evidence(self):
        with patch("pulse_cardio.read_trace", return_value=[[100, .1, 72, 0]] * 200):
            p = self.a.read_monitor_preview(self.actor, "play", 0)
            self.assertEqual(p.status, "available")
            self.assertEqual(p.artifact["manifest"]["shape"], [200, 4])
            self.assertNotIn("released_at_ms", p.artifact["manifest"])
            self.assertEqual(self.a.read_monitor_preview(Actor("other", "learner"), "play", 0).status, "forbidden")
            self.assertEqual(self.a.read_monitor_preview(self.actor, "play", True).status, "revision_conflict")
            self.assertEqual(self.a.project(self.actor, "play").revision, 0)
            bad = self.cmd("submit", "play", 0, "submit_diagnosis", {"leading_diagnosis": "DX-A",
                "differential": ["DX-A"], "evidence_ids": [p.artifact["manifest"]["artifact_id"]]})
            self.assertEqual(bad.status, "invalid_command")
        self.assertEqual(self.cmd("wait", "play", 0, "wait", {"duration_ms": 20}).status, "committed")
        self.assertEqual(self.a.read_monitor_preview(self.actor, "play", 0).status, "revision_conflict")

    def test_released_synchronized_trace_survives_reload_and_is_citable(self):
        self.assertEqual(self.cmd("order", "play", 0, "order_pulse_trace",
            {"order_id": "cardio", "trace_id": cardio.TRACE_ID}).status, "committed")
        self.assertEqual(self.cmd("wait", "play", 1, "wait", {"duration_ms": 5000}).status, "committed")
        self.a = self.open()
        order = self.a.project(self.actor, "play").data["pulse_investigations"]["orders"][0]
        m = order["artifact"]
        self.assertEqual(m["channels"], cardio.CHANNELS)
        self.assertEqual(m["shape"], [200, 4])
        self.assertEqual(self.a.read_waveform(self.actor, "play", m["artifact_id"]).status, "available")
        self.assertEqual(self.cmd("submit", "play", 2, "submit_diagnosis", {"leading_diagnosis": "DX-A",
            "differential": ["DX-A"], "evidence_ids": [m["artifact_id"]]}).status, "committed")

    def test_signal_bounds(self):
        self.assertEqual(cardio.checked_sample([100., -.3, 70., 0.]), [100., -.3, 70., 0.])
        for row in ([100., float("nan"), 70., 0.], [100., .1, 70., .5], [100., .1, 70., 99.]):
            with self.assertRaises(traces.PulseSignalUnavailable):
                cardio.checked_sample(row)

    @unittest.skipUnless(INSTALL, "set GAME_PULSE_INSTALL for native verification")
    def test_native_shared_clock_and_restore(self):
        runtime = NativePulseRuntime(INSTALL)
        session = runtime.open_condition("systolic-dysfunction")
        blob, values = session.snapshot(), list(session.values)
        session.advance(4000)
        rows = runtime.read_trace(blob, 0, values, 4000, session.values, cardio.TRACE_ID)
        self.assertEqual(len(rows), 200)
        self.assertTrue(all(len(row) == 4 for row in rows))
        self.assertGreater(max(r[0] for r in rows) - min(r[0] for r in rows), 1)
        self.assertGreater(max(r[1] for r in rows) - min(r[1] for r in rows), .01)
        self.assertTrue(all(r[3].is_integer() for r in rows))
        self.runtime = runtime
        self.a = self.open()
        started = self.cmd("native-start", "case:Fixture-A", None, "start_playthrough",
                           {"playthrough_id": "native-play", "pulse_condition": "systolic-dysfunction"})
        self.assertEqual(started.status, "committed")
        preview = self.a.read_monitor_preview(self.actor, "native-play", 0)
        self.assertEqual(preview.status, "available")
        self.assertEqual(preview.artifact["manifest"]["shape"], [200, 4])


if __name__ == "__main__":
    unittest.main()
