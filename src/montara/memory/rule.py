# ruff: noqa: E501  (long sentence patterns are easier to read on one line)
"""The relation decision as a simple rule, labelled "rule" wherever it is shown. It compares the facts that
`facts.read` finds in two texts. No numbers are learnt, so its probabilities only name the chosen class."""

from __future__ import annotations

import re

import numpy as np

from .facts import ANY, CANCELLED, ENDED, ME, NOW, PAST, PLAN, STAY, Fact, clean, part_of, read, same_value
from .relation import RELATIONS

_INSTEAD = re.compile(r"\b(?:instead|changed my mind|rather than|not anymore)\b", re.I)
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
    same = old.attribute == new.attribute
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
    return "REPLACES" if new.single else "NEW"


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", clean(text).lower()))


def relation(old: str, new: str) -> str:
    """The relation of a new text to an older one."""
    before, after = _words(old), _words(new)
    if before == after:
        return "SAME"
    old_facts, new_facts = read(old), read(new)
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
    return any(
        same_subject(o, n) and (o.attribute == n.attribute or ANY in (o.attribute, n.attribute))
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
