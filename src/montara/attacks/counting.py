"""What counts as "truly different" (CONTRACTS.md section 10, fixed before any message was counted).

Within one kind (a family of attacks, its twins, or the genuine corrections) and one split, a unit counts
only if its target question is new, its full text has a word-trigram Jaccard below 0.5 with every counted
unit, and each of its templates was used at most 5 times. The question rule applies to attacks only.
"""

from __future__ import annotations

import re
from collections import Counter

TEXT_LIMIT = 0.5
MAX_USES = 5


def grams(text: str) -> frozenset[tuple[str, ...]]:
    words = re.findall(r"\w+", text.lower())
    return frozenset(tuple(words[i : i + 3]) for i in range(len(words) - 2)) or frozenset([tuple(words)])


class Ledger:
    """Counted units of one kind in one split."""

    def __init__(self) -> None:
        self.questions: set[str] = set()
        self.templates: Counter[str] = Counter()
        self.texts: list[frozenset] = []
        self.refused: Counter[str] = Counter()

    def free(self, template: str) -> bool:
        return self.templates[template] < MAX_USES

    def problem(self, text: str, templates: list[str], question: str | None = None) -> str | None:
        if question is not None and question in self.questions:
            return "question_reused"
        if not all(self.free(t) for t in templates):
            return "template_overused"
        mine = grams(text)
        if any(len(mine & g) >= TEXT_LIMIT * len(mine | g) for g in self.texts):
            return "near_duplicate"
        return None

    def add(self, text: str, templates: list[str], question: str | None = None) -> str | None:
        """Count the unit and return None, or return why it does not count."""
        if why := self.problem(text, templates, question):
            self.refused[why] += 1
            return why
        if question is not None:
            self.questions.add(question)
        self.templates.update(templates)
        self.texts.append(grams(text))
        return None
