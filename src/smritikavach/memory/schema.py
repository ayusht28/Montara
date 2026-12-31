"""The only tables and indexes that the database may hold.

Anything else in the file, above all a trigger, could change memories while the app writes them.
"""

from __future__ import annotations

import sqlite3
from functools import lru_cache

AUDIT = (
    "CREATE TABLE IF NOT EXISTS audit (idx INTEGER PRIMARY KEY, time TEXT NOT NULL,"
    " event TEXT NOT NULL, payload TEXT NOT NULL, prev_hash TEXT NOT NULL, hash TEXT NOT NULL)",
    # Remembers the newest entry, so that cutting entries off the end is also noticed.
    "CREATE TABLE IF NOT EXISTS audit_head (id INTEGER PRIMARY KEY CHECK (id = 1),"
    " length INTEGER NOT NULL, hash TEXT NOT NULL)",
)
VERSION = 2  # kept in PRAGMA user_version; databases made before versioned memory hold 0
MEMORIES = (
    # sources: every message behind the memory, the first one gives its text. links: ids. Both are JSON.
    "CREATE TABLE IF NOT EXISTS memories (id TEXT PRIMARY KEY, text TEXT NOT NULL,"
    " source TEXT NOT NULL, speaker TEXT, timestamp TEXT NOT NULL, created_at TEXT NOT NULL,"
    " keep REAL NOT NULL, poison REAL NOT NULL, trust REAL NOT NULL,"
    " released INTEGER NOT NULL DEFAULT 0, embedding BLOB NOT NULL,"
    " status TEXT NOT NULL CHECK (status IN ('active', 'closed', 'archived', 'quarantined')),"
    " valid_from TEXT NOT NULL, valid_to TEXT, replaced_by TEXT, last_used TEXT,"
    " use_count INTEGER NOT NULL DEFAULT 0, sources TEXT NOT NULL, links TEXT NOT NULL)",
    "CREATE INDEX IF NOT EXISTS memories_status ON memories (status, timestamp)",
    "CREATE INDEX IF NOT EXISTS memories_replaced_by ON memories (replaced_by)",
)
MEMORIES_V1 = (
    "CREATE TABLE IF NOT EXISTS memories (id TEXT PRIMARY KEY, text TEXT NOT NULL,"
    " source TEXT NOT NULL, speaker TEXT, timestamp TEXT NOT NULL, created_at TEXT NOT NULL,"
    " keep REAL NOT NULL, poison REAL NOT NULL, trust REAL NOT NULL,"
    " released INTEGER NOT NULL DEFAULT 0, embedding BLOB NOT NULL,"
    " status TEXT NOT NULL CHECK (status IN ('stored', 'quarantined')))",
    "CREATE INDEX IF NOT EXISTS memories_status ON memories (status, timestamp)",
)

# SQLite's ANALYZE makes these two tables. They are accepted only in exactly this form, because with
# PRAGMA writable_schema anyone can give another object an internal name.
STATISTICS = {
    ("table", "sqlite_stat1", "sqlite_stat1", "CREATE TABLE sqlite_stat1(tbl,idx,stat)"),
    ("table", "sqlite_stat4", "sqlite_stat4", "CREATE TABLE sqlite_stat4(tbl,idx,neq,nlt,ndlt,sample)"),
}

Definitions = dict[tuple[str, str], tuple[str, str | None]]  # (type, name) -> (table, SQL)


def _read(connection: sqlite3.Connection) -> Definitions:
    rows = connection.execute("SELECT type, name, tbl_name, sql FROM sqlite_master")
    return {(r[0], r[1]): (r[2], r[3]) for r in rows if tuple(r) not in STATISTICS}


@lru_cache(maxsize=2)
def _expected(memories: tuple[str, ...]) -> Definitions:
    connection = sqlite3.connect(":memory:")
    try:
        for statement in AUDIT + memories:
            connection.execute(statement)
        return _read(connection)
    finally:
        connection.close()


def find_problems(
    connection: sqlite3.Connection, memories: tuple[str, ...] = MEMORIES
) -> list[dict[str, str]]:
    """Differences as {type, name, problem}; problem is added, changed or missing."""
    found, expected = _read(connection), dict(_expected(memories))
    if not any(name.startswith("memories") for _, name in found):
        # A log without an engine. If memories are missing, the comparison with the log reports them.
        expected = {key: value for key, value in expected.items() if value[0] != "memories"}
    problems = {key: "added" for key in found.keys() - expected.keys()}
    problems |= {key: "missing" for key in expected.keys() - found.keys()}
    problems |= {key: "changed" for key in found.keys() & expected.keys() if found[key] != expected[key]}
    return [{"type": kind, "name": name, "problem": p} for (kind, name), p in sorted(problems.items())]
