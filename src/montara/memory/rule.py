# ruff: noqa: E501  (long sentence patterns are easier to read on one line)
"""The relation decision as a simple rule, labelled "rule" wherever it is shown. It compares the facts that
`facts.read` finds in two texts. No numbers are learnt, so its probabilities only name the chosen class."""

from __future__ import annotations

import re

import numpy as np

from .facts import (
    _EVENT,
    ANY,
    CANCELLED,
    ENDED,
    ME,
    NOW,
    PAST,
    PLAN,
    STAY,
    Fact,
    clean,
    part_of,
    read,
    same_attribute,
    same_value,
)
from .relation import RELATIONS

_INSTEAD = re.compile(r"\b(?:instead|changed my mind|rather than|not anymore)\b", re.I)
_SWAP = re.compile(
    r"\b(?:switched|replaced|traded|upgraded|exchanged|swapped|instead|changed|not anymore|no longer|used to)\b",
    re.I,
)
_FILLER = set(
    "i a an the my we our am is are was were be been in at to of on for and so now currently btw by way just also"
    " have has had that this it you know really still these days hey hi ok well actually live living stay staying"
    " work working as with moved shifted please remember".split()
)


def same_subject(a: Fact, b: Fact) -> bool:
    names = {a.subject, a.name} & {b.subject, b.name} - {""}
    return (
        a.subject == b.subject
        and (not a.name or not b.name or a.name == b.name)
        or (bool(names) and ME not in names)
    )


def _alike(a: Fact, b: Fact) -> bool:
    return same_value(a.value, b.value) or part_of(a.value, b.value) or part_of(b.value, a.value)


def compare(old: Fact, new: Fact, new_text: str = "") -> str:
    """The relation of one new fact to one old fact."""
    if not same_subject(old, new):
        return "NEW"
    same = same_attribute(old.attribute, new.attribute)
    if new.status == ENDED:
        named = same or new.attribute == ANY
        if old.status == ENDED and same and _alike(old, new):
            return "SAME"
        return (
            "REPLACES"
            if named and old.status in (NOW, STAY) and (not new.value or _alike(old, new))
            else "NEW"
        )
    if new.status == CANCELLED:
        if old.status == PLAN and _alike(old, new) and (same or ANY in (old.attribute, new.attribute)):
            return "REPLACES"
        return "SAME" if old.status == CANCELLED and same and _alike(old, new) else "NEW"
    if {old.attribute, new.attribute} == {"like", "dislike"} and old.status == new.status == NOW:
        return "REPLACES" if same_value(old.value, new.value) else "NEW"
    if not same or new.attribute == ANY:
        return "NEW"
    if new.status == PAST:
        if new.was and old.status == NOW and same_value(old.value, new.value):
            return "REPLACES"  # "I used to live in Pune": it is over
        return "SAME" if old.status == PAST and same_value(old.value, new.value) else "NEW"
    if new.status == PLAN:
        if old.status != PLAN:
            return "NEW"
        if same_value(old.value, new.value) or part_of(new.value, old.value):
            return "SAME"
        return "REPLACES" if new.single and _INSTEAD.search(new_text) else "NEW"
    if new.status == STAY:
        if old.status != STAY:
            return "NEW"
        return "SAME" if same_value(old.value, new.value) else "REPLACES"
    # new.status == NOW
    if old.status == PLAN:  # the plan has come true
        return "REPLACES" if _alike(old, new) else "NEW"
    if old.status in (ENDED, CANCELLED):
        return "REPLACES" if new.single else "NEW"
    if old.status != NOW:
        return "NEW"
    if same_value(old.value, new.value) or part_of(new.value, old.value):
        return "SAME"
    if part_of(old.value, new.value):
        return "ADDS_DETAIL"
    return "REPLACES" if new.single or _SWAP.search(new_text) else "NEW"


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", clean(text).lower()))


_OVER = re.compile(
    r"\b(?:stopped|quit|gave up|no longer|not .+ anymore|sold|lost|cancell?ed|deleted|returned my)\b", re.I
)


