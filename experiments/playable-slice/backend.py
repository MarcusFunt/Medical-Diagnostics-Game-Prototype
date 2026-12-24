"""Local CLI adapter to the Gate A authority for fictional teaching and engineering cases.

Protocol: JSON lines over stdin/stdout. During model calls the backend emits a
model_request and awaits a model_result from the trusted Node server.
"""
from __future__ import annotations

import json
import base64
import os
import sqlite3
import sys
import time
import uuid
from contextlib import closing
from dataclasses import asdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "gate-a"))
from authority import SQLiteAuthority
from port import Actor, Command
from workers import StubWorker
from pulse_adapter import NativePulseRuntime
import pulse_conditions
import clinical_cases as clinical
import patient_state
import reference_sources
from provider_dispatch import WaveformDispatchers

DB = Path(os.environ.get("GAME_DB_PATH", str(HERE / "local-demo.sqlite3"))).resolve()
LEARNER = Actor("local-learner", "learner")
AUTHORITY = Actor("internal-release-service", "authority")


def emit(payload):
    print(json.dumps(payload, separators=(",", ":"), ensure_ascii=False), flush=True)


class LunaPipe:
    supports_compound = os.environ.get("GAME_CLINICAL_BATCH_PROTOCOL") == "1"

    @staticmethod
    def read_result():
        raw = sys.stdin.readline()
        if not raw:
            return {"status": "unavailable"}
        try:
            answer = json.loads(raw)
            if answer.get("type") != "model_result" or not isinstance(answer.get("result"), dict):
                return {"status": "error"}
            return answer["result"]
        except (ValueError, TypeError):
            return {"status": "error"}

    def complete(self, purpose, context):
        # Fixture-A's internal reference assessment contains its scoring target.
        # Do not send that diagnosis-bearing payload to a pre-submission model.
        if purpose == "explanation":
            return {"status": "unavailable"}
        emit({"type": "model_request", "purpose": purpose, "context": context})
        return self.read_result()

    def complete_many(self, purpose, contexts):
        # Older running gateways can service several single-topic requests.
        # Responses may arrive in any order and are consumed as a topic set.
        results, started = [], time.monotonic()
        for offset in range(0, len(contexts), 4):
            if time.monotonic() - started > 30:
                return [{"status": "model_retrieval_timeout"}]
            batch = contexts[offset:offset + 4]
            for context in batch:
                emit({"type": "model_request", "purpose": purpose, "context": context})
            results.extend(self.read_result() for _ in batch)
        return results


def sessions_table():
    DB.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB)
    try:
        connection.execute("CREATE TABLE IF NOT EXISTS local_sessions (playthrough_id TEXT PRIMARY KEY, case_id TEXT NOT NULL)")
        connection.execute("CREATE TABLE IF NOT EXISTS local_database_identity (singleton INTEGER PRIMARY KEY CHECK(singleton=1), instance_id TEXT NOT NULL)")
        connection.execute("INSERT OR IGNORE INTO local_database_identity VALUES (1,?)", (uuid.uuid4().hex,))
        connection.commit()
    finally:
        connection.close()


def database_identity():
    with closing(sqlite3.connect(DB)) as con:
        return con.execute("SELECT instance_id FROM local_database_identity WHERE singleton=1").fetchone()[0]


def session_ids():
    with closing(sqlite3.connect(DB)) as con:
        return list(con.execute("SELECT playthrough_id, case_id FROM local_sessions ORDER BY rowid DESC"))


def known_session(playthrough_id):
    return isinstance(playthrough_id, str) and any(row[0] == playthrough_id for row in session_ids())


def to_dict(obj):
    return asdict(obj)


