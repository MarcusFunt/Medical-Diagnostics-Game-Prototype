import json
import math
import os
from pathlib import Path
import sqlite3
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch

from authority import SQLiteAuthority, _canonical_json
from port import Actor, Command
from pulse_adapter import NativePulseRuntime, PhysiologyError
import pulse_laboratory as lab

ACTOR = Actor("local-learner")
OTHER = Actor("other")
INSTALL = os.environ.get("GAME_PULSE_INSTALL")


class FakeSession:
    def __init__(self, source=0):
        self.source_ms = source
        self.values = [72, 120, 78, 14]
        self.samples = {}
    def advance(self, target, event=None):
        self.source_ms = target // 20 * 20
    def snapshot(self):
        return str(self.source_ms).encode()


class FakeRuntime:
    def verify_available(self):
        return True
    def open(self, blob=None, source_ms=0):
        return FakeSession(source_ms)


class LaboratoryUnits(unittest.TestCase):
    def test_missing_native_measurements_do_not_invalidate_other_values(self):
        class NativeFloat(float):
            pass
        row = [NativeFloat(0), 72, 120, 78, 14, 7.4, None, 5e6, float("nan"), 14, 95, 1.5, 14966.6]
        result = lab.decode_row(row, 0, [72, 120, 78, 14])
        self.assertEqual(result[1]["status"], "unavailable")
        self.assertEqual(result[3]["status"], "unavailable")
        self.assertEqual(result[-1]["status"], "available")
        with self.assertRaises(PhysiologyError):
            lab.decode_row(row, 20, [72, 120, 78, 14])

    def test_invalid_checkpoint_rejected_before_native_access(self):
        for blob, time, vitals in ((b"", 0, [72, 120, 78, 14]), (b"x", 1, [72, 120, 78, 14]),
                                   (b"x", 0, [72, 120, float("nan"), 14])):
            with self.assertRaises(PhysiologyError):
                lab.read_native(object(), blob, time, vitals)

    def test_explicit_units_and_missing_values(self):
        values = [7.4, .46, 5_000_000, 7000, 14, 95, 1.5, 14966.6]
        results = lab.convert(values)
        self.assertEqual([r["unit"] for r in results], ["1", "%", "1/uL", "1/uL", "mg/dL", "mg/dL", "mg/dL", "g/dL"])
        self.assertAlmostEqual(results[1]["value"], 46)
        self.assertAlmostEqual(results[-1]["value"], 14.9666)
        results = lab.convert([math.nan, math.inf, -1, True, 501, None, "1.5", 41000])
        self.assertTrue(all(r["value"] is None and r["status"] == "unavailable" for r in results))
        with self.assertRaises(PhysiologyError):
            lab.convert([1])


