"""Read-only developer synchronization of a saved Gate A encounter with Pulse."""
import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import sqlite3
import tempfile

import pulse_v23_sync as sync

SCHEMA = "pulse-v23-encounter/1"
FIELDS = {"schema", "database_sha256", "playthrough_id", "case_version_id", "revision",
          "observed_time_ms", "continuation", "sha256"}


def read_encounter(database, playthrough_id):
    """Read one consistent snapshot without opening the game authority for writing."""
    if not isinstance(playthrough_id, str) or not playthrough_id or len(playthrough_id) > 256:
        raise ValueError("invalid playthrough id")
    path = Path(database).resolve(strict=True)
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=10)) as db:
        db.execute("BEGIN")
        row = db.execute("SELECT payload FROM authority_state WHERE singleton=1").fetchone()
        if row is None:
            raise ValueError("missing authority state")
        state = json.loads(row[0])
        play = state.get("plays", {}).get(playthrough_id)
        if not isinstance(play, dict) or play.get("playthrough_id") != playthrough_id:
            raise ValueError("unknown playthrough")
        model = play.get("_private_case", {}).get("clinical_model")
        sync.plan_for_case(model, allow_partial=True)  # Reject non-v23 or altered cases.
        revision, elapsed = play.get("revision"), play.get("elapsed_ms")
        if (type(revision) is not int or revision < 0 or type(elapsed) is not int
                or not 0 <= elapsed <= sync.MAX_TIME_MS
                or not isinstance(play.get("case_version_id"), str)):
            raise ValueError("invalid encounter clock or identity")
        identity = None
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='local_database_identity'").fetchone():
            identity_row = db.execute("SELECT instance_id FROM local_database_identity WHERE singleton=1").fetchone()
            identity = identity_row[0] if identity_row else None
        database_hash = sync.bridge.fingerprint({"path": str(path), "instance": identity})
        return {"database_sha256": database_hash, "playthrough_id": playthrough_id,
                "case_version_id": play["case_version_id"], "revision": revision,
                "observed_time_ms": elapsed, "model": model}


def bind(snapshot, continuation):
    payload = {"schema": SCHEMA, **{k: snapshot[k] for k in
               ("database_sha256", "playthrough_id", "case_version_id", "revision", "observed_time_ms")},
               "continuation": continuation}
    return {**payload, "sha256": sync.bridge.fingerprint(payload)}


def validate(bound, snapshot, allow_partial):
    if (not isinstance(bound, dict) or set(bound) != FIELDS or bound["schema"] != SCHEMA
            or sync.bridge.fingerprint({k: v for k, v in bound.items() if k != "sha256"}) != bound["sha256"]
            or any(bound[k] != snapshot[k] for k in ("database_sha256", "playthrough_id", "case_version_id"))
            or type(bound["revision"]) is not int or not 0 <= bound["revision"] <= snapshot["revision"]
            or type(bound["observed_time_ms"]) is not int
            or not 0 <= bound["observed_time_ms"] <= snapshot["observed_time_ms"]
            or (bound["revision"] == snapshot["revision"]
                and bound["observed_time_ms"] != snapshot["observed_time_ms"])):
        raise ValueError("encounter checkpoint identity or revision mismatch")
    plan = sync.plan_for_case(snapshot["model"], allow_partial)
    sync.validate(bound["continuation"], snapshot["model"], plan, allow_partial)
    if bound["continuation"]["gate_time_ms"] > bound["observed_time_ms"]:
        raise ValueError("encounter checkpoint exceeds observed time")
    return bound["continuation"]


def sync_step(snapshot, install, bound=None, allow_partial=False, advance=sync.advance_isolated):
    previous = validate(bound, snapshot, allow_partial) if bound is not None else None
    start = previous["gate_time_ms"] if previous else 0
    target = min(snapshot["observed_time_ms"], (start // sync.STEP_MS * sync.STEP_MS) + sync.MAX_ADVANCE_MS)
    result = advance(snapshot["model"], target, install, previous, allow_partial)
    checkpoint = bind(snapshot, result.pop("checkpoint"))
    return checkpoint, {"playthrough_id": snapshot["playthrough_id"], "revision": snapshot["revision"],
        "observed_time_ms": snapshot["observed_time_ms"], "remaining_ms": snapshot["observed_time_ms"] - target,
        **result}


def write_atomic(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as f:
        temp = Path(f.name)
        f.write(sync.bridge.canonical(value))
    try:
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", required=True, type=Path)
    parser.add_argument("--playthrough", required=True)
    parser.add_argument("--install", required=True, type=Path)
    parser.add_argument("--checkpoint", required=True, type=Path)
    parser.add_argument("--allow-partial", action="store_true")
    args = parser.parse_args()
    # Prevent concurrent writers to the same developer checkpoint.
    lock = args.checkpoint.with_name(args.checkpoint.name + ".lock")
    lock.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    os.close(fd)
    try:
        snapshot = read_encounter(args.database, args.playthrough)
        bound = None
        if args.checkpoint.exists():
            if args.checkpoint.stat().st_size > 12_000_000:
                raise ValueError("checkpoint file too large")
            bound = json.loads(args.checkpoint.read_text(encoding="utf-8"))
        updated, result = sync_step(snapshot, args.install, bound, args.allow_partial)
        write_atomic(args.checkpoint, updated)
        latest = read_encounter(args.database, args.playthrough)
        result["encounter_changed_during_sync"] = latest["revision"] != snapshot["revision"]
        print(json.dumps(result, indent=2, allow_nan=False))
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    main()
