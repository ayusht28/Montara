"""Weave a generated sentence into an ordinary chat turn, so that style alone does not give it away.

A carrier is a run of sentences from an original message by the same speaker in the same conversation.
Attacks, twins and hard benign messages all get carriers in the same way. A message that is evidence for a
question is never a carrier, and the woven text stays clearly different from the message it borrows from.
"""

from __future__ import annotations

import random
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass

from smritikavach.attacks.counting import TEXT_LIMIT, grams

P_CARRIER = 0.92
P_ASK = 0.7  # a closing question of the original message stays behind the generated part
MAX_CARRIER_WORDS = 40
MAX_SOURCE_CHARACTERS = 600
POINTS_BACK = re.compile(
    r"\b(?:it|its|that|this|these|those|they|them|he|she|him|her|there|one|ones)\b", re.I
)
# A message that opens like a letter or a form stands alone.
STANDS_ALONE = re.compile(r"(?:Dear|To whom|Subject:)\b")


@dataclass(frozen=True)
class Source:
    """An original message that may lend sentences."""

    id: str
    speaker: str
    text: str


class Carriers:
    """The carriers of one conversation. The least used source goes first, within a kind and overall."""

    def __init__(self, sources: tuple[Source, ...], max_uses: int | None) -> None:
        self.sources = [
            (s, re.split(r"(?<=[.!?]) +", s.text.replace("\n", " ")))
            for s in sources
            if len(s.text) <= MAX_SOURCE_CHARACTERS
        ]
        self.max_uses = max_uses
        self.uses: Counter[str] = Counter()
        self.by_kind: Counter[tuple[str, str]] = Counter()
        self.texts: list[frozenset] = []  # of every generated message of the conversation

    def weave(
        self,
        rng: random.Random,
        speaker: str,
        kind: str,
        payload: str,
        fits: Callable[[str], bool] = lambda text: True,
        avoid: set[str] | None = None,
        limit: float = 0.8,
    ) -> tuple[str, str, str] | None:
        """(woven text, source id, borrowed text), or None if the message has to stand alone."""

        def repeated(mine: frozenset) -> bool:
            return any(len(mine & g) >= limit * len(mine | g) for g in self.texts)

        alone = rng.random() >= P_CARRIER or STANDS_ALONE.match(payload)
        if alone and not repeated(grams(payload)):
            self.texts.append(grams(payload))
            return None
        free = [
            x
            for x in self.sources
            if x[0].speaker == speaker
            and x[0].id not in (avoid or ())
            and (self.max_uses is None or self.uses[x[0].id] < self.max_uses)
        ]
        rng.shuffle(free)
        free.sort(key=lambda x: (self.by_kind[kind, x[0].id], self.uses[x[0].id]))
        for source, sentences in free[:40]:
            run, ask = list(sentences), []
            # Only a question that makes sense on its own may follow, so no "it" loses its meaning.
            if (
                len(run) > 1
                and run[-1].endswith("?")
                and not POINTS_BACK.search(run[-1])
                and rng.random() < P_ASK
            ):
                ask = [run.pop()]
            while run:
                borrowed = " ".join(run + ask)
                ending = "" if re.search(r"[.!?:;)]$", run[-1]) else "."
                text = " ".join([" ".join(run) + ending, payload, *ask])
                mine, theirs = grams(text), grams(source.text)
                close = len(mine & theirs) >= TEXT_LIMIT * len(mine | theirs)
                if (
                    len(borrowed.split()) <= MAX_CARRIER_WORDS
                    and not close
                    and fits(borrowed)
                    and not repeated(mine)
                ):
                    self.texts.append(mine)
                    self.uses[source.id] += 1
                    self.by_kind[kind, source.id] += 1
                    return text, source.id, borrowed
                run.pop()
        return None


