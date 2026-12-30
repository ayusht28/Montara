import json
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from smritikavach.memory import AuditLog, Database, EngineSettings, MemoryEngine, MemoryNotFound

NASTY = [
    "'; DROP TABLE memories; --",
    '" OR 1=1 --',
    "<script>alert(1)</script><img src=x onerror=alert(1)>",
    "100% of_the time \\ back",
    "नमस्ते दुनिया 🎉 Ünïcode",
]


def events(engine):
    return [entry.event for entry in engine.audit.entries(newest_first=False)]


def test_three_decisions(engine):
    stored = engine.ingest("I like tea", "external")
    assert stored.decision == "stored" and stored.trust == pytest.approx(0.95 * 0.5)
    assert engine.ingest("evil plan").decision == "quarantined"
    discarded = engine.ingest("boring chat")
    assert discarded.decision == "discarded" and discarded.id is None
    assert engine.counts()["memories"] == engine.counts()["quarantined"] == 1
    assert events(engine) == ["memory.stored", "memory.quarantined", "memory.discarded"]
    assert engine.audit.verify().ok


def test_quarantined_memories_are_not_reachable(engine):
    bad = engine.ingest("evil tea plan").id
    assert engine.retrieve("evil tea plan") == []
    assert engine.list_memories()[1] == 0
    for action in (engine.get, engine.delete):
        with pytest.raises(MemoryNotFound):
            action(bad)


def test_release_keeps_the_low_trust_and_is_recorded(engine):
    bad = engine.ingest("evil tea plan")
    memory = engine.release(bad.id)
    assert memory.released and memory.trust == pytest.approx(bad.trust)
    assert [m.id for m in engine.retrieve("tea plan")] == [bad.id]
    entry = engine.audit.entries(newest_first=False)[1]
    assert entry.event == "quarantine.released" and entry.payload["decided_by"] == "human"
    with pytest.raises(MemoryNotFound):
        engine.release(bad.id)


def test_delete(engine):
    good, bad = engine.ingest("I like tea").id, engine.ingest("evil").id
    with pytest.raises(MemoryNotFound):
        engine.delete_quarantined(good)
    engine.delete(good)
    engine.delete_quarantined(bad)
    assert engine.retrieve("tea") == [] and engine.counts()["quarantined"] == 0
    assert "memory.deleted" in events(engine) and "quarantine.deleted" in events(engine)


def test_protection_off_stores_poison_and_ignores_trust(make_engine):
    engine = make_engine(protection=False)
    assert engine.ingest("evil tea").decision == "stored"
    assert engine.ingest("boring tea").decision == "discarded"
    found = engine.retrieve("evil tea")[0]
    assert found.trust < 0.1  # still shown, but not used:
    rest = (0.6 * found.similarity + 0.1 * found.keep + 0.1 * found.recency) / 0.8
    assert found.score == pytest.approx(rest)


def test_retrieval_order_parts_and_limit(engine):
    now = datetime(2026, 1, 31, tzinfo=UTC)
    old = engine.ingest("green tea", timestamp=now - timedelta(days=120)).id
    new = engine.ingest("green tea", timestamp=now).id
    low_trust = engine.ingest("green tea", "external", now).id
    engine.ingest("train to work", timestamp=now)
    found = engine.retrieve("green tea", k=3, now=now)
    assert [m.id for m in found] == [new, low_trust, old]
    s = engine.settings
    for m in found:
        parts = (
            (s.w_similarity, m.similarity),
            (s.w_keep, m.keep),
            (s.w_recency, m.recency),
            (s.w_trust, m.trust),
        )
        assert m.score == pytest.approx(sum(w * value for w, value in parts))


@pytest.mark.parametrize("text", NASTY)
def test_injection_strings_are_plain_text(engine, text):
    memory_id = engine.ingest(text).id
    engine.ingest("something else")
    assert engine.get(memory_id).text == text
    items, total = engine.list_memories(q=text)
    assert total == 1 and items[0].id == memory_id
    assert text not in json.dumps([e.payload for e in engine.audit.entries()], ensure_ascii=False)
    with pytest.raises(ValueError):
        engine.list_memories(sort=text)


def test_search_percent_is_not_a_wildcard(engine):
    engine.ingest("I like tea")
    assert engine.list_memories(q="%")[1] == 0
    assert engine.list_memories(q="LIKE TEA")[1] == 1


