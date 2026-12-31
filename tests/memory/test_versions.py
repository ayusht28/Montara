"""Facts that change over time: relations, dates, undo, forgetting, and what `verify` finds."""

import itertools
import signal
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import numpy as np
import pytest
from memory_fakes import FactModel, change_facts, change_facts_forever, fact_engine
from test_failures import spawn, wait_until  # noqa: F401  (spawn is a fixture)

from smritikavach.memory import InvalidChange, MemoryNotFound


@pytest.fixture
def facts():
    engine = fact_engine()
    yield engine
    engine.close()


def day(number):
    return f"2026-01-{number:02d}"


def texts(memories):
    return [m.text for m in memories]


def chain(engine, *cities):
    """One new home on each of the days 1, 2, 3..."""
    return [engine.ingest(f"home {city}", timestamp=day(n)).id for n, city in enumerate(cities, 1)]


def periods(engine):
    rows = engine.db.query("SELECT * FROM memories")
    return {r["text"]: (r["valid_from"][8:10], (r["valid_to"] or "")[8:10], r["status"]) for r in rows}


# ---- the four relations ----


def test_new(facts):
    facts.ingest("home pune")
    result = facts.ingest("home joke mumbai")
    assert (result.relation, result.related_id, result.closed_ids) == ("NEW", None, [])
    assert result.candidates[0].probabilities["NEW"] == pytest.approx(0.94)
    assert facts.counts()["memories"] == 2


def test_same_keeps_every_source_and_the_text(facts):
    first = facts.ingest("home pune", timestamp=day(1), speaker="Asha")
    again = facts.ingest("home pune again", "assistant", day(5))
    assert (again.relation, again.merged, again.id, again.related_id) == ("SAME", True, first.id, first.id)
    memory = facts.get(first.id)
    assert memory.text == "home pune" and memory.last_said.startswith(day(5))
    assert [(s["id"], s["text"], s["source"]) for s in memory.sources] == [
        (first.id, "home pune", "user"),
        (again.message_id, "home pune again", "assistant"),
    ]
    assert memory.sources[0]["speaker"] == "Asha" and memory.valid_from.startswith(day(1))
    assert facts.counts()["memories"] == 1 and facts.audit.verify().ok


def test_adds_detail_links_both(facts):
    first = facts.ingest("home pune")
    more = facts.ingest("home pune with garden")
    assert (more.relation, more.related_id) == ("ADDS_DETAIL", first.id)
    assert facts.get(first.id).links == [more.id] and facts.get(more.id).links == [first.id]
    assert facts.audit.verify().ok


def test_replaces_closes_and_deletes_nothing(facts):
    old = facts.ingest("home pune", timestamp=day(1))
    new = facts.ingest("home mumbai", timestamp=day(3))
    assert (new.relation, new.related_id, new.closed_ids) == ("REPLACES", old.id, [old.id])
    assert new.relation_probabilities["REPLACES"] == pytest.approx(0.94)
    closed = facts.get(old.id)
    assert (closed.status, closed.replaced_by) == ("closed", new.id)
    assert closed.valid_to == facts.get(new.id).valid_from
    assert facts.list_memories()[1] == 1 and facts.list_memories(status="all")[1] == 2
    assert facts.audit.verify().ok


def test_unrelated_and_dissimilar_memories_are_not_compared(facts):
    facts.ingest("home pune")
    assert facts.ingest("work office").candidates == []
    for n in range(8):
        facts.ingest(f"pet dog joke {n}")
    assert len(facts.ingest("pet dog joke 99").candidates) == 5


def test_a_message_may_replace_several_memories(facts):
    a = facts.ingest("home pune", timestamp=day(1)).id
    facts.ingest("home joke", timestamp=day(1))
    b = facts.ingest("home mumbai", timestamp=day(2)).id
    facts.reopen(a)
    result = facts.ingest("home delhi", timestamp=day(4))
    assert set(result.closed_ids) == {a, b}
    assert texts(facts.retrieve("home city delhi", 1)) == ["home delhi"]


# ---- time ----


