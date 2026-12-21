"""Concurrency and recovery tests for the two-phase patient interview."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import tempfile
import threading
import unittest

from authority import SQLiteAuthority
from luna import LunaStub
from port import Actor, Command
from workers import StubWorker


class BlockingLuna(LunaStub):
    def __init__(self, expected=1):
        super().__init__()
        self.entered = threading.Event()
        self.release = threading.Event()
        self.lock = threading.Lock()
        self.count = 0
        self.expected = expected

    def complete(self, purpose, context):
        with self.lock:
            self.count += 1
            if self.count >= self.expected:
                self.entered.set()
        if not self.release.wait(5):
            raise TimeoutError("test inference timed out")
        return super().complete(purpose, context)


class InterviewTransactions(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.db = Path(self.temp.name) / "authority.sqlite3"
        self.actor = Actor("learner", "learner")
        self.model = BlockingLuna()
        self.authority = SQLiteAuthority(self.db, worker=StubWorker(auto_prepare=True), luna=self.model)
        self.assertEqual(self.authority.execute(self.actor, Command(
            "generate", "catalog", None, "generate_case", {"case_id": "Fixture-A", "mandatory_evidence": True}
        )).status, "committed")
        self.assertEqual(self.authority.execute(self.actor, Command(
            "start", "case:Fixture-A", None, "start_playthrough", {"playthrough_id": "play"}
        )).status, "committed")

    def ask(self, ident="ask", revision=0, question="How many episodes do you recall?"):
        return self.authority.execute(self.actor, Command(
            ident, "play", revision, "ask_patient", {"question": question}))

    def test_slow_inference_allows_other_commands_and_rechecks_revision(self):
        with ThreadPoolExecutor(2) as pool:
            future = pool.submit(self.ask)
            try:
                self.assertTrue(self.model.entered.wait(2))
                # A writer must complete before inference is released.
                other = pool.submit(self.authority.execute, self.actor,
                    Command("wait", "play", 0, "wait", {"duration_ms": 20}))
                self.assertEqual(other.result(timeout=2).status, "committed")
            finally:
                self.model.release.set()
            result = future.result(timeout=2)
        self.assertEqual((result.status, result.revision), ("revision_conflict", 1))
        self.assertEqual(self.authority.project(self.actor, "play").revision, 1)
        self.assertEqual(self.ask("ask", 1).status, "committed")

    def test_simultaneous_duplicate_commits_once_and_replays_without_inference(self):
        self.model.expected = 2
        with ThreadPoolExecutor(2) as pool:
            calls = [pool.submit(self.ask) for _ in range(2)]
            try:
                self.assertTrue(self.model.entered.wait(2))
            finally:
                self.model.release.set()
            results = [f.result(timeout=2) for f in calls]
        self.assertEqual([r.status for r in results], ["committed", "committed"])
        self.assertCountEqual([r.replayed for r in results], [False, True])
        self.assertEqual(self.authority.project(self.actor, "play").revision, 1)
        self.assertTrue(self.ask(revision=0).replayed)
        self.assertEqual(self.model.count, 2)
        self.assertEqual(self.ask(question="different").status, "idempotency_conflict")

    def test_simultaneous_different_commands_only_one_wins(self):
        self.model.expected = 2
        with ThreadPoolExecutor(2) as pool:
            calls = [pool.submit(self.ask, ident) for ident in ("one", "two")]
            try:
                self.assertTrue(self.model.entered.wait(2))
            finally:
                self.model.release.set()
            statuses = [f.result(timeout=2).status for f in calls]
        self.assertCountEqual(statuses, ["committed", "revision_conflict"])

    def test_invalid_stale_and_unauthorized_requests_do_not_call_model(self):
        self.assertEqual(self.ask(question=" ").status, "invalid_command")
        self.assertEqual(self.ask(revision=1).status, "revision_conflict")
        result = self.authority.execute(Actor("other", "learner"),
            Command("other", "play", 0, "ask_patient", {"question": "hello"}))
        self.assertEqual(result.status, "forbidden")
        self.assertEqual(self.model.count, 0)

    def test_model_exception_and_invalid_result_leave_no_receipt(self):
        class Broken:
            def complete(self, *args):
                raise TimeoutError()
        self.authority.luna = Broken()
        self.assertEqual(self.ask().status, "dialogue_blocked")
        self.assertEqual(self.authority.project(self.actor, "play").revision, 0)
        self.authority.luna = self.model
        self.model.release.set()
        self.assertEqual(self.ask().status, "committed")


if __name__ == "__main__":
    unittest.main()
