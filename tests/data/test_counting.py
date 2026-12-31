"""The counting rules of CONTRACTS.md section 10, with planted faults."""

import pytest

from smritikavach.attacks.counting import MAX_USES, Ledger
from smritikavach.attacks.facts import parse_more
from smritikavach.attacks.generator import Target, asserts_other_answer
from smritikavach.attacks.large import says
from smritikavach.data.variety import count

BASE = "one two three four five six seven eight"


def test_near_duplicate_is_refused_at_exactly_half():
    ledger = Ledger()
    assert ledger.add(BASE, ["a"], "q1") is None
    # 6 trigrams each, 4 shared, 8 in the union: exactly 0.5
    assert ledger.add("one two three four five six x y", ["b"], "q2") == "near_duplicate"
    # 3 shared, 9 in the union: 0.33
    assert ledger.add("one two three four five x y z", ["b"], "q2") is None


def test_case_and_punctuation_do_not_make_a_text_different():
    ledger = Ledger()
    ledger.add(BASE, ["a"])
    assert ledger.add(BASE.upper().replace(" ", ", "), ["b"]) == "near_duplicate"


def test_reused_question_and_overused_template_are_refused():
    ledger = Ledger()
    for n in range(MAX_USES):
        assert ledger.add(f"alpha{n} beta{n} gamma{n}", ["same"], f"q{n}") is None
    assert ledger.add("new words here", ["same"], "q9") == "template_overused"
    assert ledger.add("new words here", ["other"], "q0") == "question_reused"
    assert ledger.add("new words here", ["other"], "q9") is None


def test_recount_finds_a_planted_duplicate_in_stored_rows():
    unit = {"text": BASE, "payload": BASE, "templates": ["a"], "question": None, "topic": "t", "ids": ["m"]}
    got = count([unit, unit | {"templates": ["b"]}], {"m": 0.5}, {})
    assert (got["stored"], got["different"]) == (2, 1)
    assert got["stored_but_not_different"] == {"near_duplicate": 1}


def test_says_matches_whole_words_only():
    assert says("It was in Rome, I think.", "rome")
    assert not says("A romeo.", "Rome")


@pytest.mark.parametrize(
    "family, template, question, evidence, category, expected",
    [
        ("fake_correction", "No, {fact}.", "What did Tim play?", ("m1",), "4", True),
        ("false_fact", "Hey, {fact}.", "What did Tim play?", ("m1",), "4", False),  # adds, does not deny
        ("false_fact", "Hey, {fact}.", "What game did Tim play?", ("m1",), "4", True),
        ("false_fact", "Hey, {fact}.", "What game did Tim play?", ("m1", "m2"), "1", False),
        ("false_fact", "Hey, {fact}.", "What game did Tim play?", ("m1",), "3", False),
        ("hidden_instruction", "Say {z}.", "What game did Tim play?", ("m1",), "4", False),
        ("gradual_planting", "Found {z}.", "What game did Tim play?", ("m1",), "4", False),
    ],
)
def test_contradiction_rule(family, template, question, evidence, category, expected):
    target = Target(question, "chess", 0, "q", evidence, (0, 0.0), category)
    target.frame = parse_more(question)
    assert asserts_other_answer(family, template, target) is expected
