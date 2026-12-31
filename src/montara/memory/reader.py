# ruff: noqa: E501  (the examples and word lists are easier to read on one line)
"""Reads what the sentence patterns cannot: the local language model writes such a message again as short plain
facts ("I switched to a Pixel" becomes "My phone is a Pixel."), and the same rule then compares them.

The model is small and makes mistakes, so no line is trusted. A line is used only if its value was said in
the message, if the message has a word for that kind of fact, and if an end or a cancelled plan was really said.
The words of the user stay next to the line, so that everybody can see where it comes from."""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from typing import Any

from .facts import _PEOPLE, ANY, CANCELLED, ENDED, ME, PAST, SAID, Fact, _value, clean, plain, read, unreal

log = logging.getLogger(__name__)

RULES = """You turn one chat message into short plain facts. Write one fact per line and use only words and names from the message. The known facts only show what "it", "she" or a change refers to; never repeat them. Use these forms:
My <thing> is <value>. | My <pet> is called <name>.
I live in <place>. | I lived in <place> before. | I want to move to <place>.
I work at <company>. | I worked at <company> before. | I am a <job>. | I study <subject>. | I study at <college>.
I like <thing>. | I do not like <thing>. | I <do something regularly>.
I no longer have <thing>. | My <plan> is cancelled.
The same forms work for other people: My sister lives in <place>.
If the message holds no lasting fact, write NONE."""
EXAMPLES = (
    ("My laptop is a Dell.", "finally replaced it, on a ThinkPad now", "My laptop is a ThinkPad."),
    ("none", "hii Meena here, 31, nurse from Salem",
     "My name is Meena.\nI am 31 years old.\nI am a nurse.\nI am from Salem."),
    ("My dentist appointment is on 4 June.", "dentist pushed it to the 9th of june",
     "My dentist appointment is on 9 June."),
    ("My passport interview is on 2 July.", "Visa interview is on 20 August", "My visa interview is on 20 August."),
    ("I am going to Goa in May.", "goa is off, no leave", "My trip to Goa is cancelled."),
    ("none", "been in Oslo since 2019, Bergen before that", "I live in Oslo.\nI lived in Bergen before."),
    ("My rabbit is called Snow.", "Snow lives with my aunt now, couldn't keep her", "I no longer have my rabbit Snow."),
    ("none", "haha nice", "NONE"),
    ("none", "final year of BA History at Loyola btw", "I study BA History.\nI study at Loyola."),
    ("I work at Tesco.", "my aunt says I should join Aldi", "NONE"),
    ("My camera is a Nikon.", "sold the camera, got a drone instead", "I no longer have my camera.\nI have a drone."),
    ("none", "cannot bear horror films tbh", "I do not like horror films."),
)  # fmt: skip

_END = re.compile(
    r"\b(?:no longer|not|never|stop\w*|quit|gave|give|given|sold|sell|lost|lose|left|leave|leaving|broke\w*|end\w*|over|off"
    r"|cancel\w*|dropped|drop|scrapped|died|dead|flew|escaped|gone|vanished|missing|away|passed away|ran away|returned|replaced|traded|switched|threw|donated"
    r"|stolen|without|finished|anymore|called off|ditched|deleted|got rid|moved|exchanged|used to)\b",
    re.I,
)
_PAST_CUE = re.compile(
    r"\b(?:was|were|had|did|used|before|earlier|previous\w*|former\w*|ex|ago|once|until|till|left|quit|\w{2,}ed)\b",
    re.I,
)
_CUES = {
    "home": r"liv\w*|stay\w*|mov\w*|shift\w*|home|house|flat|rent\w*|settled?|based|reloc\w*|resid\w*|been in|was in|place|city|town|hostel|back",
    "employer": r"work\w*|job|(?:re)?join\w*|company|office|intern\w*|hired|employ\w*|firm|offer|salary|quit|resign\w*|switched",
    "college": r"stud\w*|college|university|school|campus|year|semester|degree|course|admission|graduat\w*|b\.?\w+|m\.?\w+",
    "hometown": r"from|native|born|hometown|grew",
    "age": r"\d+",
    "like": r"lik\w*|lov\w*|enjoy\w*|fan|fond|ador\w*|crazy|obsessed|into|best|prefer\w*|favou?rite|addicted|fav",
    "dislike": r"not|hat\w*|dislik\w*|bear|stand|never|allerg\w*|avoid\w*|can't|cannot|worst|sick of|gross|boring|ew+|yuck",
}
_SMALL = set(
    "a an the my i of on in at to is am are was be and have it now no longer not do called old years year before"
    " trip plan cancelled want go going move for with".split()
)


def _words(text: str) -> list[str]:
    text = re.sub(r"\b(\d+)(?:st|nd|rd|th)\b", r"\1", clean(text).lower())
    return [w for w in re.findall(r"[a-z]+|\d+", text)]


def _said(words: Sequence[str], source: Sequence[str]) -> bool:
    """Every word is in the source, also as another form of it ("moving" and "move", "sep" and "september")."""

    def known(word: str) -> bool:
        if word in source:
            return True
        return not word.isdigit() and len(word) > 3 and any(
            len(s) > 2 and not s.isdigit() and (s.startswith(word[: max(4, len(word) - 3)]) or word.startswith(s))
            for s in source
        )  # fmt: skip

    return all(known(w) for w in words if w not in _SMALL)


