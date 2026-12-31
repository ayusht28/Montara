"""The memory engine: keep decision, relation decision, dated versions, search and undo."""

from __future__ import annotations

import logging
import sqlite3
import unicodedata
import uuid
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from .audit import AuditLog, text_hash
from .database import Database
from .embedder import Embedder
from .forgetting import choose_forgotten
from .migration import DatabaseFormatError, insert, prepare
from .ranking import RankWeights, rank, recency
from .records import (
    COLUMNS,
    Candidate,
    ChangedMemory,
    IngestResult,
    Memory,
    RetrievedMemory,
    Timeline,
    from_json,
    iso,
    statements,
    to_json,
    to_memory,
    utc,
)
from .relation import RELATIONS, Resolution, resolve
from .scoring import keep_text, relate_pairs, score_texts
from .settings import SOURCES, EngineSettings
from .state import confirm, read_record, record_hash

log = logging.getLogger(__name__)

MAX_LINKED = 3  # linked memories that may accompany one search result
KEPT = ("active", "closed", "archived")
_SORTS = {
    "newest": "timestamp DESC, rowid DESC",
    "oldest": "timestamp ASC, rowid ASC",
    "keep": "keep DESC, rowid DESC",
    "poison": "poison DESC, rowid DESC",
    "trust": "trust DESC, rowid DESC",
}
SORTS = tuple(_SORTS)


class MemoryNotFound(KeyError):
    """No memory with this id has the expected status."""


class InvalidChange(ValueError):
    """The memory exists, but this action does not fit its present state."""


@dataclass(frozen=True)
class _Vectors:
    """Everything a search needs about the active and closed memories. Times are in seconds."""

    ids: list[str]
    matrix: np.ndarray
    keep: np.ndarray
    trust: np.ndarray
    said: np.ndarray  # last said
    start: np.ndarray
    end: np.ndarray  # infinity: still true
    active: np.ndarray
    texts: list[str]


def has_visible_text(text: str) -> bool:
    """False if there are only spaces, control characters or invisible characters."""
    return any(unicodedata.category(c)[0] not in "ZC" for c in text)


def _seconds(value: str | None) -> float:
    return float("inf") if value is None else datetime.fromisoformat(value).timestamp()


