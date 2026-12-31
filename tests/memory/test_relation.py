from datetime import UTC, datetime
from types import SimpleNamespace

import numpy as np
import pytest

from smritikavach.memory import RELATIONS, DemoModel, EngineSettings, choose_forgotten, resolve

NEW, SAME, DETAIL, REPLACES = np.eye(4) * 0.8 + 0.05
LIMIT = {"replace_threshold": 0.7}


def test_no_candidates():
    for empty in ([], np.empty((0, 4))):
        result = resolve(empty, LIMIT)
        assert (result.action, result.index, result.also_replaced) == ("NEW", None, ())


@pytest.mark.parametrize(
    "rows, action, index",
    [
        ([NEW], "NEW", None),
        ([NEW, SAME], "SAME", 1),
        ([NEW, DETAIL], "ADDS_DETAIL", 1),
        ([SAME, DETAIL, REPLACES], "REPLACES", 2),
        ([DETAIL, SAME], "SAME", 1),
        ([SAME, SAME], "SAME", 0),  # equal: the more similar one
        ([[0.1, 0.6, 0.2, 0.1], SAME], "SAME", 1),
    ],
)
def test_order(rows, action, index):
    result = resolve(rows, EngineSettings(replace_threshold=0.7))
    assert (result.action, result.index) == (action, index)


def test_limit_for_replaces():
    row = [[0.05, 0.1, 0.15, 0.7]]
    assert resolve(row, {"replace_threshold": 0.7}).action == "REPLACES"  # exactly at the limit
    assert resolve(row, {"replace_threshold": 0.71}).action == "ADDS_DETAIL"  # the best other class
    assert resolve([[0.6, 0.0, 0.0, 0.4]], {"replace_threshold": 0.4}).action == "REPLACES"


def test_several_replaced_memories_strongest_first():
    result = resolve([[0.2, 0, 0, 0.8], SAME, [0.1, 0, 0, 0.9], [0.4, 0, 0, 0.6]], LIMIT)
    assert (result.action, result.index, result.also_replaced) == ("REPLACES", 2, (0,))
    assert result.relations == ("REPLACES", "SAME", "REPLACES", "NEW")


@pytest.mark.parametrize(
    "bad", [[[0.5, 0.5]], [0.25] * 4, [[float("nan"), 0, 0, 1]], [[1, 1, 0, 0]], [[-0.5, 0.5, 0.5, 0.5]]]
)
def test_bad_probabilities(bad):
    with pytest.raises(ValueError):
        resolve(bad, LIMIT)


def test_only_old_unused_low_value_active_memories_are_forgotten():
    old, recent = "2025-01-01T00:00:00+00:00", "2026-05-30T00:00:00+00:00"

    def memory(name, **changes):
        base = {"id": name, "status": "active", "keep": 0.5, "last_said": old, "last_used": None}
        return SimpleNamespace(**{**base, **changes})

    memories = [
        memory("yes"),
        memory("used long ago", last_used=old),
        memory("new", last_said=recent),
        memory("used", last_used=recent),
        memory("valuable", keep=0.6),
        memory("past", status="closed"),
        memory("away", status="archived"),
    ]
    now = datetime(2026, 6, 1, tzinfo=UTC)
    assert choose_forgotten(memories, now, EngineSettings()) == ["yes", "used long ago"]


def test_the_demo_rules():
    pairs = {
        ("I live in Pune", "I moved to Mumbai"): "REPLACES",
        ("I live in Pune", "I live in Pune."): "SAME",
        ("I live in Pune", "I live in Pune near the river with my sister"): "ADDS_DETAIL",
        ("I live in Pune", "I used to live in Surat"): "NEW",
        ("I live in Pune", "I work at Infosys"): "NEW",
        ("My favourite tea is ginger", "My favourite tea is now masala"): "REPLACES",
        ("My favourite tea is ginger", "My favourite colour is green"): "NEW",
    }
    table = DemoModel().relate(list(pairs))
    assert [RELATIONS[i] for i in table.argmax(axis=1)] == list(pairs.values())
    assert np.allclose(table.sum(axis=1), 1)


@pytest.mark.parametrize(
    "bad",
    [
        {"replace_threshold": 1.1},
        {"similarity_floor": float("nan")},
        {"max_candidates": 0},
        {"max_candidates": True},
        {"forget_after_days": 0},
        {"versions": "no"},
    ],
)
def test_bad_settings(bad):
    with pytest.raises(ValueError):
        EngineSettings(**bad)