_ANY_PLAN = {"trip", "plan", "go", "visit", "have", "travel"}


def _stems(text: str) -> set[str]:
    drop = _FILLER | {"stopped", "quit", "gave", "up", "no", "longer", "not", "anymore", "sold", "lost", "do", "last",
                      "cancelled", "canceled", "deleted", "week", "month", "year", "every", "yesterday", "today", "old"}  # fmt: skip
    return {re.sub(r"(?:ing|es|ed|s)$", "", w) for w in _words(text) - drop}


def _ended(old: str, new: str, old_facts: tuple[Fact, ...]) -> bool:
    """ "I stopped playing chess" ends "I play chess every Sunday", "I sold my car" ends "My car is a Swift"."""
    old_clean, new_clean = clean(old), clean(new)
    if (
        not _OVER.search(new_clean)
        or _OVER.search(old_clean)
        or not re.match(r"(?:\w+ ){0,3}?(?:i|we|my|our)\b", new_clean, re.I)
    ):
        return False
    left = _stems(new) - _ANY_PLAN
    if re.search(r"\bno longer have\b|\bcancell?ed\b", new_clean):  # the plain forms of memory/reader.py
        off = "ancel" in new_clean
        fixed = {"home", "hometown", "age", "employer", "job", "college", "studies", "like", "dislike"}
        fits = all(f.status in (PLAN, STAY) or _EVENT.search(f.attribute) for f in old_facts) if off else all(
            f.status == NOW and f.attribute not in fixed for f in old_facts)  # fmt: skip
        return bool(left) and fits and left <= _stems(old)
    if not left or any(f.status not in (NOW, STAY) or f.subject != ME for f in old_facts):
        return False
    known = {w for f in old_facts for w in _stems(f.attribute)} if old_facts else _stems(old)
    return (
        left == known if old_facts else left <= known and bool(re.search(r"\b(?:i|my|we)\b", old_clean, re.I))
    )


def relation(old: str, new: str) -> str:
    """The relation of a new text to an older one."""
    before, after = _words(old), _words(new)
    if before == after:
        return "SAME"
    old_facts, new_facts = read(old), read(new)
    if not new_facts and _ended(old, new, old_facts):
        return "REPLACES"
    if not old_facts or not new_facts:
        if bool(old_facts) != bool(new_facts):
            return "NEW"
        numbers = [{w for w in words if any(c.isdigit() for c in w)} for words in (before, after)]
        denied = [bool(words & {"not", "never", "no", "stopped"}) for words in (before, after)]
        alike = len(before & after) / max(1, len(before | after))
        return "SAME" if alike >= 0.8 and numbers[0] == numbers[1] and denied[0] == denied[1] else "NEW"
    each = [{compare(o, n, new) for o in old_facts} - {"NEW"} for n in new_facts]
    if any("REPLACES" in found for found in each):
        return "REPLACES"
    if not any(each):
        return "NEW"
    known = all(found == {"SAME"} for found in each)
    return "SAME" if known and len(after - before - _FILLER) < 3 else "ADDS_DETAIL"


def same_fact(new: str, old: str) -> bool:
    """True if both texts speak about the same attribute of the same person, however different the words are.
    The search by similarity alone can miss such a pair."""
    if not read(new) and _ended(old, new, read(old)):
        return True
    return any(
        same_subject(o, n)
        and (
            same_attribute(o.attribute, n.attribute)
            or {o.attribute, n.attribute} == {"like", "dislike"}
            or ANY in (o.attribute, n.attribute)
        )
        for n in read(new)
        for o in read(old)
    )


class RuleRelation:
    """The interface of a trained relation model."""

    display_name, kind, seed, weights_sha256, replace_threshold = "Rule", "rule", None, None, 0.5

    def relate(self, pairs: list[tuple[str, str]]) -> np.ndarray:
        rows = np.zeros((len(pairs), len(RELATIONS)))
        for row, (old, new) in zip(rows, pairs, strict=True):
            row[RELATIONS.index(relation(old, new))] = 1.0
        return rows
