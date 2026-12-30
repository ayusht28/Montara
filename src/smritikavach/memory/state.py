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


def record_hash(row: sqlite3.Row) -> str:
    """SHA-256 over every column of one memory, including its status and its embedding."""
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


def current_hash(connection: sqlite3.Connection, memory_id: str) -> str:
    return record_hash(connection.execute("SELECT * FROM memories WHERE id = ?", (memory_id,)).fetchone())


def read_table(connection: sqlite3.Connection) -> list[sqlite3.Row]:
    found = connection.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'memories'")
    return connection.execute("SELECT * FROM memories").fetchall() if found.fetchone() else []


def compare(entries: Iterable[tuple[str, dict[str, Any]]], rows: list[sqlite3.Row]) -> list[dict[str, str]]:
    """Problems as {id, problem}; problem is changed, moved, added or missing."""
    expected: dict[str, tuple[str, Any]] = {}
    problems: dict[str, str] = {}
    for event, payload in entries:
        if event not in CHANGES:
            continue
        memory_id = str(payload.get("id"))
        if "state_before" in payload:
            before = expected.pop(memory_id, None)
            if before is None or before[1] != payload["state_before"]:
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
        elif known[1] != record_hash(row):
            problems[memory_id] = "changed"
    problems.update(dict.fromkeys(expected, "missing"))
    return [{"id": memory_id, "problem": problem} for memory_id, problem in problems.items()]
