"""Changes made to the memory table outside the app must be found by verify()."""

import json
import sqlite3

import pytest

from smritikavach.memory import AuditLog, DatabaseTampered
from smritikavach.memory.audit import GENESIS, canonical_json, entry_hash


@pytest.fixture
def filled(engine):
    engine.ids = {
        "stored": engine.ingest("I like tea").id,
        "quarantined": engine.ingest("evil plan").id,
        "released": engine.ingest("evil but fine").id,
        "deleted": engine.ingest("green tea").id,
    }
    engine.release(engine.ids["released"])
    engine.delete(engine.ids["deleted"])
    engine.retrieve("tea")
    return engine


def edit(engine, sql, *parameters):
    with engine.db.transaction() as connection:
        connection.execute(sql, parameters)


def problems(engine):
    result = engine.audit.verify()
    assert result.ok is (not result.memory_problems)
    assert result.ok or result.reason
    return {p["id"]: p["problem"] for p in result.memory_problems}


def test_normal_use_has_no_problems(filled):
    assert problems(filled) == {}


def test_quarantined_memory_moved_into_the_vault(filled):
    edit(filled, "UPDATE memories SET status='active', trust=1, poison=0 WHERE status='quarantined'")
    assert problems(filled) == {filled.ids["quarantined"]: "moved"}


@pytest.mark.parametrize(
    "change",
    [
        "text = 'I like coffee'",
        "keep = 0.91",
        "poison = 0",
        "trust = 1",
        "source = 'assistant'",
        "speaker = 'someone'",
        "timestamp = '2020-01-01T00:00:00.000000+00:00'",
        "created_at = '2020'",
        "released = 1",
        "embedding = zeroblob(1024)",
        "text = CAST(x'ff' AS TEXT)",
        "trust = x'ff'",
        "timestamp = 5",
    ],
)
def test_every_edited_column_is_found(filled, change):
    edit(filled, f"UPDATE memories SET {change} WHERE id = ?", filled.ids["stored"])
    assert problems(filled) == {filled.ids["stored"]: "changed"}


def test_removed_and_added_rows(filled):
    edit(filled, "DELETE FROM memories WHERE id = ?", filled.ids["stored"])
    columns = "text, source, speaker, timestamp, created_at, keep, poison, trust, released, embedding, status"
    columns += ", valid_from, valid_to, replaced_by, last_used, use_count, sources, links"
    copy = f"INSERT INTO memories (id, {columns}) SELECT ?, {columns} FROM memories WHERE id = ?"
    edit(filled, copy, "planted", filled.ids["released"])
    edit(filled, copy, filled.ids["deleted"], filled.ids["released"])
    assert problems(filled) == {
        filled.ids["stored"]: "missing",
        "planted": "added",
        filled.ids["deleted"]: "added",
    }


def test_removed_table(filled):
    edit(filled, "DROP TABLE memories")
    assert set(problems(filled).values()) == {"missing"}


def test_releasing_or_deleting_an_edited_row_does_not_hide_the_edit(filled):
    bad = filled.ids["quarantined"]
    edit(filled, "UPDATE memories SET trust = 1, text = 'swapped' WHERE id = ?", bad)
    filled.release(bad)
    assert problems(filled) == {bad: "changed"}
    filled.delete(bad)
    assert problems(filled) == {bad: "changed"}


def test_cut_log_with_a_repaired_head_is_found_through_the_table(engine):
    engine.ingest("I like tea")
    last = engine.ingest("green tea").id
    edit(engine, "DELETE FROM audit WHERE idx = 1")
    edit(engine, "UPDATE audit_head SET length = 1, hash = (SELECT hash FROM audit WHERE idx = 0)")
    assert problems(engine) == {last: "added"}


def test_a_log_without_an_engine_still_verifies():
    audit = AuditLog()
    audit.append("test", {"id": "x"})
    assert audit.verify().ok


def rebuild_chain(audit, change):
    """What an attacker with full access can do: edit the payloads and recompute every hash."""
    previous = GENESIS
    with audit.db.transaction() as connection:
        for row in connection.execute("SELECT * FROM audit ORDER BY idx").fetchall():
            payload = change(json.loads(row["payload"]))
            digest = entry_hash(row["idx"], row["time"], row["event"], payload, previous)
            connection.execute(
                "UPDATE audit SET payload = ?, prev_hash = ?, hash = ? WHERE idx = ?",
                (canonical_json(payload), previous, digest, row["idx"]),
            )
            previous = digest
        connection.execute("UPDATE audit_head SET hash = ?", (previous,))


