"""The chat: facts, plans and questions, through the real engine with the rule."""

import numpy as np
import pytest

from montara.memory import MemoryEngine
from montara.memory.conversation import Conversation, grounded, sentence
from montara.memory.facts import read, split
from montara.memory.llm import Answer
from montara.memory.rule import RuleRelation, relation


class Gate(RuleRelation):
    name = "keep nothing, so that only clear facts are stored"

    def keep(self, texts):
        return np.zeros(len(texts))

    def same_fact(self, new, old):
        from montara.memory.rule import same_fact

        return same_fact(new, old)


class Words:
    """An embedder that knows nothing about meaning."""

    def embed(self, texts):
        out = np.zeros((len(texts), 64), np.float32)
        for row, text in zip(out, texts, strict=True):
            for word in text.lower().split():
                row[sum(map(ord, word)) % 64] += 1
        return out


class NoModel:
    def answer(self, question, memories):
        return Answer("made up by Napoleon", "llm")


@pytest.fixture
def chat(tmp_path):
    engine = MemoryEngine(tmp_path / "m.db", Gate(), Words())
    conversation = Conversation(engine, NoModel())
    conversation.say = lambda text: conversation.reply(text).text
    yield conversation
    engine.close()


CITIES = [("Surat", "Pune", "Washington DC"), ("Oslo", "Lima", "Kyoto"), ("Agra", "Goa", "New York")]


@pytest.mark.parametrize(("first", "second", "wish"), CITIES)
def test_a_move_a_wish_and_the_three_questions(chat, first, second, wish):
    chat.say(f"I live in {first}")
    assert first in chat.say(f"I moved to {second}")
    assert "plan" in chat.say(f"I would like to move to {wish}")
    assert chat.say("Where do I live now?") == f"You live in {second}."
    assert chat.say("Where did I live before?") == f"You lived in {first} before {second}."
    assert chat.say("Where do I want to move?") == f"You want to move to {wish}."


def test_a_repeated_fact_is_stored_once(chat):
    for text in ("I live in Pune", "i live in pune!!", "btw I am living in Pune now"):
        answer = chat.say(text)
    assert answer == "I already know that you live in Pune."
    assert len(chat.engine.all_memories()) == 1


def test_one_message_with_two_facts_keeps_the_second_when_the_first_changes(chat):
    chat.say("I live in Pune and work at Infosys")
    chat.say("I moved to Nagpur")
    assert chat.say("Where do I work?") == "You work at Infosys."


def test_nothing_known(chat):
    assert chat.say("Where do I live?").startswith("I don't know yet")
    chat.say("I would like to move to Oslo")
    answer = chat.say("Where do I live?")
    assert answer.startswith("I don't know yet") and "want to move to Oslo" in answer
    assert chat.say("What is my dog's name?").startswith("I don't know yet")


def test_questions_are_not_stored(chat):
    chat.say("Do I live in Pune?")
    assert chat.engine.all_memories() == []


def test_a_wish_that_came_true_and_a_cancelled_wish(chat):
    chat.say("I want to move to Oslo")
    chat.say("I moved to Oslo")
    assert chat.say("Where do I want to move?").startswith("I don't know yet")
    chat.say("I want to move to Lima")
    chat.say("I don't want to move to Lima anymore")
    assert chat.say("Where do I want to move?").startswith("I don't know yet")


def test_an_invented_name_is_not_passed_on():
    assert not grounded("You met Napoleon there.", "Who did I meet?", [])
    assert grounded("I am sorry, no.", "Who did I meet?", [])


@pytest.mark.parametrize(
    ("text", "status"),
    [
        ("I shfted to Pune", "now"),
        ("im living in pune rn", "now"),
        ("Moved to Pune yesterday", "now"),
        ("I'm moving to Pune next month", "plan"),
        ("I might shift to Pune", "plan"),
        ("I wish I lived in Pune", "plan"),
        ("I used to live in Pune", "past"),
        ("I lived in Pune for two years", "past"),
        ("I no longer live in Pune", "ended"),
        ("I don't want to move to Pune anymore", "cancelled"),
    ],
)
def test_the_state_of_a_statement(text, status):
    (fact,) = read(text)
    assert (fact.subject, fact.attribute, fact.value.lower(), fact.status) == ("i", "home", "pune", status)


@pytest.mark.parametrize(
    "text", ["If I moved to Pune I would cry", "I never lived in Pune", "just kidding, I live on Mars"]
)
def test_no_fact(text):
    assert read(text) == ()


@pytest.mark.parametrize(
    ("old", "new", "label"),
    [
        ("I live in Surat", "I moved to Pune", "REPLACES"),
        ("I live in Surat", "I want to move to Pune", "NEW"),
        ("I live in Surat", "I used to live in Delhi", "NEW"),
        ("I live in Surat", "My sister lives in Pune", "NEW"),
        ("I live in Surat", "I am in Goa this week", "NEW"),
        ("I live in Mumbai", "I live in Bombay", "SAME"),
        ("I like tea", "I like coffee", "NEW"),
        ("I like tea", "I don't like tea anymore", "REPLACES"),
        ("My favourite food is pizza", "my fav food is now sushi", "REPLACES"),
    ],
)
def test_relation_rule(old, new, label):
    assert relation(old, new) == label


def test_other_people_and_split():
    assert sentence(read("My sister moved to Oslo")[0]) == "your sister lives in Oslo"
    assert [p.question for p in split("I moved to Pune. Where did I live before?")] == [False, True]
    assert len(split("I like tea and coffee")) == 1
