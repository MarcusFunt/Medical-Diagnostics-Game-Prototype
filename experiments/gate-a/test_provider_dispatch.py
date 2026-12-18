"""Public Gate A provider workflow, storage and recovery tests."""
import json
import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
import tempfile
import unittest
from pathlib import Path

from authority import SQLiteAuthority
from fixture import make_fixture
from port import Actor, Command
from provider_dispatch import EngineeringDispatcher
from waveform_store import decode_waveform


class ProviderDispatchTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "authority.sqlite"
        self.dispatch = EngineeringDispatcher()
        self.factory = lambda path, **kw: SQLiteAuthority(path, provider_dispatch=self.dispatch, **kw)
        self.rig = make_fixture(self.db, authority_factory=self.factory)
        self.a = self.rig.authority
        self.user = self.rig.learner
        self.pid = self.rig.playthrough_id
        self.seq = 0

    def send(self, kind, payload, actor=None, command_id=None, revision=None):
        self.seq += 1
        if revision is None:
            revision = self.a.project(self.user, self.pid).revision
        return self.a.execute(actor or self.user, Command(command_id or f"p-{self.seq}", self.pid, revision, kind, payload))

    def order(self, order_id="wave-1", investigation="engineering_waveform"):
        return self.send("order_platform_investigation", {"order_id": order_id, "investigation_id": investigation, "version": "1"})

    def wait(self, ms):
        return self.send("wait", {"duration_ms": ms})

    def projection(self):
        return self.a.project_platform(self.user, self.pid)

    def test_acquire_validate_release_and_replay(self):
        self.assertEqual(self.order().status, "committed")
        self.assertEqual(self.wait(1000).status, "committed")
        p = self.projection()
        self.assertEqual(p["artifacts"], [])
        self.assertEqual(p["orders"][0]["status"], "processing")
        self.assertEqual(self.wait(2000).status, "committed")
        p = self.projection()
        self.assertEqual(p["orders"][0]["status"], "released")
        artifact = p["artifacts"][0]
        self.assertEqual(artifact["format"], "f32le")
        self.assertEqual(artifact["shape"], [100, 2])
        self.assertEqual(artifact["sampling"]["sample_rate_hz"], 100)
        access = self.a.read_waveform(self.user, self.pid, artifact["artifact_id"])
        self.assertEqual(access.status, "available")
        rows = decode_waveform(access.artifact["manifest"], access.artifact["data"])
        self.assertEqual(len(rows), 100)
        self.assertEqual(len(rows[0]), 2)
        self.a = self.factory(self.db)
        self.assertEqual(self.projection(), p)
        self.assertEqual(self.a.read_waveform(self.user, self.pid, artifact["artifact_id"]).artifact["data"], access.artifact["data"])
        self.assertEqual(self.a.read_waveform(Actor("other"), self.pid, artifact["artifact_id"]).status, "forbidden")

    def test_duplicate_stale_and_identical_time_orders_have_distinct_ids(self):
        payload = {"order_id": "one", "investigation_id": "engineering_waveform", "version": "1"}
        rev = self.a.project(self.user, self.pid).revision
        first = self.send("order_platform_investigation", payload, command_id="same", revision=rev)
        again = self.send("order_platform_investigation", payload, command_id="same", revision=rev)
        self.assertEqual(first.status, "committed")
        self.assertTrue(again.replayed)
        self.assertEqual(self.send("order_platform_investigation", {**payload, "order_id": "changed"}, command_id="same", revision=rev).status, "idempotency_conflict")
        self.assertEqual(self.send("order_platform_investigation", {**payload, "order_id": "two"}, revision=rev).status, "revision_conflict")
        self.assertEqual(self.order("two").status, "committed")
        self.assertEqual(self.wait(3000).status, "committed")
        ids = [a["artifact_id"] for a in self.projection()["artifacts"]]
        self.assertEqual(len(ids), 2)
        self.assertEqual(len(set(ids)), 2)

    def test_interrupted_transaction_rolls_back_blob_and_state(self):
        self.order()
        before = self.projection()
        with closing(sqlite3.connect(self.db)) as c, c:
            c.execute("CREATE TRIGGER fail_update BEFORE UPDATE ON authority_state BEGIN SELECT RAISE(ABORT,'fault'); END")
        self.assertEqual(self.wait(3000).status, "storage_failed")
        self.assertEqual(self.projection(), before)
        with closing(sqlite3.connect(self.db)) as c, c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM waveform_blobs").fetchone()[0], 0)
            c.execute("DROP TRIGGER fail_update")
        self.a = self.factory(self.db)
        self.assertEqual(self.wait(3000).status, "committed")
        self.assertEqual(len(self.projection()["artifacts"]), 1)

    def test_corrupted_checkpoint_and_blob_fail_closed(self):
        self.order()
        self.wait(3000)
        artifact = self.projection()["artifacts"][0]
        with closing(sqlite3.connect(self.db)) as c, c:
            c.execute("UPDATE waveform_blobs SET payload=?", (b"bad",))
        self.assertEqual(self.a.read_waveform(self.user, self.pid, artifact["artifact_id"]).status, "corrupt_artifact")
        with closing(sqlite3.connect(self.db)) as c, c:
            state = json.loads(c.execute("SELECT payload FROM authority_state").fetchone()[0])
            state["plays"][self.pid]["platform"]["checkpoints"]["engineering-wave"]["descriptor"]["provider_version"] = "wrong"
            c.execute("UPDATE authority_state SET payload=?", (json.dumps(state),))
        self.a = self.factory(self.db)
        self.assertEqual(self.wait(1).status, "restore_blocked")

    def test_point_provider_and_private_release_boundary(self):
        self.assertEqual(self.order("point-1", "engineering_snapshot").status, "committed")
        self.wait(3000)
        p = self.projection()
        self.assertEqual(len(p["observations"]), 1)
        self.assertEqual(p["observations"][0]["value"], 1)
        self.assertEqual(p["observations"][0]["released_at_ms"], 3000)
        self.assertEqual(p["artifacts"], [])

    def test_unavailable_provider_result_terminates_order_and_recovers(self):
        original = self.dispatch.provider.acquire_bundle
        def unavailable(*args):
            result, _ = original(*args)
            return {**result, "status": "unavailable", "observations": [], "artifact_ids": []}, {}
        self.dispatch.provider.acquire_bundle = unavailable
        self.assertEqual(self.order().status, "committed")
        self.assertEqual(self.wait(3000).status, "committed")
        self.assertEqual(self.projection()["orders"][0]["status"], "failed")
        self.assertEqual(self.projection()["artifacts"], [])
        self.a = self.factory(self.db)
        self.assertEqual(self.wait(1).status, "committed")
        self.assertEqual(self.projection()["orders"][0]["status"], "failed")

    def test_zero_delay_investigation_processes_at_order_time(self):
        definition = self.dispatch.registry.investigations[("engineering_snapshot", "1")]
        definition.update(collection_delay_ms=0, processing_delay_ms=0, release_delay_ms=0)
        self.assertEqual(self.order("immediate", "engineering_snapshot").status, "committed")
        projection = self.projection()
        self.assertEqual(projection["orders"][0]["status"], "released")
        self.assertEqual(projection["observations"][0]["released_at_ms"], 0)

    def test_process_crash_after_blob_write_recovers_atomically(self):
        self.order()
        before = self.projection()
        root = Path(__file__).resolve().parents[2]
        script = """
import os, sys
sys.path[:0] = [sys.argv[1], sys.argv[1] + '/experiments/gate-a']
from authority import SQLiteAuthority
from provider_dispatch import EngineeringDispatcher
from port import Actor, Command
class CrashAuthority(SQLiteAuthority):
    @staticmethod
    def _save_state(connection, state):
        os._exit(73)
a = CrashAuthority(sys.argv[2], provider_dispatch=EngineeringDispatcher())
a.execute(Actor('learner-1'), Command('crash-wait', 'play-1', int(sys.argv[3]), 'wait', {'duration_ms': 3000}))
"""
        revision = self.a.project(self.user, self.pid).revision
        child = subprocess.run([sys.executable, "-B", "-c", script, str(root), str(self.db), str(revision)],
                               capture_output=True, text=True, timeout=30)
        self.assertEqual(child.returncode, 73, child.stderr)
        self.a = self.factory(self.db)
        self.assertEqual(self.projection(), before)
        with closing(sqlite3.connect(self.db)) as c, c:
            self.assertEqual(c.execute("SELECT COUNT(*) FROM waveform_blobs").fetchone()[0], 0)
        command = Command("crash-wait", self.pid, revision, "wait", {"duration_ms": 3000})
        self.assertEqual(self.a.execute(self.user, command).status, "committed")
        self.assertTrue(self.a.execute(self.user, command).replayed)

    def test_manual_release_and_corruption_before_release(self):
        self.order("manual", "engineering_manual_waveform")
        self.wait(3000)
        self.assertEqual(self.projection()["artifacts"], [])
        self.assertEqual(self.send("release_platform_result", {"order_id":"manual"}).status, "forbidden")
        self.assertEqual(self.send("release_platform_result", {"order_id":"manual"}, actor=self.rig.release_actor).status, "committed")
        self.assertEqual(len(self.projection()["artifacts"]), 1)

        self.order("next")
        self.wait(1000)
        with closing(sqlite3.connect(self.db)) as c, c:
            c.execute("UPDATE waveform_blobs SET payload=?", (b"corrupt",))
        before = self.a.project(self.user, self.pid)
        self.assertEqual(self.wait(2000).status, "corrupt_artifact")
        self.assertEqual(self.a.project(self.user, self.pid), before)

    def test_checkpoint_version_rejected_even_with_recomputed_continuation(self):
        self.order()
        with closing(sqlite3.connect(self.db)) as c, c:
            state = json.loads(c.execute("SELECT payload FROM authority_state").fetchone()[0])
            play = state["plays"][self.pid]
            play["platform"]["checkpoints"]["engineering-wave"]["descriptor"]["provider_version"] = "2"
            self.a._update_continuation(play)
            c.execute("UPDATE authority_state SET payload=?", (json.dumps(state),))
        self.a = self.factory(self.db)
        self.assertEqual(self.wait(1).status, "restore_blocked")

    def test_changed_waveform_calibration_blocks_recovery(self):
        self.order()
        self.wait(1000)
        with closing(sqlite3.connect(self.db)) as c, c:
            state = json.loads(c.execute("SELECT payload FROM authority_state").fetchone()[0])
            play = state["plays"][self.pid]
            manifest = next(iter(play["platform"]["orders"]["wave-1"]["manifests"].values()))
            manifest["channels"][0]["scale"] = 2
            self.a._update_continuation(play)
            c.execute("UPDATE authority_state SET payload=?", (json.dumps(state),))
        self.a = self.factory(self.db)
        self.assertEqual(self.wait(2000).status, "restore_blocked")

    def test_missing_runtime_and_wrong_provider_result_fail_closed(self):
        self.order()
        self.a = SQLiteAuthority(self.db)
        self.assertEqual(self.wait(1000).status, "restore_blocked")
        self.a = self.factory(self.db)
        original = self.dispatch.provider.acquire_bundle
        def wrong(*args):
            result, artifacts = original(*args)
            result["encounter_id"] = "other"
            return result, artifacts
        self.dispatch.provider.acquire_bundle = wrong
        before = self.projection()
        self.assertEqual(self.wait(1000).status, "invalid_command")
        self.assertEqual(self.projection(), before)

    def test_concurrent_duplicate_command_is_committed_once(self):
        revision = self.a.project(self.user, self.pid).revision
        command = Command("race", self.pid, revision, "order_platform_investigation",
                          {"order_id":"race", "investigation_id":"engineering_waveform", "version":"1"})
        def execute(_):
            return self.factory(self.db).execute(self.user, command)
        with ThreadPoolExecutor(max_workers=2) as pool:
            receipts = list(pool.map(execute, range(2)))
        self.assertEqual([r.status for r in receipts], ["committed", "committed"])
        self.assertEqual(sum(r.replayed for r in receipts), 1)
        self.assertEqual(len(self.projection()["orders"]), 1)

    def test_wrong_actor_unknown_investigation_and_duplicate_order(self):
        self.assertEqual(self.send("order_platform_investigation", {"order_id":"x", "investigation_id":"engineering_waveform", "version":"1"}, actor=Actor("other")).status, "forbidden")
        self.assertEqual(self.order("x", "not-registered").status, "unsupported_investigation")
        self.assertEqual(self.order("x").status, "committed")
        self.assertEqual(self.order("x").status, "order_exists")


if __name__ == "__main__":
    unittest.main()
