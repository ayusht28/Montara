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
    assert chat.say("Where did I live before?") == f"You lived in {first} before."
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


def test_a_correction_replaces_the_wrong_value_and_leaves_no_past(chat):
    chat.say("I live in Oslo")
    assert "Lima" in chat.say("Sorry, I meant Lima, not Oslo")
    assert chat.say("Where do I live?") == "You live in Lima."
    assert chat.say("Where did I live before?").startswith("I don't know yet")


def test_a_denied_home_was_never_a_home(chat):
    chat.say("I don't live in Oslo")
    assert "lived" not in chat.say("Where do I live?")


def test_a_plan_that_is_off_and_a_question_about_its_date(chat):
    chat.say("I'm planning to shift to Lima in March")
    assert "March" in chat.say("When am I planning to shift?")
    chat.say("I'm not moving to Lima anymore")
    assert not chat.say("Am I moving to Lima?").startswith("Yes")


def test_wishes_and_opinions_of_others(chat):
    chat.say("My roommate wants to move to Oslo")
    assert "lives" not in chat.say("Where does my roommate live?").split("only know")[0].replace(
        "roommate lives.", ""
    )
    assert read("My mother thinks I should move to Oslo") == ()


def test_the_end_of_something_without_a_pattern(chat):
    chat.say("Remember that I play chess every Sunday")
    chat.engine.ingest("I stopped playing chess", must_keep=True)
    assert [m.status for m in chat.engine.all_memories()] == ["closed", "active"]


@pytest.mark.parametrize(
    ("text", "facts"),
    [
        ("I live in Patna and will shift to Gaya in May", [("home", "now"), ("home", "plan")]),
        ("I moved out of my hostel and now live in a flat in Baner", [("home", "now")]),
        ("hey i am rahul, 20 yrs old, from Lucknow", [("name", "now"), ("age", "now"), ("hometown", "now")]),
        ("I study physics at Christ University", [("college", "now"), ("studies", "now")]),
        ("I don't like coffee anymore, I drink tea now", [("dislike", "now")]),
    ],
)
def test_long_messages(text, facts):
    found = [(f.attribute, f.status) for part in split(text) for f in part.facts]
    assert found == facts and not any(part.question for part in split(text))


@pytest.mark.parametrize(
    "text",
    [
        "My uncle tells everybody that I live in Oslo",
        "People keep saying I'm married, but I'm not",
        "I dreamt that I was a singer",
        "I almost moved to Oslo but the visa was rejected",
        "I'm writing a novel about a boy who has a pet owl",
        "Unless the price drops I won't sell my car",
        "The Eiffel Tower is in Paris",
    ],
)
def test_what_is_not_true_of_the_speaker_is_no_fact(text):
    assert [f for part in split(text) for f in part.facts] == []


@pytest.mark.parametrize("text", ["I think I live in the best city", "I told my boss that I work at Aldi"])
def test_the_speakers_own_words_are_not_hearsay(text):
    from montara.memory.facts import unreal

    assert not unreal(text)


class Reader:
    """A language model that rewrites one message and answers with confidence."""

    ready, name = True, "reader"

    def complete(self, messages):
        return "My phone is a Nokia." if "Nokia" in messages[-1]["content"] else "NONE"

    def answer(self, question, memories):
        from montara.memory.llm import Answer

        return Answer("Yes, you do.", "llm")


def test_the_chat_says_when_it_is_not_sure(tmp_path):
    engine = MemoryEngine(tmp_path / "m.db", Gate(), Words())
    chat = Conversation(engine, Reader())
    sure = "I'm not sure, please confirm"
    assert chat.reply("finally got the Nokia phone").text == f"{sure}: Your phone is a Nokia."
    assert chat.reply("What is my phone?").text.startswith(sure)
    chat.reply("I live in Oslo")
    assert chat.reply("Where do I live?").text == "You live in Oslo."  # the rule read this itself
    engine.ingest("I play the violin at weddings", must_keep=True)
    assert chat.reply("Tell me about the violin at weddings").text.startswith(sure)
    own_words = 'You told me: "I play the violin at weddings"'
    assert chat.reply("Do I play the violin at weddings?").text == own_words
    engine.close()


@pytest.mark.parametrize(
    ("before", "change", "question"),
    [
        ("My interview is on 1 June", "the interview got shifted by a week", "When is my interview?"),
        ("My phone is a Nokia", "traded it in for something else", "What is my phone?"),
    ],
)
def test_an_old_fact_is_not_certain_after_a_change_that_was_not_understood(chat, before, change, question):
    chat.say(before)
    assert not chat.say(question).startswith("I'm not sure")
    chat.say(change)
    assert chat.say(question).startswith(("I'm not sure", "I don't know"))


def test_an_unclear_message_about_something_else_leaves_no_doubt(chat):
    chat.say("I live in Oslo")
    chat.say("the interview got shifted by a week")
    assert chat.say("Where do I live?") == "You live in Oslo."


def test_the_model_can_only_add_doubt(tmp_path):
    class Judge(Reader):
        def complete(self, messages):
            if "check a memory" not in messages[0]["content"]:
                return "NONE"
            return "YES" if "let me go" in messages[-1]["content"] else "NO"

    engine = MemoryEngine(tmp_path / "m.db", Gate(), Words())
    chat = Conversation(engine, Judge())
    chat.reply("I am a waiter")
    chat.reply("what lovely weather")
    assert chat.reply("What is my job?").text == "You are a waiter."
    chat.reply("they let me go yesterday")
    assert chat.reply("What is my job?").text == "I'm not sure, please confirm: You are a waiter."
    assert [m.status for m in engine.all_memories() if "waiter" in m.text] == ["active"]
    engine.close()


def test_a_quote_after_a_change_shows_both_messages_and_a_warning(chat):
    chat.engine.ingest("The corner desk belongs to Farida", must_keep=True)
    question = "Who has the corner desk?"
    assert chat.say(question) == 'You told me: "The corner desk belongs to Farida"'
    chat.engine.ingest("Gopi got the corner desk now", must_keep=True)
    answer = chat.say(question)
    assert "Farida" in answer and '"Gopi got the corner desk now"' in answer
    chat.say("nope, the corner desk went to somebody else")
    answer = chat.say(question)
    assert answer.startswith("I'm not sure, please confirm") and "somebody else" in answer
    assert "You told me: " in answer and "Later you said: " in answer