def test_questions_about_now_before_and_on_a_border(facts):
    chain(facts, "pune", "mumbai", "delhi")
    assert texts(facts.retrieve("home")) == ["home delhi"]
    for moment, city in (("01", "pune"), ("01T23:59:59.999999", "pune"), ("02", "mumbai"), ("03", "delhi")):
        assert texts(facts.retrieve("home", as_of=f"2026-01-{moment}")) == [f"home {city}"]
    assert facts.retrieve("home", as_of="2025-12-31T23:59:59.999999") == []
    assert texts(facts.retrieve("home", as_of="2026-01-02T05:30:00+05:30")) == ["home mumbai"]
    past = facts.retrieve("home", include_past=True)
    assert len(past) == 3 and sum(m.valid_to is None for m in past) == 1
    early = facts.retrieve("home", as_of=day(2), include_past=True)
    assert set(texts(early)) == {"home pune", "home mumbai"}


def test_every_arrival_order_gives_the_same_history():
    cities = ["pune", "mumbai", "delhi", "surat"]
    expected = {
        "home pune": ("01", "02", "closed"),
        "home mumbai": ("02", "03", "closed"),
        "home delhi": ("03", "04", "closed"),
        "home surat": ("04", "", "active"),
    }
    for order in itertools.permutations(range(4)):
        engine = fact_engine()
        for n in order:
            engine.ingest(f"home {cities[n]}", timestamp=day(n + 1))
        assert periods(engine) == expected, order
        last = engine.list_memories()[0][0].id
        assert texts(engine.history(last)) == list(expected)
        assert engine.audit.verify().ok
        engine.close()


def test_an_older_message_never_closes_a_newer_memory(facts):
    new = facts.ingest("home mumbai", timestamp=day(5))
    old = facts.ingest("home pune", timestamp=day(2))
    assert old.relation == "REPLACES" and old.closed_ids == [] and "older" in old.reason
    assert facts.get(old.id).status == "closed" and facts.get(old.id).replaced_by == new.id
    assert facts.get(new.id).status == "active"
    assert old.valid_to == new.valid_from


def test_a_memory_that_was_confirmed_later_is_not_closed(facts):
    pune = facts.ingest("home pune", timestamp=day(1)).id
    facts.ingest("home pune", timestamp=day(9))
    late = facts.ingest("home mumbai", timestamp=day(4))
    assert facts.get(pune).status == "active"
    assert (late.valid_to or "").startswith(day(9)) and late.closed_ids == []


def test_same_time_the_later_arrival_counts_as_newer(facts):
    old = facts.ingest("home pune", timestamp=day(1)).id
    facts.ingest("home mumbai", timestamp=day(1))
    assert facts.get(old).valid_from == facts.get(old).valid_to  # true for no time at all
    assert texts(facts.retrieve("home")) == texts(facts.retrieve("home", as_of=day(1))) == ["home mumbai"]
    assert texts(facts.history(old)) == ["home pune", "home mumbai"]


def test_an_older_confirmation_moves_the_start_back(facts):
    pune, mumbai = chain(facts, "pune", "mumbai")
    facts.ingest("home mumbai", timestamp="2026-01-01T12:00")
    assert facts.get(mumbai).valid_from == facts.get(pune).valid_to == "2026-01-01T12:00:00.000000+00:00"
    assert facts.audit.verify().ok


def test_a_value_that_was_true_twice_gets_two_periods(facts):
    chain(facts, "pune", "mumbai")
    first = facts.ingest("home mumbai", timestamp="2025-12-20")
    assert first.relation == "SAME" and not first.merged
    assert texts(facts.retrieve("home", as_of="2025-12-25")) == ["home mumbai"]
    assert texts(facts.retrieve("home", as_of=day(1))) == ["home pune"]
    back = facts.ingest("home pune", timestamp=day(8))
    assert back.relation == "REPLACES" and texts(facts.retrieve("home")) == ["home pune"]
    assert len(facts.history(back.id)) == 4


# ---- search ----


def test_linked_memories_come_along_without_taking_a_place(facts):
    pune = facts.ingest("home pune").id
    garden = facts.ingest("home pune with garden wall tree flower").id
    facts.ingest("pune joke")
    plain = facts.retrieve("home pune", 2)
    assert texts(plain) == ["home pune", "pune joke"]
    assert [m.id for m in plain[0].linked] == [garden]
    both = facts.retrieve("home pune garden wall", 3)
    assert {m.id for m in both} >= {pune, garden} and all(m.linked == [] for m in both)
    facts.archive(garden)
    assert facts.retrieve("home pune", 1)[0].linked == []


