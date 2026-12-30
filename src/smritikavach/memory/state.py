"""Compares the memory table with the state that the audit log implies.

Every entry that writes, releases or deletes a memory holds a hash of the whole record. Someone who only
edits the table therefore leaves a difference.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Iterable
from typing import Any

# event -> the status of the memory afterwards (None: it no longer exists)
CHANGES = {
    "memory.stored": "stored",
    "memory.quarantined": "quarantined",
    "quarantine.released": "stored",
    "memory.deleted": None,
    "quarantine.deleted": None,
}


class DatabaseTampered(RuntimeError):
    """The database did not keep what the engine wrote, so the write was rolled back."""


def record_hash(row: sqlite3.Row | dict[str, Any]) -> str:
    """SHA-256 over every column of one memory, including its status and its embedding.

    A dict of the intended values and the stored row give the same hash.
    """
    record = {}
    for name in row.keys():  # noqa: SIM118  (a Row iterates over values)
        value = row[name]
        if name in ("text", "embedding"):  # hashed first, to keep the record small
            raw = value.encode("utf-8", "surrogatepass") if isinstance(value, str) else value
            value = [type(value).__name__, hashlib.sha256(raw or b"").hexdigest()]
        elif isinstance(value, bytes):
            value = ["bytes", value.hex()]
        record[name] = value
    text = json.dumps(record, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def read_record(connection: sqlite3.Connection, memory_id: str) -> dict[str, Any] | None:
    row = connection.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone()
    return dict(row) if row else None


def confirm(connection: sqlite3.Connection, memory_id: str, intended: dict[str, Any] | None) -> None:
    """Last step of a write: what is stored must be exactly what was intended (None: nothing)."""
    stored = read_record(connection, memory_id)
    if (stored and record_hash(stored)) != (intended and record_hash(intended)):
        raise DatabaseTampered(
            "The database changed this record while it was being saved, so nothing was saved. "
            "Use Verify on the Audit page to see what was added to the database."
        )


def read_table(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    found = connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'memories'")
    return connection.execute("SELECT * FROM memories").fetchall() if found.fetchone() else []


def compare(entries: Iterable[tuple[str, dict[str, Any]]], rows: list[sqlite3.Row]) -> list[dict[str, str]]:
    """Problems as {id, problem}; problem is changed, moved, added, missing or old_format."""
    expected: dict[str, tuple[str, Any]] = {}
    problems: dict[str, str] = {}
    for event, payload in entries:
        if event not in CHANGES:
            continue
        memory_id = str(payload.get("id"))
        if "state_before" in payload:
            before = expected.pop(memory_id, None)
            old_format = before is not None and before[1] is None  # nothing to compare with
            if not old_format and (before is None or before[1] != payload["state_before"]):
                problems[memory_id] = "changed"  # edited before it was released or deleted
        status = CHANGES[event]
        if status:
            expected[memory_id] = (status, payload.get("state"))
        else:
            expected.pop(memory_id, None)
    for row in rows:
        memory_id = str(row["id"])
        known = expected.pop(memory_id, None)
        if known is None:
            problems[memory_id] = "added"
        elif known[0] != row["status"]:
            problems[memory_id] = "moved"
        elif known[1] is None:
            problems[memory_id] = "old_format"  # saved before the log held a hash of the record
        elif known[1] != record_hash(row):
            problems[memory_id] = "changed"
    problems.update(dict.fromkeys(expected, "missing"))
    return [{"id": memory_id, "problem": problem} for memory_id, problem in problems.items()]
