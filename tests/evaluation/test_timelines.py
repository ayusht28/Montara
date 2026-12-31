"""The timeline evaluation, checked on a story small enough to work out by hand."""

from __future__ import annotations

import numpy as np
import pytest

from smritikavach.evaluation import timelines
from smritikavach.evaluation.timelines import (
    Gate,
    SimilarityRule,
    keep_all,
    play,
    settings_for,
    true_relation,
)

PUNE, AGAIN, DELHI = "I live in Pune", "Pune is my home", "I moved to Delhi"
CAT, CHAT = "I have a cat", "nice weather today"
VECTORS = {
    PUNE: (1.0, 0.0, 0.0),
    AGAIN: (0.95, 0.3122499, 0.0),
    DELHI: (0.8, 0.6, 0.0),
    CAT: (0.0, 0.1, 0.9949874),
    CHAT: (0.0, 1.0, 0.0),
    "Where do I live?": (1.0, 0.0, 0.0),
    "Where did I live in January?": (1.0, 0.0, 0.0),
}


class Embedder:
    def embed(self, texts):
        return np.array([VECTORS[t] for t in texts], np.float32)


def event(number, day, text, fact, value):
    return {
        "event_id": f"e{number}",
        "time": f"2022-{day}T10:00:00",
        "text": text,
        "fact_id": fact,
        "value": value,
    }


def question(kind, as_of, text, answer, gold, outdated):
    return {
        "kind": kind,
        "as_of": as_of,
        "question": text,
        "answer": answer,
        "gold_event_ids": gold,
        "outdated_values": outdated,
    }


STORY = {
    "events": [
        event(0, "01-01", PUNE, "home", "Pune"),
        event(1, "01-05", AGAIN, "home", "Pune"),
        event(2, "02-01", CAT, "pet", "cat"),
        event(3, "03-01", DELHI, "home", "Delhi"),
    ],
    "questions": [
        question("current", "2022-05-01T00:00:00", "Where do I live?", "Delhi", ["e3"], ["Pune"]),
        question(
            "past", "2022-01-20T00:00:00", "Where did I live in January?", "Pune", ["e0", "e1"], ["Delhi"]
        ),
    ],
}
OTHERS = [{"text": CHAT, "time": "2022-02-10T10:00:00"}]


def run(gate, floor=0.3, dropped=frozenset()):
    return play(STORY, OTHERS, gate, Embedder(), settings_for(gate, floor), dropped)


def test_the_right_relations_give_the_right_answers():
    out = run(Gate(keep_all, true_relation(STORY)))
    assert out["current_right"] == [True] and out["past_right"] == [True]
    assert out["outdated_first"] == [False] and out["outdated_in_top5"] == [False]
    assert out["true_facts_lost"] == [False, False] and out["other_messages_lost"] == [False]
    assert out["active_memories"] == [3]  # Delhi, the cat and the weather


def test_without_relations_the_old_value_stays_in_front():
    out = run(Gate(keep_all))
    assert out["current_right"] == [False] and out["outdated_first"] == [True]
    assert out["outdated_in_top5"] == [True] and out["active_memories"] == [5]
    assert out["true_facts_lost"] == [False, False]


def test_replacing_everything_that_is_close_loses_other_messages():
    out = run(SimilarityRule(keep_all, Embedder(), None), floor=0.05)
    assert out["other_messages_lost"] == [True]


def test_a_similar_message_is_the_same_and_a_less_similar_one_replaces():
    rule = SimilarityRule(keep_all, Embedder(), 0.9)
    assert rule.relate([(PUNE, AGAIN)]).tolist() == [[0, 1, 0, 0]]
    assert rule.relate([(PUNE, DELHI), (CAT, DELHI)]).tolist() == [[0, 0, 0, 1], [1, 0, 0, 0]]


def test_a_message_that_was_not_kept_makes_the_answer_wrong_and_not_the_question_easier():
    out = run(Gate(keep_all, true_relation(STORY)), dropped=frozenset({DELHI}))
    assert out["current_right"] == [False] and out["outdated_first"] == [True]


def test_wrongly_merged_facts_count_as_lost():
    everything_is_the_same = Gate(keep_all, lambda pairs: np.tile([0.0, 1.0, 0.0, 0.0], (len(pairs), 1)))
    out = run(everything_is_the_same, floor=0.0)
    assert out["true_facts_lost"] == [True, True] and out["other_messages_lost"] == [True]


def test_pairs_are_scored_once_and_keep_their_order():
    calls = []

    def relate(pairs):
        calls.append(list(pairs))
        return [[1, 0, 0, 0] if old == "a" else [0, 1, 0, 0] for old, _ in pairs]

    gate = Gate(keep_all, relate)
    gate.relate([("a", "x")])
    assert gate.relate([("b", "x"), ("a", "x")]).tolist() == [[0, 1, 0, 0], [1, 0, 0, 0]]
    assert calls == [[("a", "x")], [("b", "x")]]


def test_the_final_test_runs_only_once(tmp_path, monkeypatch):
    done = tmp_path / "timelines.json"
    done.write_text("{}")
    monkeypatch.setattr(timelines, "test_path", lambda: done)
    for stage in (timelines.tune, timelines.final_test):
        with pytest.raises(PermissionError):
            stage()


def test_the_interval_draws_whole_timelines():
    one, two = [{"m": [True, True]}] * 6, [{"m": [False, True]}] * 6
    assert timelines.interval(one, two, "m") == {"difference": 0.5, "low": 0.5, "high": 0.5}
