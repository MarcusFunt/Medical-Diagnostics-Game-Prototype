import copy
import json
import math
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "experiments" / "gate-a"))

from contracts.platform_v1 import canonical_sha256, require_valid, validate
from contracts.provider import (ConstantFixtureProvider, make_acquisition_request, acquisition_id,
                                validate_provider_result, verify_checkpoint_descriptor)
from contracts.registry import Registry
from contracts.migration import migrate_copy, recovery_copy
from authority import SQLiteAuthority
from fixture import make_fixture
from port import Command
from workers import StubWorker
from platform_bridge import public_projection


def fixture(name):
    return json.loads((ROOT / "fixtures" / "engineering" / name).read_text(encoding="utf-8"))


class SharedContractTests(unittest.TestCase):
    def test_shared_cases(self):
        for case in fixture("contract-cases-v1.json"):
            with self.subTest(case=case["name"]):
                self.assertEqual(not validate(case["kind"], case["value"]), case["valid"])

    def test_nonfinite_and_nonportable_values(self):
        value = fixture("contract-cases-v1.json")[8]["value"]
        for number in (float("nan"), float("inf"), -float("inf"), True, 2**60):
            with self.subTest(number=number):
                self.assertTrue(validate("Observation", {**value, "value": number}))
        self.assertTrue(validate("UnknownContract", {}))

    def test_canonical_vectors(self):
        for case in fixture("canonical-vectors-v1.json"):
            self.assertEqual(canonical_sha256(case["value"]), case["sha256"])


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.document = fixture("platform-v1.json")
        self.registry = Registry(self.document)

    def test_two_profiles_and_distinct_investigations(self):
        self.assertEqual(self.registry.explain("combined-1", "vital_snapshot", "1")["status"], "available")
        self.assertEqual(self.registry.explain("combined-1", "respiratory_snapshot", "1")["status"], "available")
        self.assertEqual(self.registry.explain("respiratory-1", "vital_snapshot", "1")["status"], "unavailable")
        self.assertEqual(self.registry.explain("respiratory-1", "unknown", "1")["status"], "unsupported")
        self.assertEqual(len(self.registry.compile("combined-1")["owners"]), 4)

    def test_reject_conflicts_before_initialization(self):
        changes = (
            lambda d: d["configurations"][0]["owners"].append(d["configurations"][0]["owners"][0]),
            lambda d: d["configurations"][0]["owners"][0].update(unit="mm[Hg]"),
            lambda d: d["providers"][0].update(dependencies=["missing"]),
            lambda d: d["providers"][0].update(dependencies=["fixture-respiratory"]) or
                      d["providers"][1].update(dependencies=["fixture-vitals"]),
            lambda d: d["profiles"][0]["initial_parameters"][0].update(value=900),
            lambda d: d["configurations"][0]["providers"][0].update(provider_version="unknown"),
            lambda d: d["providers"][0].update(restore="unsupported"),
            lambda d: d["providers"][1]["outputs"].append(copy.deepcopy(d["providers"][0]["outputs"][0])),
            lambda d: d["investigations"][0]["requirements"][0].update(unit="mm[Hg]"),
        )
        for change in changes:
            with self.subTest(change=change):
                document = copy.deepcopy(self.document)
                change(document)
                with self.assertRaises(ValueError):
                    Registry(document)

    def test_candidate_checkpoint_binding_and_acquisition(self):
        profile = self.document["profiles"][0]
        provider = ConstantFixtureProvider(self.document["providers"][0])
        initial = provider.initialize(profile, 7)
        advanced = provider.propose_advance(initial, 1200)
        self.assertEqual(initial.time_ms, 0)
        checkpoint = provider.checkpoint(advanced)
        self.assertEqual(provider.restore(checkpoint, profile, 7), advanced)
        for bad_profile, bad_seed in ((self.document["profiles"][1], 7), (profile, 8)):
            with self.assertRaises(ValueError):
                provider.restore(checkpoint, bad_profile, bad_seed)
        damaged = copy.deepcopy(checkpoint)
        damaged["payload"]["time_ms"] += 1
        with self.assertRaises(ValueError):
            provider.restore(damaged, profile, 7)
        with self.assertRaises(ValueError):
            provider.propose_advance(advanced, 1199)
        definition = self.document["investigations"][0]
        request = make_acquisition_request(advanced, definition, "enc-1", 3)
        result = provider.acquire(advanced, definition, request)
        self.assertEqual(result["observations"][0]["value"], 72)
        self.assertIsNone(result["observations"][0]["released_at_ms"])
        self.assertEqual(result["observations"][0]["acquired_at_ms"], 1200)
        other = self.document["investigations"][1]
        unsupported = provider.acquire(advanced, other, make_acquisition_request(advanced, other, "enc-1", 3))
        self.assertEqual(unsupported["status"], "unsupported")
        self.assertEqual(unsupported["observations"], [])

    def test_result_binding_rejects_substitution_and_wrong_outputs(self):
        provider = ConstantFixtureProvider(self.document["providers"][0])
        state = provider.propose_advance(provider.initialize(self.document["profiles"][0], 7), 1200)
        definition = self.document["investigations"][0]
        manifest = self.document["providers"][0]
        request = make_acquisition_request(state, definition, "enc-1", 3)
        result = provider.acquire(state, definition, request)
        self.assertEqual(validate_provider_result(result, request, manifest, definition), result)
        for key, value in (("acquisition_id", "other"), ("encounter_id", "other"),
                           ("source_revision", 4), ("source_time_ms", 1201),
                           ("provider_id", "other"), ("provider_version", "other")):
            with self.subTest(key=key):
                bad = copy.deepcopy(result)
                bad[key] = value
                with self.assertRaises(ValueError):
                    validate_provider_result(bad, request, manifest, definition)
        for change in (
            lambda r: r["observations"][0].update(unit="mm[Hg]"),
            lambda r: r["observations"][0]["code"].update(code="other"),
            lambda r: r["observations"].append({**r["observations"][0], "observation_id": "other"}),
            lambda r: r.update(observations=[]),
            lambda r: r.update(artifact_ids=["other"]),
        ):
            bad = copy.deepcopy(result)
            change(bad)
            with self.assertRaises(ValueError):
                validate_provider_result(bad, request, manifest, definition)
        for key, value in (("seed", 8), ("profile_id", "other"), ("investigation_version", "2")):
            bad = {**request, key: value}
            with self.assertRaises(ValueError):
                provider.acquire(state, definition, bad)
            bad["acquisition_id"] = acquisition_id(bad)
            with self.assertRaises(ValueError):
                provider.acquire(state, definition, bad)

    def test_checkpoint_descriptor_bytes_and_context(self):
        provider = ConstantFixtureProvider(self.document["providers"][0])
        profile = self.document["profiles"][0]
        state = provider.propose_advance(provider.initialize(profile, 7), 1200)
        request = make_acquisition_request(state, self.document["investigations"][0], "enc-1", 3)
        descriptor, blob = provider.pack_checkpoint(state, request)
        self.assertEqual(provider.restore_packed_checkpoint(descriptor, blob, request, profile), state)
        later = provider.propose_advance(state, 2400)
        later_request = make_acquisition_request(later, self.document["investigations"][0], "enc-1", 4)
        self.assertEqual(provider.restore_packed_checkpoint(descriptor, blob, later_request, profile), state)
        for key, value in (("provider_version", "other"), ("profile_version", "other"),
                           ("encounter_id", "other"), ("source_revision", 4),
                           ("seed", 8), ("source_time_ms", 1201), ("kind", "replay"),
                           ("reference", "other"), ("sha256", "a" * 64)):
            with self.subTest(key=key):
                with self.assertRaises(ValueError):
                    verify_checkpoint_descriptor({**descriptor, key: value}, blob, request, self.document["providers"][0])
        with self.assertRaises(ValueError):
            provider.restore_packed_checkpoint(descriptor, blob + b"x", request, profile)
        # A descriptor cannot relabel a valid older payload as a different revision.
        with self.assertRaisesRegex(ValueError, "payload"):
            provider.restore_packed_checkpoint({**descriptor, "source_revision": 2}, blob, request, profile)

    def test_boolean_registry_version_rejected(self):
        with self.assertRaises(ValueError):
            Registry({**self.document, "schema_version": True})

    def test_independent_states(self):
        provider = ConstantFixtureProvider(self.document["providers"][1])
        a = provider.initialize(self.document["profiles"][0], 1)
        b = provider.initialize(self.document["profiles"][1], 2)
        self.assertNotEqual(a.quantities, b.quantities)
        a = provider.propose_advance(a, 1000)
        self.assertEqual(b.time_ms, 0)
        self.assertNotEqual(provider.checkpoint(a), provider.checkpoint(b))


class GateABridgeAndMigrationTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        def factory(path, **kwargs):
            return SQLiteAuthority(path, **kwargs, demo_release=True, player_safe=True)
        self.rig = make_fixture(self.root / "legacy.sqlite3", worker=StubWorker(auto_prepare=True),
                                authority_factory=factory)
        self.a = self.rig.authority
        self.actor = self.rig.learner
        self.play = self.rig.playthrough_id

    def command(self, ident, revision, kind, payload):
        return self.a.execute(self.actor, Command(ident, self.play, revision, kind, payload))

    def test_gate_a_release_and_read_only_projection(self):
        self.assertEqual(self.command("order", 0, "order_tests", {"items": [{"item_id": "A", "kind": "point"}]}).status, "committed")
        self.assertEqual(self.command("early", 1, "wait", {"duration_ms": 7999}).status, "committed")
        before = self.a.project(self.actor, self.play)
        self.assertEqual(public_projection(before)["observations"], [])
        self.assertEqual(self.a.project(self.actor, self.play), before)
        self.assertEqual(self.command("release", 2, "wait", {"duration_ms": 1}).status, "committed")
        released = self.a.project(self.actor, self.play)
        result = public_projection(released)
        self.assertEqual(result["observations"][0]["value"], 2)
        self.assertEqual(result["observations"][0]["acquired_at_ms"], 5000)
        self.assertEqual(result["observations"][0]["released_at_ms"], 8000)
        self.assertNotIn("case_id", result)
        replay = self.command("release", 2, "wait", {"duration_ms": 1})
        self.assertTrue(replay.replayed)
        self.assertEqual(self.a.project(self.actor, self.play), released)
        self.assertEqual(self.command("stale", 2, "wait", {"duration_ms": 1}).status, "revision_conflict")
        with self.assertRaises(ValueError):
            public_projection(self.a.project(self.rig.other_learner, self.play))

    def test_legacy_trace_is_not_fabricated_into_artifact(self):
        self.command("order", 0, "order_tests", {"items": [{"item_id": "T", "kind": "trace"}]})
        self.command("wait", 1, "wait", {"duration_ms": 9000})
        with self.assertRaisesRegex(ValueError, "artifact"):
            public_projection(self.a.project(self.actor, self.play))

    def test_offline_migration_recovery_and_identity(self):
        source = self.rig.db_path
        with closing(sqlite3.connect(source)) as con:
            con.execute("CREATE TABLE local_database_identity(singleton INTEGER PRIMARY KEY,instance_id TEXT NOT NULL)")
            con.execute("INSERT INTO local_database_identity VALUES(1,'old-identity')")
            con.commit()
        original = source.read_bytes()
        migrated = self.root / "migrated.sqlite3"
        report = migrate_copy(source, migrated)
        self.assertEqual(source.read_bytes(), original)
        self.assertNotEqual(report["database_id"], "old-identity")
        with closing(sqlite3.connect(migrated)) as con:
            self.assertEqual(con.execute("SELECT version FROM platform_metadata").fetchone()[0], 1)
            self.assertEqual(con.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        reopened = SQLiteAuthority(migrated, player_safe=True)
        self.assertEqual(reopened.project(self.actor, self.play), self.a.project(self.actor, self.play))
        recovered = self.root / "recovered.sqlite3"
        new_id = recovery_copy(source, recovered)
        self.assertNotIn(new_id, ("old-identity", report["database_id"]))
        self.assertEqual(SQLiteAuthority(recovered, player_safe=True).project(self.actor, self.play),
                         self.a.project(self.actor, self.play))
        with self.assertRaises(FileExistsError):
            migrate_copy(source, migrated)
        with self.assertRaises(ValueError):
            migrate_copy(source, source)

    def test_failed_migration_leaves_source_and_no_partial_target(self):
        source = self.root / "bad.sqlite3"
        with closing(sqlite3.connect(source)) as con:
            con.execute("CREATE TABLE authority_state(singleton INTEGER PRIMARY KEY,payload TEXT NOT NULL)")
            con.execute("INSERT INTO authority_state VALUES(1,?)", ('{"schema_version":999}',))
            con.commit()
        original = source.read_bytes()
        target = self.root / "failed.sqlite3"
        with self.assertRaises(ValueError):
            migrate_copy(source, target)
        self.assertEqual(source.read_bytes(), original)
        self.assertFalse(target.exists())

    def test_recovery_rejects_unknown_or_malformed_versions(self):
        source = self.rig.db_path
        migrated = self.root / "versioned.sqlite3"
        migrate_copy(source, migrated)
        with closing(sqlite3.connect(migrated)) as con:
            con.execute("UPDATE platform_metadata SET version=999")
            con.commit()
        original = migrated.read_bytes()
        target = self.root / "rejected.sqlite3"
        with self.assertRaisesRegex(ValueError, "version"):
            recovery_copy(migrated, target)
        self.assertEqual(migrated.read_bytes(), original)
        self.assertFalse(target.exists())
        with closing(sqlite3.connect(migrated)) as con:
            con.execute("DELETE FROM platform_metadata")
            con.commit()
        with self.assertRaisesRegex(ValueError, "version"):
            recovery_copy(migrated, target)
        self.assertFalse(target.exists())

    def test_recovery_rejects_boolean_legacy_version(self):
        source = self.root / "bad-version.sqlite3"
        with closing(sqlite3.connect(source)) as con:
            con.execute("CREATE TABLE authority_state(singleton INTEGER PRIMARY KEY,payload TEXT NOT NULL)")
            con.execute("INSERT INTO authority_state VALUES(1,?)", ('{"schema_version":true}',))
            con.commit()
        target = self.root / "rejected.sqlite3"
        for operation in (migrate_copy, recovery_copy):
            with self.assertRaisesRegex(ValueError, "legacy"):
                operation(source, target)
            self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
