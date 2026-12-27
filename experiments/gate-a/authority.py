"""SQLite-backed synthetic case authority used only by the Gate A fixture."""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from contextlib import closing
from pathlib import Path
import sys
from typing import Any, Mapping, Sequence

# Gate A is also launched directly from the playable slice directory.
ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from port import Actor, ArtifactAccess, ClinicalEvent, Command, Projection, Receipt
from luna import LunaStub
from scheduler import EventScheduler, ScheduleError
from workers import StubWorker, WorkerCandidate
from player_contract import public_projection, public_receipt
from artifact_store import create_tables as create_waveform_tables, put as put_waveform, get as get_waveform, public_manifest
from contracts.platform_v1 import require_valid
from pulse_adapter import (PhysiologyError, PROFILE, MAX_WAIT_MS, valid_checkpoint, metadata, monitor_packet, patient_context)
import pulse_laboratory as laboratory
import pulse_conditions
import pulse_investigations as pulse_traces
import clinical_cases as clinical
import patient_state
import clinical_laboratory as clinical_lab
import clinical_ecg
from waveform_adapters import AdapterUnavailable

class ProviderRuntimeError(RuntimeError):
    """The provider could not produce a valid candidate for this transaction."""


MAX_CLINICAL_TIME_MS = 2**31 - 1
MAX_SAME_TIME_EVENTS = 1000
_UNPREPARED = object()
SCHEMA_VERSION = 1
DISPLAY_PREVIEW_LEADS = ("I", "II", "III", "aVR", "aVL", "aVF", "V1", "V2", "V3", "V4", "V5", "V6")
FIXTURE_VERSIONS = {
    "model_version": "fixture-scalar-model-v1",
    "adapter_version": "fixture-adapter-v1",
    "investigation_version": "fixture-investigation-v1",
    "validation_policy_version": "fixture-validation-v1",
}
FIXTURE_INVESTIGATIONS = {
    "A": {"kind": "point", "capability": "supported", "capture_at_ms": 5000, "processing_at_ms": 6000, "eligible_at_ms": 8000, "release_policy": "automatic", "release_at_ms": 8000},
    "B": {"kind": "point", "capability": "supported", "capture_at_ms": 5000, "processing_at_ms": 6000, "eligible_at_ms": 8000, "release_policy": "automatic", "release_at_ms": 8000, "cancel_before_ms": 6000},
    "T": {"kind": "trace", "capability": "supported", "capture_at_ms": 4999, "sample_offsets_ms": [0, 1, 2], "processing_at_ms": 6000, "eligible_at_ms": 8000, "release_policy": "manual", "assessment": {"status": "available", "supported_assertions": ["DX-A is supported by the trace step under Fixture-A rules"], "evidence": ["trace samples at offsets 0, 1, and 2 ms"], "uncertainty": "limited to the fictional fixture rubric"}},
    "C": {"kind": "point", "capability": "supported", "capture_at_ms": 11000, "processing_at_ms": 12000, "eligible_at_ms": 13000, "release_policy": "automatic", "release_at_ms": 13000},
    "N": {"kind": "point", "capability": "unavailable", "cause": "unavailable_in_context"},
}
WORKER_FAILURE_CAUSES = {"solver_timeout", "worker_timeout", "worker_unavailable", "technical_error"}


def _valid_command_envelope(actor: Any, command: Any) -> bool:
    if not isinstance(actor, Actor) or not isinstance(command, Command):
        return False
    if not isinstance(actor.actor_id, str) or not actor.actor_id or not isinstance(actor.role, str):
        return False
    if not isinstance(command.command_id, str) or not command.command_id or len(command.command_id) > 128:
        return False
    if not isinstance(command.target_id, str) or not command.target_id or len(command.target_id) > 256:
        return False
    if not isinstance(command.kind, str) or not command.kind:
        return False
    revision = command.expected_revision
    if revision is not None and (isinstance(revision, bool) or not isinstance(revision, int) or revision < 0):
        return False
    if not isinstance(command.payload, Mapping):
        return False
    try:
        _canonical_json(dict(command.payload))
    except (TypeError, ValueError):
        return False
    return True


def _empty_state() -> dict[str, Any]:
    return {
        "schema_version": SCHEMA_VERSION,
        "catalog_revision": 0,
        "publication_count": 0,
        "cases": {},
        "plays": {},
        "catalog_events": [],
    }


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _sha256(value: Any) -> str:
    return hashlib.sha256(_canonical_json(value).encode("utf-8")).hexdigest()


def _fingerprint(command: Command) -> str:
    content = {
        "target_id": command.target_id,
        "kind": command.kind,
        "payload": dict(command.payload),
    }
    return hashlib.sha256(_canonical_json(content).encode("utf-8")).hexdigest()