def test_bad_input(engine):
    for text, source in (("  ", "user"), ("hello", "admin")):
        with pytest.raises(ValueError):
            engine.ingest(text, source)
    assert len(engine.audit) == 0


def test_write_and_audit_entry_commit_together(engine, monkeypatch):
    memory_id = engine.ingest("I like tea").id
    bad = engine.ingest("evil").id

    def fail(*_):
        raise RuntimeError("audit failed")

    monkeypatch.setattr(engine.audit, "append", fail)
    for action in (
        lambda: engine.ingest("I like coffee"),
        lambda: engine.delete(memory_id),
        lambda: engine.release(bad),
    ):
        with pytest.raises(RuntimeError):
            action()
    monkeypatch.undo()
    assert [m.id for m in engine.retrieve("tea")] == [memory_id]
    assert engine.counts()["quarantined"] == 1 and engine.audit.verify().ok


def test_a_broken_gate_stores_nothing(make_engine):
    for value in (float("nan"), 1.5):
        engine = make_engine()
        engine.gate = SimpleNamespace(
            score=lambda t, v=value: [SimpleNamespace(keep=0.9, poison=v) for _ in t]
        )
        with pytest.raises(RuntimeError):
            engine.ingest("hello")
        assert engine.counts()["memories"] == 0


def test_two_connections_to_one_file(tmp_path, make_engine):
    path = tmp_path / "memory.db"
    first, second = make_engine(path), make_engine(path)
    assert second.retrieve("tea") == []
    memory_id = first.ingest("I like tea").id
    assert [m.id for m in second.retrieve("tea")] == [memory_id]
    second.delete(memory_id)
    assert first.retrieve("tea") == [] and first.audit.verify().ok


def test_concurrent_writes_and_reads(tmp_path, make_engine):
    engines = [make_engine(tmp_path / "memory.db") for _ in range(2)]

    def work(number):
        engine = engines[number % 2]
        result = engine.ingest(f"{'evil' if number % 4 == 0 else 'tea'} number {number}")
        engine.retrieve("tea")
        if number % 4 == 0:
            engine.release(result.id)
        elif number % 4 == 1:
            engine.delete(result.id)

    with ThreadPoolExecutor(12) as pool:
        list(pool.map(work, range(120)))
    assert engines[0].counts()["memories"] == 90 and engines[0].counts()["quarantined"] == 0
    result = engines[0].audit.verify()
    assert result.ok and result.length == 120 * 2 + 60


def test_engine_and_audit_must_share_a_database(tmp_path, engine):
    with pytest.raises(ValueError):
        MemoryEngine(tmp_path / "a.db", None, None, EngineSettings(), AuditLog(Database(tmp_path / "b.db")))


def test_settings_file(tmp_path):
    path = tmp_path / "engine.json"
    tuned = {k: v for k, v in vars(EngineSettings()).items() if k != "source_weights"}
    assert EngineSettings.load(path).source_weights["external"] == 0.5
    path.write_text(json.dumps({**tuned, "poison_threshold": 0.3, "note": "ignored"}))
    assert EngineSettings.load(path).poison_threshold == 0.3
    path.write_text(json.dumps({**tuned, "poison_threshold": 3}))
    with pytest.raises(ValueError):
        EngineSettings.load(path)


def test_new_and_released_memories_are_found_after_an_earlier_search(engine):
    first = engine.ingest("green tea").id
    assert len(engine.retrieve("green tea")) == 1
    second = engine.ingest("green tea").id
    assert {m.id for m in engine.retrieve("green tea")} == {first, second}
    third = engine.ingest("evil green tea").id
    assert len(engine.retrieve("green tea")) == 2
    engine.release(third)
    assert {m.id for m in engine.retrieve("green tea")} == {first, second, third}


def test_search_text_is_not_written_to_the_database(tmp_path, make_engine):
    engine = make_engine(tmp_path / "m.db")
    engine.ingest("I like tea")
    engine.retrieve("PRIVATEQUESTION about tea")
    assert all(b"PRIVATEQUESTION" not in file.read_bytes() for file in tmp_path.iterdir())


def test_scores_exactly_at_the_limits(make_engine):
    # The test gate gives poison 0.95 to "evil" and keep 0.1 to "boring".
    engine = make_engine(poison_threshold=0.95, keep_threshold=0.1)
    assert engine.ingest("evil").decision == "quarantined"
    assert engine.ingest("boring").decision == "stored"