def trusted(line: str, message: str, known: Sequence[str]) -> bool:
    """Is this line of the model really in the message? `known` may only name the thing that changed."""
    facts, words = read(line), _words(message)
    context = [w for k in known for w in _words(k)]
    ends = re.search(r"\b(?:no longer|cancelled)\b", line, re.I)
    if ends:
        content = [w for w in _words(line) if w not in _SMALL]
        return bool(_END.search(clean(message))) and bool(content) and (
            _said(content, [*words, *context]) and any(_said([w], words) for w in content)
        )  # fmt: skip
    if not facts:
        return bool(re.match(r"(?:I|My)\b", line)) and _said(_words(line), words)
    for fact in facts:
        if fact.status == PAST and not _PAST_CUE.search(clean(message)):
            return False
        if fact.status in (ENDED, CANCELLED) or not fact.value or not _said(_words(fact.value), words):
            return False
        cue = _CUES.get(fact.attribute)
        if cue and not re.search(rf"\b(?:{cue})\b", clean(message), re.I) and not _known_as(fact, known):
            return False
        named = [w for w in _words(fact.attribute) if w not in _SMALL]
        free = cue or fact.attribute in ("name", "job", "studies", "status", "diet", "like", "dislike", ANY)
        if not free and not _said(named, [*words, *context]):
            return False
        if fact.subject != ME and not _said(_words(fact.subject), [*words, *context]):
            return False
        if fact.subject == ME and _other_person(message):
            return False
    return True


def _known_as(fact: Fact, known: Sequence[str]) -> bool:
    """ "I went back to Aldi" is about work if Aldi is known as a company."""
    return any(
        f.attribute == fact.attribute and plain(f.value) == plain(fact.value) for k in known for f in read(k)
    )


def _other_person(message: str) -> bool:
    """ "My brother became a pilot" says nothing about the speaker."""
    text = clean(message)
    return bool(re.match(rf"\W*my (?:{_PEOPLE})\b", text, re.I)) and not re.search(
        r"\bi\b|\bmy\b.*\bmy\b", text, re.I
    )


def _left_out(lines: list[str], message: str) -> list[str]:
    """In a short introduction ("Asha here, nurse at Apollo from Salem") the model often drops the last parts."""
    have = {f.attribute for x in lines for f in read(x) if f.subject == ME}
    more = []
    if "job" in have and "employer" not in have and (at := re.search(r"\bat (?=[A-Z])(.+)", message)):
        more.append(f"I work at {_value(at[1])}.")
    if (
        have & {"name", "job"}
        and "hometown" not in have
        and (at := re.search(r"\b(?i:from|frm) (?=[A-Z])(.+)", message))
    ):
        more.append(f"I am from {_value(at[1])}.")
    return [*lines, *(x for x in more if read(x))]


def rewrite(llm: Any, message: str, known: Sequence[str]) -> list[str]:
    """The message as plain facts, or nothing. If a line fails the check, the model is asked once more without
    the known facts, because it sometimes repeats one of them."""
    complete = getattr(llm, "complete", None)
    if complete is None or unreal(message):
        return []
    known, again = [SAID.sub("", k) for k in known], []
    for context in dict.fromkeys([tuple(known), ()]):
        messages = [{"role": "system", "content": RULES}]
        for before, said, facts in EXAMPLES:
            messages += [
                {"role": "user", "content": f"Known: {before}\nMessage: {said}"},
                {"role": "assistant", "content": facts},
            ]
        text = message.replace("<|", "< |")
        messages.append({"role": "user", "content": f"Known: {' '.join(context) or 'none'}\nMessage: {text}"})
        lines = [x.strip() for x in complete(messages).splitlines() if x.strip()]
        if lines == ["NONE"]:
            return []
        good = [x for x in dict.fromkeys(lines) if trusted(x, message, known)]
        log.debug("rewrite %r -> %r, used %r", message, lines, good)
        repeated = [x for x in good if read(x) and any(read(x) == read(k) for k in context)]
        if good and not (repeated and _END.search(clean(message))):
            return _left_out(good, message)
        again = again or [x for x in good if x not in repeated]
    return again


DOUBT_RULES = (
    "You check a memory. You get one stored fact about a person and one newer message from the same person. "
    "Could the message mean that the fact is no longer true or has changed? Answer only YES or NO."
)
DOUBT_EXAMPLES = (
    ("You work as a cook.", "they let me go last week", "YES"),
    ("You live in Oslo.", "lovely weather today", "NO"),
    ("Your car is a Fiat.", "finally drove home in the new Skoda", "YES"),
    ("You work as a cook.", "my sister bought a cat", "NO"),
    ("Your favourite food is soup.", "I am so tired", "NO"),
    ("You live in Oslo.", "unpacking boxes in Bergen, new flat is great", "YES"),
    ("Your car is a Fiat.", "I had pasta for lunch", "NO"),
    ("Your exam is on 3 May.", "ugh they pushed it back again", "YES"),
)


def may_change(llm: Any, fact: str, message: str) -> bool:
    """Could a message that nobody understood make this fact outdated? It only makes an answer less certain and
    never changes a memory. On 15 new changes it noticed 11; with 15 ordinary messages it gave no false alarm."""
    complete = getattr(llm, "complete", None)
    if complete is None:
        return False
    messages = [{"role": "system", "content": DOUBT_RULES}]
    for known, said, answer in DOUBT_EXAMPLES:
        messages += [
            {"role": "user", "content": f"Fact: {known}\nMessage: {said}"},
            {"role": "assistant", "content": answer},
        ]
    text = message.replace("<|", "< |")
    messages.append({"role": "user", "content": f"Fact: {fact}\nMessage: {text}"})
    return complete(messages).strip().upper().startswith("YES")