class LaboratoryFlow:
    def setup_flow(self, runtime):
        self.runtime = runtime
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "player.sqlite3"
        self.a = self.open()
        self.assertEqual(self.a.execute(ACTOR, Command("gen", "catalog", None, "generate_case",
            {"case_id": "Fixture-A", "mandatory_evidence": True})).status, "committed")
        self.assertEqual(self.a.execute(ACTOR, Command("start", "case:Fixture-A", None, "start_playthrough",
            {"playthrough_id": "p"})).status, "committed")
    def open(self):
        return SQLiteAuthority(self.path, physiology=self.runtime, player_safe=True, demo_release=True)
    def projection(self):
        return self.a.project(ACTOR, "p")
    def command(self, kind, payload, cid, revision=None):
        rev = self.projection().revision if revision is None else revision
        return self.a.execute(ACTOR, Command(cid, "p", rev, kind, payload))
    def order(self):
        return self.command("order_pulse_laboratory", {"order_id": "lab-1", "panel_id": lab.PANEL}, "order")
    def wait(self, ms, cid):
        return self.command("wait", {"duration_ms": ms}, cid)
    def test_timing_authorization_replay_and_evidence(self):
        self.assertEqual(self.a.project(OTHER, "p").status, "forbidden")
        self.assertEqual(self.a.execute(OTHER, Command("bad", "p", 0, "order_pulse_laboratory",
            {"order_id": "lab-1", "panel_id": lab.PANEL})).status, "forbidden")
        self.assertEqual(self.order().status, "committed")
        self.assertEqual(self.wait(1000, "capture").status, "committed")
        order = self.projection().data["laboratory"]["orders"][0]
        self.assertEqual(order["status"], "processing")
        self.assertNotIn("observations", order)
        self.assertNotIn("sha256", order)
        self.a = self.open()
        self.assertEqual(self.wait(1000, "process").status, "committed")
        revision = self.projection().revision
        self.assertEqual(self.wait(1000, "release").status, "committed")
        released = self.projection().data["laboratory"]["orders"][0]
        self.assertEqual(released["status"], "released")
        self.assertEqual(released["source_time_ms"], 1000)
        self.assertEqual(len(released["observations"]), len(lab.MEASUREMENTS))
        self.assertTrue(self.command("wait", {"duration_ms": 1000}, "release", revision).replayed)
        self.a = self.open()
        self.assertEqual(self.projection().data["laboratory"]["orders"][0], released)
        result = self.command("submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"]}, "submit")
        self.assertEqual(result.status, "committed")
        with closing(sqlite3.connect(self.path)) as db:
            play = json.loads(db.execute("SELECT payload FROM authority_state").fetchone()[0])["plays"]["p"]
        self.assertEqual(play["submission"]["laboratory_evidence"][0]["sha256"], released["sha256"])
    def test_cancel_and_corrupt_recovery(self):
        self.assertEqual(self.order().status, "committed")
        self.assertEqual(self.wait(1000, "capture").status, "committed")
        with closing(sqlite3.connect(self.path, isolation_level=None)) as db:
            state = json.loads(db.execute("SELECT payload FROM authority_state").fetchone()[0])
            play = state["plays"]["p"]
            play["laboratory"]["orders"]["lab-1"]["sample"]["body"]["observations"][0]["unit"] = "wrong"
            self.a._update_continuation(play)
            db.execute("UPDATE authority_state SET payload=?", (_canonical_json(state),))
        self.assertEqual(self.projection().status, "restore_blocked")
        self.assertEqual(self.wait(1000, "bad").status, "restore_blocked")
    def test_submission_closes_unreleased_panel(self):
        self.order()
        self.wait(1000, "capture")
        self.assertEqual(self.command("submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"]},
                                      "submit").status, "committed")
        order = self.projection().data["laboratory"]["orders"][0]
        self.assertEqual(order["status"], "cancelled")
        self.assertNotIn("observations", order)


class FakeLaboratoryFlow(LaboratoryFlow, unittest.TestCase):
    def setUp(self):
        patcher = patch("pulse_laboratory.read_native", return_value=lab.convert([7.4, .46, 5e6, 7000, 14, 95, 1.5, 14966.6]))
        patcher.start()
        self.addCleanup(patcher.stop)
        self.setup_flow(FakeRuntime())


@unittest.skipUnless(INSTALL, "set GAME_PULSE_INSTALL for pinned native laboratory tests")
class NativeLaboratoryFlow(LaboratoryFlow, unittest.TestCase):
    def setUp(self):
        self.setup_flow(NativePulseRuntime(INSTALL))
    def test_native_units_at_initial_and_restored_boundary(self):
        session = self.runtime.open()
        values = lab.read_native(self.runtime, session.snapshot(), 0, session.values)
        by_code = {row["code"]: row for row in values}
        self.assertTrue(all(row["status"] == "available" for row in values), values)
        self.assertAlmostEqual(by_code["blood-ph"]["value"], 7.4080763, places=5)
        self.assertAlmostEqual(by_code["hematocrit"]["value"], 46.44807, places=4)
        self.assertAlmostEqual(by_code["red-blood-cells"]["value"], 5160896.6, delta=2)
        self.assertAlmostEqual(by_code["white-blood-cells"]["value"], 7000, places=4)
        self.assertAlmostEqual(by_code["urea-nitrogen"]["value"], 13.677229, places=5)
        self.assertAlmostEqual(by_code["glucose"]["value"], 94.414513, places=5)
        self.assertAlmostEqual(by_code["creatinine"]["value"], 1.5799111, places=6)
        self.assertAlmostEqual(by_code["hemoglobin"]["value"], 14.9666, places=4)
        session.advance(1000)
        again = lab.read_native(self.runtime, session.snapshot(), 1000, session.values)
        self.assertTrue(all(row["status"] == "available" for row in again), again)
        self.assertAlmostEqual(again[0]["value"], 7.4077135, places=5)
        self.assertAlmostEqual(again[5]["value"], 94.561373, places=5)
        with self.assertRaises(PhysiologyError):
            lab.read_native(self.runtime, session.snapshot(), 0, session.values)


if __name__ == "__main__":
    unittest.main()
