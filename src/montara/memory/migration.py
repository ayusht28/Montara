"""Creates the memory table, and converts a database made before memories had versions."""

from __future__ import annotations

from . import schema
from .audit import AuditLog
from .database import DatabaseUnavailable
from .records import to_json
from .state import confirm, record_hash


class DatabaseFormatError(DatabaseUnavailable):
    """The database was made by another version and cannot be used. It was not changed."""


def prepare(audit: AuditLog) -> None:
    """All or nothing: after an error or a crash the old database is still complete."""
    with audit.db.transaction() as connection:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        exists = connection.execute("SELECT 1 FROM sqlite_master WHERE name = 'memories'").fetchone()
        if version > schema.VERSION:
            raise DatabaseFormatError(
                f"The database {audit.db.path} was made by a newer version of this program "
                f"(format {version}, this program knows {schema.VERSION}). It was not changed."
            )
        if exists and version < schema.VERSION:
            _convert(connection, audit)
        for statement in schema.MEMORIES:
            connection.execute(statement)
        connection.execute(f"PRAGMA user_version = {schema.VERSION}")


def _convert(connection, audit: AuditLog) -> None:
    # Checked first: converting would otherwise give a changed memory a fresh, valid hash.
    result = audit.verify(memories_schema=schema.MEMORIES_V1)
    if not result.ok:
        raise DatabaseFormatError(
            f"The database {audit.db.path} was made by an earlier version and does not pass its audit "
            f"check, so it was not converted or changed ({result.reason}). Move the file away to start "
            "with an empty memory."
        )
    rows = [dict(row) for row in connection.execute("SELECT * FROM memories ORDER BY rowid")]
    connection.execute("DROP TABLE memories")
    for statement in schema.MEMORIES:
        connection.execute(statement)
    for old in rows:
        message = {k: old[k] for k in ("id", "text", "source", "speaker", "timestamp", "keep", "poison")}
        record = {
            **old,
            "status": "active" if old["status"] == "stored" else old["status"],
            "valid_from": old["timestamp"],
            "valid_to": None,
            "replaced_by": None,
            "last_used": None,
            "use_count": 0,
            "sources": to_json([{**message, "trust": old["trust"]}]),
            "links": "[]",
        }
        insert(connection, record)
        audit.append(
            "memory.migrated",
            {
                "id": old["id"],
                "status": record["status"],
                "state_before": record_hash(old),
                "state": record_hash(record),
            },
        )
        confirm(connection, old["id"], record)


def insert(connection, record: dict) -> None:
    names = ", ".join(record)
    values = ", ".join(f":{name}" for name in record)
    connection.execute(f"INSERT INTO memories ({names}) VALUES ({values})", record)
