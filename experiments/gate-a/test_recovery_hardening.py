"""Regression tests for durable continuation and provider failure recovery."""
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from authority import FIXTURE_VERSIONS, SQLiteAuthority, _sha256
from fixture import make_fixture
from port import Command
from provider_dispatch import EngineeringDispatcher
from workers import StubWorker


def legacy_basis(play):
    basis = {
        "schema_version": 1,
        "case_version_id": play["case_version_id"],
        **FIXTURE_VERSIONS,
        "last_committed_ms": play["elapsed_ms"],
        "current_state": dict(play["state"]),
        "orders": {k: dict(v) for k, v in play["orders"].items()},
        "acquisitions": {k: dict(v) for k, v in play["acquisitions"].items()},
        "pending_schedule": list(play["schedule"]),
        "next_schedule_ordinal": play["next_schedule_ordinal"],
        "next_event_sequence": play["next_event_sequence"],
        "event_history_sha256": _sha256(play["events"]),
        "private_case_sha256": _sha256(play["_private_case"]),
        "random_stream_state": {"fixture": "Fixture-A:stable-v1"},
    }
    for key in ("physiology", "platform"):
        if key in play:
            basis[key] = dict(play[key])
    return {**basis, "integrity_sha256": _sha256(basis)}


class RecoveryHardeningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "authority.sqlite"
        self.rig = make_fixture(self.db, worker=StubWorker(auto_prepare=True))

    def state(self):
        with closing(sqlite3.connect(self.db)) as db:
            return json.loads(db.execute("SELECT payload FROM authority_state").fetchone()[0])

    def change(self, fn):
        with closing(sqlite3.connect(self.db)) as db, db:
            state = json.loads(db.execute("SELECT payload FROM authority_state").fetchone()[0])
            fn(state["plays"][self.rig.playthrough_id])
            db.execute("UPDATE authority_state SET payload=?", (json.dumps(state),))

    def send(self, kind, payload, revision, command_id="next"):
        return self.rig.authority.execute(
            self.rig.learner, Command(command_id, self.rig.playthrough_id, revision, kind, payload))

    def make_legacy(self):
        self.change(lambda play: play.__setitem__("continuation", legacy_basis(play)))

    def test_revision_and_lifecycle_corruption_block_without_writes(self):
        for field, value, kind, revision in (
            ("revision", 42, "wait", 42),
            ("status", "encounter_complete", "skip_review", 0),
            ("artifact_views", [{"item_id": "A", "at_ms": 0}], "wait", 0),
            ("dialogue_history", [{"question": "changed"}], "wait", 0),
        ):
            with self.subTest(field=field):
                original = self.state()
                self.change(lambda play: play.__setitem__(field, value))
                corrupted = self.state()
                result = self.send(kind, {"duration_ms": 1} if kind == "wait" else {}, revision)
                self.assertEqual(result.status, "restore_blocked")
                self.assertEqual(self.state(), corrupted)
                with closing(sqlite3.connect(self.db)) as db, db:
                    db.execute("UPDATE authority_state SET payload=?", (json.dumps(original),))

    def test_corrupt_projection_and_released_assets_are_blocked(self):
        self.assertEqual(self.send("order_tests", {"items": [{"item_id": "A", "kind": "point"}]},
                                   0, "order").status, "committed")
        self.assertEqual(self.send("wait", {"duration_ms": 8000}, 1, "wait").status, "committed")
        self.change(lambda play: play["orders"]["A"]["result"].__setitem__("value", 99))
        projection = self.rig.authority.project(self.rig.learner, self.rig.playthrough_id)
        self.assertEqual(projection.status, "restore_blocked")
        self.assertNotIn("released_results", projection.data)
        for method in (self.rig.authority.read_artifact, self.rig.authority.artifact_metadata,
                       self.rig.authority.read_asset):
            self.assertEqual(method(self.rig.learner, self.rig.playthrough_id, "A").status, "restore_blocked")
        replay = self.send("wait", {"duration_ms": 8000}, 1, "wait")
        self.assertEqual(replay.status, "restore_blocked")

    def test_completed_debrief_corruption_blocks_review(self):
        self.assertEqual(self.send("submit_diagnosis", {
            "leading_diagnosis": "DX-A", "differential": ["DX-A"]}, 0, "submit").status, "committed")
        self.change(lambda play: play["debrief"].__setitem__("rubric_version", "corrupt"))
        before = self.state()
        self.assertEqual(self.send("skip_review", {}, 1).status, "restore_blocked")
        self.assertEqual(self.state(), before)

    def test_valid_v1_resumes_and_upgrades_only_on_a_committed_write(self):
        self.make_legacy()
        before = self.state()
        self.assertEqual(self.rig.authority.project(self.rig.learner, self.rig.playthrough_id).revision, 0)
        self.assertEqual(self.state(), before)
        self.assertEqual(self.send("wait", {"duration_ms": 1}, 0).status, "committed")
        self.assertEqual(self.state()["plays"][self.rig.playthrough_id]["continuation"]["schema_version"], 2)

    def test_v1_revision_is_checked_against_receipts(self):
        self.assertEqual(self.send("wait", {"duration_ms": 1}, 0, "first").status, "committed")
        self.make_legacy()
        self.change(lambda play: play.__setitem__("revision", 42))
        before = self.state()
        self.assertEqual(self.send("wait", {"duration_ms": 1}, 42).status, "restore_blocked")
        self.assertEqual(self.state(), before)

    def test_v1_history_and_evidence_are_checked_before_migration(self):
        commands = [
            ("order_tests", {"items": [{"item_id": "A", "kind": "point"}]}),
            ("wait", {"duration_ms": 8000}),
            ("open_artifact", {"item_id": "A"}),
            ("ask_patient", {"question": "How many episodes do you recall?"}),
            ("submit_diagnosis", {"leading_diagnosis": "DX-A", "differential": ["DX-A"]}),
        ]
        for revision, (kind, payload) in enumerate(commands):
            self.assertEqual(self.send(kind, payload, revision, "step-" + str(revision)).status, "committed")
        self.make_legacy()
        original = self.state()
        self.change(lambda play: play["artifact_views"][0].__setitem__("at_ms", 123))
        self.assertEqual(self.send("skip_review", {}, 5, "blocked").status, "restore_blocked")
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE authority_state SET payload=?", (json.dumps(original),))
        self.assertEqual(self.send("skip_review", {}, 5, "review").status, "committed")
        self.assertEqual(self.state()["plays"][self.rig.playthrough_id]["continuation"]["schema_version"], 2)

    def test_invalid_lifecycle_is_rejected_even_with_a_recomputed_checksum(self):
        def corrupt(play):
            play["status"] = "encounter_complete"
            self.rig.authority._update_continuation(play)
        self.change(corrupt)
        before = self.state()
        self.assertEqual(self.send("skip_review", {}, 0).status, "restore_blocked")
        self.assertEqual(self.state(), before)

    def test_v1_with_authority_release_receipts_can_resume(self):
        self.assertEqual(self.send("order_tests", {"items": [{"item_id": "T", "kind": "trace"}]},
                                   0, "order").status, "committed")
        self.assertEqual(self.send("wait", {"duration_ms": 8000}, 1, "wait").status, "committed")
        release = self.rig.authority.execute(self.rig.release_actor,
            Command("release", self.rig.playthrough_id, 2, "release_result", {"item_id": "T"}))
        self.assertEqual(release.status, "committed")
        self.make_legacy()
        self.assertEqual(self.send("wait", {"duration_ms": 1}, 3, "resume").status, "committed")

    def test_completed_v1_can_record_review_after_upgrade(self):
        self.assertEqual(self.send("submit_diagnosis", {
            "leading_diagnosis": "DX-A", "differential": ["DX-A"]}, 0, "submit").status, "committed")
        self.make_legacy()
        self.assertEqual(self.send("skip_review", {}, 1).status, "committed")
        play = self.state()["plays"][self.rig.playthrough_id]
        self.assertEqual(play["review"]["status"], "skipped")
        self.assertEqual(play["continuation"]["schema_version"], 2)

    def test_provider_runtime_failures_roll_back_and_allow_retry(self):
        dispatch = EngineeringDispatcher()
        self.rig = make_fixture(Path(self.temp.name) / "runtime.sqlite",
            authority_factory=lambda path, **kw: SQLiteAuthority(path, provider_dispatch=dispatch, **kw))
        self.db = self.rig.db_path
        before = self.state()
        for method, expected in (("restore", "restore_blocked"), ("checkpoint", "provider_failed")):
            with self.subTest(method=method), patch.object(dispatch, method, side_effect=RuntimeError("fault")):
                self.assertEqual(self.send("wait", {"duration_ms": 1000}, 0, "retry").status, expected)
                self.assertEqual(self.state(), before)
                if method == "restore":
                    with self.assertRaises(PermissionError):
                        self.rig.authority.project_platform(self.rig.learner, self.rig.playthrough_id)
        for advance in (lambda state, target: state,
                        lambda state, target: replace(state, time_ms=target, provider_id="different"),
                        RuntimeError("fault")):
            with self.subTest(advance=advance), patch.object(dispatch.provider, "propose_advance", side_effect=advance):
                self.assertEqual(self.send("wait", {"duration_ms": 1000}, 0, "retry").status, "provider_failed")
                self.assertEqual(self.state(), before)
        self.assertEqual(self.send("wait", {"duration_ms": 1000}, 0, "retry").status, "committed")

    def test_provider_exception_finishes_order_and_can_resume(self):
        dispatch = EngineeringDispatcher()
        self.rig = make_fixture(Path(self.temp.name) / "provider.sqlite",
            authority_factory=lambda path, **kw: SQLiteAuthority(path, provider_dispatch=dispatch, **kw))
        self.db = self.rig.db_path
        self.assertEqual(self.send("order_platform_investigation", {
            "order_id": "wave-1", "investigation_id": "engineering_waveform", "version": "1"}, 0, "order").status,
            "committed")
        with patch.object(dispatch.provider, "acquire_bundle", side_effect=RuntimeError("simulated failure")):
            self.assertEqual(self.send("wait", {"duration_ms": 3000}, 1, "wait").status, "committed")
        projection = self.rig.authority.project_platform(self.rig.learner, self.rig.playthrough_id)
        self.assertEqual(projection["orders"][0]["status"], "failed")
        self.assertEqual(projection["artifacts"], [])
        self.rig.authority = SQLiteAuthority(self.db, provider_dispatch=dispatch)
        self.assertEqual(self.send("wait", {"duration_ms": 1}, 2, "resume").status, "committed")


if __name__ == "__main__":
    unittest.main()