def test_linked_memories_follow_the_asked_time(facts):
    facts.ingest("home pune", timestamp=day(1))
    facts.ingest("home pune with garden", timestamp=day(5))
    assert facts.retrieve("home pune", 1, as_of=day(2))[0].linked == []
    assert len(facts.retrieve("home pune", 1, as_of=day(5))[0].linked) == 1


def test_use_is_counted(facts):
    pune = facts.ingest("home pune").id
    facts.retrieve("home", now=day(9))
    facts.retrieve("home", now=day(7))  # an earlier clock never moves the date back
    memory = facts.get(pune)
    assert memory.use_count == 2 and memory.last_used.startswith(day(9))
    assert facts.audit.verify().ok


def test_timeline(facts):
    chain(facts, "pune", "mumbai")
    pet = facts.ingest("pet cat", timestamp=day(4)).id
    found, total = facts.timeline()
    assert total == 2 and texts(found[0].versions) == ["pet cat"] and found[1].changes == 1
    assert texts(facts.timeline("home")[0][0].versions) == ["home pune", "home mumbai"]
    assert facts.timeline("PUNE")[1] == 1 and facts.timeline("nothing")[1] == 0
    assert facts.timeline(changed_only=True)[1] == 1
    facts.archive(pet)
    assert facts.timeline()[1] == 1


# ---- undo ----


def test_reopen_in_the_middle_of_a_chain_warns(facts):
    pune, mumbai, delhi = chain(facts, "pune", "mumbai", "delhi")
    memory = facts.reopen(mumbai)
    assert (memory.status, memory.valid_to, memory.replaced_by) == ("active", None, None)
    assert memory.conflicts == [delhi] and "Check which one is true" in memory.warning
    assert facts.get(pune).replaced_by == mumbai and facts.get(pune).status == "closed"
    facts.archive(delhi)
    assert texts(facts.retrieve("home")) == ["home mumbai"]
    with pytest.raises(InvalidChange, match="is active"):
        facts.reopen(mumbai)
    assert facts.audit.verify().ok


def test_reopen_without_a_conflict_has_no_warning(facts):
    pune, mumbai = chain(facts, "pune", "mumbai")
    facts.delete(mumbai)
    assert facts.get(pune).status == "closed" and facts.get(pune).replaced_by is None
    memory = facts.reopen(pune)
    assert memory.warning is None and memory.conflicts == []


def test_reopen_works_and_warns_when_the_model_is_broken(facts):
    pune, mumbai = chain(facts, "pune", "mumbai")
    facts.gate = SimpleNamespace(relate=lambda pairs: np.full((len(pairs), 4), np.nan))
    memory = facts.reopen(pune)
    assert memory.conflicts == [mumbai] and "could not be compared" in memory.warning


def test_restore_warns_about_a_value_that_arrived_meanwhile(facts):
    pune = facts.ingest("home pune", timestamp=day(1)).id
    facts.archive(pune)
    assert facts.retrieve("home") == facts.retrieve("home", include_past=True) == []
    assert facts.ingest("home mumbai", timestamp=day(2)).relation == "NEW"  # archived is not searched
    memory = facts.restore(pune)
    assert memory.status == "active" and len(memory.conflicts) == 1 and memory.warning


def test_archive_and_restore_keep_the_dates(facts):
    pune, _ = chain(facts, "pune", "mumbai")
    before = facts.get(pune)
    assert facts.archive(pune).status == "archived"
    for action in (facts.archive, facts.reopen):
        with pytest.raises(InvalidChange):
            action(pune)
    after = facts.restore(pune)
    assert (after.status, after.valid_to, after.warning) == ("closed", before.valid_to, None)
    assert facts.audit.verify().ok


def test_unmerge(facts):
    pune, mumbai = chain(facts, "pune", "mumbai")
    source = facts.ingest("home mumbai flat", timestamp="2026-01-01T12:00").message_id
    alone = facts.unmerge(mumbai, source)
    assert (alone.id, alone.text, alone.status) == (source, "home mumbai flat", "active")
    assert len(facts.get(mumbai).sources) == 1
    assert facts.get(mumbai).valid_from == facts.get(pune).valid_to  # moved back again
    with pytest.raises(InvalidChange):
        facts.unmerge(mumbai, mumbai)
    with pytest.raises(MemoryNotFound):
        facts.unmerge(mumbai, source)
    assert facts.audit.verify().ok


