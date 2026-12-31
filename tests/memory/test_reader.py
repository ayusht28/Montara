"""The language model may write a message again as plain facts, but nothing it invents may be used."""

import pytest

from montara.memory.facts import clean, read
from montara.memory.reader import rewrite, trusted
from montara.memory.rule import relation


class Model:
    def __init__(self, *answers):
        self.answers, self.asked = list(answers), []

    def complete(self, messages):
        self.asked.append(messages[-1]["content"])
        return self.answers.pop(0) if self.answers else "NONE"


@pytest.mark.parametrize(
    ("line", "message", "known", "good"),
    [
        ("My phone is a Nokia.", "switched to a Nokia", ["My phone is a Sony"], True),
        ("My phone is a Sony.", "switched to a Nokia", ["My phone is a Sony"], False),  # not said
        (
            "My exam is on 10 May.",
            "Maths exam is on 6 May",
            ["My exam is on 10 May"],
            False,
        ),  # another number
        ("I work at Cult.", "I go to Cult every day", [], False),  # no word about work
        ("I am a pilot.", "my brother became a pilot", [], False),  # another person
        ("I no longer have my dog Rex.", "gave Rex to my aunt", ["My dog is called Rex"], True),
        (
            "I no longer have my dog Rex.",
            "Rex is so cute",
            ["My dog is called Rex"],
            False,
        ),  # no end was said
        ("I worked at Aldi before.", "I like Aldi", [], False),
    ],
)
def test_only_what_was_said_is_trusted(line, message, known, good):
    assert trusted(line, message, known) is good


def test_a_repeated_known_fact_is_asked_again_without_context():
    model = Model("My exam is on 10 May.", "My maths exam is on 6 May.")
    assert rewrite(model, "Maths exam is on 6 May", ["My exam is on 10 May"]) == [
        "My maths exam is on 6 May."
    ]
    assert "Known: none" in model.asked[1]


def test_jokes_and_missing_models_give_nothing():
    model = Model("I want to move to Paris.")
    assert rewrite(model, "if I win the lottery I will move to Paris", []) == [] and not model.asked
    assert rewrite(object(), "switched to a Nokia", []) == []


def test_the_words_of_the_user_are_kept_but_not_read_as_facts():
    text = "My phone is a Nokia. [said: I live in Oslo, switched to a Nokia]"
    assert [f.attribute for f in read(text)] == ["phone"] and "Oslo" not in clean(text)


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("My phone is a Sony", "My phone is a Nokia.", "REPLACES"),
        ("I have a dog called Rex", "I no longer have my dog Rex.", "REPLACES"),
        ("I'm going to Lima on 4 May", "My trip to Lima is cancelled.", "REPLACES"),
        ("I live in Lima", "My trip to Lima is cancelled.", "NEW"),
        ("My friend is Ada", "My friend is Bo", "NEW"),
    ],
)
def test_the_plain_forms_change_older_facts(old, new, expected):
    assert relation(old, new) == expected
