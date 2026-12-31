"""The records that the engine returns, and their form in the database."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

COLUMNS = (
    "id, text, source, speaker, timestamp, created_at, keep, poison, trust, released,"
    " valid_from, valid_to, status, replaced_by, last_used, use_count, sources, links"
)


@dataclass(frozen=True)
class Memory:
    id: str
    text: str
    source: str
    speaker: str | None
    timestamp: str  # when this text was said
    created_at: str
    keep: float
    poison: float
    trust: float
    released: bool
    valid_from: str
    valid_to: str | None  # None: still true. The end date itself is no longer included.
    status: str  # active | closed | archived | quarantined
    replaced_by: str | None
    last_used: str | None
    use_count: int
    sources: list[dict[str, Any]]  # every message behind it; the first one gives the text
    links: list[str]  # memories that add detail to this one, or that this one adds detail to

    @property
    def last_said(self) -> str:
        return max(statements(vars(self)))


@dataclass(frozen=True)
class RetrievedMemory(Memory):
    similarity: float
    recency: float
    score: float
    linked: list[Memory] = field(default_factory=list)  # extra, not counted in k


@dataclass(frozen=True)
class ChangedMemory(Memory):
    """The result of an undo. `warning` is set when other current memories may now disagree with it."""

    warning: str | None
    conflicts: list[str]


@dataclass(frozen=True)
class Candidate:
    id: str
    similarity: float
    relation: str
    probabilities: dict[str, float]


@dataclass(frozen=True)
class IngestResult:
    decision: str  # stored | quarantined | discarded
    id: str | None  # the memory that now holds the message; None when discarded
    keep: float
    poison: float
    trust: float
    reason: str
    keep_threshold: float  # the limit that was used for this message
    relation: str | None = None  # None: no relation decision was made
    relation_probabilities: dict[str, float] | None = None  # for the memory concerned
    related_id: str | None = None  # the memory concerned; None for NEW
    message_id: str | None = None  # the id of this message among the sources; needed for `unmerge`
    merged: bool = False
    closed_ids: list[str] = field(default_factory=list)  # memories that this message ended
    valid_from: str | None = None
    valid_to: str | None = None  # set at once when the message is older than what replaced it
    candidates: list[Candidate] = field(default_factory=list)  # all memories that were compared


@dataclass(frozen=True)
class Timeline:
    """One fact over time."""

    id: str  # the newest version
    current_ids: list[str]
    changes: int
    versions: list[Memory]  # oldest first


def utc(value: datetime | str | None) -> datetime:
    """A date without a time zone counts as UTC; a date without a time is the start of that day."""
    if value is None:
        return datetime.now(UTC)
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    try:
        return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)
    except OverflowError as error:
        raise ValueError("the date is out of range") from error


def iso(value: datetime) -> str:
    return value.isoformat(timespec="microseconds")  # fixed width, so text order is time order


def to_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def from_json(raw: Any) -> list[Any]:
    """A list that was damaged outside the app must still be viewable; `verify` reports it."""
    try:
        value = json.loads(raw)
    except (TypeError, ValueError, RecursionError):
        return []
    return value if isinstance(value, list) else []


def to_memory(record: Any) -> dict[str, Any]:
    values = {key: record[key] for key in COLUMNS.split(", ")}
    values["released"] = bool(values["released"])
    values["sources"] = [s for s in from_json(values["sources"]) if isinstance(s, dict)]
    values["links"] = [link for link in from_json(values["links"]) if isinstance(link, str)]
    return values


def statements(record: Any) -> list[str]:
    """Every date on which this memory was said. Takes a database record or the fields of a Memory."""
    sources = record["sources"]
    sources = from_json(sources) if isinstance(sources, str) else sources
    times = [s.get("timestamp") for s in sources if isinstance(s, dict)]
    return [t for t in times if isinstance(t, str)] or [record["timestamp"]]
