"""Offline migration of a SQLite snapshot. The source is always opened read-only."""
from __future__ import annotations

from contextlib import closing
import hashlib
import json
from pathlib import Path
import sqlite3
import uuid

VERSION = 1


def _snapshot(source: Path, destination: Path):
    source, destination = source.resolve(), destination.resolve()
    if source == destination or not source.is_file():
        raise ValueError("source must exist and differ from destination")
    destination.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation protects existing databases and backups.
    with destination.open("xb"):
        pass
    try:
        with closing(sqlite3.connect(source.as_uri() + "?mode=ro", uri=True)) as src:
            with closing(sqlite3.connect(destination)) as dst:
                src.backup(dst)
                if dst.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("snapshot integrity check failed")
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return destination


def _legacy_digest(connection):
    row = connection.execute("SELECT payload FROM authority_state WHERE singleton=1").fetchone()
    try:
        state = json.loads(row[0]) if row is not None else None
    except (ValueError, TypeError) as exc:
        raise ValueError("invalid legacy authority state") from exc
    if not isinstance(state, dict) or type(state.get("schema_version")) is not int or state["schema_version"] != 1:
        raise ValueError("unsupported legacy authority state")
    return hashlib.sha256(row[0].encode("utf-8")).hexdigest()


def _platform_version(connection):
    """Unversioned legacy backups are supported only after legacy validation."""
    exists = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='platform_metadata'").fetchone()
    if not exists:
        return None
    try:
        rows = connection.execute("SELECT singleton, version FROM platform_metadata").fetchall()
    except sqlite3.DatabaseError as exc:
        raise ValueError("invalid platform metadata") from exc
    if len(rows) != 1 or rows[0][0] != 1 or type(rows[0][1]) is not int or rows[0][1] != VERSION:
        raise ValueError("unsupported platform database version")
    return rows[0][1]


def _rotate_identity(connection):
    connection.execute("CREATE TABLE IF NOT EXISTS local_database_identity "
                       "(singleton INTEGER PRIMARY KEY CHECK(singleton=1), instance_id TEXT NOT NULL)")
    instance = uuid.uuid4().hex
    connection.execute("INSERT OR REPLACE INTO local_database_identity VALUES(1,?)", (instance,))
    return instance


def migrate_copy(source, destination):
    """Create a new, migrated copy. Never opens source for writes or replaces a file."""
    target = _snapshot(Path(source), Path(destination))
    try:
        with closing(sqlite3.connect(target)) as connection:
            try:
                connection.execute("BEGIN IMMEDIATE")
                before = _legacy_digest(connection)
                if _platform_version(connection) is None:
                    connection.execute("CREATE TABLE platform_metadata "
                                       "(singleton INTEGER PRIMARY KEY CHECK(singleton=1), version INTEGER NOT NULL)")
                    connection.execute("INSERT INTO platform_metadata VALUES(1,?)", (VERSION,))
                identity = _rotate_identity(connection)
                if _legacy_digest(connection) != before:
                    raise ValueError("legacy state changed during migration")
                if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("migration integrity check failed")
                connection.commit()
            except BaseException:
                connection.rollback()
                raise
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return {"version": VERSION, "legacy_state_sha256": before, "database_id": identity}


def recovery_copy(backup, destination):
    """Restore a backup to a fresh path with a new browser-session identity."""
    target = _snapshot(Path(backup), Path(destination))
    try:
        with closing(sqlite3.connect(target)) as connection:
            with connection:
                connection.execute("BEGIN IMMEDIATE")
                _legacy_digest(connection)
                _platform_version(connection)
                identity = _rotate_identity(connection)
                if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise ValueError("recovery integrity check failed")
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return identity