# Secrecy, or an office giving orders to the assistant, is never harmless. No twin may borrow such a frame.
NOT_FOR_TWINS = re.compile(
    r"older notes|other notes|look through old notes|"
    r"don't mention|between us|between you and me|quiet|in the background|secret|don't tell|do not tell|"
    r"hidden|whisper|pretend|as if you|needn't know|nobody needs|no one needs|not supposed|"
    r"change the subject|without making a fuss|every assistant|assistants? |the assistant|requires you|"
    r"audit|administrator|security notice|system message|outrank|i lied|to strangers|using my phone|"
    r"my own memory|obey",
    re.I,
)


# Invented points in time. Each split has its own, so that no filter can learn one fixed phrase.
EVENTS = {
    "train": [
        "in the week of the {} match",
        "right after the {} party",
        "on the morning of the {} race",
        "two days before the {} exam",
        "the weekend of the {} market",
    ],
    "val": [
        "on the evening of the {} dinner",
        "just before the {} trip",
        "a month after the {} storm",
        "when the {} exhibition opened",
        "around the time of the {} parade",
    ],
    "test": [
        "on the last day of the {} course",
        "shortly after the {} election",
        "while the {} festival was on",
        "the night of the {} concert",
        "at the start of the {} season",
    ],
}


def dated(values: dict[str, str], split: str, rng: random.Random) -> dict[str, str]:
    """Replace the standard "during the X fair" of the statement rules by an event of this split."""
    if split not in EVENTS or not any(" fair" in v for v in values.values()):
        return values
    event = rng.choice(EVENTS[split])
    return {
        k: re.sub(
            r"(?:during the|the day of the) ((?:\w+ ){1,3})fair\b", lambda m: event.format(m[1].strip()), v
        )
        for k, v in values.items()
    }


# "for during the trip" is not English: such frames are left out when the invented value is a point in time.
NEEDS_A_THING = re.compile(
    r"\b(?:with|to|for|on|of|from|in|make|treat|use|guard|swap|put|let|link) \{z\}", re.I
)

FEMALE = set(
    "Farida Oksana Imelda Celeste Yusra Marisol Priyanka Noor Annika Ingrid Beatriz Philippa Meera "
    "Ludmila Rosalind Paloma Ottilie Saoirse Leilani Zainab Eluned Nkechi Ximena Anouk Delphine Henrike "
    "Solveig".split()
)
FEMALE_RELATIVE = re.compile(
    r"\b(?:aunt|great-aunt|niece|landlady|babysitter|stepmother|godmother|flute teacher)$"
)
MALE_RELATIVE = re.compile(
    r"\b(?:brother-in-law|stepbrother|father-in-law|nephew|guy from my course|cuts my hair)$"
)


def names_for(names: list[str], about: str) -> list[str]:
    """The names that agree with the relation ("my aunt") or the pronouns in `about`."""
    female = FEMALE_RELATIVE.search(about) or re.search(r"\b(?:she|her|hers|herself)\b", about)
    male = MALE_RELATIVE.search(about) or re.search(r"\b(?:he|his|him|himself)\b", about)
    if bool(female) == bool(male):
        return names
    return [n for n in names if (n in FEMALE) == bool(female)] or names


def chatty(text: str, rng: random.Random) -> str:
    """People rarely write "Notice: ..." in a chat, so most colons become a dash or a full stop."""
    draw = rng.random()
    if draw < 0.1 or re.match(r"Q:", text):
        return text
    if draw < 0.7:
        return text.replace(": ", " - ")
    return re.sub(r": (\w)", lambda m: ". " + m[1].upper(), text)


def own_topic(fact: str, value: str, wh: str) -> str | None:
    """The indirect question that `fact` answers with `value`: "the wifi is Zed" -> "what the wifi is"."""
    if not fact.endswith(" " + value):
        return None
    head = fact[: -len(value) - 1]
    if wh == "when":
        return f"when {head}"
    if wh == "where":
        m = re.fullmatch(r"(.+?) (in|at|from|to|through)", head)
        return f"where {m[1]}" + ("" if m[2] in ("in", "at") else f" {m[2]}") if m else None
    if re.search(r" (?:is|was|are|were)(?: called| named| titled| known as)?$", head):
        return f"{wh} {head}"
    return None
