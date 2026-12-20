"""Authorized, isolated controls for the pinned constant engineering models.

This store never opens or changes a player database. Model checkpoints are
validated by their providers before a snapshot can be used or restored.
"""
from __future__ import annotations

from contextlib import closing
from copy import deepcopy
import json
import math
import os
from pathlib import Path
import sqlite3
import uuid

from contracts.platform_v1 import canonical_sha256
from contracts.provider import ConstantFixtureProvider
from contracts.registry import Registry
from port import Actor

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "engineering" / "platform-v1.json"
SCHEMA = "developer-state/1"
MAX_TIME_MS = 900_000
SEED = 7
CONFIGURATIONS = ("combined-1", "respiratory-1")


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def distinct_database(path, player_path):
    """Reject aliases, including existing hard links, before opening SQLite."""
    path, player_path = Path(path).resolve(), Path(player_path).resolve()
    if path == player_path or (path.exists() and player_path.exists() and os.path.samefile(path, player_path)):
        raise ValueError("developer_database_must_be_separate")
    return path


class SandboxError(Exception):
    def __init__(self, status):
        super().__init__(status)
        self.status = status


class DeveloperSandbox:
    def __init__(self, path, player_path):
        self.path = distinct_database(path, player_path)
        document = json.loads(FIXTURE.read_text(encoding="utf-8"))
        self.registry = Registry(document)
        self.registry_hash = canonical_sha256(document)
        self.models = {key: self.registry.compile(key) for key in CONFIGURATIONS}

    def _connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=15, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout=15000")
        return connection

    def _initialize(self, db):
        tables = {row[0] for row in db.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")}
        if tables and tables != {"sandbox_state", "sandbox_checkpoints", "sandbox_commands"}:
            raise SandboxError("developer_database_unrecognized")
        db.execute("CREATE TABLE IF NOT EXISTS sandbox_state (singleton INTEGER PRIMARY KEY CHECK(singleton=1), "
                   "database_id TEXT NOT NULL, revision INTEGER NOT NULL, snapshot TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS sandbox_checkpoints (id TEXT PRIMARY KEY, label TEXT NOT NULL, "
                   "snapshot TEXT NOT NULL)")
        db.execute("CREATE TABLE IF NOT EXISTS sandbox_commands (id TEXT PRIMARY KEY, fingerprint TEXT NOT NULL, "
                   "receipt TEXT NOT NULL)")
        if db.execute("SELECT 1 FROM sandbox_state WHERE singleton=1").fetchone() is None:
            if tables:
                raise SandboxError("restore_blocked")
            identity = uuid.uuid4().hex
            state = self._build(identity, 0, CONFIGURATIONS[0], 0)
            db.execute("INSERT INTO sandbox_state VALUES (1,?,?,?)", (identity, 0, canonical(state)))

    def _model(self, config, values=None):
        if config not in self.models:
            raise SandboxError("unsupported_model")
        compiled = self.models[config]
        profile = deepcopy(compiled["profile"])
        rules = {r["code"]: r for p in compiled["providers"] for r in p["inputs"]}
        if values is not None:
            if not isinstance(values, dict) or set(values) != set(rules):
                raise SandboxError("invalid_parameters")
            for parameter in profile["initial_parameters"]:
                code = parameter["code"]
                if code not in rules:
                    continue
                entry, rule = values[code], rules[code]
                if (not isinstance(entry, dict) or set(entry) != {"unit", "value"} or entry["unit"] != rule["unit"]
                        or type(entry["value"]) not in (int, float) or not math.isfinite(entry["value"])
                        or not rule["min"] <= entry["value"] <= rule["max"]):
                    raise SandboxError("invalid_parameters")
                parameter["value"] = entry["value"]
        selected = {p["code"]: p["value"] for p in profile["initial_parameters"]}
        if ("systolic_pressure" in rules and selected["systolic_pressure"] <= selected["diastolic_pressure"]):
            raise SandboxError("invalid_parameters")
        return profile, rules, [ConstantFixtureProvider(p) for p in compiled["providers"]]

    def _build(self, identity, revision, config, time_ms, values=None):
        if type(time_ms) is not int or not 0 <= time_ms <= MAX_TIME_MS:
            raise SandboxError("invalid_time")
        profile, rules, providers = self._model(config, values)
        quantities = {p["code"]: {"unit": p["unit"], "value": p["value"]}
                      for p in profile["initial_parameters"] if p["code"] in rules}
        checkpoints = {}
        for provider in providers:
            state = provider.initialize(profile, SEED)
            state = provider.propose_advance(state, time_ms)
            checkpoints[state.provider_id] = provider.checkpoint(state)
        payload = {"schema": SCHEMA, "database_id": identity, "revision": revision,
                   "registry_sha256": self.registry_hash, "configuration_id": config,
                   "seed": SEED, "time_ms": time_ms, "parameters": quantities, "providers": checkpoints}
        return {"payload": payload, "sha256": canonical_sha256(payload)}

    def _restore(self, snapshot, identity, revision=None):
        try:
            if not isinstance(snapshot, dict) or set(snapshot) != {"payload", "sha256"}:
                raise ValueError()
            p = snapshot["payload"]
            if (set(p) != {"schema", "database_id", "revision", "registry_sha256", "configuration_id", "seed",
                           "time_ms", "parameters", "providers"} or canonical_sha256(p) != snapshot["sha256"]
                    or p["schema"] != SCHEMA or p["database_id"] != identity or p["registry_sha256"] != self.registry_hash
                    or type(p["revision"]) is not int or p["revision"] < 0
                    or (revision is not None and p["revision"] != revision) or p["seed"] != SEED
                    or type(p["time_ms"]) is not int or not 0 <= p["time_ms"] <= MAX_TIME_MS):
                raise ValueError()
            profile, rules, providers = self._model(p["configuration_id"], p["parameters"])
            if set(p["providers"]) != {provider.describe()["provider_id"] for provider in providers}:
                raise ValueError()
            for provider in providers:
                state = provider.restore(p["providers"][provider.describe()["provider_id"]], profile, SEED)
                if state.time_ms != p["time_ms"]:
                    raise ValueError()
            return p, rules
        except (ValueError, TypeError, KeyError, SandboxError) as exc:
            raise SandboxError("restore_blocked") from exc

    def _public(self, db, row):
        identity, revision = row["database_id"], row["revision"]
        try:
            p, rules = self._restore(json.loads(row["snapshot"]), identity, revision)
        except (ValueError, SandboxError):
            p, rules = None, {}
        checkpoints = []
        for item in db.execute("SELECT id,label,snapshot FROM sandbox_checkpoints ORDER BY rowid DESC"):
            try:
                saved, _ = self._restore(json.loads(item["snapshot"]), identity)
                checkpoints.append({"id": item["id"], "label": item["label"], "revision": saved["revision"],
                                    "time_ms": saved["time_ms"], "parameters": saved["parameters"], "status": "available"})
            except (ValueError, SandboxError):
                checkpoints.append({"id": item["id"], "label": item["label"], "status": "restore_blocked"})
        return {"status": "ok" if p else "restore_blocked", "database_id": identity, "revision": revision,
                "configuration_id": p["configuration_id"] if p else None, "time_ms": p["time_ms"] if p else None,
                "parameters": p["parameters"] if p else {}, "rules": list(rules.values()),
                "configurations": list(CONFIGURATIONS), "max_time_ms": MAX_TIME_MS, "checkpoints": checkpoints,
                "log": [json.loads(r[0]) for r in db.execute(
                    "SELECT receipt FROM sandbox_commands ORDER BY rowid DESC LIMIT 50")]}

    def handle(self, actor, request):
        if not isinstance(actor, Actor) or actor.role != "developer" or actor.actor_id != "local-developer":
            return {"status": "forbidden"}
        try:
            if not isinstance(request, dict) or request.get("op") not in {"read", "command"}:
                raise SandboxError("invalid_command")
            with closing(self._connect()) as db:
                db.execute("BEGIN IMMEDIATE")
                try:
                    self._initialize(db)
                    row = db.execute("SELECT * FROM sandbox_state WHERE singleton=1").fetchone()
                    if request["op"] == "read":
                        result = self._public(db, row)
                    else:
                        result = self._command(db, row, request)
                    db.commit()
                    return result
                except BaseException:
                    db.rollback()
                    raise
        except SandboxError as exc:
            return {"status": exc.status}
        except (ValueError, TypeError, KeyError):
            return {"status": "invalid_command"}
        except (OSError, sqlite3.Error):
            return {"status": "storage_failed"}

    def _command(self, db, row, request):
        if set(request) != {"op", "database_id", "command_id", "expected_revision", "kind", "payload"}:
            raise SandboxError("invalid_command")
        identity, revision = row["database_id"], row["revision"]
        cid, expected, kind, payload = (request[k] for k in ("command_id", "expected_revision", "kind", "payload"))
        if (not isinstance(cid, str) or not 1 <= len(cid) <= 128 or type(expected) is not int or expected < 0
                or not isinstance(payload, dict) or kind not in {"select_model", "set_parameters", "advance", "checkpoint", "restore"}):
            raise SandboxError("invalid_command")
        if request["database_id"] != identity:
            raise SandboxError("database_mismatch")
        fingerprint = canonical_sha256(request)
        previous = db.execute("SELECT fingerprint,receipt FROM sandbox_commands WHERE id=?", (cid,)).fetchone()
        if previous:
            if previous["fingerprint"] != fingerprint:
                raise SandboxError("idempotency_conflict")
            return {**json.loads(previous["receipt"]), "replayed": True}
        if expected != revision:
            raise SandboxError("revision_conflict")
        config, time_ms, values = None, None, None
        if kind == "restore":
            if set(payload) != {"id"} or not isinstance(payload["id"], str):
                raise SandboxError("invalid_command")
            saved = db.execute("SELECT snapshot FROM sandbox_checkpoints WHERE id=?", (payload["id"],)).fetchone()
            if saved is None:
                raise SandboxError("checkpoint_not_found")
            try:
                p, _ = self._restore(json.loads(saved[0]), identity)
            except ValueError as exc:
                raise SandboxError("restore_blocked") from exc
            config, time_ms, values = p["configuration_id"], p["time_ms"], p["parameters"]
        else:
            try:
                p, rules = self._restore(json.loads(row["snapshot"]), identity, revision)
            except ValueError as exc:
                raise SandboxError("restore_blocked") from exc
            config, time_ms, values = p["configuration_id"], p["time_ms"], deepcopy(p["parameters"])
            if kind == "select_model":
                if set(payload) != {"configuration_id"} or payload["configuration_id"] not in self.models:
                    raise SandboxError("unsupported_model")
                config, time_ms, values = payload["configuration_id"], 0, None
            elif kind == "set_parameters":
                if set(payload) != {"parameters"} or not isinstance(payload["parameters"], dict) or not payload["parameters"]:
                    raise SandboxError("invalid_parameters")
                for code, entry in payload["parameters"].items():
                    if code not in rules or rules[code]["mutable"] is not True:
                        raise SandboxError("invalid_parameters")
                    values[code] = entry
            elif kind == "advance":
                if set(payload) != {"duration_ms"} or type(payload["duration_ms"]) is not int or payload["duration_ms"] <= 0:
                    raise SandboxError("invalid_time")
                time_ms += payload["duration_ms"]
            elif kind == "checkpoint":
                label = payload.get("label")
                if (set(payload) != {"label"} or not isinstance(label, str) or not 1 <= len(label.strip()) <= 80
                        or not label.isprintable()):
                    raise SandboxError("invalid_command")
                if db.execute("SELECT count(*) FROM sandbox_checkpoints").fetchone()[0] >= 100:
                    raise SandboxError("capacity_exceeded")
                checkpoint_id = "checkpoint-" + uuid.uuid4().hex
                db.execute("INSERT INTO sandbox_checkpoints VALUES (?,?,?)", (checkpoint_id, label.strip(), row["snapshot"]))
        snapshot = self._build(identity, revision + 1, config, time_ms, values)
        self._restore(snapshot, identity, revision + 1)
        db.execute("UPDATE sandbox_state SET revision=?,snapshot=? WHERE singleton=1", (revision + 1, canonical(snapshot)))
        receipt = {"status": "committed", "command_id": cid, "kind": kind, "revision": revision + 1,
                   **({"checkpoint_id": checkpoint_id} if kind == "checkpoint" else {})}
        db.execute("INSERT INTO sandbox_commands VALUES (?,?,?)", (cid, fingerprint, canonical(receipt)))
        return receipt