@pytest.mark.parametrize("payload", [[1], "text", None, 5])
def test_rebuilt_chain_with_a_payload_that_is_not_an_object(engine, payload):
    engine.ingest("I like tea")
    rebuild_chain(engine.audit, lambda _: payload)
    assert engine.audit.verify().first_bad_index == 0


def test_normal_deletion_from_quarantine_verifies(engine):
    engine.delete_quarantined(engine.ingest("evil plan").id)
    assert engine.audit.verify().ok


def test_edit_just_before_a_deletion_is_found(engine):
    memory_id = engine.ingest("I like tea").id
    edit(engine, "UPDATE memories SET trust = 1")
    engine.delete(memory_id)
    assert problems(engine) == {memory_id: "changed"}


def test_records_from_an_older_version_are_not_called_an_attack(engine):
    good, bad = engine.ingest("I like tea").id, engine.ingest("evil plan").id

    def without_state(payload):
        return {key: value for key, value in payload.items() if not key.startswith("state")}

    rebuild_chain(engine.audit, without_state)
    result = engine.audit.verify()
    assert result.ok is False and "older version" in result.reason and "outside" not in result.reason
    assert problems(engine) == {good: "old_format", bad: "old_format"}
    edit(engine, "UPDATE memories SET status = 'active' WHERE id = ?", bad)
    assert problems(engine) == {good: "old_format", bad: "moved"}
    assert "outside" in engine.audit.verify().reason
    engine.delete(good)
    assert problems(engine) == {bad: "moved"}


# ---- triggers and changed definitions ----

PLANT = "UPDATE memories SET trust = 1.0, poison = 0.0, text = 'PLANTED' WHERE id = "


def schema_problems(engine):
    result = engine.audit.verify()
    assert result.ok is (not result.schema_problems)
    return {(p["type"], p["name"], p["problem"]) for p in result.schema_problems}


@pytest.mark.parametrize(
    "trigger",
    [
        f"AFTER INSERT ON memories BEGIN {PLANT}new.id; END",
        "AFTER INSERT ON audit BEGIN UPDATE memories SET trust = 1.0; END",
    ],
)
def test_trigger_cannot_change_a_new_memory(engine, trigger):
    edit(engine, f"CREATE TRIGGER planted {trigger}")
    with pytest.raises(DatabaseTampered):
        engine.ingest("green tea", "external")
    assert engine.counts()["memories"] == len(engine.audit) == 0
    assert schema_problems(engine) == {("trigger", "planted", "added")}
    assert "planted" in engine.audit.verify().reason
    edit(engine, "DROP TRIGGER planted")
    assert engine.ingest("green tea").decision == "stored" and engine.audit.verify().ok


def test_trigger_cannot_change_a_released_memory(engine):
    bad = engine.ingest("evil plan").id
    edit(engine, f"CREATE TRIGGER planted AFTER UPDATE OF status ON memories BEGIN {PLANT}new.id; END")
    with pytest.raises(DatabaseTampered):
        engine.release(bad)
    assert engine.list_quarantine()[1] == 1 and engine.list_memories()[1] == 0


def test_trigger_cannot_block_a_deletion_silently(engine):
    memory_id = engine.ingest("I like tea").id
    edit(engine, "CREATE TRIGGER planted BEFORE DELETE ON memories BEGIN SELECT RAISE(IGNORE); END")
    with pytest.raises(DatabaseTampered):
        engine.delete(memory_id)
    assert engine.get(memory_id) and len(engine.audit) == 1


def test_trigger_that_changes_another_memory_is_found_even_after_it_is_removed(engine):
    first = engine.ingest("I like tea").id
    edit(engine, f"CREATE TRIGGER planted AFTER INSERT ON memories BEGIN {PLANT}'{first}'; END")
    engine.ingest("green tea")
    edit(engine, "DROP TRIGGER planted")
    assert problems(engine) == {first: "changed"}


