"""Databases of format 1, from before memories had versions."""

import sqlite3

import numpy as np
import pytest
from memory_fakes import fact_engine

from smritikavach.memory import AuditLog, Database, DatabaseFormatError
from smritikavach.memory.migration import insert
from smritikavach.memory.schema import MEMORIES_V1, VERSION
from smritikavach.memory.state import record_hash


def old_database(path):
    audit = AuditLog(Database(path))
    with audit.db.transaction() as connection:
        for statement in MEMORIES_V1:
            connection.execute(statement)
        for name, text, status in (("a", "home pune", "stored"), ("b", "home evil", "quarantined")):
            vector = np.zeros(256, dtype=np.float32)
            vector[0] = 1
            time = "2026-01-01T00:00:00.000000+00:00"
            record = {"id": name * 32, "text": text, "source": "user", "speaker": None, "timestamp": time}
            record |= {"created_at": time, "keep": 0.9, "poison": 0.1, "trust": 0.9, "released": 0}
            record |= {"embedding": vector.tobytes(), "status": status}
            insert(connection, record)
            audit.append(f"memory.{status}", {"id": record["id"], "state": record_hash(record)})
    audit.db.close()


def test_old_memories_become_versions(tmp_path):
    path = tmp_path / "m.db"
    old_database(path)
    for _ in range(2):  # the second time there is nothing left to convert
        engine = fact_engine(path)
        memory = engine.get("a" * 32)
        assert (memory.status, memory.valid_from, memory.valid_to) == ("active", memory.timestamp, None)
        assert [s["text"] for s in memory.sources] == ["home pune"] and memory.links == []
        assert engine.list_quarantine()[1] == 1
        assert engine.audit.counts()["memory.migrated"] == 2 and engine.audit.verify().ok
        assert engine.db.query("PRAGMA user_version")[0][0] == VERSION
        engine.close()


@pytest.mark.parametrize(
    "change",
    [
        "UPDATE memories SET text = 'home agra' WHERE status = 'stored'",
        "UPDATE memories SET status = 'stored'",
        "UPDATE audit SET event = 'x' WHERE idx = 0",
        "CREATE TRIGGER t AFTER INSERT ON memories BEGIN SELECT 1; END",
        "PRAGMA user_version = 99",
    ],
)
def test_changed_or_unknown_databases_are_refused_and_left_alone(tmp_path, change):
    path = tmp_path / "m.db"
    old_database(path)
    with sqlite3.connect(path) as other:
        other.execute(change)
        before = list(other.iterdump())
    with pytest.raises(DatabaseFormatError, match="not .*changed"):
        fact_engine(path)
    assert list(other.iterdump()) == before
    other.close()


def test_a_failure_during_the_conversion_changes_nothing(tmp_path, monkeypatch):
    path = tmp_path / "m.db"
    old_database(path)
    other = sqlite3.connect(path)
    before = list(other.iterdump())
    with monkeypatch.context() as patch:

        def broken(*_):
            raise OSError("stopped")

        patch.setattr("smritikavach.memory.migration.confirm", broken)
        with pytest.raises(OSError):
            fact_engine(path)
    assert list(other.iterdump()) == before
    other.close()
    assert fact_engine(path).audit.verify().ok