class SQLiteAuthority:
    """Small, transactional implementation of the public GateAPort."""

    def __init__(
        self,
        db_path: str | Path,
        worker: StubWorker | None = None,
        luna: LunaStub | None = None,
        physiology=None,
        demo_release=False,
        player_safe=False,
        expected_database_id=None,
        provider_dispatch=None,
    ):
        self.db_path = Path(db_path).resolve()
        self.worker = worker or StubWorker()
        self.luna = luna or LunaStub()
        self.scheduler = EventScheduler(MAX_SAME_TIME_EVENTS)
        self.physiology = physiology
        self.demo_release = demo_release
        # Raw Gate A mode exists only for historical fixture contract tests.
        self.player_safe = player_safe
        self.expected_database_id = expected_database_id
        self.provider_dispatch = provider_dispatch
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        with closing(self._connect()) as connection:
            connection.execute(
                "CREATE TABLE IF NOT EXISTS authority_state ("
                "singleton INTEGER PRIMARY KEY CHECK (singleton = 1), "
                "payload TEXT NOT NULL)"
            )
            connection.execute(
                "CREATE TABLE IF NOT EXISTS command_receipts ("
                "actor_id TEXT NOT NULL, scope TEXT NOT NULL, command_id TEXT NOT NULL, "
                "fingerprint TEXT NOT NULL, receipt TEXT NOT NULL, "
                "PRIMARY KEY (actor_id, scope, command_id))"
            )
            connection.execute("CREATE TABLE IF NOT EXISTS physiology_checkpoints (playthrough_id TEXT PRIMARY KEY, snapshot BLOB NOT NULL)")
            connection.execute("CREATE TABLE IF NOT EXISTS physiology_observations (playthrough_id TEXT NOT NULL, source_time_ms INTEGER NOT NULL, payload TEXT NOT NULL, PRIMARY KEY(playthrough_id,source_time_ms))")
            create_waveform_tables(connection)
            pulse_traces.create_tables(connection)
            if self.demo_release:
                connection.execute("CREATE TABLE IF NOT EXISTS local_sessions (playthrough_id TEXT PRIMARY KEY, case_id TEXT NOT NULL)")
            connection.execute(
                "INSERT OR IGNORE INTO authority_state(singleton, payload) VALUES(1, ?)",
                (_canonical_json(_empty_state()),),
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA busy_timeout = 10000")
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    @staticmethod
    def _load_state(connection: sqlite3.Connection) -> dict[str, Any]:
        row = connection.execute(
            "SELECT payload FROM authority_state WHERE singleton = 1"
        ).fetchone()
        if row is None:
            raise sqlite3.DatabaseError("authority state row is missing")
        return json.loads(row["payload"])

    @staticmethod
    def _save_state(connection: sqlite3.Connection, state: Mapping[str, Any]) -> None:
        connection.execute(
            "UPDATE authority_state SET payload = ? WHERE singleton = 1",
            (_canonical_json(state),),
        )

    def execute(self, actor: Actor, command: Command) -> Receipt:
        receipt = self._execute(actor, command)
        return public_receipt(receipt) if self.player_safe and getattr(actor, "role", None) == "learner" else receipt

    def _execute(self, actor: Actor, command: Command, dialogue_response=_UNPREPARED) -> Receipt:
        """Authorize, deduplicate, revise and commit a single command atomically."""
        target_id = command.target_id if isinstance(command, Command) and isinstance(command.target_id, str) else ""
        if not _valid_command_envelope(actor, command):
            return Receipt("invalid_command", target_id)
        connection: sqlite3.Connection | None = None
        try:
            connection = self._connect()
            connection.execute("BEGIN IMMEDIATE")
            if self.expected_database_id is not None:
                exists = connection.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='local_database_identity'"
                ).fetchone()
                row = (connection.execute("SELECT instance_id FROM local_database_identity WHERE singleton=1").fetchone()
                       if exists else None)
                if row is None or row[0] != self.expected_database_id:
                    connection.rollback()
                    return Receipt("database_mismatch", target_id)
            state = self._load_state(connection)

            if not self._authorized_command(state, actor, command):
                connection.rollback()
                return Receipt("forbidden", command.target_id)

            play = state["plays"].get(command.target_id)
            if play is not None and clinical.unsupported_model_version(play):
                connection.rollback()
                revision = play.get("revision") if type(play.get("revision")) is int else None
                return Receipt("unsupported_model_version", command.target_id, revision)
            if play is not None and not self._continuation_available(play, connection, command.target_id):
                connection.rollback()
                revision = play.get("revision") if type(play.get("revision")) is int else None
                return Receipt("restore_blocked", command.target_id, revision)

            fingerprint = _fingerprint(command)
            scope = command.target_id
            existing = connection.execute(
                "SELECT fingerprint, receipt FROM command_receipts "
                "WHERE actor_id = ? AND scope = ? AND command_id = ?",
                (actor.actor_id, scope, command.command_id),
            ).fetchone()
            if existing is not None:
                connection.rollback()
                if existing["fingerprint"] != fingerprint:
                    return Receipt("idempotency_conflict", command.target_id)
                original = json.loads(existing["receipt"])
                return Receipt(
                    status=original["status"],
                    target_id=original["target_id"],
                    revision=original.get("revision"),
                    data=original.get("data", {}),
                    replayed=True,
                )

            current_revision = self._current_revision(state, command.target_id)
            if command.target_id in state["plays"]:
                if command.expected_revision != current_revision:
                    connection.rollback()
                    return Receipt("revision_conflict", command.target_id, current_revision)
            elif command.target_id == "catalog":
                if command.expected_revision is not None and command.expected_revision != current_revision:
                    connection.rollback()
                    return Receipt("revision_conflict", command.target_id, current_revision)

            # Model inference may take seconds. Release the write lock before
            # calling it, then recheck authorization, receipts and revision in
            # a fresh transaction before accepting the response.
            if (command.kind == "ask_patient" and dialogue_response is _UNPREPARED
                    and play is not None and play["status"] == "active"
                    and ("clinical" not in play or command.payload.get("use_model") is True)):
                question = command.payload.get("question")
                if not isinstance(question, str) or not question.strip():
                    connection.rollback()
                    return Receipt("invalid_command", command.target_id, play["revision"])
                if "clinical" in play:
                    try:
                        parts, unknown = clinical.interview_plan(question)
                    except ValueError:
                        connection.rollback()
                        return Receipt("invalid_command", command.target_id, play["revision"])
                    model_version=play["_private_case"]["clinical_model"]["version"]
                    contexts = [{"question": part, "topics": clinical.topic_ids(model_version)} for part in parts]
                else:
                    purpose = "dialogue"
                    facts = list(state["cases"][play["case_id"]].get("dialogue_facts", []))
                    context = {"question": question, "facts": facts, "role": "patient",
                               **({"patient_context": patient_context(play, facts)} if "physiology" in play else {})}
                connection.rollback()
                connection.close()
                connection = None
                try:
                    if "clinical" in play:
                        if not contexts:
                            results = []
                        elif getattr(self.luna, "supports_compound", False):
                            # The current gateway can classify the complete question in one call.
                            results = [self.luna.complete("clinical_dialogue_multi", {
                                "question": "; ".join(parts), "topics": clinical.topic_ids(model_version)})]
                        elif hasattr(self.luna, "complete_many"):
                            # Older running gateways accept single-topic requests. Results may
                            # arrive out of order, so only their validated topic set is used.
                            results = self.luna.complete_many("clinical_dialogue", contexts)
                        else:
                            results = [self.luna.complete("clinical_dialogue", c) for c in contexts]
                        response = clinical.model_topics(question, results, unknown, model_version)
                    else:
                        response = self.luna.complete(purpose, context)
                except Exception:
                    response = {"status": "error"}
                return self._execute(actor, command, response)

            # Only after authorization, idempotency and revision validation.
            if play is not None and "physiology" in play and play["status"] == "active":
                blob = self._checkpoint(connection, play)
                if blob is None or self.physiology is None:
                    raise PhysiologyError("restore_blocked")
                play["_pulse_blob"] = blob
                play["_pulse_connection"] = connection
            if play is not None and "platform" in play:
                try:
                    if self.provider_dispatch is None:
                        raise ValueError("provider runtime unavailable")
                    play["_provider_state"] = self._platform_dispatch(play).restore(
                        play["platform"], play["playthrough_id"], play["revision"], play["elapsed_ms"])
                except Exception as exc:
                    raise PhysiologyError("restore_blocked") from exc
                play["_provider_pending"] = {}
                play["_provider_connection"] = connection
            if play is not None and "clinical" in play:
                play["_clinical_pending"] = {}
            receipt, changed = self._dispatch(state, actor, command, dialogue_response)
            if changed and command.kind == "start_playthrough":
                started = state["plays"][receipt.data["playthrough_id"]]
                condition_id = command.payload.get("pulse_condition")
                if self.physiology is not None and started["case_id"] == "Fixture-A":
                    session = (self.physiology.open_condition(condition_id) if condition_id is not None
                               else self.physiology.open())
                    self._persist_pulse(connection, started, session, session.snapshot())
                    self._update_continuation(started)
                if self.provider_dispatch is not None and started["case_id"] == "Fixture-A" and condition_id is None:
                    try:
                        dispatch = self.provider_dispatch.for_configuration(command.payload.get("provider_configuration") or "waveform-1")
                        started["platform"] = dispatch.initialize(started["playthrough_id"], started["revision"])
                    except Exception as exc:
                        raise ProviderRuntimeError() from exc
                    self._update_continuation(started)
                if self.demo_release:
                    connection.execute("INSERT INTO local_sessions VALUES (?,?)",(started["playthrough_id"],started["case_id"]))
            if play is not None:
                for manifest, payload in play.pop("_clinical_pending", {}).values():
                    put_waveform(connection, manifest, payload)
                provider_state = play.pop("_provider_state", None)
                pending = play.pop("_provider_pending", {})
                play.pop("_provider_connection", None)
                if changed and provider_state is not None:
                    try:
                        self._platform_dispatch(play).checkpoint(play["platform"], provider_state, play["playthrough_id"], play["revision"])
                    except Exception as exc:
                        raise ProviderRuntimeError() from exc
                    for manifest, payload in pending.values():
                        put_waveform(connection, manifest, payload)
                session = play.pop("_pulse_session", None)
                blob = play.pop("_pulse_blob", None)
                play.pop("_pulse_connection", None)
                if changed and "physiology" in play:
                    if session is not None:
                        self._persist_pulse(connection, play, session, session.snapshot())
                    else:
                        play["physiology"]["revision"] = play["revision"]
                        play["physiology"]["gate_time_ms"] = play["elapsed_ms"]
                        play["physiology"]["remainder_ms"] = play["elapsed_ms"] % 20
                if changed:
                    if "shared_patient" in play:
                        patient_state.synchronize(play)
                    self._update_continuation(play)
            if changed:
                self._save_state(connection, state)
            if receipt.status in {"committed", "generation_failed"}:
                connection.execute(
                    "INSERT INTO command_receipts(actor_id, scope, command_id, fingerprint, receipt) "
                    "VALUES(?, ?, ?, ?, ?)",
                    (
                        actor.actor_id,
                        scope,
                        command.command_id,
                        fingerprint,
                        _canonical_json(
                            {
                                "status": receipt.status,
                                "target_id": receipt.target_id,
                                "revision": receipt.revision,
                                "data": dict(receipt.data),
                            }
                        ),
                    ),
                )
            connection.commit()
            return receipt
        except ProviderRuntimeError:
            if connection is not None and connection.in_transaction:
                connection.rollback()
            return Receipt("provider_failed", command.target_id)
        except PhysiologyError as exc:
            if connection is not None and connection.in_transaction:
                connection.rollback()
            return Receipt(exc.status, command.target_id)
        except ScheduleError:
            if connection is not None and connection.in_transaction:
                connection.rollback()
            return Receipt("invalid_schedule", command.target_id)
        except sqlite3.Error:
            if connection is not None and connection.in_transaction:
                connection.rollback()
            return Receipt("storage_failed", command.target_id)
        except (TypeError, ValueError, KeyError, AttributeError):
            if connection is not None and connection.in_transaction:
                connection.rollback()
            return Receipt("invalid_command", command.target_id)
        finally:
            if connection is not None:
                connection.close()

    @staticmethod
    def _checkpoint(connection, play):
        row = connection.execute("SELECT snapshot FROM physiology_checkpoints WHERE playthrough_id=?", (play["playthrough_id"],)).fetchone()
        blob = None if row is None else row[0]
        return blob if valid_checkpoint(play["physiology"],blob,play) else None

    def _persist_pulse(self, connection, play, session, blob):
        meta = metadata(play,session,blob)
        if not valid_checkpoint(meta,blob,play):
            raise PhysiologyError()
        play["physiology"] = meta
        connection.execute("INSERT OR REPLACE INTO physiology_checkpoints VALUES (?,?)",(play["playthrough_id"],blob))
        samples = {**session.samples,session.source_ms:list(session.values)}
        for t, values in samples.items():
            payload = {"schema":"physiology-observation/1","source_time_ms":t,"engine_pin":meta["engine_pin"],
                       "case_version_id":play["case_version_id"],"values":values,"quality":"model_output_unvalidated"}
            connection.execute("INSERT OR REPLACE INTO physiology_observations VALUES (?,?,?)",(play["playthrough_id"],t,_canonical_json(payload)))
        # Retain a bounded trusted history, not interpolated waveforms.
        connection.execute("DELETE FROM physiology_observations WHERE playthrough_id=? AND source_time_ms NOT IN (SELECT source_time_ms FROM physiology_observations WHERE playthrough_id=? ORDER BY source_time_ms DESC LIMIT 1200)",(play["playthrough_id"],play["playthrough_id"]))

    def _pulse_boundary(self, play, time_ms, event=None):
        if "physiology" not in play:
            return
        if event and (event.get("payload",{}).get("requires_pulse") or event["kind"]=="action_effect"):
            if time_ms % 20:
                raise PhysiologyError("unsupported_physiology_time")
            raise PhysiologyError("unsupported_physiology_event")
        if time_ms//20*20 == play["physiology"]["source_time_ms"] and "_pulse_session" not in play:
            return
        if "_pulse_session" not in play:
            meta = play["physiology"]
            session = (self.physiology.open(play["_pulse_blob"], meta["source_time_ms"], meta["condition_id"])
                       if "condition_id" in meta else self.physiology.open(play["_pulse_blob"], meta["source_time_ms"]))
            if not all(math.isclose(a,b,rel_tol=1e-8,abs_tol=1e-6)
                       for a,b in zip(session.values,play["physiology"]["values"])):
                raise PhysiologyError("restore_blocked")
            play["_pulse_session"] = session
        play["_pulse_session"].advance(time_ms,event)

    @staticmethod
    def _current_revision(state: Mapping[str, Any], target_id: str) -> int:
        if target_id == "catalog":
            return int(state["catalog_revision"])
        play = state["plays"].get(target_id)
        if play is not None:
            return int(play["revision"])
        return 0

    @staticmethod
    def _authorized_command(state: Mapping[str, Any], actor: Actor, command: Command) -> bool:
        if command.kind in {"generate_case", "generate_clinical_case"}:
            return command.target_id == "catalog" and actor.role in {"learner", "authority"}
        if command.kind == "start_playthrough":
            case_id = command.target_id.removeprefix("case:")
            return (
                command.target_id.startswith("case:")
                and case_id in state["cases"]
                and actor.role == "learner"
            )
        play = state["plays"].get(command.target_id)
        if play is None:
            return False
        if command.kind in {"release_result", "record_processing_failure", "release_platform_result"}:
            return actor.role == "authority"
        if actor.role == "authority":
            return False
        return actor.role == "learner" and actor.actor_id == play["owner_id"]

    def _dispatch(
        self, state: dict[str, Any], actor: Actor, command: Command, dialogue_response=_UNPREPARED
    ) -> tuple[Receipt, bool]:
        if command.kind == "generate_case":
            return self._generate_case(state, command)
        if command.kind == "generate_clinical_case":
            return self._generate_clinical_case(state, command)
        if command.kind == "start_playthrough":
            return self._start_playthrough(state, actor, command)
        play = state["plays"].get(command.target_id)
        if play is None:
            return Receipt("not_found", command.target_id), False
        review_commands = {"review_case", "skip_review"}
        if play["status"] != "active" and command.kind not in review_commands:
            return Receipt("encounter_complete", command.target_id, play["revision"]), False
        if play["status"] == "active" and command.kind in review_commands:
            return Receipt("review_not_available", command.target_id, play["revision"]), False
        if "clinical" in play:
            if command.kind == "cancel_clinical_investigation":
                return self._cancel_clinical_investigation(play,command)
            if command.kind in {"clinical_examine", "order_clinical_investigation", "ask_patient"}:
                return self._clinical_action(play, command, dialogue_response)
            if command.kind == "submit_diagnosis":
                return self._submit_clinical(play, command)
            if command.kind not in {"wait", "review_case", "skip_review"}:
                return Receipt("unsupported_command", command.target_id, play["revision"]), False
        if command.kind == "order_platform_investigation":
            return self._order_platform(play, command)
        if command.kind == "order_pulse_laboratory":
            return self._order_laboratory(play, command)
        if command.kind == "order_pulse_trace":
            return self._order_pulse_trace(play, command)
        if command.kind == "release_platform_result":
            return self._release_platform(play, command)
        if command.kind == "open_platform_artifact":
            return self._open_platform_artifact(play, command)
        if command.kind == "order_tests":
            return self._order_tests(play, command)
        if command.kind == "wait":
            return self._wait(play, command)
        if command.kind == "cancel_order":
            return self._cancel_order(play, command)
        if command.kind == "release_result":
            return self._release_result(play, command)
        if command.kind == "record_processing_failure":
            return self._record_processing_failure(play, command)
        if command.kind == "submit_diagnosis":
            return self._submit_diagnosis(play, command)
        if command.kind == "open_artifact":
            return self._open_artifact(play, command)
        if command.kind == "request_interpretation":
            return self._request_interpretation(play, command)
        if command.kind == "ask_patient":
            return self._ask_patient(play, state["cases"][play["case_id"]], command, dialogue_response)
        if command.kind == "review_case":
            return self._review_case(play, command)
        if command.kind == "skip_review":
            return self._skip_review(play, command)
        return Receipt("unsupported_command", command.target_id, play["revision"]), False

    def _generate_clinical_case(self, state, command):
        try:
            if "practice_version" in command.payload:
                if command.payload["practice_version"] not in clinical.PRACTICE_VERSIONS or "model_version" in command.payload:
                    raise ValueError("invalid mixed practice request")
                case = clinical.make_practice_case(command.payload.get("seed"), command.payload["practice_version"])
            else:
                case = (clinical.make_case(command.payload.get("seed"), command.payload["model_version"])
                        if "model_version" in command.payload else clinical.make_case(command.payload.get("seed")))
        except (ValueError, TypeError):
            return Receipt("invalid_command", command.target_id), False
        case_id = case["case_id"]
        if case_id in state["cases"]:
            if state["cases"][case_id] != case:
                return Receipt("case_conflict", command.target_id, state["catalog_revision"]), False
            return Receipt("case_exists", command.target_id, state["catalog_revision"], {"case_id": case_id}), False
        state["cases"][case_id] = case
        state["catalog_revision"] += 1
        state["publication_count"] += 1
        state["catalog_events"].append({
            "event_id": f"catalog-{state['catalog_revision']}", "clinical_time_ms": 0,
            "event_sequence": state["catalog_revision"], "phase": 6, "kind": "case_published",
            "subject_id": case_id, "payload": {"case_version_id": case["case_version_id"]},
        })
        return Receipt("committed", command.target_id, state["catalog_revision"],
                       {"case_id": case_id, "case_version_id": case["case_version_id"]}), True

    def _generate_case(
        self, state: dict[str, Any], command: Command
    ) -> tuple[Receipt, bool]:
        case_id = command.payload.get("case_id", "")
        mandatory_evidence = command.payload.get("mandatory_evidence")
        if not isinstance(case_id, str) or not case_id or not isinstance(mandatory_evidence, bool):
            return Receipt("invalid_command", command.target_id), False
        if not mandatory_evidence:
            state["generation_attempts"] = state.get("generation_attempts", []) + [
                {"case_id": case_id, "status": "generation_failed", "reason": "mandatory_evidence_missing"}
            ]
            state["catalog_revision"] += 1
            return (
                Receipt(
                    "generation_failed",
                    command.target_id,
                    state["catalog_revision"],
                    {"reason": "mandatory_evidence_missing"},
                ),
                True,
            )
        if case_id in state["cases"]:
            return Receipt("case_exists", command.target_id, state["catalog_revision"]), False

        version_id = f"{case_id}:v1"
        state["cases"][case_id] = {
            "case_id": case_id,
            "case_version_id": version_id,
            "schema_version": 1,
            "initial_state": {"x": 1},
            "trajectory": [{"time_ms": 5000, "x": 2}, {"time_ms": 11000, "x": 3}],
            "reference_key": ["DX-A"],
            "reference_differential": ["DX-A", "DX-B"],
            "valid_alternatives": ["DX-B"],
            "investigations": json.loads(_canonical_json(FIXTURE_INVESTIGATIONS)),
            "dialogue_mode": "luna_required",
            "dialogue_facts": [
                {
                    "fact_id": "subjective-prior-episodes",
                    "text": "The patient recalls one prior fictional episode.",
                    "source": "subjective_report",
                }
            ],
            "published": True,
        }
        state["catalog_revision"] += 1
        state["publication_count"] += 1
        state.setdefault("generation_attempts", []).append(
            {"case_id": case_id, "status": "published", "case_version_id": version_id}
        )
        event = {
            "event_id": f"catalog-{state['catalog_revision']}",
            "clinical_time_ms": 0,
            "event_sequence": state["catalog_revision"],
            "phase": 6,
            "kind": "case_published",
            "subject_id": case_id,
            "payload": {"case_version_id": version_id},
        }
        state["catalog_events"].append(event)
        return (
            Receipt(
                "committed",
                command.target_id,
                state["catalog_revision"],
                {"case_id": case_id, "case_version_id": version_id},
            ),
            True,
        )

    def _start_playthrough(
        self, state: dict[str, Any], actor: Actor, command: Command
    ) -> tuple[Receipt, bool]:
        case_id = command.target_id.removeprefix("case:")
        playthrough_id = command.payload.get("playthrough_id", "")
        configuration = command.payload.get("provider_configuration")
        condition_id = command.payload.get("pulse_condition")
        if condition_id is not None:
            if (case_id != "Fixture-A" or configuration is not None or self.physiology is None
                    or not self.physiology.verify_available()):
                return Receipt("unsupported_physiology", command.target_id), False
            try:
                pulse_conditions.descriptor(condition_id)
            except (OSError, KeyError, TypeError, ValueError):
                return Receipt("invalid_command", command.target_id), False
        if configuration is not None:
            if self.provider_dispatch is None or case_id != "Fixture-A":
                return Receipt("invalid_command", command.target_id), False
            try:
                self.provider_dispatch.for_configuration(configuration)
            except (ValueError, TypeError):
                return Receipt("invalid_command", command.target_id), False
        if (
            not isinstance(playthrough_id, str)
            or not playthrough_id
            or playthrough_id == "catalog"
            or playthrough_id.startswith("case:")
            or case_id not in state["cases"]
        ):
            return Receipt("invalid_command", command.target_id), False
        if state["cases"][case_id].get("dialogue_mode", "luna_required") == "canned_only":
            return Receipt("legacy_case_not_playable", command.target_id), False
        if playthrough_id in state["plays"]:
            return Receipt("playthrough_exists", command.target_id), False
        case = state["cases"][case_id]
        if clinical.unsupported_model_version({"_private_case": case}):
            return Receipt("unsupported_model_version", command.target_id), False
        play = {
            "playthrough_id": playthrough_id,
            "owner_id": actor.actor_id,
            "case_id": case_id,
            "case_version_id": case["case_version_id"],
            "_private_case": dict(case),
            "revision": 0,
            "elapsed_ms": 0,
            "status": "active",
            "state": dict(case["initial_state"]),
            "orders": {},
            "acquisitions": {},
            "results": {},
            "disclosures": [],
            "dialogue_history": [],
            "interpretation_aids": [],
            "artifact_views": [],
            "submission": None,
            "debrief": None,
            "review": None,
            "schedule": [],
            "next_schedule_ordinal": 1,
            "next_event_sequence": 1,
            "events": [],
            "continuation": {},
        }
        if "clinical_model" in case:
            play["clinical"] = clinical.initialize()
            patient_state.synchronize(play)
        self._append_event(
            play,
            clinical_time_ms=0,
            phase=1,
            kind="case_initialized",
            subject_id=playthrough_id,
            payload={"case_version_id": case["case_version_id"], **({"x": play["state"]["x"]} if "x" in play["state"] else {})},
        )
        for transition in case["trajectory"]:
            self._schedule(
                play,
                transition["time_ms"],
                1,
                "disease_transition",
                f"case-state:{playthrough_id}",
                {"x": transition["x"]},
            )
        self._update_continuation(play)
        state["plays"][playthrough_id] = play
        return (
            Receipt("committed", command.target_id, 0, {"playthrough_id": playthrough_id}),
            True,
        )

    def _platform_dispatch(self, play):
        if self.provider_dispatch is None:
            raise ValueError("provider runtime unavailable")
        return self.provider_dispatch.for_configuration(play["platform"]["configuration_id"])

    def _order_platform(self, play, command):
        if "platform" not in play or self.provider_dispatch is None:
            return Receipt("unsupported_command", command.target_id, play["revision"]), False
        payload = command.payload
        if set(payload) != {"order_id", "investigation_id", "version"}:
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        order_id, investigation, version = (payload[k] for k in ("order_id", "investigation_id", "version"))
        for value in (order_id, investigation, version):
            require_valid("Identifier", value)
        platform = play["platform"]
        if order_id in platform["orders"]:
            return Receipt("order_exists", command.target_id, play["revision"]), False
        if len(platform["orders"]) >= 64:
            return Receipt("capacity_exceeded", command.target_id, play["revision"]), False
        definition = self._platform_dispatch(play).definition(investigation, version)
        if definition is None:
            return Receipt("unsupported_investigation", command.target_id, play["revision"]), False
        now = play["elapsed_ms"]
        capture = now + definition["collection_delay_ms"]
        process = capture + definition["processing_delay_ms"]
        release = process + definition["release_delay_ms"]
        if release > MAX_CLINICAL_TIME_MS:
            return Receipt("clock_overflow", command.target_id, play["revision"]), False
        platform["orders"][order_id] = {"investigation_id": investigation, "version": version,
            "ordered_at_ms": now, "capture_at_ms": capture, "process_at_ms": process,
            "release_at_ms": release, "status": "ordered", "validated": False,
            "result": None, "manifests": {}}
        self._append_event(play, now, 2, "provider_ordered", order_id,
                           {"investigation_id": investigation, "version": version})
        self._schedule(play, capture, 3, "provider_capture", order_id, {})
        self._schedule(play, process, 4, "provider_process", order_id, {})
        if definition["release_policy"] == "automatic":
            self._schedule(play, release, 5, "provider_release", order_id, {})
        if not self._advance(play, now):
            return Receipt("processing_blocked", command.target_id, play["revision"], {"committed_time_ms": now}), False
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"order_id": order_id}), True

    def _order_laboratory(self, play, command):
        if ("physiology" not in play or self.physiology is None or not self.physiology.verify_available()
                or set(command.payload) != {"order_id", "panel_id"} or not isinstance(command.payload["panel_id"], str)
                or command.payload["panel_id"] not in laboratory.PANELS):
            return Receipt("unsupported_investigation", command.target_id, play["revision"]), False
        order_id = command.payload["order_id"]
        require_valid("Identifier", order_id)
        orders = play.setdefault("laboratory", {"schema": "pulse-laboratory-orders/1", "orders": {}})["orders"]
        if order_id in orders:
            return Receipt("order_exists", command.target_id, play["revision"]), False
        if len(orders) >= 32:
            return Receipt("capacity_exceeded", command.target_id, play["revision"]), False
        now = play["elapsed_ms"]
        if now + 3000 > MAX_CLINICAL_TIME_MS:
            return Receipt("clock_overflow", command.target_id, play["revision"]), False
        orders[order_id] = {"panel_id": command.payload["panel_id"], "ordered_at_ms": now, "capture_at_ms": now + 1000,
                            "process_at_ms": now + 2000, "release_at_ms": now + 3000, "status": "ordered",
                            "validated": False, "sample": None, "released_at_ms": None}
        self._append_event(play, now, 2, "laboratory_ordered", order_id, {"panel_id": command.payload["panel_id"]})
        for offset, phase, kind in ((1000, 3, "laboratory_capture"), (2000, 4, "laboratory_process"),
                                    (3000, 5, "laboratory_release")):
            self._schedule(play, now + offset, phase, kind, order_id, {})
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"order_id": order_id}), True

    def _order_pulse_trace(self, play, command):
        if ("physiology" not in play or self.physiology is None or not self.physiology.verify_available()
                or set(command.payload) != {"order_id", "trace_id"}
                or not isinstance(command.payload["trace_id"], str)
                or command.payload["trace_id"] not in pulse_traces.SPECS):
            return Receipt("unsupported_investigation", command.target_id, play["revision"]), False
        order_id, trace_id = command.payload["order_id"], command.payload["trace_id"]
        require_valid("Identifier", order_id)
        orders = play.setdefault("pulse_investigations", {"schema": pulse_traces.VERSION, "orders": {}, "views": []})["orders"]
        if order_id in orders:
            return Receipt("order_exists", command.target_id, play["revision"]), False
        if len(orders) >= 16 or play["elapsed_ms"] + 5000 > MAX_CLINICAL_TIME_MS:
            return Receipt("capacity_exceeded", command.target_id, play["revision"]), False
        order = pulse_traces.start(play["_pulse_connection"], play, order_id, trace_id)
        orders[order_id] = order
        now = play["elapsed_ms"]
        self._append_event(play, now, 2, "pulse_trace_ordered", order_id, {"trace_id": trace_id})
        for field, phase, kind in (("capture_at_ms", 3, "pulse_trace_capture"),
                                   ("process_at_ms", 4, "pulse_trace_process"),
                                   ("release_at_ms", 5, "pulse_trace_release")):
            self._schedule(play, order[field], phase, kind, order_id, {})
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"order_id": order_id}), True

    def _process_pulse_trace(self, play, kind, order_id, time_ms):
        order = play["pulse_investigations"]["orders"][order_id]
        if order["status"] in {"cancelled", "unavailable"}:
            return True
        if kind == "pulse_trace_capture":
            if order["status"] != "ordered" or time_ms != order["capture_at_ms"]:
                raise ValueError("Pulse capture out of sequence")
            session = play.get("_pulse_session")
            if session is None:
                raise PhysiologyError("restore_blocked")
            pulse_traces.capture(play["_pulse_connection"], self.physiology, play, order_id, order,
                                 session.source_ms, session.values)
        elif kind == "pulse_trace_process":
            if order["status"] != "processing" or time_ms != order["process_at_ms"]:
                raise ValueError("Pulse processing out of sequence")
            get_waveform(play["_pulse_connection"], order["manifest"])
        else:
            if order["status"] != "processing" or time_ms != order["release_at_ms"]:
                raise ValueError("Pulse release out of sequence")
            get_waveform(play["_pulse_connection"], order["manifest"])
            order["manifest"].update(visibility="released", released_at_ms=time_ms)
            order.update(status="released", released_at_ms=time_ms)
        self._append_event(play, time_ms, {"pulse_trace_capture": 3, "pulse_trace_process": 4,
                                         "pulse_trace_release": 5}[kind], kind, order_id, {})
        return True

    def _process_laboratory(self, play, kind, order_id, time_ms):
        order = play["laboratory"]["orders"][order_id]
        if order["status"] == "cancelled":
            return True
        if kind == "laboratory_capture":
            if order["status"] != "ordered":
                raise ValueError("laboratory capture out of sequence")
            session = play.get("_pulse_session")
            if session is not None:
                blob, source_ms, vitals = session.snapshot(), session.source_ms, session.values
            else:
                meta = play["physiology"]
                blob, source_ms, vitals = play["_pulse_blob"], meta["source_time_ms"], meta["values"]
            order["sample"] = laboratory.capture(self.physiology, blob, source_ms, vitals, play["playthrough_id"],
                play["case_version_id"], order_id, play["revision"] + 1, time_ms, order["panel_id"], play["physiology"]["profile"])
            order["status"] = "processing"
        elif kind == "laboratory_process":
            if order["status"] != "processing" or order["sample"] is None:
                raise ValueError("laboratory processing out of sequence")
            order["validated"] = True
        else:
            if order["status"] != "processing" or not order["validated"] or time_ms != order["release_at_ms"]:
                raise ValueError("laboratory release out of sequence")
            # The next committed revision will include this sample.
            check_play = {**play, "revision": play["revision"] + 1}
            laboratory.validate_sample(order["sample"], check_play, order_id, order)
            order["status"], order["released_at_ms"] = "released", time_ms
        self._append_event(play, time_ms, {"laboratory_capture": 3, "laboratory_process": 4,
                                         "laboratory_release": 5}[kind], kind, order_id, {})
        return True

    def _provider_boundary(self, play, target_ms):
        if "platform" not in play:
            return
        state = play["_provider_state"]
        dispatcher = self._platform_dispatch(play)
        provider = dispatcher.provider
        limit = dispatcher.manifest["resource_limits"]["max_advance_ms"]
        try:
            if limit <= 0 or state.time_ms > target_ms:
                raise ValueError("invalid provider clock")
            while state.time_ms < target_ms:
                expected = min(target_ms, state.time_ms + limit)
                candidate = provider.propose_advance(state, expected)
                if (candidate.time_ms != expected or any(getattr(candidate, key) != getattr(state, key)
                        for key in ("provider_id", "provider_version", "profile_id", "profile_version", "seed"))):
                    raise ValueError("invalid provider advance")
                state = candidate
        except Exception as exc:
            raise ProviderRuntimeError() from exc
        play["_provider_state"] = state

    def _process_provider_event(self, play, kind, order_id, time_ms):
        order = play["platform"]["orders"].get(order_id)
        if order is None or order["status"] in {"cancelled", "failed", "unavailable"}:
            return True
        if kind == "provider_capture":
            if order["status"] != "ordered":
                raise ValueError("provider capture out of sequence")
            definition = self._platform_dispatch(play).definition(order["investigation_id"], order["version"])
            if definition is None:
                raise PhysiologyError("restore_blocked")
            request, result, artifacts = self._platform_dispatch(play).acquire(
                play["_provider_state"], definition, play["playthrough_id"], play["revision"] + 1, order_id)
            order["request"] = request
            order["result"] = result
            if result["status"] != "available":
                order["status"] = self._platform_dispatch(play).failure_status(definition)
                play["schedule"] = [event for event in play["schedule"] if not (
                    event["subject_id"] == order_id and event["kind"] in {"provider_process", "provider_release"})]
                self._append_event(play, time_ms, 3, "provider_failed", order_id,
                                   {"acquisition_id": request["acquisition_id"], "disposition": order["status"]})
                return True
            order["manifests"] = {key: pair[0] for key, pair in artifacts.items()}
            play["_provider_pending"].update(artifacts)
            order["status"] = "processing"
            self._append_event(play, time_ms, 3, "provider_acquired", order_id,
                               {"acquisition_id": request["acquisition_id"]})
        elif kind == "provider_process":
            if order["status"] != "processing":
                raise ValueError("provider processing out of sequence")
            order["validated"] = True
            self._append_event(play, time_ms, 4, "provider_validated", order_id,
                               {"acquisition_id": order["request"]["acquisition_id"]})
        else:
            self._commit_platform_release(play, order_id, order, time_ms)
        return True

    def _commit_platform_release(self, play, order_id, order, time_ms):
        if not order["validated"]:
            raise ValueError("provider result has not been validated")
        for key, manifest in order["manifests"].items():
            if key not in play["_provider_pending"]:
                try:
                    get_waveform(play["_provider_connection"], manifest)
                except ValueError as exc:
                    raise PhysiologyError("corrupt_artifact") from exc
        self._platform_dispatch(play).release(order, time_ms)
        self._append_event(play, time_ms, 5, "provider_released", order_id,
                           {"acquisition_id": order["request"]["acquisition_id"]})

    def _release_platform(self, play, command):
        if "platform" not in play or set(command.payload) != {"order_id"}:
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        order_id = command.payload["order_id"]
        require_valid("Identifier", order_id)
        order = play["platform"]["orders"].get(order_id)
        if (order is None or order["status"] != "processing" or not order["validated"]
                or play["elapsed_ms"] < order["release_at_ms"]):
            return Receipt("release_not_eligible", command.target_id, play["revision"]), False
        self._commit_platform_release(play, order_id, order, play["elapsed_ms"])
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"order_id": order_id}), True

    def _open_platform_artifact(self, play, command):
        if set(command.payload) == {"artifact_id"} and "pulse_investigations" in play:
            artifact_id = command.payload["artifact_id"]
            require_valid("Identifier", artifact_id)
            traces = play["pulse_investigations"]
            for order_id, order in traces["orders"].items():
                manifest = order["manifest"]
                if order["status"] != "released" or manifest["artifact_id"] != artifact_id:
                    continue
                get_waveform(play["_pulse_connection"], manifest)
                if len(traces["views"]) >= 1024:
                    return Receipt("capacity_exceeded", command.target_id, play["revision"]), False
                view = {"artifact_id": artifact_id, "order_id": order_id,
                        "acquisition_id": manifest["acquisition_id"], "at_ms": play["elapsed_ms"]}
                traces["views"].append(view)
                self._append_event(play, play["elapsed_ms"], 6, "pulse_trace_opened", artifact_id, view)
                play["revision"] += 1
                return Receipt("committed", command.target_id, play["revision"], view), True
        if "platform" not in play or set(command.payload) != {"artifact_id"}:
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        artifact_id = command.payload["artifact_id"]
        require_valid("Identifier", artifact_id)
        for order_id, order in play["platform"]["orders"].items():
            manifest = order["manifests"].get(artifact_id)
            if manifest is None or order["status"] != "released" or manifest["visibility"] != "released":
                continue
            try:
                get_waveform(play["_provider_connection"], manifest)
            except ValueError as exc:
                raise PhysiologyError("corrupt_artifact") from exc
            view = {"artifact_id": artifact_id, "order_id": order_id,
                    "acquisition_id": order["request"]["acquisition_id"], "at_ms": play["elapsed_ms"]}
            views = play["platform"].setdefault("views", [])
            if len(views) >= 1024:
                return Receipt("capacity_exceeded", command.target_id, play["revision"]), False
            views.append(view)
            self._append_event(play, play["elapsed_ms"], 6, "provider_artifact_opened", artifact_id, view)
            play["revision"] += 1
            return Receipt("committed", command.target_id, play["revision"], view), True
        return Receipt("withheld", command.target_id, play["revision"]), False

    def _platform_evidence(self, play):
        """Snapshot verified, released acquisitions at the submission boundary."""
        evidence = []
        for order_id, order in play["platform"]["orders"].items():
            if order["status"] != "released":
                continue
            request = order["request"]
            for artifact_id, manifest in sorted(order["manifests"].items()):
                if manifest["visibility"] != "released" or manifest["released_at_ms"] > play["elapsed_ms"]:
                    raise ValueError("unreleased platform evidence")
                try:
                    get_waveform(play["_provider_connection"], manifest)
                except ValueError as exc:
                    raise PhysiologyError("corrupt_artifact") from exc
                kind = {"u16le-volume": "volume", "u16le-cine": "cine"}.get(manifest["format"], "waveform")
                evidence.append({"kind": kind, "artifact_id": artifact_id, "order_id": order_id,
                    "investigation_id": order["investigation_id"], "investigation_version": order["version"],
                    "acquisition_id": request["acquisition_id"], "source_revision": request["source_revision"],
                    "acquired_at_ms": manifest["acquired_at_ms"], "released_at_ms": manifest["released_at_ms"],
                    "sha256": manifest["sha256"], "provenance_id": manifest["provenance_id"],
                    "provider_id": request["provider_id"], "provider_version": request["provider_version"]})
            for observation in order["result"]["observations"]:
                if observation["released_at_ms"] is None or observation["released_at_ms"] > play["elapsed_ms"]:
                    raise ValueError("unreleased platform observation")
                evidence.append({"kind": "observation", "observation_id": observation["observation_id"],
                    "order_id": order_id, "investigation_id": order["investigation_id"],
                    "investigation_version": order["version"], "acquisition_id": request["acquisition_id"],
                    "source_revision": request["source_revision"], "acquired_at_ms": observation["acquired_at_ms"],
                    "released_at_ms": observation["released_at_ms"], "code": observation["code"],
                    "value": observation["value"], "unit": observation["unit"]})
        return evidence

    def _order_tests(
        self, play: dict[str, Any], command: Command
    ) -> tuple[Receipt, bool]:
        items = command.payload.get("items")
        if not isinstance(items, list) or not items:
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        investigations = play["_private_case"].get("investigations", {})
        new_items: list[tuple[str, str, Mapping[str, Any] | None, str]] = []
        for item in items:
            if not isinstance(item, dict):
                return Receipt("invalid_command", command.target_id, play["revision"]), False
            item_id, kind = item.get("item_id"), item.get("kind")
            if "capability" in item or not set(item).issubset({"item_id", "kind"}):
                return Receipt("invalid_command", command.target_id, play["revision"]), False
            if (
                not isinstance(item_id, str)
                or not item_id.strip()
                or not isinstance(kind, str)
                or kind not in {"point", "trace"}
            ):
                return Receipt("invalid_command", command.target_id, play["revision"]), False
            if item_id in play["orders"] or any(item_id == seen_id for seen_id, _, _, _ in new_items):
                return Receipt("item_exists", command.target_id, play["revision"]), False
            definition = investigations.get(item_id)
            if definition is not None and kind != definition["kind"]:
                return Receipt("investigation_mismatch", command.target_id, play["revision"]), False
            capability = "unsupported" if definition is None else definition["capability"]
            if capability == "supported":
                first_time = int(definition["capture_at_ms"])
                if first_time < play["elapsed_ms"]:
                    return Receipt("acquisition_window_closed", command.target_id, play["revision"]), False
            new_items.append((item_id, kind, definition, capability))

        order_time = play["elapsed_ms"]
        for item_id, kind, definition, capability in new_items:
            order = {
                "item_id": item_id,
                "kind": kind,
                "status": "ordered",
                "ordered_at_ms": order_time,
                "acquisition_id": None,
                "acquisition_ids": [],
                "capture_at_ms": None if definition is None else definition.get("capture_at_ms"),
                "eligible_at_ms": None if definition is None else definition.get("eligible_at_ms"),
                "failure_cause": None,
                "release_at_ms": None if definition is None else definition.get("release_at_ms"),
                "release_policy": "none" if definition is None else definition.get("release_policy", "none"),
                "cancel_before_ms": None if definition is None else definition.get("cancel_before_ms"),
                "capability": capability,
                "result": None,
                **FIXTURE_VERSIONS,
            }
            if definition is not None and definition.get("assessment") is not None:
                order["assessment_template"] = dict(definition["assessment"])
            play["orders"][item_id] = order
            self._append_event(
                play,
                clinical_time_ms=order_time,
                phase=2,
                kind="order_placed",
                subject_id=item_id,
                payload={"kind": kind, "investigation_version": order["investigation_version"], "capability": capability},
            )
        for item_id, kind, definition, capability in new_items:
            if capability != "supported":
                cause = "no_registered_capability" if definition is None else definition.get("cause", "unavailable_in_context")
                self._schedule(
                    play,
                    order_time,
                    4,
                    "terminal_disposition",
                    item_id,
                    {"status": capability, "cause": cause},
                )
                continue
            if kind == "trace":
                for offset in definition["sample_offsets_ms"]:
                    self._schedule(
                        play,
                        definition["capture_at_ms"] + offset,
                        3,
                        "trace_sample",
                        item_id,
                        {"sample_offset_ms": offset, "is_endpoint": offset == 2},
                    )
                processing_time = int(definition["processing_at_ms"])
            else:
                capture_time = int(definition["capture_at_ms"])
                self._schedule(play, capture_time, 3, "point_capture", item_id, {})
                processing_time = int(definition["processing_at_ms"])
            self._schedule(play, processing_time, 4, "process_result", item_id, {})
        if not self._advance(play, order_time):
            return Receipt("processing_blocked", command.target_id, play["revision"], {"committed_time_ms": order_time}), False
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"ordered": [i for i, _, _, _ in new_items]}), True

    def _wait(
        self, play: dict[str, Any], command: Command
    ) -> tuple[Receipt, bool]:
        duration = command.payload.get("duration_ms")
        if isinstance(duration, bool) or not isinstance(duration, int) or duration < 0:
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        target = play["elapsed_ms"] + duration
        if target > MAX_CLINICAL_TIME_MS:
            return Receipt("clock_overflow", command.target_id, play["revision"]), False
        previous_time = play["elapsed_ms"]
        if "physiology" in play and duration > MAX_WAIT_MS:
            raise PhysiologyError("unsupported_physiology_time")
        if self.demo_release:
            order = play["orders"].get("T")
            if order and order["status"] == "ready_withheld" and not any(e["kind"] == "automatic_release" and e["subject_id"] == "T" for e in play["schedule"]):
                self._schedule(play,max(previous_time,9000),5,"automatic_release","T",{})
        if not self._advance(play, target):
            return Receipt(
                "processing_blocked",
                command.target_id,
                play["revision"],
                {"committed_time_ms": previous_time},
            ), False
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"elapsed_ms": target}), True

    def _advance(self, play: dict[str, Any], target_ms: int) -> bool:
        last_time: int | None = None
        count_at_timestamp = 0
        while True:
            scheduled = self.scheduler.next_due(play["schedule"], target_ms)
            if scheduled is None:
                break
            play["schedule"] = [
                event for event in play["schedule"] if event["ordinal"] != scheduled["ordinal"]
            ]
            if scheduled["time_ms"] == last_time:
                count_at_timestamp += 1
            else:
                last_time = scheduled["time_ms"]
                count_at_timestamp = 1
            self.scheduler.check_chain(count_at_timestamp)
            self._provider_boundary(play, scheduled["time_ms"])
            self._pulse_boundary(play,scheduled["time_ms"],scheduled)
            play["elapsed_ms"] = scheduled["time_ms"]
            if "shared_patient" in play:
                patient_state.synchronize(play)
            play["_scheduler_cursor"] = {
                "time_ms": scheduled["time_ms"],
                "phase": scheduled["phase"],
            }
            try:
                processed = self._process_scheduled(play, scheduled)
            finally:
                play.pop("_scheduler_cursor", None)
            if not processed:
                return False
        self._provider_boundary(play, target_ms)
        self._pulse_boundary(play,target_ms)
        play["elapsed_ms"] = target_ms
        if "shared_patient" in play:
            patient_state.synchronize(play)
        return True

    def _process_scheduled(self, play: dict[str, Any], scheduled: Mapping[str, Any]) -> bool:
        time_ms = int(scheduled["time_ms"])
        kind = str(scheduled["kind"])
        subject_id = str(scheduled["subject_id"])
        payload = dict(scheduled["payload"])
        if kind in {"clinical_capture", "clinical_release"}:
            return self._process_clinical(play, kind, subject_id, time_ms)
        if kind in {"provider_capture", "provider_process", "provider_release"}:
            return self._process_provider_event(play, kind, subject_id, time_ms)
        if kind in {"laboratory_capture", "laboratory_process", "laboratory_release"}:
            return self._process_laboratory(play, kind, subject_id, time_ms)
        if kind in {"pulse_trace_capture", "pulse_trace_process", "pulse_trace_release"}:
            return self._process_pulse_trace(play, kind, subject_id, time_ms)
        if kind == "disease_transition":
            play["state"].update(payload)
            self._append_event(play, time_ms, 1, kind, subject_id, payload)
            return True

        order = play["orders"].get(subject_id)
        if order is None or order["status"] in {
            "cancelled", "closed_at_submission", "failed", "unsupported", "unavailable", "released"
        }:
            return True

        if kind == "terminal_disposition":
            order["status"] = payload["status"]
            order["failure_cause"] = payload["cause"]
            self._append_event(play, time_ms, 4, "item_disposition_recorded", subject_id, payload)
            return True

        if kind == "point_capture":
            acquisition_id = f"acq-{play['playthrough_id']}-{subject_id}"
            acquisition = {
                "acquisition_id": acquisition_id,
                "item_id": subject_id,
                "kind": "point",
                "captured_at_ms": time_ms,
                "complete": True,
                "value": int(play["state"]["x"]),
                **{name: order[name] for name in ("investigation_version", "adapter_version", "validation_policy_version", "model_version")},
            }
            acquisition["input_hash"] = self._acquisition_hash(play, acquisition)
            play["acquisitions"][subject_id] = acquisition
            order["acquisition_id"] = acquisition_id
            order["acquisition_ids"] = [acquisition_id]
            order["status"] = "processing"
            self._append_event(
                play,
                time_ms,
                3,
                "point_captured",
                subject_id,
                {
                    "acquisition_id": acquisition_id,
                    "input_hash": acquisition["input_hash"],
                    "investigation_version": order["investigation_version"],
                    "adapter_version": order["adapter_version"],
                    "validation_policy_version": order["validation_policy_version"],
                    "value": acquisition["value"],
                },
            )
            return True

        if kind == "trace_sample":
            acquisition_id = f"acq-{play['playthrough_id']}-{subject_id}"
            acquisition = play["acquisitions"].setdefault(
                subject_id,
                {
                    "acquisition_id": acquisition_id,
                    "item_id": subject_id,
                    "kind": "trace",
                    "captured_at_ms": int(order["capture_at_ms"]),
                    "complete": False,
                    "samples": [],
                    **{name: order[name] for name in ("investigation_version", "adapter_version", "validation_policy_version", "model_version")},
                },
            )
            value = int(play["state"]["x"])
            acquisition["samples"].append(
                {"offset_ms": payload["sample_offset_ms"], "time_ms": time_ms, "value": value}
            )
            order["acquisition_id"] = acquisition_id
            order["acquisition_ids"] = [acquisition_id]
            order["status"] = "collecting" if not payload["is_endpoint"] else "processing"
            event_payload: dict[str, Any] = {
                "acquisition_id": acquisition_id,
                "offset_ms": payload["sample_offset_ms"],
                "value": value,
            }
            if payload["is_endpoint"]:
                acquisition["complete"] = True
                acquisition["input_hash"] = self._acquisition_hash(play, acquisition)
                event_payload.update(
                    {
                        "input_hash": acquisition["input_hash"],
                        "investigation_version": order["investigation_version"],
                        "adapter_version": order["adapter_version"],
                        "validation_policy_version": order["validation_policy_version"],
                    }
                )
            self._append_event(play, time_ms, 3, "trace_sample", subject_id, event_payload)
            return True

        if kind == "process_result":
            acquisition = play["acquisitions"].get(subject_id)
            if acquisition is None or not acquisition.get("complete"):
                return False
            disposition = order.get("failure_disposition")
            if disposition is not None:
                order["status"] = "failed"
                order["failure_cause"] = disposition["cause"]
                order["validation"] = {"policy_version": order["validation_policy_version"], "outcome": "not_run"}
                self._append_event(
                    play,
                    time_ms,
                    4,
                    "result_failed",
                    subject_id,
                    {"cause": order["failure_cause"], "acquisition_id": acquisition["acquisition_id"], "disposition_recorded_at_ms": disposition["recorded_at_ms"]},
                )
                return True
            versions = {name: order[name] for name in ("investigation_version", "adapter_version", "validation_policy_version")}
            candidate = self.worker.get_candidate(play["playthrough_id"], subject_id, acquisition, versions)
            if candidate is None or not self._candidate_matches(candidate, play, order, acquisition):
                return False
            if candidate.outcome == "failed":
                order["status"] = "failed"
                order["failure_cause"] = (
                    candidate.failure_cause
                    if isinstance(candidate.failure_cause, str) and candidate.failure_cause in WORKER_FAILURE_CAUSES
                    else "worker_failed"
                )
                order["validation"] = {"policy_version": order["validation_policy_version"], "outcome": "not_run"}
                self._append_event(
                    play,
                    time_ms,
                    4,
                    "result_failed",
                    subject_id,
                    {"cause": order["failure_cause"], "acquisition_id": acquisition["acquisition_id"]},
                )
                return True
            if candidate.outcome != "ready":
                return False
            validation = self._validate_candidate(candidate, acquisition, order)
            if validation["outcome"] == "reject":
                order["status"] = "failed"
                order["failure_cause"] = "validation_rejected"
                order["validation"] = validation
                self._append_event(
                    play,
                    time_ms,
                    4,
                    "validation_rejected",
                    subject_id,
                    {"acquisition_id": acquisition["acquisition_id"], "reason": validation["reason"]},
                )
                return True
            eligible_at = int(order["eligible_at_ms"])
            candidate_result = dict(candidate.result)
            if acquisition["kind"] == "point":
                validated_payload = {"value": candidate_result["value"], "units": "fixture-unit"}
            else:
                validated_payload = {
                    "samples": list(candidate_result["samples"]),
                    "units": "fixture-unit",
                    "media_available": candidate_result.get("media_available", True),
                }
                if "display_waveform" in candidate_result:
                    validated_payload["display_waveform"] = dict(candidate_result["display_waveform"])
                if validation["outcome"] == "limited":
                    validated_payload["sample_offsets"] = list(candidate_result["sample_offsets"])
                else:
                    validated_payload["sample_offsets"] = [sample["offset_ms"] for sample in acquisition["samples"]]
            result = {
                **validated_payload,
                "item_id": subject_id,
                "acquisition_id": acquisition["acquisition_id"],
                "collected_at_ms": acquisition["captured_at_ms"],
                "processed_at_ms": time_ms,
                "eligible_at_ms": eligible_at,
                "quality": "limited" if validation["outcome"] == "limited" else "valid",
                "validation": validation,
                "provenance": {
                    "investigation_version": order["investigation_version"],
                    "adapter_version": order["adapter_version"],
                    "input_hash": acquisition["input_hash"],
                },
            }
            if acquisition["kind"] == "trace":
                result["primary_media_available"] = bool(candidate.result.get("media_available", True))
                if not result["primary_media_available"]:
                    offsets = result.get("sample_offsets", [0, 1, 2][: len(result["samples"])])
                    result["accessible_text"] = (
                        "Trace samples: "
                        + ", ".join(
                            f"offset {offset} ms = {value} fixture-units"
                            for offset, value in zip(offsets, result["samples"])
                        )
                        + "."
                    )
            if order.get("assessment_template") is not None:
                if validation["outcome"] == "pass":
                    order["validated_assessment"] = {
                        **dict(order["assessment_template"]),
                        "study_id": acquisition["acquisition_id"],
                    }
                else:
                    order["validated_assessment"] = {"status": "unavailable", "study_id": acquisition["acquisition_id"]}
            order["status"] = "ready_withheld"
            order["eligible_at_ms"] = eligible_at
            order["result"] = result
            self._append_event(
                play,
                time_ms,
                4,
                "result_validated",
                subject_id,
                {
                    "acquisition_id": acquisition["acquisition_id"],
                    "validation_outcome": validation["outcome"],
                    "quality": result["quality"],
                },
            )
            if order["release_policy"] == "automatic":
                self._schedule(play, int(order["release_at_ms"]), 5, "automatic_release", subject_id, {})
            elif self.demo_release and subject_id == "T":
                self._schedule(play, max(9000,eligible_at), 5, "automatic_release", subject_id, {})
            return True

        if kind == "automatic_release":
            if order["status"] == "ready_withheld":
                self._commit_release(play, order, time_ms)
            return True
        return True

    @staticmethod
    def _candidate_matches(
        candidate: WorkerCandidate,
        play: Mapping[str, Any],
        order: Mapping[str, Any],
        acquisition: Mapping[str, Any],
    ) -> bool:
        return (
            candidate.playthrough_id == play["playthrough_id"]
            and candidate.item_id == order["item_id"]
            and candidate.acquisition_id == acquisition["acquisition_id"]
            and candidate.input_hash == acquisition["input_hash"]
            and candidate.investigation_version == order["investigation_version"]
            and candidate.adapter_version == order["adapter_version"]
            and candidate.validation_policy_version == order["validation_policy_version"]
        )

    @staticmethod
    def _validate_candidate(
        candidate: WorkerCandidate,
        acquisition: Mapping[str, Any],
        order: Mapping[str, Any],
    ) -> dict[str, Any]:
        result = dict(candidate.result)
        if result.get("units") != "fixture-unit":
            return {"policy_version": order["validation_policy_version"], "outcome": "reject", "reason": "invalid_units"}
        if acquisition["kind"] == "point" and (
            isinstance(result.get("value"), bool)
            or not isinstance(result.get("value"), int)
            or result.get("value") != acquisition["value"]
        ):
            return {"policy_version": order["validation_policy_version"], "outcome": "reject", "reason": "unsupported_value"}
        quality = result.get("quality", "valid")
        if quality not in {"valid", "limited"}:
            return {"policy_version": order["validation_policy_version"], "outcome": "reject", "reason": "invalid_quality"}
        if acquisition["kind"] == "trace":
            expected = [sample["value"] for sample in acquisition["samples"]]
            sample_values = result.get("samples")
            if not isinstance(sample_values, list):
                return {"policy_version": order["validation_policy_version"], "outcome": "reject", "reason": "trace_binding_mismatch"}
            expected_interpretation = "supports DX-A" if quality == "valid" else "partial trace only"
            candidate_interpretation = result.get("interpretation")
            if candidate_interpretation is not None and candidate_interpretation != expected_interpretation:
                return {"policy_version": order["validation_policy_version"], "outcome": "reject", "reason": "unsupported_interpretation"}
            display_waveform = result.get("display_waveform")
            if display_waveform is not None and not SQLiteAuthority._valid_display_waveform(display_waveform):
                return {"policy_version": order["validation_policy_version"], "outcome": "reject", "reason": "invalid_display_waveform"}
            if quality == "valid":
                if (
                    sample_values != expected
                    or any(isinstance(value, bool) or not isinstance(value, int) for value in sample_values)
                ):
                    return {"policy_version": order["validation_policy_version"], "outcome": "reject", "reason": "trace_binding_mismatch"}
            else:
                offsets = result.get("sample_offsets")
                if (
                    not isinstance(offsets, list)
                    or len(offsets) != len(sample_values)
                    or not offsets
                    or any(isinstance(offset, bool) or not isinstance(offset, int) or offset not in range(len(expected)) for offset in offsets)
                    or offsets != sorted(offsets)
                    or len(offsets) != len(set(offsets))
                    or any(isinstance(value, bool) or not isinstance(value, int) for value in sample_values)
                    or any(sample_values[index] != expected[offset] for index, offset in enumerate(offsets))
                ):
                    return {"policy_version": order["validation_policy_version"], "outcome": "reject", "reason": "limited_trace_binding_mismatch"}
        if "media_available" in result and not isinstance(result["media_available"], bool):
            return {"policy_version": order["validation_policy_version"], "outcome": "reject", "reason": "invalid_media_status"}
        return {
            "policy_version": order["validation_policy_version"],
            "outcome": "limited" if quality == "limited" else "pass",
            "input_hash": acquisition["input_hash"],
        }

    @staticmethod
    def _valid_display_waveform(value: Any) -> bool:
        if not isinstance(value, Mapping):
            return False
        expected_keys = {
            "kind", "sample_rate_hz", "duration_seconds", "paper_speed_mm_s",
            "gain_mm_per_fixture_mv", "units", "lead_order", "leads",
        }
        if set(value) != expected_keys:
            return False
        if (
            value.get("kind") != "display_only_synthetic_fixture"
            or value.get("sample_rate_hz") != 100
            or value.get("duration_seconds") != 10
            or value.get("paper_speed_mm_s") != 25
            or value.get("gain_mm_per_fixture_mv") != 10
            or value.get("units") != "fixture-mV"
            or value.get("lead_order") != list(DISPLAY_PREVIEW_LEADS)
        ):
            return False
        leads = value.get("leads")
        if not isinstance(leads, Mapping) or set(leads) != set(DISPLAY_PREVIEW_LEADS):
            return False
        for lead in DISPLAY_PREVIEW_LEADS:
            samples = leads[lead]
            if not isinstance(samples, list) or len(samples) != 1000:
                return False
            if any(
                isinstance(sample, bool)
                or not isinstance(sample, (int, float))
                or not math.isfinite(sample)
                or abs(sample) > 2
                for sample in samples
            ):
                return False
        return True

    @staticmethod
    def _acquisition_hash(play: Mapping[str, Any], acquisition: Mapping[str, Any]) -> str:
        keys = (
            "acquisition_id", "item_id", "kind", "captured_at_ms", "complete", "value", "samples",
            "investigation_version", "adapter_version", "validation_policy_version", "model_version",
        )
        content = {
            "playthrough_id": play["playthrough_id"],
            "case_version_id": play["case_version_id"],
            "acquisition": {key: acquisition[key] for key in keys if key in acquisition},
        }
        return _sha256(content)

    def _cancel_order(self, play: dict[str, Any], command: Command) -> tuple[Receipt, bool]:
        item_id = command.payload.get("item_id", "")
        if not isinstance(item_id, str):
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        order = play["orders"].get(item_id)
        if order is None:
            return Receipt("not_found", command.target_id, play["revision"]), False
        cutoff = order.get("cancel_before_ms")
        if cutoff is None or play["elapsed_ms"] >= cutoff:
            return Receipt("cancellation_closed", command.target_id, play["revision"]), False
        if order["status"] in {"released", "cancelled", "failed", "closed_at_submission", "unsupported", "unavailable"}:
            return Receipt("cancellation_closed", command.target_id, play["revision"]), False
        order["status"] = "cancelled"
        order["cancelled_at_ms"] = play["elapsed_ms"]
        order_event_kinds = {"point_capture", "trace_sample", "process_result", "automatic_release", "terminal_disposition"}
        play["schedule"] = [
            event for event in play["schedule"]
            if not (event["subject_id"] == item_id and event["kind"] in order_event_kinds)
        ]
        self._append_event(
            play,
            play["elapsed_ms"],
            2,
            "order_cancelled",
            item_id,
            {"acquisition_id": order.get("acquisition_id")},
        )
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"item_id": item_id}), True

    def _release_result(self, play: dict[str, Any], command: Command) -> tuple[Receipt, bool]:
        item_id = command.payload.get("item_id", "")
        if not isinstance(item_id, str):
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        order = play["orders"].get(item_id)
        if order is None:
            return Receipt("not_found", command.target_id, play["revision"]), False
        if order["status"] != "ready_withheld" or play["elapsed_ms"] < order["eligible_at_ms"]:
            return Receipt("release_not_eligible", command.target_id, play["revision"]), False
        self._commit_release(play, order, play["elapsed_ms"])
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"item_id": item_id}), True

    def _record_processing_failure(self, play: dict[str, Any], command: Command) -> tuple[Receipt, bool]:
        item_id = command.payload.get("item_id", "")
        cause = command.payload.get("cause", "")
        if not isinstance(item_id, str) or not isinstance(cause, str) or cause not in WORKER_FAILURE_CAUSES:
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        order = play["orders"].get(item_id)
        acquisition = play["acquisitions"].get(item_id)
        if order is None or order["status"] != "processing" or acquisition is None or not acquisition.get("complete"):
            return Receipt("failure_not_eligible", command.target_id, play["revision"]), False
        if order.get("failure_disposition") is not None:
            return Receipt("failure_already_recorded", command.target_id, play["revision"]), False
        order["failure_disposition"] = {"cause": cause, "recorded_at_ms": play["elapsed_ms"]}
        self._append_event(
            play,
            play["elapsed_ms"],
            6,
            "failure_disposition_recorded",
            item_id,
            {"cause": cause, "acquisition_id": acquisition["acquisition_id"]},
        )
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"item_id": item_id, "cause": cause}), True

    def _commit_release(self, play: dict[str, Any], order: dict[str, Any], time_ms: int) -> None:
        order["status"] = "released"
        order["result"]["released_at_ms"] = time_ms
        self._append_event(
            play,
            time_ms,
            5,
            "result_released",
            order["item_id"],
            {"acquisition_id": order["acquisition_id"], "released_at_ms": time_ms},
        )

    def _submit_diagnosis(self, play: dict[str, Any], command: Command) -> tuple[Receipt, bool]:
        submitted_at = play["elapsed_ms"]
        cutoff_sequence = play["next_event_sequence"] - 1
        differential = command.payload.get("differential", [])
        leading = command.payload.get("leading_diagnosis")
        reasoning = command.payload.get("reasoning")
        case = self._case_for_play(play)
        accepted_diagnoses = case.get("reference_differential", [])
        if (
            not isinstance(differential, list)
            or not differential
            or not all(isinstance(item, str) and item for item in differential)
            or len(differential) != len(set(differential))
            or len(differential) > len(accepted_diagnoses)
            or any(item not in accepted_diagnoses for item in differential)
            or not isinstance(leading, str)
            or leading not in differential
            or not (reasoning is None or isinstance(reasoning, str))
        ):
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        accessible_evidence = {
            item_id: {
                "acquisition_id": order["acquisition_id"],
                "input_hash": order["result"].get("provenance", {}).get("input_hash"),
                "released_at_ms": order["result"].get("released_at_ms"),
                "result": dict(order["result"]),
                "versions": {
                    name: order[name]
                    for name in ("investigation_version", "adapter_version", "validation_policy_version")
                },
            }
            for item_id, order in play["orders"].items()
            if order["status"] == "released"
            and order["result"].get("released_at_ms", submitted_at + 1) <= submitted_at
        }
        cited = command.payload.get("evidence_ids", [])
        if (not isinstance(cited, list) or not all(isinstance(item, str) for item in cited)
                or len(cited) != len(set(cited)) or len(cited) > 64):
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        platform_evidence = self._platform_evidence(play) if "platform" in play else []
        pulse_evidence = pulse_traces.evidence(play)
        released_ids = {item["artifact_id"] for item in platform_evidence + pulse_evidence
                        if item["kind"] in {"waveform", "volume", "cine"}}
        if not set(cited).issubset(released_ids):
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        submission = {
            "submitted_at_ms": submitted_at,
            "leading_diagnosis": leading,
            "differential": list(differential),
            "reasoning": reasoning,
            "evidence_cutoff_ms": submitted_at,
            "event_sequence_cutoff": cutoff_sequence,
            "accessible_evidence": {
                item_id: {
                    "acquisition_id": evidence["acquisition_id"],
                    "input_hash": evidence["input_hash"],
                    "released_at_ms": evidence["released_at_ms"],
                    "versions": dict(evidence["versions"]),
                }
                for item_id, evidence in accessible_evidence.items()
            },
            "artifact_views": [dict(view) for view in play["artifact_views"] if view["at_ms"] <= submitted_at],
            "interpretation_aids": [dict(aid) for aid in play["interpretation_aids"] if aid["delivered_at_ms"] <= submitted_at],
            **({"platform_evidence": platform_evidence, "cited_artifact_ids": list(cited)}
               if "platform" in play or "pulse_investigations" in play else {}),
            **({"pulse_evidence": pulse_evidence} if "pulse_investigations" in play else {}),
            **({"laboratory_evidence": laboratory.evidence(play)} if "laboratory" in play else {}),
        }

        # No pending provider result may be released after submission.
        if "platform" in play:
            for order_id, order in play["platform"]["orders"].items():
                if order["status"] in {"ordered", "processing"}:
                    order["status"] = "cancelled"
                    play["schedule"] = [event for event in play["schedule"] if not (
                        event["subject_id"] == order_id and event["kind"] in
                        {"provider_capture", "provider_process", "provider_release"})]
        if "laboratory" in play:
            for order_id, order in play["laboratory"]["orders"].items():
                if order["status"] in {"ordered", "processing"}:
                    order["status"] = "cancelled"
                    play["schedule"] = [event for event in play["schedule"] if not (
                        event["subject_id"] == order_id and event["kind"] in
                        {"laboratory_capture", "laboratory_process", "laboratory_release"})]
        if "pulse_investigations" in play:
            for order_id, order in play["pulse_investigations"]["orders"].items():
                if order["status"] in {"ordered", "processing"}:
                    order["status"] = "cancelled"
                    play["schedule"] = [event for event in play["schedule"] if not (
                        event["subject_id"] == order_id and event["kind"] in
                        {"pulse_trace_capture", "pulse_trace_process", "pulse_trace_release"})]
        # Freeze adjudication inputs before changing any outstanding order states.
        play["submission"] = submission
        play["debrief"] = self._build_debrief(play, case, submission, accessible_evidence)
        for item_id, order in play["orders"].items():
            if order["status"] in {"ordered", "collecting", "processing", "ready_withheld"}:
                previous = order["status"]
                order["pre_close_state"] = previous
                order["closure_reason"] = "diagnosis_submission"
                order["status"] = "closed_at_submission"
                order["closed_at_ms"] = submitted_at
                order_event_kinds = {"point_capture", "trace_sample", "process_result", "automatic_release", "terminal_disposition"}
                play["schedule"] = [
                    event for event in play["schedule"]
                    if not (event["subject_id"] == item_id and event["kind"] in order_event_kinds)
                ]
                self._append_event(
                    play,
                    submitted_at,
                    6,
                    "order_closed_at_submission",
                    item_id,
                    {"pre_close_state": previous, "acquisition_id": order.get("acquisition_id")},
                )
        play["status"] = "encounter_complete"
        play["review"] = {"status": "prompted"}
        self._append_event(
            play,
            submitted_at,
            6,
            "diagnosis_submitted",
            play["playthrough_id"],
            {"evidence_cutoff_ms": submitted_at, "event_sequence_cutoff": cutoff_sequence},
        )
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"submitted_at_ms": submitted_at}), True

    @staticmethod
    def _case_for_play(play: Mapping[str, Any]) -> dict[str, Any]:
        # The case record is attached privately at play creation for offline adjudication.
        return dict(play["_private_case"])

    @staticmethod
    def _build_debrief(
        play: Mapping[str, Any],
        case: Mapping[str, Any],
        submission: Mapping[str, Any],
        accessible_evidence: Mapping[str, Mapping[str, Any]],
    ) -> dict[str, Any]:
        leading = submission["leading_diagnosis"]
        differential = submission["differential"]
        reasoning = submission["reasoning"]
        if "platform" in play or "pulse_investigations" in play:
            evidence = submission["platform_evidence"] + submission.get("pulse_evidence", [])
            cited = set(submission["cited_artifact_ids"])
            selected = sorted({order["investigation_id"] for order in play.get("platform", {}).get("orders", {}).values()}
                              | {order["trace_id"] for order in play.get("pulse_investigations", {}).get("orders", {}).values()})
            return {
                "rubric_version": "fixture-provider-rubric-v1",
                "submitted_at_ms": submission["submitted_at_ms"],
                "event_sequence_cutoff": submission["event_sequence_cutoff"],
                "dimensions": {
                    "diagnostic_accuracy": {"status": "correct" if leading in case.get("reference_key", []) else "incorrect",
                                            "leading_diagnosis": leading},
                    "differential_quality": {"status": "reference_ranked" if differential == case.get("reference_differential", [])
                                             else "partial", "reference_order": list(case.get("reference_differential", []))},
                    "test_selection": ({"status": "engineering_only", "required": [], "selected": selected}
                        if "pulse_investigations" in play or
                           play["platform"]["configuration_id"] in {"investigations-1", "investigations-2", "reference-data-1"} else
                        {"status": "required_tests_selected" if "engineering_waveform" in selected
                         else "missing_required_tests", "required": ["engineering_waveform"], "selected": selected}),
                    "evidence_binding": {"status": "linked" if cited else "none_cited",
                                         "cited_count": len(cited), "released_count": len(evidence)},
                },
                "key_evidence": [{**item, "item_id": item["order_id"],
                                  "observation": "Released " + item["kind"] + " · " + item["investigation_id"],
                                  "cited": item.get("artifact_id") in cited} for item in evidence],
                "valid_alternative_reasoning": [],
                "uncertainty": {"reference_limit": "fictional engineering fixture"},
                "interpretation_aids": [],
            }
        required = {"A", "T"}
        selected = set(play["orders"])
        redundant = sorted(item_id for item_id in selected if item_id == "C")
        text = reasoning.strip().lower() if isinstance(reasoning, str) else ""
        point_result = accessible_evidence.get("A", {}).get("result", {})
        trace_result = accessible_evidence.get("T", {}).get("result", {})
        point = point_result.get("value")
        samples = trace_result.get("samples", [])
        offsets = trace_result.get("sample_offsets", [])
        sample_by_offset = dict(zip(offsets, samples))
        point_claim_supported = point == 2 and "point sample was 2" in text
        trace_claim_supported = sample_by_offset.get(0) == 1 and sample_by_offset.get(1) == 2 and "trace rose from 1 to 2" in text
        evidence_link = (
            "unassessed" if not text else
            "present" if point_claim_supported and trace_claim_supported else
            "absent"
        )
        uncertainty = "present" if any(word in text for word in ("uncertain", "uncertainty", "might", "possibly")) else "absent" if text else "unassessed"
        full_trace = samples == [1, 2, 2] and offsets == [0, 1, 2] and trace_result.get("quality") == "valid"
        if not text or "T" not in accessible_evidence:
            interpretation_status = "unassessed"
        elif trace_result.get("quality") == "limited" and trace_claim_supported:
            interpretation_status = "qualified"
        elif "A" not in accessible_evidence:
            interpretation_status = "qualified" if trace_claim_supported else "unassessed"
        else:
            interpretation_status = "supported" if full_trace and point_claim_supported and trace_claim_supported else "unsupported"
        key_evidence = []
        if "A" in accessible_evidence:
            key_evidence.append({
                "item_id": "A",
                "observation": f"point sample = {point_result['value']}",
                "value": point_result.get("value"),
                "quality": point_result.get("quality"),
                "acquisition_id": accessible_evidence["A"]["acquisition_id"],
            })
        if "T" in accessible_evidence:
            key_evidence.append({
                "item_id": "T",
                "observation": f"trace samples = {samples}",
                "samples": list(samples),
                "sample_offsets": list(offsets),
                "quality": trace_result.get("quality"),
                "acquisition_id": accessible_evidence["T"]["acquisition_id"],
            })
        return {
            "rubric_version": "fixture-rubric-v1",
            "submitted_at_ms": submission["submitted_at_ms"],
            "event_sequence_cutoff": submission["event_sequence_cutoff"],
            "dimensions": {
                "diagnostic_accuracy": {"status": "correct" if leading in case.get("reference_key", []) else "incorrect", "leading_diagnosis": leading},
                "differential_quality": {"status": "reference_ranked" if differential == case.get("reference_differential", []) else "partial" if leading in case.get("reference_key", []) else "incorrect", "reference_order": list(case.get("reference_differential", []))},
                "test_selection": {"status": "required_tests_selected" if required.issubset(selected) else "missing_required_tests", "required": sorted(required), "selected": sorted(selected)},
                "unnecessary_testing": {"status": "redundant_test" if redundant else "none", "items": redundant},
                "interpretation": {"status": interpretation_status, "evidence_link": evidence_link},
                "explanation": {"status": "unassessed" if not text else "assessed"},
                "reasoning": {"evidence_link": evidence_link, "uncertainty": uncertainty},
            },
            "key_evidence": key_evidence,
            "valid_alternative_reasoning": (["DX-B was retained as a valid alternative under the fixture rubric."] if "DX-B" in differential else []),
            "uncertainty": {"reasoning_discussed": uncertainty == "present", "reference_limit": "fictional fixture rubric"},
            "interpretation_aids": [dict(aid) for aid in submission["interpretation_aids"]],
        }

    def _open_artifact(self, play: dict[str, Any], command: Command) -> tuple[Receipt, bool]:
        item_id = str(command.payload.get("item_id", ""))
        order = play["orders"].get(item_id)
        if order is None:
            return Receipt("not_found", command.target_id, play["revision"]), False
        if order["status"] != "released":
            return Receipt(order["status"] if order["status"] in {"unsupported", "unavailable", "failed", "cancelled"} else "withheld", command.target_id, play["revision"]), False
        view = {"item_id": item_id, "at_ms": play["elapsed_ms"], "acquisition_id": order["acquisition_id"]}
        play["artifact_views"].append(view)
        self._append_event(play, play["elapsed_ms"], 6, "artifact_opened", item_id, view)
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], view), True

    def _request_interpretation(self, play: dict[str, Any], command: Command) -> tuple[Receipt, bool]:
        item_id = str(command.payload.get("item_id", ""))
        order = play["orders"].get(item_id)
        if order is None:
            return Receipt("not_found", command.target_id, play["revision"]), False
        if order["status"] != "released":
            return Receipt("withheld", command.target_id, play["revision"]), False
        assessment = order.get("validated_assessment", {"status": "unavailable"})
        if assessment.get("status") != "available":
            return Receipt("assessment_unavailable", command.target_id, play["revision"], {"assessment": dict(assessment)}), False
        explanation_status = "not_requested"
        explanation_text = None
        if command.payload.get("explanation", False) and self.player_safe:
            explanation_status = "unavailable"
        elif command.payload.get("explanation", False):
            response = self.luna.complete(
                "explanation",
                {"study_id": assessment["study_id"], "assessment": dict(assessment), "observation": dict(order["result"])},
            )
            explanation_status = response.get("status", "error")
            if explanation_status == "success":
                expected_explanation = (
                    "The trace rises from 1 to 2 and supports DX-A under Fixture-A rules; "
                    "the conclusion is limited to this fictional rubric."
                )
                if response.get("text") == expected_explanation:
                    explanation_text = expected_explanation
                else:
                    explanation_status = "inconsistent"
        aid = {
            "item_id": item_id,
            "assessment": dict(assessment),
            "explanation_status": explanation_status,
            "explanation": explanation_text,
            "delivered_at_ms": play["elapsed_ms"],
            "acquisition_id": order["acquisition_id"],
        }
        play["interpretation_aids"].append(aid)
        self._append_event(
            play,
            play["elapsed_ms"],
            6,
            "interpretation_delivered",
            item_id,
            {"acquisition_id": order["acquisition_id"], "explanation_status": explanation_status},
        )
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"assessment": dict(assessment), "explanation_status": explanation_status}), True

    def _cancel_clinical_investigation(self,play,command):
        data=command.payload;order_id=data.get("order_id")
        if set(data)!={"order_id"} or not isinstance(order_id,str):
            return Receipt("invalid_command",command.target_id,play["revision"]),False
        order=play["clinical"]["orders"].get(order_id)
        if order is None:
            return Receipt("not_found",command.target_id,play["revision"]),False
        if not clinical.clinical_cancel_available(play,order):
            return Receipt("cancellation_closed",command.target_id,play["revision"]),False
        now=play["elapsed_ms"]
        order["status"]="cancelled";order["cancelled_at_ms"]=now
        play["schedule"]=[e for e in play["schedule"] if not (e["subject_id"]==order_id and e["kind"] in {"clinical_capture","clinical_release"})]
        self._append_event(play,now,6,"clinical_investigation_cancelled",order_id,{"test_id":order["test_id"]})
        play["revision"]+=1
        return Receipt("committed",command.target_id,play["revision"],{"order_id":order_id}),True

    def _clinical_action(self, play, command, response):
        model = play["_private_case"]["clinical_model"]
        data = command.payload
        now = play["elapsed_ms"]
        if command.kind == "clinical_examine":
            exam_id = data.get("exam_id")
            if not isinstance(exam_id, str) or exam_id not in clinical.examinations_for(model):
                status = ("not_modeled" if isinstance(exam_id,str) and clinical.shared_practice_menu(play["_private_case"])
                          and exam_id in clinical.shared_practice_examinations(play["_private_case"]) else "invalid_command")
                return Receipt(status, command.target_id, play["revision"]), False
            body, supports = clinical.exam(model, now, exam_id, play.get("shared_patient"))
            item = clinical.add_evidence(play, "examination", clinical.EXAMS[exam_id], body, supports,
                                         roles=clinical.examination_roles(exam_id, supports))
            self._append_event(play, now, 6, "clinical_examination_recorded", item["id"],
                               {"sha256": item["sha256"], "exam_id": exam_id,
                                "annotations_sha256": clinical.annotations_digest(item)})
        elif command.kind == "ask_patient":
            question, use_model = data.get("question"), data.get("use_model", False)
            if type(use_model) is not bool:
                return Receipt("invalid_command", command.target_id, play["revision"]), False
            try:
                clinical.interview_parts(question)
            except ValueError:
                return Receipt("invalid_command", command.target_id, play["revision"]), False
            if use_model:
                if not isinstance(response, Mapping) or response.get("status") != "success":
                    cause = response.get("status", "error") if isinstance(response, Mapping) else "error"
                    return Receipt("dialogue_blocked", command.target_id, play["revision"], {"cause": cause}), False
                try:
                    topics = clinical.ordered_topics(question, response.get("topic_ids"),model["version"])
                except ValueError:
                    return Receipt("dialogue_blocked", command.target_id, play["revision"],
                                   {"cause": "invalid_model_output"}), False
            else:
                topics = clinical.classify_many(question, model["version"])
            refs, answer, supports, roles = clinical.answer_many(model, question, topics, play.get("shared_patient"))
            utterance = {"question": question, "answer": answer, "fact_refs": refs,
                         "subjective_report": True, "at_ms": now}
            body = {"question": question, "answer": answer}
            if len(topics) > 1:
                body["topics"] = topics
            item = clinical.add_evidence(play, "interview", "Patient report",
                                         body, supports, roles=roles)
            utterance["evidence_id"] = item["id"]
            utterance["annotations_sha256"] = clinical.annotations_digest(item)
            play["dialogue_history"].append(utterance)
            self._append_event(play, now, 6, "patient_utterance_committed", "patient", utterance)
        else:
            test_id = data.get("test_id")
            if not isinstance(test_id, str) or test_id not in clinical.investigations_for(model):
                status = ("not_modeled" if isinstance(test_id,str) and clinical.shared_practice_menu(play["_private_case"])
                          and test_id in clinical.shared_practice_investigations(play["_private_case"]) else "invalid_command")
                return Receipt(status, command.target_id, play["revision"]), False
            orders = play["clinical"]["orders"]
            if any(o["test_id"] == test_id and o["status"] in {"ordered", "processing"} for o in orders.values()):
                return Receipt("order_pending", command.target_id, play["revision"]), False
            if len(orders) >= 100:
                return Receipt("order_limit", command.target_id, play["revision"]), False
            delay = clinical.INVESTIGATIONS[test_id]["delay_ms"]
            if now + delay > MAX_CLINICAL_TIME_MS:
                return Receipt("clock_overflow", command.target_id, play["revision"]), False
            order_id = f"clinical-order-{len(orders) + 1:04d}"
            order = {"order_id": order_id, "test_id": test_id, "status": "ordered",
                     "ordered_at_ms": now, "capture_at_ms": now + 300000, "release_at_ms": now + delay}
            orders[order_id] = order
            self._schedule(play, order["capture_at_ms"], 3, "clinical_capture", order_id, {})
            self._schedule(play, order["release_at_ms"], 5, "clinical_release", order_id, {})
            self._append_event(play, now, 6, "clinical_investigation_ordered", order_id, {"test_id": test_id})
            play["revision"] += 1
            return Receipt("committed", command.target_id, play["revision"], {"order_id": order_id}), True
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"item_id": item["id"]}), True

    def _process_clinical(self, play, kind, order_id, time_ms):
        order = play["clinical"]["orders"].get(order_id)
        if not order or order["status"] in {"closed_at_submission", "released", "unavailable", "cancelled"}:
            return True
        if kind == "clinical_capture":
            patient = play.get("shared_patient")
            body, supports = clinical.report(play["_private_case"]["clinical_model"], time_ms, order["test_id"], patient)
            order["capture"] = {"body": body, "supports": supports}
            if (patient is not None and patient["model_version"] in patient_state.SIGNAL_MODELS
                    and order["test_id"] == "ecg"):
                try:
                    captured, payload = clinical_ecg.capture(patient, order_id)
                except AdapterUnavailable:
                    del order["capture"]
                    order["status"] = "unavailable"
                    self._append_event(play, time_ms, 3, "clinical_investigation_unavailable", order_id,
                                       {"test_id": "ecg", "reason": "signal_provider_unavailable"})
                    return True
                if captured["body"] != body:
                    raise ValueError("ECG report mismatch")
                order["capture"].update(captured)
                manifest = captured["manifest"]
                play["_clinical_pending"][manifest["artifact_id"]] = (manifest, payload)
            elif patient is not None and clinical_lab.managed(order["test_id"], patient["model_version"]):
                protocol = clinical_lab.measurement_protocol(play["_private_case"], order["test_id"])
                sample = clinical_lab.capture(patient, order_id, order["test_id"], protocol=protocol)
                if protocol is not None:
                    body, supports = clinical.report(play["_private_case"]["clinical_model"], time_ms,
                                                     order["test_id"], patient, measured_body=sample["body"])
                    order["capture"] = {"body": body, "supports": supports}
                elif sample["body"] != body:
                    raise ValueError("laboratory measurement mismatch")
                order["capture"]["acquisition"] = sample["acquisition"]
            order["status"] = "processing"
            self._append_event(play, time_ms, 3, "clinical_investigation_captured", order_id,
                               {"test_id": order["test_id"],
                                "sha256": (order["capture"]["acquisition"]["sha256"]
                                           if "acquisition" in order["capture"] else clinical.digest(body)),
                                **({"acquisition_id": order["capture"]["acquisition"]["acquisition_id"]}
                                   if "acquisition" in order["capture"] else {})})
        else:
            capture = order["capture"]
            is_ecg = "manifest" in capture
            roles = ([] if is_ecg else clinical_lab.evidence_roles(capture["body"], play["_private_case"]["clinical_model"]["sex"],
                                                order["test_id"], model_version=play["_private_case"]["clinical_model"]["version"])
                     if "acquisition" in capture
                     else clinical.investigation_roles(order["test_id"], capture["supports"]))
            body = clinical_ecg.released_body(capture, time_ms) if is_ecg else capture["body"]
            item = clinical.add_evidence(play, "investigation", clinical.INVESTIGATIONS[order["test_id"]]["label"],
                                         body, capture["supports"], order["capture_at_ms"],
                                         roles,
                                         clinical_lab.public_acquisition(capture["acquisition"])
                                         if "acquisition" in capture else None)
            order["status"], order["evidence_id"] = "released", item["id"]
            self._append_event(play, time_ms, 5, "clinical_investigation_released", order_id,
                               {"evidence_id": item["id"], "sha256": item["sha256"]})
        return True

    def _submit_clinical(self, play, command):
        try:
            submission = clinical.validate_submission(play, command.payload)
        except (ValueError, TypeError, KeyError):
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        submission["event_sequence_cutoff"] = play["next_event_sequence"] - 1
        play["submission"] = submission
        play["debrief"] = clinical.grade(play, submission)
        for order in play["clinical"]["orders"].values():
            if order["status"] in {"ordered", "processing"}:
                order["status"] = "closed_at_submission"
        play["schedule"] = [e for e in play["schedule"] if e["kind"] not in {"clinical_capture", "clinical_release"}]
        play["status"], play["review"] = "encounter_complete", {"status": "prompted"}
        self._append_event(play, play["elapsed_ms"], 6, "diagnosis_submitted", play["playthrough_id"],
                           {"evidence_cutoff_ms": play["elapsed_ms"], "event_sequence_cutoff": submission["event_sequence_cutoff"]})
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"submitted_at_ms": play["elapsed_ms"]}), True

    def _ask_patient(
        self,
        play: dict[str, Any],
        case: Mapping[str, Any],
        command: Command,
        response,
    ) -> tuple[Receipt, bool]:
        question = command.payload.get("question")
        if not isinstance(question, str) or not question.strip():
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        allowed_facts = list(case.get("dialogue_facts", []))
        if not isinstance(response, Mapping):
            response = {"status": "error"}
        if response.get("status") != "success":
            return Receipt("dialogue_blocked", command.target_id, play["revision"], {"cause": response.get("status", "error")}), False
        text = response.get("text")
        fact_refs = response.get("fact_refs", [])
        allowed_ids = {fact["fact_id"] for fact in allowed_facts}
        if (
            not isinstance(text, str)
            or not text.strip()
            or not isinstance(fact_refs, list)
            or any(not isinstance(ref, str) for ref in fact_refs)
            or any(ref not in allowed_ids for ref in fact_refs)
            or (not fact_refs and response.get("uncertainty") is not True)
            or response.get("subjective_report") is not True
        ):
            return Receipt("dialogue_blocked", command.target_id, play["revision"], {"cause": "response_not_grounded"}), False
        expected_text = (
            "I remember one prior episode."
            if fact_refs == ["subjective-prior-episodes"]
            else "I'm not sure about that."
        )
        if text != expected_text or (not fact_refs and response.get("uncertainty") is not True):
            return Receipt("dialogue_blocked", command.target_id, play["revision"], {"cause": "unsupported_assertion"}), False
        # The engineering fixture has only a general prior-episode report.
        # A model choosing it for an unrelated symptom would imply an unsupported answer.
        if fact_refs and not re.search(
                r"\b(?:episode|episodes|history)\b|\b(?:happened|had this|had that) before\b",
                question, re.IGNORECASE):
            text, fact_refs = "I'm not sure about that.", []
        utterance = {
            "question": question,
            "answer": text,
            "fact_refs": list(fact_refs),
            "subjective_report": True,
            "at_ms": play["elapsed_ms"],
        }
        play["dialogue_history"].append(utterance)
        self._append_event(play, play["elapsed_ms"], 6, "patient_utterance_committed", "patient", utterance)
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], {"utterance": utterance}), True

    def _review_case(self, play: dict[str, Any], command: Command) -> tuple[Receipt, bool]:
        if play.get("review", {}).get("status") != "prompted":
            return Receipt("review_already_recorded", command.target_id, play["revision"]), False
        rating = command.payload.get("rating")
        if isinstance(rating, bool) or not isinstance(rating, int) or rating not in range(1, 6):
            return Receipt("invalid_command", command.target_id, play["revision"]), False
        review = {"status": "submitted", "rating": rating, "comment": str(command.payload.get("comment", "")), "at_ms": play["elapsed_ms"]}
        play["review"] = review
        self._append_event(play, play["elapsed_ms"], 6, "case_review_submitted", play["playthrough_id"], review)
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], review), True

    def _skip_review(self, play: dict[str, Any], command: Command) -> tuple[Receipt, bool]:
        if play.get("review", {}).get("status") != "prompted":
            return Receipt("review_already_recorded", command.target_id, play["revision"]), False
        review = {"status": "skipped", "at_ms": play["elapsed_ms"]}
        play["review"] = review
        self._append_event(play, play["elapsed_ms"], 6, "case_review_skipped", play["playthrough_id"], review)
        play["revision"] += 1
        return Receipt("committed", command.target_id, play["revision"], review), True

    @staticmethod
    def _continuation_basis_v1(play: Mapping[str, Any]) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "case_version_id": play["case_version_id"],
            **FIXTURE_VERSIONS,
            "last_committed_ms": play["elapsed_ms"],
            "current_state": dict(play["state"]),
            "orders": {item_id: dict(order) for item_id, order in play["orders"].items()},
            "acquisitions": {item_id: dict(acquisition) for item_id, acquisition in play["acquisitions"].items()},
            "pending_schedule": list(play["schedule"]),
            "next_schedule_ordinal": play["next_schedule_ordinal"],
            "next_event_sequence": play["next_event_sequence"],
            "event_history_sha256": _sha256(play["events"]),
            "private_case_sha256": _sha256(play["_private_case"]),
            "random_stream_state": ({"clinical_seed": play["_private_case"]["clinical_model"]["seed"]}
                                    if "clinical" in play else {"fixture": "Fixture-A:stable-v1"}),
            **({"physiology": dict(play["physiology"])} if "physiology" in play else {}),
            **({"platform": dict(play["platform"])} if "platform" in play else {}),
        }

    @classmethod
    def _continuation_basis(cls, play: Mapping[str, Any]) -> dict[str, Any]:
        # Bind every durable field, including lifecycle, revision and review data.
        basis = cls._continuation_basis_v1(play)
        durable = {key: value for key, value in play.items() if key != "continuation"}
        return {**basis, "schema_version": 2, "playthrough_id": play["playthrough_id"],
                "owner_id": play["owner_id"], "revision": play["revision"], "status": play["status"],
                "play_state_sha256": _sha256(durable)}

    def _update_continuation(self, play: dict[str, Any]) -> None:
        basis = self._continuation_basis(play)
        play["continuation"] = {**basis, "integrity_sha256": _sha256(basis)}

    def _legacy_continuation_valid(self, play, connection):
        # Version 1 did not bind revision or UI history. Check the independent
        # receipts and event records before allowing a committed write to upgrade it.
        revision = play["revision"]
        if type(revision) is not int or revision < 0:
            return False
        rows = connection.execute(
            "SELECT actor_id, receipt FROM command_receipts WHERE scope = ?", (play["playthrough_id"],)
        ).fetchall()
        if len(rows) != revision:
            return False
        receipts = [(row["actor_id"], json.loads(row["receipt"])) for row in rows]
        # Authority actors may also commit release or failure commands in this scope.
        if any(not isinstance(actor, str) or not actor or receipt["status"] != "committed"
               or receipt["target_id"] != play["playthrough_id"] or type(receipt["revision"]) is not int
               for actor, receipt in receipts):
            return False
        if sorted(receipt["revision"] for _, receipt in receipts) != list(range(1, revision + 1)):
            return False
        case = play["_private_case"]
        if play["case_id"] != case["case_id"] or play["case_version_id"] != case["case_version_id"]:
            return False
        starts = connection.execute(
            "SELECT actor_id, receipt FROM command_receipts WHERE scope = ?", ("case:" + play["case_id"],)
        ).fetchall()
        starts = [(row["actor_id"], json.loads(row["receipt"])) for row in starts]
        starts = [(actor, receipt) for actor, receipt in starts
                  if receipt.get("data", {}).get("playthrough_id") == play["playthrough_id"]]
        if len(starts) != 1 or starts[0][0] != play["owner_id"] or starts[0][1].get("revision") != 0:
            return False
        events = play["events"]
        if not events or events[0]["kind"] != "case_initialized" or events[0]["subject_id"] != play["playthrough_id"]:
            return False
        if events[0]["payload"]["case_version_id"] != play["case_version_id"]:
            return False
        def of_kind(kind):
            return [event for event in events if event["kind"] == kind]
        if [event["payload"] for event in of_kind("artifact_opened")] != play["artifact_views"]:
            return False
        if [event["payload"] for event in of_kind("patient_utterance_committed")] != play["dialogue_history"]:
            return False
        aid_events = of_kind("interpretation_delivered")
        if len(aid_events) != len(play["interpretation_aids"]):
            return False
        for event, aid in zip(aid_events, play["interpretation_aids"]):
            if (event["subject_id"] != aid["item_id"] or event["clinical_time_ms"] != aid["delivered_at_ms"]
                    or event["payload"] != {"acquisition_id": aid["acquisition_id"],
                                            "explanation_status": aid["explanation_status"]}
                    or aid["assessment"] != play["orders"][aid["item_id"]]["validated_assessment"]):
                return False
        diagnoses = of_kind("diagnosis_submitted")
        reviews = of_kind("case_review_submitted") + of_kind("case_review_skipped")
        if not diagnoses:
            return (play["status"] == "active" and play["submission"] is None and play["debrief"] is None
                    and play["review"] is None and not reviews)
        if len(diagnoses) != 1 or play["status"] != "encounter_complete":
            return False
        submission = play["submission"]
        diagnosis = diagnoses[0]
        if (diagnosis["subject_id"] != play["playthrough_id"]
                or diagnosis["clinical_time_ms"] != submission["submitted_at_ms"]
                or submission["evidence_cutoff_ms"] != submission["submitted_at_ms"]
                or diagnosis["payload"] != {"evidence_cutoff_ms": submission["evidence_cutoff_ms"],
                                            "event_sequence_cutoff": submission["event_sequence_cutoff"]}):
            return False
        if not reviews:
            if play["review"] != {"status": "prompted"}:
                return False
        elif (len(reviews) != 1 or reviews[0]["subject_id"] != play["playthrough_id"]
              or reviews[0]["payload"] != play["review"]):
            return False
        accessible = {
            item_id: {"acquisition_id": order["acquisition_id"],
                      "input_hash": order["result"].get("provenance", {}).get("input_hash"),
                      "released_at_ms": order["result"].get("released_at_ms"),
                      "result": dict(order["result"]),
                      "versions": {name: order[name] for name in
                                   ("investigation_version", "adapter_version", "validation_policy_version")}}
            for item_id, order in play["orders"].items()
            if order["status"] == "released" and order["result"].get("released_at_ms", submission["submitted_at_ms"] + 1)
            <= submission["submitted_at_ms"]
        }
        expected_evidence = {item_id: {key: value for key, value in evidence.items() if key != "result"}
                             for item_id, evidence in accessible.items()}
        return (submission["accessible_evidence"] == expected_evidence
                and submission["artifact_views"] == play["artifact_views"]
                and submission["interpretation_aids"] == play["interpretation_aids"]
                and play["debrief"] == self._build_debrief(play, case, submission, accessible))

    def _continuation_available(self, play: Mapping[str, Any], connection, expected_play_id: str) -> bool:
        try:
            if play["playthrough_id"] != expected_play_id:
                return False
            if (type(play["revision"]) is not int or play["revision"] < 0
                    or type(play["elapsed_ms"]) is not int or play["elapsed_ms"] < 0
                    or play["status"] not in {"active", "encounter_complete"}):
                return False
            if play["status"] == "active":
                if any(play[key] is not None for key in ("submission", "debrief", "review")):
                    return False
            elif (not isinstance(play["submission"], dict) or not isinstance(play["debrief"], dict)
                  or not isinstance(play["review"], dict)
                  or play["review"].get("status") not in {"prompted", "submitted", "skipped"}):
                return False
            if "clinical" in play:
                clinical.validate_state(play, connection)
                if play["continuation"]["schema_version"] != 2:
                    return False
            if "laboratory" in play:
                if "physiology" not in play:
                    return False
                laboratory.validate_orders(play)
            if "pulse_investigations" in play:
                if "physiology" not in play:
                    return False
                pulse_traces.validate(connection, play)
            continuation = play["continuation"]
            version = continuation["schema_version"]
            if type(version) is not int or version not in (1, 2):
                return False
            basis = self._continuation_basis_v1(play) if version == 1 else self._continuation_basis(play)
            if continuation != {**basis, "integrity_sha256": _sha256(basis)}:
                return False
            return version == 2 or self._legacy_continuation_valid(play, connection)
        except (KeyError, TypeError, ValueError, OverflowError, PhysiologyError, OSError):
            return False

    @staticmethod
    def _schedule(
        play: dict[str, Any], time_ms: int, phase: int, kind: str, subject_id: str, payload: Mapping[str, Any]
    ) -> None:
        cursor = play.get("_scheduler_cursor")
        current_phase = None if cursor is None else int(cursor["phase"])
        EventScheduler.validate_new_event(
            int(play["elapsed_ms"]), current_phase, int(time_ms), int(phase)
        )
        play["schedule"].append(
            {
                "time_ms": int(time_ms),
                "phase": int(phase),
                "ordinal": play["next_schedule_ordinal"],
                "kind": kind,
                "subject_id": subject_id,
                "payload": dict(payload),
            }
        )
        play["next_schedule_ordinal"] += 1

    @staticmethod
    def _append_event(
        play: dict[str, Any],
        clinical_time_ms: int,
        phase: int,
        kind: str,
        subject_id: str,
        payload: Mapping[str, Any],
    ) -> None:
        sequence = play["next_event_sequence"]
        play["events"].append(
            {
                "event_id": f"evt-{play['playthrough_id']}-{sequence}",
                "clinical_time_ms": int(clinical_time_ms),
                "event_sequence": sequence,
                "phase": int(phase),
                "kind": kind,
                "subject_id": subject_id,
                "payload": dict(payload),
            }
        )
        play["next_event_sequence"] += 1

    def project(self, actor: Actor, playthrough_id: str) -> Projection:
        projection = self._project(actor, playthrough_id)
        return public_projection(projection) if self.player_safe and actor.role == "learner" else projection

    def project_many(self, actor: Actor, playthrough_ids: Sequence[str]) -> list[Projection]:
        """Validate all requested public read models within one SQLite snapshot.

        Each result uses the same ownership, continuation and public-data checks
        as a single projection. Do not cache across transactions or bypass any
        corrupt/missing/provider state validation.
        """
        targets=list(playthrough_ids)
        if not targets:
            return []
        with closing(self._connect()) as connection:
            connection.execute("BEGIN")
            state=self._load_state(connection)
            # Duplicate requested targets do not require duplicate validation.
            results={target:self._project_from_snapshot(actor,target,connection,state)
                     for target in dict.fromkeys(targets)}
            return [public_projection(results[target]) if self.player_safe and actor.role=="learner"
                    else results[target] for target in targets]

    def _project(self, actor: Actor, playthrough_id: str) -> Projection:
        with closing(self._connect()) as connection:
            connection.execute("BEGIN")
            state=self._load_state(connection)
            return self._project_from_snapshot(actor,playthrough_id,connection,state)

    def _project_from_snapshot(self, actor: Actor, playthrough_id: str, connection, state) -> Projection:
        continuation_status = None
        platform_projection = None
        candidate = state["plays"].get(playthrough_id)
        if playthrough_id != "catalog":
            if playthrough_id not in state["plays"]:
                return Projection(playthrough_id,0,0,"not_found")
            if (not isinstance(candidate,Mapping) or actor.role!="learner"
                    or actor.actor_id!=candidate.get("owner_id")):
                return Projection(playthrough_id,0,0,"forbidden")
        if candidate is not None and clinical.unsupported_model_version(candidate):
            revision = candidate.get("revision") if type(candidate.get("revision")) is int else 0
            elapsed = candidate.get("elapsed_ms") if type(candidate.get("elapsed_ms")) is int else 0
            return Projection(playthrough_id, revision, elapsed, "unsupported_model_version", {
                "continuation_status": "unsupported_model_version",
            })
        monitor = None
        continuation_valid = (candidate is not None and actor.role == "learner"
                              and actor.actor_id == candidate.get("owner_id")
                              and self._continuation_available(candidate, connection, playthrough_id))
        if candidate and "platform" in candidate and continuation_valid:
            try:
                if self.provider_dispatch is None:
                    raise ValueError("provider runtime unavailable")
                dispatch = self._platform_dispatch(candidate)
                dispatch.restore(candidate["platform"], playthrough_id,
                                 candidate["revision"], candidate["elapsed_ms"])
                platform_projection = dispatch.projection(
                    candidate["platform"], playthrough_id, candidate["revision"],
                    candidate["elapsed_ms"], candidate["status"])
            except (ValueError, KeyError, TypeError):
                continuation_valid = False
        if candidate and "physiology" in candidate and actor.role == "learner" and actor.actor_id == candidate.get("owner_id"):
            valid = continuation_valid and self._checkpoint(connection,candidate) is not None
            if candidate["status"] != "active":
                continuation_status = "closed"
            else:
                runtime_ok = self.physiology is not None and self.physiology.verify_available()
                continuation_status = "available" if valid and runtime_ok else "restore_blocked"
            monitor = monitor_packet(candidate, valid)
            monitor["continuation_status"] = continuation_status
        if playthrough_id == "catalog":
            if actor.role not in {"learner", "authority"}:
                return Projection(playthrough_id, 0, 0, "forbidden")
            case_ids = sorted(
                case_id
                for case_id, case in state["cases"].items()
                if case["published"] and case.get("dialogue_mode", "luna_required") != "canned_only"
            )
            return Projection(
                playthrough_id,
                state["catalog_revision"],
                0,
                "ready",
                {"playable_case_ids": case_ids, "publication_count": state["publication_count"],
                 "clinical_cases": [clinical.public_case(state["cases"][case_id]) for case_id in case_ids
                                    if "clinical_model" in state["cases"][case_id]]},
            )
        play = state["plays"].get(playthrough_id)
        if play is None:
            return Projection(playthrough_id, 0, 0, "not_found")
        if actor.role != "learner" or actor.actor_id != play["owner_id"]:
            return Projection(playthrough_id, 0, 0, "forbidden")
        if not continuation_valid:
            revision = play.get("revision") if type(play.get("revision")) is int else 0
            elapsed = play.get("elapsed_ms") if type(play.get("elapsed_ms")) is int else 0
            return Projection(playthrough_id, revision, elapsed, "restore_blocked", {
                "continuation_status": "restore_blocked",
                **({"monitor": monitor} if monitor is not None else {}),
            })
        public_orders: dict[str, dict[str, Any]] = {}
        released_results: dict[str, Any] = {}
        for item_id, order in play["orders"].items():
            status = order["status"]
            if status == "ready_withheld":
                status = "processing"
            public_orders[item_id] = {
                "item_id": item_id,
                "kind": order["kind"],
                "status": status,
                "ordered_at_ms": order["ordered_at_ms"],
                **({"failure_cause": order["failure_cause"]} if order.get("failure_cause") else {}),
                **({"pre_close_state": order["pre_close_state"]} if order.get("pre_close_state") else {}),
            }
            if order["status"] == "released":
                released_results[item_id] = order["result"]
        return Projection(
            playthrough_id,
            play["revision"],
            play["elapsed_ms"],
            play["status"],
            {
                "case_id": play["case_id"],
                "case_version_id": play["case_version_id"],
                **({"monitor": monitor, "continuation_status": continuation_status} if monitor is not None else {}),
                "orders": public_orders,
                "released_results": released_results,
                **({"clinical": clinical.projection(play)} if "clinical" in play else {}),
                **({"platform": platform_projection, "platform_configuration": play["platform"]["configuration_id"]}
                   if platform_projection is not None else {}),
                **({"laboratory": laboratory.projection(play, self.physiology is not None
                    and self.physiology.verify_available() and play["status"] == "active"
                    and continuation_status == "available")} if "physiology" in play else {}),
                **({"pulse_investigations": pulse_traces.projection(play, self.physiology is not None
                    and self.physiology.verify_available() and play["status"] == "active"
                    and continuation_status == "available")} if "physiology" in play else {}),
                "history": {"verified_prior_episodes": 0},
                "subjective_reports": {
                    # This fixture represents one distinct episode, not one episode per utterance.
                    "prior_episodes": int(any(
                        "subjective-prior-episodes" in utterance.get("fact_refs", [])
                        for utterance in play["dialogue_history"]
                    ))
                },
                "dialogue_history": [dict(utterance) for utterance in play["dialogue_history"]],
                "interpretation_aids": [dict(aid) for aid in play["interpretation_aids"]],
                "submission": play["submission"],
                "debrief": play["debrief"],
                "review": play.get("review") or ({"status": "prompted"} if play["status"] == "encounter_complete" else None),
            },
        )

    def _platform_read(self, connection, actor, playthrough_id):
        state = self._load_state(connection)
        play = state["plays"].get(playthrough_id)
        if play is None:
            return "not_found", None
        if actor.role != "learner" or actor.actor_id != play["owner_id"]:
            return "forbidden", None
        if "platform" not in play:
            return "unavailable", None
        if self.provider_dispatch is None or not self._continuation_available(play, connection, playthrough_id):
            return "restore_blocked", None
        try:
            self._platform_dispatch(play).restore(play["platform"], playthrough_id, play["revision"], play["elapsed_ms"])
        except Exception:
            return "restore_blocked", None
        return "available", play

    def project_platform(self, actor, playthrough_id):
        """Read the closed engineering projection; no private candidates are included."""
        with closing(self._connect()) as connection:
            connection.execute("BEGIN")
            status, play = self._platform_read(connection, actor, playthrough_id)
            if status != "available":
                raise PermissionError(status)
            return self._platform_dispatch(play).projection(play["platform"], playthrough_id,
                play["revision"], play["elapsed_ms"], play["status"])

    def read_monitor_preview(self, actor, playthrough_id, revision):
        """Read a four-second native fork. This preview is never submission evidence."""
        with closing(self._connect()) as connection:
            connection.execute("BEGIN")
            play = self._load_state(connection)["plays"].get(playthrough_id)
            if play is None:
                return ArtifactAccess("not_found")
            if actor.role != "learner" or actor.actor_id != play["owner_id"]:
                return ArtifactAccess("forbidden")
            if type(revision) is not int or revision != play["revision"]:
                return ArtifactAccess("revision_conflict")
            if play["status"] != "active" or "physiology" not in play:
                return ArtifactAccess("unavailable")
            if not self._continuation_available(play, connection, playthrough_id):
                return ArtifactAccess("restore_blocked")
            blob = self._checkpoint(connection, play)
            if blob is None or self.physiology is None or not self.physiology.verify_available():
                return ArtifactAccess("restore_blocked")
            meta = play["physiology"]
            source_ms, values, checksum = meta["source_time_ms"], list(meta["values"]), meta["state_sha256"]
        from pulse_cardio import read_trace, CHANNELS
        try:
            rows = read_trace(self.physiology, blob, source_ms, values, source_ms + pulse_traces.DURATION_MS, None)
            request = {"encounter_id": playthrough_id, "source_revision": revision,
                       "acquisition_id": "preview-" + _sha256([playthrough_id, revision, checksum]),
                       "source_time_ms": source_ms + pulse_traces.DURATION_MS}
            manifest, data = __import__("waveform_store").encode_waveform(
                rows, CHANNELS, request=request, modality="ecg",
                sampling={"sample_rate_hz": 50, "start_ms": source_ms, "duration_ms": pulse_traces.DURATION_MS},
                provenance_id="prov-pulse-cardio-synchronized-v1")
            # A preview has no release time and is never stored or offered as evidence.
            public = {key: manifest[key] for key in ("artifact_id", "modality", "format", "shape", "channels",
                       "sampling", "byte_length", "sha256", "acquired_at_ms")}
            require_valid("PublicArtifact", public)
            return ArtifactAccess("available", {"manifest": public, "data": data})
        except (PhysiologyError, pulse_traces.PulseSignalUnavailable, ValueError):
            return ArtifactAccess("unavailable")

    def read_waveform(self, actor, playthrough_id, artifact_id):
        with closing(self._connect()) as connection:
            connection.execute("BEGIN")
            play = self._load_state(connection)["plays"].get(playthrough_id)
            if play is not None and "clinical" in play:
                if actor.role != "learner" or actor.actor_id != play["owner_id"]:
                    return ArtifactAccess("forbidden")
                if not self._continuation_available(play, connection, playthrough_id):
                    return ArtifactAccess("restore_blocked")
                for order in play["clinical"]["orders"].values():
                    manifest = order.get("capture", {}).get("manifest")
                    if order["status"] == "released" and manifest and manifest["artifact_id"] == artifact_id:
                        try:
                            body = clinical_ecg.released_body(order["capture"], order["release_at_ms"])
                            return ArtifactAccess("available", {"manifest": body["artifact"],
                                                               "data": get_waveform(connection, manifest)})
                        except (ValueError, KeyError, TypeError):
                            return ArtifactAccess("corrupt_artifact")
            if play is not None and "pulse_investigations" in play:
                if actor.role != "learner" or actor.actor_id != play["owner_id"]:
                    return ArtifactAccess("forbidden")
                if not self._continuation_available(play, connection, playthrough_id):
                    return ArtifactAccess("restore_blocked")
                for order in play["pulse_investigations"]["orders"].values():
                    manifest = order["manifest"]
                    if (order["status"] == "released" and manifest["artifact_id"] == artifact_id
                            and manifest["visibility"] == "released"):
                        try:
                            return ArtifactAccess("available", {"manifest": public_manifest(manifest),
                                                               "data": get_waveform(connection, manifest)})
                        except (ValueError, KeyError, TypeError):
                            return ArtifactAccess("corrupt_artifact")
        return self._read_platform_artifact(actor, playthrough_id, artifact_id, "f32le")

    def read_volume(self, actor, playthrough_id, artifact_id):
        return self._read_platform_artifact(actor, playthrough_id, artifact_id, "u16le-volume")

    def read_cine(self, actor, playthrough_id, artifact_id):
        return self._read_platform_artifact(actor, playthrough_id, artifact_id, "u16le-cine")

    def _read_platform_artifact(self, actor, playthrough_id, artifact_id, format_name):
        with closing(self._connect()) as connection:
            connection.execute("BEGIN")
            status, play = self._platform_read(connection, actor, playthrough_id)
            if status != "available":
                return ArtifactAccess(status)
            for order in play["platform"]["orders"].values():
                manifest = order["manifests"].get(artifact_id)
                if (manifest is not None and manifest["format"] == format_name and order["status"] == "released"
                        and manifest["visibility"] == "released"):
                    try:
                        data = get_waveform(connection, manifest)
                        return ArtifactAccess("available", {"manifest": public_manifest(manifest), "data": data})
                    except (ValueError, TypeError, KeyError):
                        return ArtifactAccess("corrupt_artifact")
            return ArtifactAccess("unavailable")

    def _validated_artifact_order_access(self, actor, playthrough_id, artifact_id):
        with closing(self._connect()) as connection:
            connection.execute("BEGIN")
            state = self._load_state(connection)
            play = state["plays"].get(playthrough_id)
            status, order = self._artifact_order_access(actor, play, artifact_id)
            if status == "available" and not self._continuation_available(play, connection, playthrough_id):
                return "restore_blocked", None
            return status, order

    def read_artifact(self, actor: Actor, playthrough_id: str, artifact_id: str) -> ArtifactAccess:
        status, order = self._validated_artifact_order_access(actor, playthrough_id, artifact_id)
        if status != "available":
            return ArtifactAccess(status)
        return ArtifactAccess("available", dict(order["result"]))

    def artifact_metadata(self, actor: Actor, playthrough_id: str, artifact_id: str) -> ArtifactAccess:
        status, order = self._validated_artifact_order_access(actor, playthrough_id, artifact_id)
        if status != "available":
            return ArtifactAccess(status)
        result = order["result"]
        return ArtifactAccess(
            "available",
            {
                "item_id": artifact_id,
                "kind": order["kind"],
                "acquisition_id": order["acquisition_id"],
                "collected_at_ms": result["collected_at_ms"],
                "released_at_ms": result["released_at_ms"],
                "units": result.get("units"),
                "quality": result["quality"],
                "primary_media_status": "available" if result.get("primary_media_available", True) else "unavailable",
                "accessible_text_available": order["kind"] == "trace" or "value" in result,
            },
        )

    def read_asset(
        self,
        actor: Actor,
        playthrough_id: str,
        artifact_id: str,
        asset_id: str = "primary",
    ) -> ArtifactAccess:
        status, order = self._validated_artifact_order_access(actor, playthrough_id, artifact_id)
        if status != "available":
            return ArtifactAccess(status)
        result = order["result"]
        if asset_id == "primary":
            if not result.get("primary_media_available", True):
                return ArtifactAccess("unavailable")
            if order["kind"] == "trace":
                return ArtifactAccess(
                    "available",
                    {
                        "asset_id": "primary",
                        "representation": "synthetic-12-channel-display-preview" if result.get("display_waveform") else "synthetic-trace",
                        "samples": list(result["samples"]),
                        "units": result["units"],
                        **({"display_waveform": dict(result["display_waveform"])} if result.get("display_waveform") else {}),
                    },
                )
            return ArtifactAccess("available", {"asset_id": "primary", "representation": "synthetic-scalar", "value": result["value"], "units": result["units"]})
        if asset_id == "accessible-text":
            if order["kind"] == "trace":
                offsets = result.get("sample_offsets", [0, 1, 2][: len(result["samples"])])
                if result.get("display_waveform"):
                    display = result["display_waveform"]
                    text = (
                        "Software-generated 12-channel display fixture; not an ECG or medical evidence. "
                        f"Duration {display['duration_seconds']} seconds; sample rate {display['sample_rate_hz']} Hz; "
                        f"display scale {display['paper_speed_mm_s']} mm/s and "
                        f"10 mm per fixture-mV. Channels: " + ", ".join(display["lead_order"]) + ". "
                        "The signal shape and channel relationships are arbitrary and have no diagnostic meaning."
                    )
                else:
                    text = result.get("accessible_text") or "Trace samples: " + ", ".join(map(str, result["samples"])) + f" {result['units']}. This is a fictional software fixture, not medical evidence."
                return ArtifactAccess(
                    "available",
                    {
                        "asset_id": "accessible-text",
                        "text": text,
                        "samples": list(result["samples"]),
                        "sample_offsets": list(offsets),
                        "units": result["units"],
                    },
                )
            return ArtifactAccess(
                "available",
                {"asset_id": "accessible-text", "text": f"Measured value: {result['value']} {result['units']}.", "value": result["value"], "units": result["units"]},
            )
        return ArtifactAccess("asset_not_found")

    @staticmethod
    def _artifact_order_access(
        actor: Actor,
        play: Mapping[str, Any] | None,
        artifact_id: str,
    ) -> tuple[str, Mapping[str, Any] | None]:
        if play is None:
            return "not_found", None
        if not (
            (actor.role == "learner" and actor.actor_id == play["owner_id"])
            or actor.role == "authority"
        ):
            return "forbidden", None
        order = play["orders"].get(artifact_id)
        if order is None:
            return "not_found", None
        status = order["status"]
        if status == "released":
            return "available", order
        if status == "closed_at_submission":
            return "withheld", None
        if status in {"failed", "cancelled", "unsupported", "unavailable"}:
            return status, None
        return "withheld", None

    def trusted_events(self, playthrough_id: str) -> Sequence[ClinicalEvent]:
        with closing(self._connect()) as connection:
            state = self._load_state(connection)
        if playthrough_id == "catalog":
            records = state["catalog_events"]
        else:
            play = state["plays"].get(playthrough_id)
            records = [] if play is None else play["events"]
        return tuple(ClinicalEvent(**record) for record in records)