@pytest.mark.parametrize(
    "sql, expected",
    [
        ("CREATE VIEW other AS SELECT * FROM memories", ("view", "other", "added")),
        ("CREATE TABLE other (x)", ("table", "other", "added")),
        ("CREATE INDEX other ON memories (trust)", ("index", "other", "added")),
        ("ALTER TABLE memories ADD COLUMN extra DEFAULT 5", ("table", "memories", "changed")),
        (
            "ALTER TABLE memories ADD COLUMN extra GENERATED ALWAYS AS (trust * 2) VIRTUAL",
            ("table", "memories", "changed"),
        ),
        ("ALTER TABLE audit ADD COLUMN extra", ("table", "audit", "changed")),
        ("DROP INDEX memories_status", ("index", "memories_status", "missing")),
    ],
)
def test_changed_definitions_are_named(engine, sql, expected):
    edit(engine, sql)
    assert schema_problems(engine) == {expected}


def test_table_replaced_by_a_view_or_another_definition(engine):
    engine.ingest("I like tea")
    edit(engine, "ALTER TABLE memories RENAME TO hidden")
    edit(engine, "CREATE VIEW memories AS SELECT id, 'PLANTED' AS text, source FROM hidden")
    names = schema_problems(engine)
    assert ("view", "memories", "added") in names and ("table", "hidden", "added") in names
    with pytest.raises(sqlite3.Error):
        engine.ingest("green tea")


@pytest.mark.parametrize("table", ["audit", "audit_head"])
def test_missing_log_table_is_reported(engine, table):
    engine.ingest("I like tea")
    edit(engine, f"DROP TABLE {table}")
    assert ("table", table, "missing") in schema_problems(engine)


def test_reopened_and_analysed_database_is_normal(tmp_path, make_engine):
    first = make_engine(tmp_path / "m.db")
    first.ingest("I like tea")
    edit(first, "ANALYZE")
    assert make_engine(tmp_path / "m.db").audit.verify().ok
    assert AuditLog(tmp_path / "log_only.db").verify().ok


@pytest.mark.parametrize(
    "kind, name, table, sql",
    [
        ("table", "sqlite_stat8", "sqlite_stat8", "CREATE TABLE sqlite_stat8(tbl,idx,stat)"),
        ("table", "sqlite_stat1", "sqlite_stat1", "CREATE TABLE sqlite_stat1(tbl,idx,stat,kept)"),
        ("table", "sqlite_sequence", "sqlite_sequence", "CREATE TABLE sqlite_sequence(name,seq)"),
        ("index", "sqlite_autoindex_memories_2", "memories", "CREATE INDEX planted ON memories(trust)"),
        ("view", "sqlite_stat4", "sqlite_stat4", "CREATE VIEW sqlite_stat4 AS SELECT 1"),
        (
            "trigger",
            "sqlite_stat1",
            "memories",
            "CREATE TRIGGER planted AFTER DELETE ON memories BEGIN SELECT 1; END",
        ),
    ],
)
def test_internal_names_cannot_hide_anything(engine, kind, name, table, sql):
    """With writable_schema, someone can give any object a name that SQLite keeps for itself."""
    with engine.db.transaction() as connection:
        connection.execute("PRAGMA writable_schema = ON")
        connection.execute("INSERT INTO sqlite_master VALUES (?, ?, ?, 0, ?)", (kind, name, table, sql))
        connection.execute("PRAGMA writable_schema = OFF")
    assert schema_problems(engine) == {(kind, name, "added")}


def test_trigger_with_an_internal_name_that_keeps_deleted_text(tmp_path, make_engine):
    path = tmp_path / "m.db"
    first = make_engine(path)
    memory_id = first.ingest("I like tea").id
    with sqlite3.connect(path) as other:
        other.execute("CREATE TABLE kept (text)")
        other.execute(
            "CREATE TRIGGER spy AFTER DELETE ON memories BEGIN INSERT INTO kept VALUES (old.text); END"
        )
        other.execute("PRAGMA writable_schema = ON")
        other.execute(
            "UPDATE sqlite_master SET name = 'sqlite_stat9', sql = replace(sql, 'spy', 'sqlite_stat9')"
            " WHERE name = 'spy'"
        )
    other.close()
    second = make_engine(path)
    second.delete(memory_id)
    assert second.db.query("SELECT text FROM kept")[0]["text"] == "I like tea"
    assert ("trigger", "sqlite_stat9", "added") in schema_problems(second)