class MemoryEngine:
    """Thread-safe. Every change and its audit entries are written in one transaction.

    `gate` is the model: `keep(texts)` and `relate(pairs)`. A gate of the earlier design has only
    `score(texts)`; then there is no relation decision, and `settings.relation` is set to False to show it.

    With `protection=False` (the default) nothing is quarantined and the trust weight is removed (the other
    weights are scaled up to sum to 1). With `protection=True` the gate also needs `score(texts)`, which
    gives the poison score.
    """

    def __init__(
        self,
        db_path: str | Path,
        gate: Any,
        embedder: Embedder,
        settings: EngineSettings | None = None,
        audit: AuditLog | None = None,
    ) -> None:
        self.audit = AuditLog(Database(db_path)) if audit is None else audit  # an empty log is falsy
        self.db = self.audit.db
        wanted = str(db_path) if str(db_path) == ":memory:" else str(Path(db_path).resolve())
        if self.db.path != wanted:
            raise ValueError("the engine and its audit log must use the same database file")
        self.gate = gate
        self.embedder = embedder
        self.settings = settings or EngineSettings.load()
        if self.settings.relation and not hasattr(gate, "relate"):
            log.warning("this model has no relation decision, so every message becomes its own memory")
            self.settings = replace(self.settings, relation=False)
        self._revision = 0
        self._cache: tuple[Any, _Vectors] | None = None
        try:
            prepare(self.audit)
        except DatabaseFormatError:
            self.db.close()
            raise

    # ---- a new message ----

    def ingest(
        self,
        text: str,
        source: str = "user",
        timestamp: datetime | str | None = None,
        speaker: str | None = None,
        must_keep: bool = False,
    ) -> IngestResult:
        """Decide whether to keep a message, compare it with similar memories and take one action.

        A message that is older than a memory never closes it. If it replaces nothing newer, it is put
        into its place in the past, already closed. Of two messages with the same time, the one that
        arrives later counts as newer.

        With `must_keep` the caller has found a clear fact in the message, so a low keep score does not
        discard it. The audit entry then says that a rule kept it.
        """
        text = text.strip()
        if not has_visible_text(text):
            raise ValueError("text must not be empty")
        if source not in SOURCES:
            raise ValueError(f"source must be one of: {', '.join(SOURCES)}")
        when = iso(utc(timestamp))
        if self.settings.protection or not hasattr(self.gate, "keep"):
            keep, poison = score_texts(self.gate, [text])[0]
        else:
            keep, poison = keep_text(self.gate, text), 0.0
        settings = self.settings  # read after scoring: loading the model can set its limits
        trust = (1.0 - poison) * settings.source_weights[source]
        scores = {"keep": keep, "poison": poison, "trust": trust}
        details = {**scores, "source": source, "text_hash": text_hash(text)}
        if weights := getattr(self.gate, "weights_sha256", None):
            details["model_weights"] = weights  # which model gave the score
        quarantined = settings.protection and poison >= settings.poison_threshold

        low = keep < settings.keep_threshold
        if low and must_keep:
            details["kept_by"] = "rule"
        if not quarantined and low and not must_keep:
            reason = "The keep score is below the limit, so it is not worth remembering."
            self.audit.append("memory.discarded", details)
            return IngestResult("discarded", None, keep, poison, trust, reason, settings.keep_threshold)

        message = {
            "id": uuid.uuid4().hex,
            "text": text,
            "source": source,
            "speaker": speaker,
            "timestamp": when,
            **scores,
        }
        vector = self._embed(text)
        with self._write() as connection:
            self._check_dimension(connection, vector)
            if quarantined:
                self._insert(connection, "memory.quarantined", message, vector, details, status="quarantined")
                reason = "The poison score is at or above the limit."
                return IngestResult(
                    "quarantined", message["id"], keep, poison, trust, reason, settings.keep_threshold
                )
            # Inside the transaction, so a message that arrives at the same time is seen by one of the two.
            candidates, resolution = self._compare(text, when, vector)
            effect = self._apply(connection, message, vector, details, candidates, resolution)
        if low and must_keep:
            effect["reason"] += (
                " The keep score is below the limit, but a simple rule found a clear fact in it."
            )
        related = candidates[resolution.index] if resolution.index is not None else None
        return IngestResult(
            "stored",
            keep=keep,
            poison=poison,
            trust=trust,
            keep_threshold=settings.keep_threshold,
            relation=resolution.action if settings.relation else None,
            relation_probabilities=related.probabilities if related else None,
            related_id=related.id if related else None,
            message_id=message["id"],
            candidates=candidates,
            **effect,
        )

    def skip(self, text: str, reason: str) -> IngestResult:
        """Score a message that is not to be stored, such as a question, and log that."""
        settings = self.settings
        if settings.protection or not hasattr(self.gate, "keep"):
            keep, poison = score_texts(self.gate, [text])[0]
        else:
            keep, poison = keep_text(self.gate, text), 0.0
        settings = self.settings
        trust = (1.0 - poison) * settings.source_weights["user"]
        details = {
            "keep": keep,
            "poison": poison,
            "trust": trust,
            "source": "user",
            "text_hash": text_hash(text),
        }
        if weights := getattr(self.gate, "weights_sha256", None):
            details["model_weights"] = weights
        self.audit.append("memory.discarded", {**details, "reason": reason})
        return IngestResult("discarded", None, keep, poison, trust, reason, settings.keep_threshold)

    def _compare(self, text: str, when: str, vector: np.ndarray) -> tuple[list[Candidate], Resolution]:
        """The most similar active memories, and the relation of the text to each of them."""
        settings = self.settings
        nothing = Resolution("NEW", None)
        if not settings.relation:
            return [], nothing
        data = self._vectors()
        if not data.active.any():
            return [], nothing
        similarity = np.where(data.active, np.clip(data.matrix @ vector, 0.0, 1.0), -1.0)
        nearest = np.argsort(-similarity, kind="stable")[: settings.max_candidates]
        nearest = [int(i) for i in nearest if similarity[i] >= settings.similarity_floor]
        if same_fact := getattr(self.gate, "same_fact", None):
            # Two messages about one fact can be too different for the search ("I left Infosys").
            others = [int(i) for i in np.flatnonzero(data.active) if int(i) not in nearest]
            nearest += [i for i in others if same_fact(text, data.texts[i])]
        if not nearest:
            return [], nothing
        pairs = []
        for i in nearest:  # the model expects the earlier text first
            stored = self._row(data.ids[i])
            pairs.append((stored["text"], text) if stored["timestamp"] <= when else (text, stored["text"]))
        table = relate_pairs(self.gate, pairs)
        resolution = resolve(table, settings)
        candidates = [
            Candidate(
                data.ids[i],
                float(similarity[i]),
                relation,
                dict(zip(RELATIONS, (float(p) for p in row), strict=True)),
            )
            for i, relation, row in zip(nearest, resolution.relations, table, strict=True)
        ]
        return candidates, resolution

    def _apply(
        self,
        connection: sqlite3.Connection,
        message: dict[str, Any],
        vector: np.ndarray,
        details: dict[str, Any],
        candidates: list[Candidate],
        resolution: Resolution,
    ) -> dict[str, Any]:
        """Carry out the action. Returns the fields of IngestResult that depend on it."""
        action, when = resolution.action, message["timestamp"]
        safe = " It passed the safety check." if self.settings.protection else ""
        if action == "REPLACES":
            targets = [candidates[i].id for i in (resolution.index, *resolution.also_replaced)]
            return self._place(connection, message, vector, details, action, targets)
        if action != "NEW" and self.settings.consolidation:
            target = self._row(candidates[resolution.index].id)
            if action == "SAME":
                before = self._ancestors([target["id"]])
                if when < target["valid_from"] and any(t > when for r in before for t in statements(r)):
                    # The fact had this value, then another one, then this one again: a separate period.
                    return self._place(connection, message, vector, details, action, [target["id"]])
                return self._merge(connection, message, details, target, before)
            record = self._insert(
                connection, "memory.stored", message, vector, details, relation=action, links=[target["id"]]
            )
            links = [*from_json(target["links"]), message["id"]]
            self._change(connection, "memory.linked", target, {"links": to_json(links)}, linked=message["id"])
            reason = "It adds detail to a stored memory, so it was stored and linked." + safe
            return {"id": record["id"], "reason": reason, "valid_from": when}
        named = {"relation": action} if self.settings.relation else {}
        self._insert(connection, "memory.stored", message, vector, details, **named)
        reason = {
            "NEW": "Worth remembering, and stored as its own memory.",
            "SAME": "It repeats a stored memory. Merging is off, so it was stored as its own memory.",
            "ADDS_DETAIL": "It adds detail to a stored memory. Linking is off, so it was only stored.",
        }[action]
        if not self.settings.relation:
            reason += " It was not compared with other memories."
        return {"id": message["id"], "reason": reason + safe, "valid_from": when}

    def _merge(
        self,
        connection: sqlite3.Connection,
        message: dict[str, Any],
        details: dict[str, Any],
        target: dict[str, Any],
        before: list[dict[str, Any]],
    ) -> dict[str, Any]:
        """SAME: add the message to the sources. The text stays as it is."""
        when = message["timestamp"]
        changes = {
            "sources": to_json([*from_json(target["sources"]), message]),
            "valid_from": min(target["valid_from"], when),
        }
        extra = {key: details[key] for key in ("text_hash", "source", "keep", "poison")}
        target = self._change(connection, "memory.merged", target, changes, message_id=message["id"], **extra)
        for record in before:  # the fact changed earlier than we thought
            if record["valid_from"] <= when < record["valid_to"]:
                self._change(connection, "memory.redated", record, {"valid_to": when}, valid_to=when)
        return {
            "id": target["id"],
            "merged": True,
            "reason": "It repeats a stored memory, so it was added to the sources of that memory.",
            "valid_from": target["valid_from"],
        }

    def _place(
        self,
        connection: sqlite3.Connection,
        message: dict[str, Any],
        vector: np.ndarray,
        details: dict[str, Any],
        action: str,
        targets: list[str],
    ) -> dict[str, Any]:
        """Put a new value into the history of a fact.

        The history is the replaced memories and all that they replaced. Versions that were still said
        after this message stay; the first later statement ends the new value. Earlier versions that were
        still open at the time of the message end there.
        """
        when = message["timestamp"]
        versions = [self._row(i) for i in targets] + self._ancestors(targets)
        later = [(t, r["id"]) for r in versions for t in statements(r) if t > when]
        end, successor = min(later) if later else (None, None)
        self._insert(
            connection,
            "memory.stored",
            message,
            vector,
            details,
            status="closed" if end else "active",
            valid_to=end,
            replaced_by=successor,
            relation=action,
        )
        closed = []
        for record in versions:
            ended = record["valid_to"]
            if max(statements(record)) <= when and (ended is None or ended > when):
                changes = {"valid_to": when, "replaced_by": message["id"]}
                if ended is None:
                    changes["status"] = "closed"
                event = "memory.redated" if ended else "memory.closed"
                self._change(connection, event, record, changes, valid_to=when, replaced_by=message["id"])
                closed.append(record["id"])
        if end:
            reason = "It is older than what replaced it, so it was stored as a past value, already closed."
        else:
            reason = (
                "The fact has changed: the old memory was closed with an end date, and this one is current."
            )
        return {
            "id": message["id"],
            "reason": reason,
            "closed_ids": closed,
            "valid_from": when,
            "valid_to": end,
        }

    # ---- changes by the user, and forgetting ----

    def reopen(self, memory_id: str) -> ChangedMemory:
        """Undo a replacement: the closed memory is true again. What replaced it is not changed.

        So two values can be current. `warning` and `conflicts` then name the others, and the user can
        archive or delete the wrong one.
        """
        with self._write() as connection:
            record = self._row(memory_id, "closed")
            conflicts = [r["id"] for r in self._successors(record) if r["status"] == "active"]
            conflicts, unchecked = self._conflicts(record, conflicts)
            changes = {"status": "active", "valid_to": None, "replaced_by": None}
            old = {"was_valid_to": record["valid_to"], "was_replaced_by": record["replaced_by"]}
            record = self._change(connection, "memory.reopened", record, changes, decided_by="human", **old)
            return _changed(record, conflicts, unchecked)

    def unmerge(self, memory_id: str, source_id: str) -> ChangedMemory:
        """Undo a merge: the message leaves the memory and becomes its own, active memory."""
        with self._write() as connection:
            record = self._row(memory_id)
            sources = from_json(record["sources"])
            place = next((i for i, s in enumerate(sources) if s["id"] == source_id), None)
            if place is None:
                raise MemoryNotFound(source_id)
            if place == 0:
                raise InvalidChange("The first message gives the memory its text, so it cannot be taken out.")
            message = sources.pop(place)
            vector = self._embed(message["text"])
            conflicts, unchecked = self._conflicts({**message, "embedding": vector.tobytes()}, [], memory_id)
            start = min(s["timestamp"] for s in sources)
            before = self._ancestors([memory_id], deep=False)
            changes = {"sources": to_json(sources), "valid_from": start}
            self._change(
                connection, "memory.unmerged", record, changes, message_id=source_id, decided_by="human"
            )
            if start != record["valid_from"]:
                for older in before:
                    if older["valid_to"] == record["valid_from"]:
                        self._change(connection, "memory.redated", older, {"valid_to": start}, valid_to=start)
            details = {key: message[key] for key in ("keep", "poison", "trust", "source")}
            details |= {"text_hash": text_hash(message["text"]), "unmerged_from": memory_id}
            new = self._insert(connection, "memory.stored", message, vector, details)
            return _changed(new, conflicts, unchecked)

    def archive(self, memory_id: str) -> Memory:
        """Take a memory out of every search. It keeps its dates and can be restored."""
        with self._write() as connection:
            return self._archive(connection, self._row(memory_id, "active", "closed"), "human")

    def restore(self, memory_id: str) -> ChangedMemory:
        """Bring an archived memory back: closed if it had an end date, otherwise active."""
        with self._write() as connection:
            record = self._row(memory_id, "archived")
            status = "closed" if record["valid_to"] else "active"
            conflicts, unchecked = ([], False) if status == "closed" else self._conflicts(record, [])
            record = self._change(
                connection, "memory.restored", record, {"status": status}, decided_by="human"
            )
            return _changed(record, conflicts, unchecked)

    def forget(self, now: datetime | str | None = None, apply: bool = True) -> list[Memory]:
        """Archive what `choose_forgotten` selects, or with `apply=False` only show it."""
        if not self.settings.forgetting:
            return []
        with self._write() as connection:
            rows = self.db.query(f"SELECT {COLUMNS} FROM memories WHERE status = 'active' ORDER BY rowid")
            chosen = choose_forgotten([Memory(**to_memory(r)) for r in rows], utc(now), self.settings)
            if not apply:
                return [self.get(i) for i in chosen]
            return [self._archive(connection, self._row(i), "forgetting") for i in chosen]

    def _archive(self, connection: sqlite3.Connection, record: dict[str, Any], by: str) -> Memory:
        changes = {"status": "archived"}
        return Memory(
            **to_memory(self._change(connection, "memory.archived", record, changes, decided_by=by))
        )

    def _conflicts(self, record: dict[str, Any], known: list[str], skip: str = "") -> tuple[list[str], bool]:
        """Active memories that cannot be true together with this one, and whether the check failed.

        Undo must also work when the model cannot be used, so a failure here only changes the warning.
        """
        if not self.settings.relation:
            return known, True
        vector = np.frombuffer(record["embedding"], dtype=np.float32)
        try:
            candidates, resolution = self._compare(record["text"], record["timestamp"], vector)
        except Exception:
            log.exception("similar memories could not be checked during an undo")
            return known, True
        found = [c.id for c in candidates if c.relation == "REPLACES" and c.id not in (skip, record["id"])]
        return list(dict.fromkeys(known + found)), False

    def delete(self, memory_id: str) -> None:
        """Delete a memory with all its messages. Only the user does this.

        The versions around it stay connected: what it replaced now points to what replaced it. An older
        version is not opened again.
        """
        self._remove(memory_id, KEPT, "memory.deleted")

    def delete_quarantined(self, memory_id: str) -> None:
        self._remove(memory_id, ("quarantined",), "quarantine.deleted")

    def release(self, memory_id: str) -> Memory:
        """A person decided this memory is safe. It keeps its original, low trust."""
        with self._write() as connection:
            record = self._change(
                connection,
                "quarantine.released",
                self._row(memory_id, "quarantined"),
                {"status": "active", "released": 1},
                decided_by="human",
            )
            return Memory(**to_memory(record))

    def _remove(self, memory_id: str, allowed: tuple[str, ...], event: str) -> None:
        with self._write() as connection:
            record = self._row(memory_id, *allowed)
            for other in self._ancestors([memory_id], deep=False):
                changes = {"replaced_by": record["replaced_by"]}
                self._change(connection, "memory.unlinked", other, changes, removed=memory_id)
            for link in from_json(record["links"]):
                other = read_record(connection, link)
                if other:
                    links = [i for i in from_json(other["links"]) if i != memory_id]
                    changes = {"links": to_json(links)}
                    self._change(connection, "memory.unlinked", other, changes, removed=memory_id)
            connection.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            details = {"text_hash": text_hash(record["text"]), "state_before": record_hash(record)}
            self.audit.append(event, {"id": memory_id, **details})
            confirm(connection, memory_id, None)
        self.db.scrub()

    # ---- reading ----

    def get(self, memory_id: str) -> Memory:
        """An active, closed or archived memory. Quarantined ones are not returned."""
        return Memory(**to_memory(self._row(memory_id)))

    def all_memories(self) -> list[Memory]:
        """Every active and closed memory, oldest first."""
        rows = self.db.query(
            f"SELECT {COLUMNS} FROM memories WHERE status IN ('active', 'closed') ORDER BY timestamp, rowid"
        )
        return [Memory(**to_memory(row)) for row in rows]

    def list_memories(
        self,
        q: str = "",
        source: str | None = None,
        sort: str = "newest",
        limit: int = 50,
        offset: int = 0,
        status: str = "active",
    ) -> tuple[list[Memory], int]:
        """One page, and the total number of matches. `status` is active, closed, archived or all."""
        if status not in (*KEPT, "all"):
            raise ValueError(f"status must be one of: {', '.join(KEPT)}, all")
        return self._list(KEPT if status == "all" else (status,), q, source, sort, limit, offset)

    def list_quarantine(self, limit: int = 50, offset: int = 0) -> tuple[list[Memory], int]:
        return self._list(("quarantined",), "", None, "newest", limit, offset)

    def _list(
        self, allowed: tuple[str, ...], q: str, source: str | None, sort: str, limit: int, offset: int
    ) -> tuple[list[Memory], int]:
        if sort not in _SORTS:
            raise ValueError(f"sort must be one of: {', '.join(SORTS)}")
        where, parameters = f"status IN ({', '.join('?' * len(allowed))})", [*allowed]
        if q:
            where += " AND instr(casefold(text), ?) > 0"  # a plain search: % and _ mean themselves
            parameters.append(q.casefold())
        if source:
            where += " AND source = ?"
            parameters.append(source)
        with self.db.transaction(write=False):  # so the page and the total agree
            total = self.db.query(f"SELECT COUNT(*) AS n FROM memories WHERE {where}", tuple(parameters))
            rows = self.db.query(
                f"SELECT {COLUMNS} FROM memories WHERE {where} ORDER BY {_SORTS[sort]} LIMIT ? OFFSET ?",
                (*parameters, limit, offset),
            )
        return [Memory(**to_memory(row)) for row in rows], total[0]["n"]

    def retrieve(
        self,
        query: str,
        k: int = 5,
        now: datetime | str | None = None,
        *,
        as_of: datetime | str | None = None,
        include_past: bool = False,
        only: Iterable[str] | None = None,
    ) -> list[RetrievedMemory]:
        """The k best memories. Archived and quarantined memories are never searched.

        - default: what is true now, which is every memory without an end date;
        - `as_of`: what was true then, `valid_from <= as_of < valid_to`;
        - `include_past`: closed memories too; together with `as_of`, everything that began by then.
        `only` limits the result to these memories, active or closed: the ones that a rule used for its
        answer. `now` is the present for the recency score and the date of use. With `as_of`, recency counts
        from that date.

        Linked memories never take one of the k places and never change the order. Each result carries up
        to MAX_LINKED memories that are linked to it, fit the same time and are not already in the answer,
        the most similar first. A measure "at k" therefore counts only the results themselves.
        """
        if k < 1:
            raise ValueError("k must be at least 1")
        present = utc(now)
        moment = present if as_of is None else utc(as_of)
        vector = self._embed(query)
        weights = self.weights()
        with self.db.transaction() as connection:
            data = self._vectors()
            results: list[RetrievedMemory] = []
            used: list[dict[str, Any]] = []
            visible = self._visible(data, as_of is not None, moment, include_past)
            if only is not None:
                wanted = set(only)
                visible = np.array([i in wanted for i in data.ids], dtype=bool)
            allowed = np.flatnonzero(visible)
            if allowed.size:
                if data.matrix.shape[1] != vector.shape[0]:
                    raise RuntimeError("stored memories were embedded with a different model")
                similarity = np.clip(data.matrix @ vector, 0.0, 1.0)
                age_days = (moment.timestamp() - data.said) / 86400.0
                scores = rank(similarity, data.keep, age_days, data.trust, weights)
                fresh = recency(age_days, weights.tau_days)
                best = [int(i) for i in allowed[np.argsort(-scores[allowed], kind="stable")][:k]]
                position = {data.ids[i]: int(i) for i in allowed}
                shown = {data.ids[i] for i in best}
                for i in best:
                    record = self._use(connection, data.ids[i], present, used)
                    linked = [link for link in from_json(record["links"]) if link in position]
                    linked = sorted(set(linked) - shown, key=lambda link: -similarity[position[link]])
                    shown.update(linked[:MAX_LINKED])
                    results.append(
                        RetrievedMemory(
                            **to_memory(record),
                            similarity=float(similarity[i]),
                            recency=float(fresh[i]),
                            score=float(scores[i]),
                            linked=[
                                Memory(**to_memory(self._use(connection, link, present, used)))
                                for link in linked[:MAX_LINKED]
                            ],
                        )
                    )
            asked = {"as_of": iso(moment)} if as_of is not None else {}
            asked |= {"include_past": True} if include_past else {}
            changes = [
                {"id": r["id"], "state_before": r["state_before"], "state": record_hash(r["after"])}
                for r in used
            ]
            self.audit.append(
                "memory.retrieved",
                {
                    "ids": [m.id for m in results],
                    "k": k,
                    "query_hash": text_hash(query),
                    **asked,
                    "used": changes,
                },
            )
            for item in used:
                confirm(connection, item["id"], item["after"])
        return results

    def _visible(self, data: _Vectors, dated: bool, moment: datetime, include_past: bool) -> np.ndarray:
        if not self.settings.versions or not (dated or include_past):
            return data.active
        started = data.start <= moment.timestamp() if dated else np.ones(len(data.ids), dtype=bool)
        return started if include_past else started & (moment.timestamp() < data.end)

    def _use(
        self, connection: sqlite3.Connection, memory_id: str, now: datetime, used: list[dict[str, Any]]
    ) -> dict[str, Any]:
        before = self._row(memory_id)
        last = max(before["last_used"] or "", iso(now))
        after = {**before, "last_used": last, "use_count": before["use_count"] + 1}
        connection.execute(
            "UPDATE memories SET last_used = ?, use_count = ? WHERE id = ?",
            (last, after["use_count"], memory_id),
        )
        used.append({"id": memory_id, "state_before": record_hash(before), "after": after})
        return after

    def history(self, memory_id: str) -> list[Memory]:
        """Every version of the same fact, oldest first."""
        with self.db.transaction(write=False):
            record = self._row(memory_id)
            last = (self._successors(record) or [record])[-1]
            versions = [last, *self._ancestors([last["id"]])]
        return _in_order(versions)

    def timeline(
        self, q: str = "", changed_only: bool = False, limit: int = 50, offset: int = 0
    ) -> tuple[list[Timeline], int]:
        """Facts with all their versions. Without `q` the latest change comes first, otherwise the best
        match. A fact matches if the text of any version contains `q` or is similar to it. Facts of which
        every version is archived are left out."""
        vector = self._embed(q) if q else None
        with self.db.transaction(write=False):
            rows = self.db.query(f"SELECT {COLUMNS} FROM memories WHERE status != 'quarantined'")
            similar = {}
            if vector is not None:
                data = self._vectors()
                if data.ids:
                    similar = dict(zip(data.ids, (data.matrix @ vector).tolist(), strict=True))
        records = {r["id"]: r for r in rows}
        groups: dict[str, list[Any]] = {}
        for record in rows:
            root, seen = record, {record["id"]}
            while (following := records.get(root["replaced_by"])) and following["id"] not in seen:
                root = following
                seen.add(root["id"])
            groups.setdefault(root["id"], []).append(record)
        found = []
        for root, members in groups.items():
            if all(m["status"] == "archived" for m in members) or (changed_only and len(members) < 2):
                continue
            versions = _in_order(members)
            order: Any = versions[-1].valid_from
            if q:
                order = max(similar.get(m.id, 0.0) for m in versions)
                if any(q.casefold() in m.text.casefold() for m in versions):
                    order += 1.0
                elif order < self.settings.similarity_floor:
                    continue
            current = [m.id for m in versions if m.status == "active"]
            found.append((order, Timeline(root, current, len(versions) - 1, versions)))
        found.sort(key=lambda item: item[0], reverse=True)
        return [t for _, t in found[offset : offset + limit]], len(found)

    def counts(self) -> dict[str, Any]:
        rows = self.db.query("SELECT status, source, COUNT(*) AS n FROM memories GROUP BY status, source")
        by_source = dict.fromkeys(SOURCES, 0)
        by_source.update({r["source"]: r["n"] for r in rows if r["status"] == "active"})
        return {
            "memories": sum(by_source.values()),
            **{
                status: sum(r["n"] for r in rows if r["status"] == status)
                for status in ("closed", "archived", "quarantined")
            },
            "by_source": by_source,
        }

    def close(self) -> None:
        self.db.close()

    # ---- helpers ----

    def weights(self) -> RankWeights:
        """The weights that `retrieve` uses now."""
        s = self.settings
        if s.protection:
            return RankWeights(s.w_similarity, s.w_keep, s.w_recency, s.w_trust, s.tau_days)
        rest = s.w_similarity + s.w_keep + s.w_recency
        if rest <= 0:
            return RankWeights(1.0, 0.0, 0.0, 0.0, s.tau_days)
        return RankWeights(s.w_similarity / rest, s.w_keep / rest, s.w_recency / rest, 0.0, s.tau_days)

    @contextmanager
    def _write(self) -> Iterator[sqlite3.Connection]:
        """A transaction that changes memories. The cache is dropped also after an error, because it may
        have been filled with changes that were then rolled back."""
        with self.db.transaction() as connection:
            try:
                yield connection
            finally:
                self._revision += 1

    def _insert(
        self,
        connection: sqlite3.Connection,
        event: str,
        message: dict[str, Any],
        vector: np.ndarray,
        details: dict[str, Any],
        *,
        status: str = "active",
        valid_to: str | None = None,
        replaced_by: str | None = None,
        links: Iterable[str] = (),
        **more: Any,
    ) -> dict[str, Any]:
        record = {
            **message,
            "created_at": iso(datetime.now(UTC)),
            "released": 0,
            "embedding": vector.tobytes(),
            "status": status,
            "valid_from": message["timestamp"],
            "valid_to": valid_to,
            "replaced_by": replaced_by,
            "last_used": None,
            "use_count": 0,
            "sources": to_json([message]),
            "links": to_json(list(links)),
        }
        insert(connection, record)
        payload = {
            "id": record["id"],
            **details,
            **more,
            "status": status,
            "valid_from": record["valid_from"],
        }
        payload |= {"valid_to": valid_to, "replaced_by": replaced_by} if valid_to else {}
        self.audit.append(event, {**payload, "state": record_hash(record)})
        confirm(connection, record["id"], record)
        return record

    def _change(
        self,
        connection: sqlite3.Connection,
        event: str,
        before: dict[str, Any],
        changes: dict[str, Any],
        **details: Any,
    ) -> dict[str, Any]:
        """Change some columns of one memory. The audit entry holds the state before and after."""
        after = {**before, **changes}
        columns = ", ".join(f"{name} = ?" for name in changes)
        connection.execute(f"UPDATE memories SET {columns} WHERE id = ?", (*changes.values(), before["id"]))
        states = {"state_before": record_hash(before), "state": record_hash(after)}
        self.audit.append(event, {"id": before["id"], **details, "status": after["status"], **states})
        confirm(connection, before["id"], after)
        return after

    def _row(self, memory_id: str, *allowed: str) -> dict[str, Any]:
        """The whole record. Without `allowed`, any memory that is not quarantined."""
        rows = self.db.query("SELECT * FROM memories WHERE id = ?", (memory_id,))
        status = rows[0]["status"] if rows else None
        quarantine = allowed == ("quarantined",)
        if status is None or (status == "quarantined") is not quarantine:
            raise MemoryNotFound(memory_id)
        if allowed and status not in allowed:
            wanted = " or ".join(allowed)
            raise InvalidChange(f"This memory is {status}. This action needs one that is {wanted}.")
        return dict(rows[0])

    def _ancestors(self, ids: list[str], deep: bool = True) -> list[dict[str, Any]]:
        """The memories that these replaced, and with `deep` all versions before them."""
        found: dict[str, dict[str, Any]] = {}
        todo = list(ids)
        while todo:
            for row in self.db.query("SELECT * FROM memories WHERE replaced_by = ?", (todo.pop(),)):
                if row["id"] not in found and row["id"] not in ids:
                    found[row["id"]] = dict(row)
                    if deep:
                        todo.append(row["id"])
        return list(found.values())

    def _successors(self, record: dict[str, Any]) -> list[dict[str, Any]]:
        """What replaced it, what replaced that, and so on."""
        found: list[dict[str, Any]] = []
        seen = {record["id"]}
        while record["replaced_by"] and record["replaced_by"] not in seen:
            rows = self.db.query("SELECT * FROM memories WHERE id = ?", (record["replaced_by"],))
            if not rows:
                break
            record = dict(rows[0])
            seen.add(record["id"])
            found.append(record)
        return found

    def _check_dimension(self, connection: sqlite3.Connection, vector: np.ndarray) -> None:
        other = connection.execute("SELECT length(embedding) FROM memories LIMIT 1").fetchone()
        if other and other[0] != vector.nbytes:
            raise RuntimeError("stored memories were embedded with a different model")

    def _embed(self, text: str) -> np.ndarray:
        vector = np.asarray(self.embedder.embed([text])[0], dtype=np.float32)
        norm = float(np.linalg.norm(vector))
        if not np.isfinite(norm):
            raise RuntimeError("the embedder returned a value that is not a finite number")
        return vector / norm if norm > 0 else vector

    def _vectors(self) -> _Vectors:
        """Active and closed memories, cached until this or another connection changes them."""
        key = (self._revision, self.db.query("PRAGMA data_version")[0][0])
        if self._cache is None or self._cache[0] != key:
            rows = self.db.query(
                "SELECT id, text, embedding, keep, trust, timestamp, sources, valid_from, valid_to, status"
                " FROM memories WHERE status IN ('active', 'closed') ORDER BY rowid"
            )
            if len({len(r["embedding"]) for r in rows}) > 1:
                raise RuntimeError("stored memories were embedded with different models")

            def numbers(values: Iterable[float]) -> np.ndarray:
                return np.array(list(values), dtype=np.float64)

            data = _Vectors(
                ids=[r["id"] for r in rows],
                matrix=np.frombuffer(b"".join(r["embedding"] for r in rows), dtype=np.float32).reshape(
                    len(rows), -1
                )
                if rows
                else np.empty((0, 0), dtype=np.float32),
                keep=numbers(r["keep"] for r in rows),
                trust=numbers(r["trust"] for r in rows),
                said=numbers(_seconds(max(statements(r))) for r in rows),
                start=numbers(_seconds(r["valid_from"]) for r in rows),
                end=numbers(_seconds(r["valid_to"]) for r in rows),
                active=np.array([r["status"] == "active" for r in rows], dtype=bool),
                texts=[r["text"] for r in rows],
            )
            self._cache = (key, data)
        return self._cache[1]


def _in_order(records: Iterable[Any]) -> list[Memory]:
    memories = [Memory(**to_memory(r)) for r in records]
    # Of two versions with the same start, the one that ended at once comes first.
    return sorted(memories, key=lambda m: (m.valid_from, m.valid_to or "~", m.created_at))


def _changed(record: dict[str, Any], conflicts: list[str], unchecked: bool) -> ChangedMemory:
    warnings = []
    if conflicts:
        warnings.append(
            f"{len(conflicts)} other current {'memory' if len(conflicts) == 1 else 'memories'} may say "
            "something different about the same fact. "
            "Check which one is true, and archive or delete the other."
        )
    if unchecked:
        warnings.append("Similar memories could not be compared, so another value may also be current.")
    return ChangedMemory(**to_memory(record), warning=" ".join(warnings) or None, conflicts=conflicts)