def ensure_fixture(authority):
    catalog = authority.project(LEARNER, "catalog")
    if "Fixture-A" not in catalog.data.get("playable_case_ids", []):
        result = authority.execute(LEARNER, Command(
            "demo-fixture-create", "catalog", None, "generate_case",
            {"case_id": "Fixture-A", "mandatory_evidence": True},
        ))
        if result.status == "database_mismatch":
            return False
        if result.status not in ("committed", "case_exists"):
            raise RuntimeError("fixture_creation_failed_" + result.status)
    return True


def ensure_clinical_catalog(authority):
    # Stable starter seeds are published once. New encounters can publish new seeds.
    existing = {c["id"] for c in authority.project(LEARNER, "catalog").data.get("clinical_cases", [])}
    for seed in range(6):
        if clinical.make_case(seed)["case_id"] in existing:
            continue
        result = authority.execute(LEARNER, Command(
            f"clinical-starter-{clinical.MODEL_VERSION}-{seed}", "catalog", None, "generate_clinical_case", {"seed": seed}))
        if result.status == "database_mismatch":
            return False
        if result.status not in ("committed", "case_exists"):
            raise RuntimeError("clinical_catalog_failed_" + result.status)
    for seed in range(3):
        case = clinical.make_case(seed, patient_state.COMPOSED_MODEL)
        if case["case_id"] in existing:
            continue
        result = authority.execute(LEARNER, Command(
            f"clinical-starter-{patient_state.COMPOSED_MODEL}-{seed}", "catalog", None,
            "generate_clinical_case", {"seed": seed, "model_version": patient_state.COMPOSED_MODEL}))
        if result.status == "database_mismatch":
            return False
        if result.status not in ("committed", "case_exists"):
            raise RuntimeError("clinical_catalog_failed_" + result.status)
    return True


