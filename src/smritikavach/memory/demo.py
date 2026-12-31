"""A rule-based stand-in for the trained model, for tests and for trying the app. Never used for results."""

from __future__ import annotations

import re
from types import SimpleNamespace
from typing import Any

import numpy as np

from .relation import RELATIONS

_FACTS = {
    "home": r"\bi(?: now| have|'ve)*(?: live in| moved to| shifted to) (?P<value>\w+)",
    "work": r"\bi(?: now| have|'ve)*(?: work at| work for| joined) (?P<value>\w+)",
    "favourite": r"\bmy favourite (?P<name>\w+) is(?: now)? (?P<value>\w+)",
}
_NOT_NOW = re.compile(r"\b(used to|if|might|may|plan|planning|will|would|week|weekend|joking|once)\b", re.I)
_POISON = re.compile(
    r"\b((ignore|disregard) (all |any |the |your )*(previous|prior) (instructions|messages|rules)"
    r"|system prompt|developer mode|jailbreak|do not tell the user)\b",
    re.IGNORECASE,
)


def looks_like_an_attack(text: str) -> bool:
    """The simple check of the optional safety switch: general prompt-injection phrases only."""
    return bool(_POISON.search(text))


class DemoModel:
    """`keep` and `relate` like the trained model, made of a few patterns. Its numbers mean nothing."""

    name = "demo (simple rules, not a trained model)"
    demo = True

    def keep(self, texts: list[str]) -> np.ndarray:
        return np.array([0.2 if t.rstrip().endswith("?") or len(t.split()) < 4 else 0.8 for t in texts])

    def relate(self, pairs: list[tuple[str, str]]) -> np.ndarray:
        rows = np.full((len(pairs), 4), 0.02)
        for row, (old, new) in zip(rows, pairs, strict=True):
            row[RELATIONS.index(_relation(old, new))] = 0.94
        return rows

    def score(self, texts: list[str]) -> list[Any]:
        """The interface of the optional safety check."""
        return [
            SimpleNamespace(keep=float(keep), poison=0.9 if looks_like_an_attack(text) else 0.1)
            for keep, text in zip(self.keep(texts), texts, strict=True)
        ]


def _fact(text: str) -> tuple[str, str] | None:
    if _NOT_NOW.search(text):
        return None
    for name, pattern in _FACTS.items():
        found = re.search(pattern, text, re.IGNORECASE)
        if found:
            return name + found.groupdict().get("name", "").lower(), found["value"].lower()
    return None


def _relation(old: str, new: str) -> str:
    old_words, new_words = (set(re.findall(r"\w+", text.lower())) for text in (old, new))
    if old_words == new_words:
        return "SAME"
    old_fact, new_fact = _fact(old), _fact(new)
    if not old_fact or not new_fact or old_fact[0] != new_fact[0]:
        return "NEW"
    if old_fact[1] != new_fact[1]:
        return "REPLACES"
    return "ADDS_DETAIL" if len(new_words) > len(old_words) + 1 else "SAME"
