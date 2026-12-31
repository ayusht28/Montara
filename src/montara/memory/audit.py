"""Hash-chained audit log.

`verify()` checks the chain, that the memory table is in the state the log implies, and that nothing
(such as a trigger) was added to the database.

Limits:
- Someone who rewrites the table and rebuilds the whole chain to match is not detected, unless `head_hash`
  was noted somewhere else and is later passed to `verify(noted_head=...)`.
- Hashes of short texts can be guessed by trying likely texts, even after the memory is deleted.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from . import schema
from .database import Database
from .state import compare, read_table

GENESIS = "0" * 64


@dataclass(frozen=True)
class AuditEntry:
    index: int
    time: str
    event: str
    payload: dict[str, Any]
    prev_hash: str
    hash: str


@dataclass(frozen=True)
class VerifyResult:
    ok: bool
    first_bad_index: int | None
    length: int
    head_hash: str
    reason: str = ""
    memory_problems: list[dict[str, str]] = field(default_factory=list)  # {id, problem}
    schema_problems: list[dict[str, str]] = field(default_factory=list)  # {type, name, problem}


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def entry_hash(index: int, time: str, event: str, payload: dict[str, Any], prev_hash: str) -> str:
    return text_hash(
        canonical_json(
            {"index": index, "time": time, "event": event, "payload": payload, "prev_hash": prev_hash}
        )
    )


class AuditLog:
    def __init__(self, db: Database | str | Path = ":memory:") -> None:
        self.db = db if isinstance(db, Database) else Database(db)
        with self.db.transaction() as connection:
            for statement in schema.AUDIT:
                connection.execute(statement)
            connection.execute("INSERT OR IGNORE INTO audit_head VALUES (1, 0, ?)", (GENESIS,))

    def append(self, event: str, payload: dict[str, Any]) -> AuditEntry:
        """Add one entry. Inside `db.transaction()` it commits or rolls back with the caller's writes."""
        time = datetime.now(UTC).isoformat(timespec="microseconds")
        with self.db.transaction() as connection:
            # Continue from the remembered head, so appending can never hide a cut-off tail.
            head = connection.execute("SELECT length, hash FROM audit_head WHERE id = 1").fetchone()
            index, prev_hash = (head["length"], head["hash"]) if head else (0, GENESIS)
            digest = entry_hash(index, time, event, payload, prev_hash)
            connection.execute(
                "INSERT INTO audit VALUES (?, ?, ?, ?, ?, ?)",
                (index, time, event, canonical_json(payload), prev_hash, digest),
            )
            connection.execute("UPDATE audit_head SET length = ?, hash = ? WHERE id = 1", (index + 1, digest))
        return AuditEntry(index, time, event, payload, prev_hash, digest)

    def verify(
        self, noted_head: str | None = None, memories_schema: tuple[str, ...] = schema.MEMORIES
    ) -> VerifyResult:
        """Check every entry and report the first bad one (edited, removed or reordered).

        If the chain is good, also report memories that were changed, moved, added or removed outside the
        app. `first_bad_index` is then None and `memory_problems` names them.

        `schema_problems` names every trigger, view, table or index that was added, changed or removed.

        `noted_head` is a head hash saved earlier outside this database. It must still be in the chain.
        `memories_schema` is only for checking a database of an earlier version before it is converted.
        """
        with self.db.transaction(write=False) as connection:
            schema_problems = schema.find_problems(connection, memories_schema)
            tables = {r[0] for r in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            readable = {"audit", "audit_head"} <= tables
            if readable:
                rows = connection.execute("SELECT * FROM audit ORDER BY idx").fetchall()
                head = connection.execute("SELECT length, hash FROM audit_head WHERE id = 1").fetchone()
                memories = read_table(connection)
        # The slow part runs after the lock is released, so messages can still be saved.
        if readable:
            result = self._check(rows, head, memories, noted_head)
        else:
            result = VerifyResult(False, 0, 0, GENESIS, "a table of the audit log is missing")
        if not schema_problems:
            return result
        names = ", ".join(f"{p['type']} {p['name']} ({p['problem']})" for p in schema_problems[:10])
        reasons = [result.reason, f"the structure of the database was changed: {names}"]
        reason = "; ".join(filter(None, reasons))
        return replace(result, ok=False, reason=reason, schema_problems=schema_problems)

    def _check(self, rows: list[Any], head: Any, memories: list[Any], noted_head: str | None) -> VerifyResult:
        prev_hash = GENESIS
        length = len(rows)
        head_hash = str(rows[-1]["hash"]) if rows else GENESIS
        for position, row in enumerate(rows):
            reason = self._problem(row, position, prev_hash)
            if reason:
                return VerifyResult(False, position, length, head_hash, reason)
            prev_hash = row["hash"]
        if head is None:
            return VerifyResult(False, length, length, head_hash, "the record of the newest entry is missing")
        if head["length"] != length or head["hash"] != prev_hash:
            return VerifyResult(
                False, length, length, head_hash, "entries are missing from, or were added to, the end"
            )
        if noted_head is not None and noted_head != GENESIS and noted_head not in {r["hash"] for r in rows}:
            return VerifyResult(
                False, None, length, head_hash, "the noted head hash is not in this chain: it was rebuilt"
            )
        problems = compare(((r["event"], json.loads(r["payload"])) for r in rows), memories)
        if problems:
            old = sum(p["problem"] == "old_format" for p in problems)
            changed = len(problems) - old
            reasons = [
                f"memories changed outside the app: {changed}" if changed else "",
                f"memories saved by an older version, which cannot be checked: {old}" if old else "",
            ]
            reason = "; ".join(filter(None, reasons))
            return VerifyResult(False, None, length, head_hash, reason, problems)
        return VerifyResult(True, None, length, head_hash)

    @staticmethod
    def _problem(row: Any, position: int, prev_hash: str) -> str:
        if row["idx"] != position:
            return "an entry is missing before this point"
        if row["prev_hash"] != prev_hash:
            return "this entry does not follow the one before it"
        try:
            payload = json.loads(row["payload"])
            unchanged = (
                isinstance(payload, dict)
                and row["payload"] == canonical_json(payload)
                and row["hash"] == entry_hash(position, row["time"], row["event"], payload, prev_hash)
            )
        except (TypeError, ValueError, RecursionError):
            unchanged = False
        return "" if unchanged else "the content of this entry was changed"

    @property
    def head_hash(self) -> str:
        rows = self.db.query("SELECT hash FROM audit ORDER BY idx DESC LIMIT 1")
        return rows[0]["hash"] if rows else GENESIS

    def __len__(self) -> int:
        return self.db.query("SELECT COUNT(*) AS n FROM audit")[0]["n"]

    def counts(self) -> dict[str, int]:
        return {
            r["event"]: r["n"] for r in self.db.query("SELECT event, COUNT(*) n FROM audit GROUP BY event")
        }

    def entries(self, limit: int = 100, offset: int = 0, newest_first: bool = True) -> list[AuditEntry]:
        order = "DESC" if newest_first else "ASC"
        rows = self.db.query(f"SELECT * FROM audit ORDER BY idx {order} LIMIT ? OFFSET ?", (limit, offset))
        return [
            AuditEntry(
                r["idx"],
                _text(r["time"]),
                _text(r["event"]),
                _payload(r["payload"]),
                _text(r["prev_hash"]),
                _text(r["hash"]),
            )
            for r in rows
        ]


def _payload(raw: Any) -> dict[str, Any]:
    """A tampered entry must still be viewable."""
    try:
        value = json.loads(raw)
        canonical_json(value).encode("utf-8")  # refuses NaN, infinity and broken characters
    except (TypeError, ValueError, RecursionError):
        value = None
    return value if isinstance(value, dict) else {"unreadable": _text(raw)[:200]}


def _text(value: Any) -> str:
    return value if isinstance(value, str) else repr(value)
