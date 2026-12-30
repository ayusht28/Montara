"""Changes made to the memory table outside the app must be found by verify()."""

import pytest

from smritikavach.memory import AuditLog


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
    edit(filled, "UPDATE memories SET status='stored', trust=1, poison=0 WHERE status='quarantined'")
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