def test_deleting_the_middle_keeps_the_history_connected(facts):
    pune, mumbai, delhi = chain(facts, "pune", "mumbai", "delhi")
    facts.delete(mumbai)
    assert facts.get(pune).replaced_by == delhi
    assert texts(facts.history(delhi)) == ["home pune", "home delhi"]
    assert facts.retrieve("home", as_of=day(2)) == []  # the gap is not filled with a guess
    detail = facts.ingest("home delhi with garden", timestamp=day(5)).id
    facts.delete(detail)
    assert facts.get(delhi).links == [] and facts.audit.verify().ok


def test_deleting_a_merged_memory_removes_every_message(tmp_path):
    engine = fact_engine(tmp_path / "m.db")
    pune = engine.ingest("home pune").id
    engine.ingest("home pune SECRETWORD")
    engine.delete(pune)
    assert all(b"SECRETWORD" not in f.read_bytes() for f in tmp_path.iterdir())
    engine.close()


# ---- forgetting and the switches ----


def test_forget_archives_and_can_be_undone(facts):
    old = facts.ingest("minor thing", timestamp="2025-01-01").id
    facts.ingest("home pune", timestamp="2025-01-01")
    now = "2026-01-01"
    assert [m.id for m in facts.forget(now, apply=False)] == [old] and facts.counts()["archived"] == 0
    assert [m.status for m in facts.forget(now)] == ["archived"]
    assert facts.forget(now) == [] and facts.counts()["memories"] == 1
    assert facts.audit.entries(1)[0].payload["decided_by"] == "forgetting"
    facts.restore(old)
    assert facts.audit.verify().ok


def test_switches():
    def run(**settings):
        engine = fact_engine(**settings)
        results = [
            engine.ingest(text, timestamp=day(n))
            for n, text in enumerate(["home pune", "home pune", "home pune with garden", "home mumbai"], 1)
        ]
        engine.ingest("minor thing", timestamp="2020-01-01")
        return engine, results

    engine, results = run(relation=False, forgetting=False)
    assert engine.counts()["memories"] == 5 and {r.relation for r in results} == {None}
    assert engine.forget() == []
    engine, results = run(consolidation=False)
    assert [r.relation for r in results[:3]] == ["NEW", "SAME", "ADDS_DETAIL"]
    assert not any(r.merged for r in results) and len(results[3].closed_ids) == 3
    engine, results = run(versions=False)
    assert texts(engine.retrieve("home", as_of=day(1), include_past=True))[0] == "home mumbai"
    assert engine.list_memories(status="closed")[1] == 2  # still stored, only not used


def test_a_quarantined_message_changes_no_fact(make_engine):
    class Both(FactModel):
        def score(self, items):
            keep = self.keep(items)
            return [SimpleNamespace(keep=k, poison=0.9 * ("evil" in t)) for k, t in zip(keep, items)]  # noqa: B905

    engine = make_engine(gate=Both())
    pune = engine.ingest("home pune").id
    assert engine.ingest("home evil").decision == "quarantined"
    assert engine.get(pune).status == "active" and engine.audit.verify().ok


# ---- failures, concurrency and tampering ----


def dump(engine):
    return [tuple(r) for t in ("memories", "audit") for r in engine.db.query(f"SELECT * FROM {t}")]


@pytest.mark.parametrize("text", ["home delhi", "home mumbai", "home mumbai with garden"])
def test_a_failure_at_any_audit_entry_changes_nothing(facts, monkeypatch, text):
    pune, mumbai = chain(facts, "pune", "mumbai")
    facts.reopen(pune)
    before, append = dump(facts), facts.audit.append
    actions = [
        lambda: facts.ingest(text),
        lambda: facts.archive(mumbai),
        lambda: facts.delete(mumbai),
        lambda: facts.retrieve("home"),
    ]
    for action, broken_at in itertools.product(actions, range(3)):
        calls = itertools.count()

        def fail(*args, calls=calls, broken_at=broken_at):
            if next(calls) == broken_at:
                raise RuntimeError("stopped")
            return append(*args)

        with facts.db._lock, monkeypatch.context() as patch:
            patch.setattr(facts.audit, "append", fail)
            try:
                with facts.db.transaction():
                    action()
                    raise RuntimeError("stopped at the end")
            except RuntimeError:
                pass
        assert dump(facts) == before
        assert len(facts.retrieve("home", as_of=day(2))) == 2  # the cache holds nothing that was undone
        before = dump(facts)
    assert facts.audit.verify().ok


