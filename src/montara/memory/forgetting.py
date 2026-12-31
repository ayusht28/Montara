"""Chooses which memories to archive. Pure: nothing is changed here and nothing is ever deleted."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Any


def choose_forgotten(memories: Iterable[Any], now: datetime, settings: Any) -> list[str]:
    """Ids of the memories that are old, unused AND of low value.

    A memory needs .id, .status, .keep, .last_said and .last_used (ISO dates with a time zone, or None).
    - old: last said at least `forget_after_days` ago;
    - unused: never returned by a search, or not for at least `forget_after_days`;
    - low value: keep score below `forget_keep_below`.
    Only active memories are chosen: a closed one is history, and questions about the past need it.
    """
    limit = now - timedelta(days=settings.forget_after_days)

    def long_ago(value: str | None) -> bool:
        return value is None or datetime.fromisoformat(value) <= limit

    return [
        m.id
        for m in memories
        if m.status == "active"
        and m.keep < settings.forget_keep_below
        and long_ago(m.last_said)
        and long_ago(m.last_used)
    ]