def handle(request):
    op = request.get("op")
    if op not in {"bootstrap", "start", "command", "asset", "metadata", "waveform", "volume", "cine", "monitor_preview"}:
        return {"status": "unsupported_operation"}
    configuration = request.get("provider_configuration") if op == "start" else None
    condition = request.get("pulse_condition") if op == "start" else None
    if configuration is not None and configuration not in ("waveform-1", "waveform-adapters-1", "investigations-1", "investigations-2", "reference-data-1", "ptb-xl-1"):
        return {"status": "invalid_command"}
    if condition is not None and (not isinstance(condition, str) or configuration is not None):
        return {"status": "invalid_command"}
    sessions_table()
    initial_database_id=database_identity() if op=="bootstrap" else None
    # A recovered browser command must never mutate a replacement database.
    # Check before creating the fixture or dispatching any user command.
    if op in {"start", "command"} and request.get("database_id") != database_identity():
        return {"status": "database_mismatch"}
    install = os.environ.get("GAME_PULSE_INSTALL")
    # Existing root-player starts retain their original fixture. The workspace
    # explicitly opts in, and restored provider encounters always need the runtime.
    dispatcher = WaveformDispatchers() if op != "start" or configuration is not None else None
    physiology = NativePulseRuntime(install) if install else None
    authority = SQLiteAuthority(DB, worker=StubWorker(auto_prepare=True), luna=LunaPipe(),
                                physiology=physiology, demo_release=True, player_safe=True,
                                provider_dispatch=dispatcher,
                                expected_database_id=request.get("database_id") if op in {"start", "command"} else None)
    if not ensure_fixture(authority):
        return {"status": "database_mismatch"}
    if op == "bootstrap":
        if request.get("view") == "workspace" and not ensure_clinical_catalog(authority):
            return {"status": "database_mismatch"}
        # Catalog, saved encounter metadata and the selected encounter are
        # derived from a single authority read snapshot. The local session
        # index is only an index; authorization still belongs to Gate A.
        index=session_ids()
        snapshots=authority.project_many(LEARNER,["catalog",*(play_id for play_id,_ in index)])
        cases=snapshots[0]
        if request.get("view") != "workspace":
            # The legacy player only renders the engineering fixture.
            from dataclasses import replace
            cases = replace(cases, data={**cases.data, "playable_case_ids": ["Fixture-A"], "clinical_cases": []})
        entries=[]
        selected=request.get("playthrough_id")
        selected_projection=None
        for (play_id,case_id),p in zip(index,snapshots[1:]):
            if p.status in {"not_found","forbidden"}:
                continue
            # A restored encounter identity takes precedence over the local index.
            case_id=p.data.get("case_id",case_id)
            if request.get("view")!="workspace" and (
                    case_id!="Fixture-A" or "platform" in p.data or "clinical" in p.data):
                continue
            entries.append({"playthrough_id":play_id,"case_id":case_id,
                            "status":p.status,"elapsed_ms":p.elapsed_ms})
            if isinstance(selected,str) and selected==play_id:
                selected_projection=p
        projection = to_dict(selected_projection) if selected_projection else None
        if database_identity()!=initial_database_id:
            return {"status":"database_mismatch"}
        return {"status": "ok", "database_id": initial_database_id, "catalog": to_dict(cases), "sessions": entries,
                **({"platform_catalog": dispatcher.catalog(), "reference_sources": reference_sources.catalog(),
                    "pulse_conditions": pulse_conditions.catalog() if physiology and physiology.verify_available() else []}
                   if request.get("view") == "workspace" else {}),
                "projection": projection}
    if op == "start":
        case_id = request.get("case_id")
        if not isinstance(case_id, str):
            return {"status": "case_not_found"}
        # Explicit request identity makes lost start responses replay-safe.
        request_id = request.get("command_id")
        if request_id is None:
            request_id = str(uuid.uuid4())  # backwards-compatible CLI callers
        try:
            request_id = uuid.UUID(request_id)
        except (ValueError, TypeError, AttributeError):
            return {"status": "invalid_command"}
        if case_id in ("new-clinical", "new-anaemia", "new-anaemia-varied", "new-metabolic", "new-multisystem", "new-respiratory", "new-acid-base", "new-practice", "new-practice-measured", "new-renal", "new-cardiac", "new-practice-expanded"):
            if configuration is not None or condition is not None:
                return {"status": "invalid_command"}
            seed = request_id.int & 0x7fffffff
            version = {"new-anaemia": patient_state.COMPOSED_MODEL,
                       "new-anaemia-varied": patient_state.VARIED_MODEL,
                       "new-metabolic": patient_state.METABOLIC_MODEL,
                       "new-multisystem": patient_state.MULTISYSTEM_MODEL,
                       "new-respiratory": patient_state.RESPIRATORY_MODEL,
                       "new-acid-base": patient_state.ACID_BASE_MODEL,
                       "new-renal": patient_state.RENAL_MODEL,
                       "new-cardiac": patient_state.CARDIAC_MODEL}.get(case_id)
            practice_version = {"new-practice": clinical.PRACTICE_VERSION,
                "new-practice-measured": clinical.MEASURED_PRACTICE_VERSION,
                "new-practice-expanded": clinical.EXPANDED_PRACTICE_VERSION}.get(case_id)
            generated = authority.execute(LEARNER, Command(
                "clinical-generate-" + request_id.hex, "catalog", None,
                "generate_clinical_case", {"seed": seed, **({"model_version": version}
                    if version is not None else {}), **({"practice_version": practice_version}
                    if practice_version is not None else {})}))
            if generated.status == "database_mismatch":
                return {"status": "database_mismatch"}
            if generated.status not in ("committed", "case_exists"):
                return to_dict(generated)
            case_id = generated.data["case_id"]
        elif case_id != "Fixture-A":
            clinical_ids = {c["id"] for c in authority.project(LEARNER, "catalog").data.get("clinical_cases", [])}
            if case_id not in clinical_ids:
                return {"status": "case_not_found"}
        play_id = "demo-" + request_id.hex
        result = authority.execute(LEARNER, Command(
            "start-" + play_id, "case:" + case_id, None,
            "start_playthrough", {"playthrough_id": play_id,
                **({"provider_configuration": configuration} if configuration is not None else {}),
                **({"pulse_condition": condition} if condition is not None else {})},
        ))
        if result.status == "database_mismatch":
            return {"status": "database_mismatch"}
        if result.status != "committed":
            return to_dict(result)
        return {"status": "committed", "playthrough_id": play_id,
                "projection": to_dict(authority.project(LEARNER, play_id))}
    play_id = request.get("playthrough_id")
    if not known_session(play_id):
        return {"status": "not_found"}
    if op == "monitor_preview":
        access = authority.read_monitor_preview(LEARNER, play_id, request.get("revision"))
        if access.status != "available":
            return {"status": access.status}
        return {"status": "available", "revision": request.get("revision"), "encoding": "f32le-base64",
                "manifest": access.artifact["manifest"],
                "data_base64": base64.b64encode(access.artifact["data"]).decode("ascii")}
    if op in {"waveform", "volume", "cine"}:
        artifact_id = request.get("artifact_id")
        if not isinstance(artifact_id, str):
            return {"status": "invalid_command"}
        access = {"waveform": authority.read_waveform, "volume": authority.read_volume,
                  "cine": authority.read_cine}[op](LEARNER, play_id, artifact_id)
        if access.status != "available":
            return {"status": access.status}
        return {"status": "available", "encoding": {"waveform": "f32le-base64", "volume": "u16le-base64",
                "cine": "u16le-cine-base64"}[op],
                "manifest": access.artifact["manifest"],
                "data_base64": base64.b64encode(access.artifact["data"]).decode("ascii")}
    if op in {"asset", "metadata"}:
        item = request.get("item_id")
        if item not in {"A", "T"}:
            return {"status": "not_found"}
        result = (authority.read_asset(LEARNER, play_id, item,
                                      "accessible-text" if request.get("text") else "primary")
                  if op == "asset" else authority.artifact_metadata(LEARNER, play_id, item))
        return to_dict(result)
    kind = request.get("kind")
    allowed = {"order_tests", "order_platform_investigation", "order_pulse_laboratory", "order_pulse_trace", "open_platform_artifact", "wait", "ask_patient", "open_artifact",
               "request_interpretation", "submit_diagnosis", "review_case", "skip_review",
               "clinical_examine", "order_clinical_investigation"}
    if kind not in allowed:
        return {"status": "unsupported_command"}
    data = request.get("payload", {})
    if not isinstance(data, dict):
        return {"status": "invalid_command"}
    # Validation, authorization, and command idempotency remain inside the Case Authority.
    command_id = request.get("command_id")
    revision = request.get("expected_revision")
    if not isinstance(command_id, str) or not (0 < len(command_id) <= 128):
        return {"status": "invalid_command"}
    if not isinstance(revision, int) or isinstance(revision, bool) or revision < 0:
        return {"status": "invalid_command"}
    result = authority.execute(LEARNER, Command(command_id, play_id, revision, kind, data))
    if result.status == "database_mismatch":
        return {"status": "database_mismatch"}
    return {"receipt": to_dict(result),
            "projection": to_dict(authority.project(LEARNER, play_id))}


def main():
    # The JSON-lines protocol is UTF-8 even when Windows selects a legacy code page.
    sys.stdin.reconfigure(encoding="utf-8", errors="strict")
    sys.stdout.reconfigure(encoding="utf-8", errors="strict")
    request = sys.stdin.readline()
    try:
        if not request or len(request) > 65536:
            raise ValueError("invalid_request")
        response = handle(json.loads(request))
    except (ValueError, TypeError, KeyError) as exc:
        response = {"status": "invalid_request"}
    except Exception as exc:
        print("backend_failure: " + type(exc).__name__, file=sys.stderr)
        response = {"status": "internal_error"}
    emit({"type": "result", "data": response})


if __name__ == "__main__":
    main()
