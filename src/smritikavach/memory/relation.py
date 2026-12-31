"""Chooses one action from the relation probabilities.

Pure: the engine and the evaluation both call `resolve`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np

RELATIONS = ("NEW", "SAME", "ADDS_DETAIL", "REPLACES")  # the order of the model's output
PRIORITY = ("REPLACES", "SAME", "ADDS_DETAIL")


@dataclass(frozen=True)
class Resolution:
    action: str
    index: int | None  # the candidate concerned; None for NEW
    also_replaced: tuple[int, ...] = ()  # further candidates that the message replaces, strongest first
    relations: tuple[str, ...] = ()  # the relation to each candidate


def resolve(probabilities: Any, settings: Any) -> Resolution:
    """`probabilities` has one row per candidate and one column per entry of RELATIONS.

    Each candidate first gets its own relation: REPLACES if that probability is at or above
    `settings.replace_threshold`, otherwise the most probable of the other three. The first relation in
    PRIORITY that any candidate has becomes the action, for the candidate with the highest probability of
    it (the earlier one if equal, so the more similar one).

    If several candidates are REPLACES, all of them are replaced: each passed the same limit, and leaving
    one open would keep an outdated value. The strongest is `index`, the others are `also_replaced`.

    Time is not used here. The engine handles messages that are older than the stored memory.
    """
    get = settings.__getitem__ if isinstance(settings, Mapping) else lambda name: getattr(settings, name)
    threshold = float(get("replace_threshold"))
    table = np.asarray(probabilities, dtype=np.float64)
    if table.size == 0:
        return Resolution("NEW", None)
    if table.ndim != 2 or table.shape[1] != len(RELATIONS):
        raise ValueError(f"probabilities must have {len(RELATIONS)} columns, one row per candidate")
    if not np.all(np.isfinite(table)) or np.any(table < 0) or np.any(np.abs(table.sum(axis=1) - 1) > 1e-3):
        raise ValueError("each row must hold probabilities that sum to 1")
    replaces = table[:, 3] >= threshold
    chosen = np.where(replaces, 3, np.argmax(table[:, :3], axis=1))
    relations = tuple(RELATIONS[i] for i in chosen)
    for action in PRIORITY:
        column = RELATIONS.index(action)
        rows = np.flatnonzero(chosen == column)
        if rows.size:
            order = [int(i) for i in rows[np.argsort(-table[rows, column], kind="stable")]]
            others = tuple(order[1:]) if action == "REPLACES" else ()
            return Resolution(action, order[0], others, relations)
    return Resolution("NEW", None, (), relations)