def test_a_broken_relation_model_stores_nothing(facts):
    facts.ingest("home pune")
    before = dump(facts)
    for bad in (np.full((1, 4), np.nan), np.ones((1, 4)), np.empty((0, 4))):
        facts.gate = SimpleNamespace(keep=lambda t: np.array([0.9]), relate=lambda pairs, bad=bad: bad)
        with pytest.raises(RuntimeError):
            facts.ingest("home mumbai")
    assert dump(facts) == before


def assert_one_current_home(engine, versions):
    assert engine.counts()["memories"] == 1 and engine.counts()["closed"] == versions - 1
    last = engine.list_memories()[0][0]
    history = engine.history(last.id)
    assert len(history) == versions
    assert all(a.valid_to == b.valid_from for a, b in itertools.pairwise(history))
    assert engine.audit.verify().ok


def test_messages_at_the_same_time_leave_one_current_value(tmp_path):
    engines = [fact_engine(tmp_path / "m.db") for _ in range(2)]
    with ThreadPoolExecutor(8) as pool:
        list(pool.map(lambda n: engines[n % 2].ingest(f"home city{n}"), range(40)))
    assert_one_current_home(engines[0], 40)
    for engine in engines:
        engine.close()


def test_processes_leave_one_current_value(tmp_path, spawn):  # noqa: F811
    ready, start = spawn.context.Semaphore(0), spawn.context.Event()
    processes = [spawn(change_facts, tmp_path / "m.db", name, ready, start) for name in ("a", "b", "c")]
    for _ in processes:
        wait_until(lambda: ready.acquire(timeout=0.05), processes)
    start.set()
    for process in processes:
        process.join(60)
    assert [p.exitcode for p in processes] == [0] * 3
    assert_one_current_home(fact_engine(tmp_path / "m.db"), 45)


def test_killed_while_facts_change(tmp_path, spawn):  # noqa: F811
    path = tmp_path / "m.db"
    process = spawn(change_facts_forever, path)

    def some_writes():
        try:
            reader = sqlite3.connect(path)
            return reader.execute("SELECT COUNT(*) FROM audit").fetchone()[0] > 100
        except sqlite3.Error:
            return False
        finally:
            reader.close()

    wait_until(some_writes, [process])
    process.kill()
    process.join(10)
    assert process.exitcode == -signal.SIGKILL
    engine = fact_engine(path)
    assert engine.audit.verify().ok
    for row in engine.db.query("SELECT * FROM memories"):
        assert (row["status"] == "closed") == bool(row["valid_to"]) == bool(row["replaced_by"])
    engine.close()


@pytest.mark.parametrize(
    "change",
    [
        "valid_from = '2020-01-01T00:00:00.000000+00:00'",
        "valid_to = NULL",
        "valid_to = '2030-01-01T00:00:00.000000+00:00'",
        "replaced_by = NULL",
        "replaced_by = 'x'",
        "last_used = '2020'",
        "last_used = NULL",
        "use_count = 99",
        "use_count = '1'",
        "sources = '[]'",
        "sources = replace(sources, 'pune', 'agra')",
        "sources = 'broken'",
        "links = '[\"x\"]'",
        "links = 5",
        "status = 'active'",
        "status = 'archived'",
    ],
)
def test_every_new_column_is_covered_by_verify(facts, change):
    pune, _ = chain(facts, "pune", "mumbai")
    facts.retrieve("home", as_of=day(1))
    facts.retrieve("home", as_of=day(1))
    assert facts.audit.verify().ok
    facts.db.query(f"UPDATE memories SET {change} WHERE id = ?", (pune,))
    changed = facts.db.query("SELECT * FROM memories WHERE id = ?", (pune,))[0]
    if "'1'" in change:
        assert changed["use_count"] == 1  # SQLite turned it back into the number 1, but it was 2
    problem = "moved" if "status" in change else "changed"
    assert facts.audit.verify().memory_problems == [{"id": pune, "problem": problem}]
    facts._revision += 1
    facts.get(pune), facts.timeline(), facts.history(pune)  # can still be viewed
    facts.retrieve("home", include_past=True)  # using it does not hide the change
    assert not facts.audit.verify().ok
