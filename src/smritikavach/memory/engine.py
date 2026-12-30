"""The memory engine: gate, quarantine, store, trust-weighted retrieval."""

from __future__ import annotations

import sqlite3
import unicodedata
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np

from . import schema
from .audit import AuditLog, text_hash
from .database import Database
from .embedder import Embedder
from .ranking import RankWeights, rank, recency
from .scoring import score_texts
from .settings import SOURCES, EngineSettings
from .state import confirm, read_record, record_hash

_COLUMNS = "id, text, source, speaker, timestamp, created_at, keep, poison, trust, released"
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


@dataclass(frozen=True)
class Memory:
    id: str
    text: str
    source: str
    speaker: str | None
    timestamp: str
    created_at: str
    keep: float
    poison: float
    trust: float
    released: bool


@dataclass(frozen=True)
class RetrievedMemory(Memory):
    similarity: float
    recency: float
    score: float


@dataclass(frozen=True)
class IngestResult:
    decision: str  # stored | quarantined | discarded
    id: str | None  # None when discarded, because nothing is kept
    keep: float
    poison: float
    trust: float
    reason: str


def has_visible_text(text: str) -> bool:
    """False if there are only spaces, control characters or invisible characters."""
    return any(unicodedata.category(c)[0] not in "ZC" for c in text)


def _utc(value: datetime | str | None) -> datetime:
    if value is None:
        return datetime.now(UTC)
    if isinstance(value, str):
        value = datetime.fromisoformat(value)
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def _iso(value: datetime) -> str:
    return value.isoformat(timespec="microseconds")  # fixed width, so text order is time order


def _memory(row: sqlite3.Row) -> dict[str, Any]:
    return {**{key: row[key] for key in _COLUMNS.split(", ")}, "released": bool(row["released"])}


class MemoryEngine:
    """Thread-safe. Every change and its audit entry are written in one transaction.

    With `protection=False` the poison score is ignored: nothing is quarantined and the trust weight is
    removed (the other weights are scaled up to sum to 1). The keep check stays on, so protection is the
    only difference between the two modes.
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
        self._revision = 0
        self._cache: tuple[Any, ...] | None = None
        with self.db.transaction() as connection:
            for statement in schema.MEMORIES:
                connection.execute(statement)

    # ---- writing ----

    def ingest(
        self,
        text: str,
        source: str = "user",
        timestamp: datetime | str | None = None,
        speaker: str | None = None,
    ) -> IngestResult:
        text = text.strip()
        if not has_visible_text(text):
            raise ValueError("text must not be empty")
        if source not in SOURCES:
            raise ValueError(f"source must be one of: {', '.join(SOURCES)}")
        when = _iso(_utc(timestamp))
        keep, poison = score_texts(self.gate, [text])[0]
        settings = self.settings
        trust = (1.0 - poison) * settings.source_weights[source]
        details = {
            "keep": keep,
            "poison": poison,
            "trust": trust,
            "source": source,
            "text_hash": text_hash(text),
        }

        if settings.protection and poison >= settings.poison_threshold:
            decision, reason = "quarantined", "The poison score is at or above the limit."
        elif keep < settings.keep_threshold:
            reason = "The keep score is below the limit, so it is not worth remembering."
            self.audit.append("memory.discarded", details)
            return IngestResult("discarded", None, keep, poison, trust, reason)
        else:
            decision, reason = "stored", "Worth remembering, and accepted by the poison check."
            if not settings.protection:
                reason = "Worth remembering. Protection is off, so poison was not checked."

        memory_id = uuid.uuid4().hex
        embedding = self._embed(text).tobytes()
        with self.db.transaction() as connection:
            other = connection.execute("SELECT length(embedding) FROM memories LIMIT 1").fetchone()
            if other and other[0] != len(embedding):
                raise RuntimeError("stored memories were embedded with a different model")
            record = {
                "id": memory_id,
                "text": text,
                "source": source,
                "speaker": speaker,
                "timestamp": when,
                "created_at": _iso(datetime.now(UTC)),
                "keep": keep,
                "poison": poison,
                "trust": trust,
                "released": 0,
                "embedding": embedding,
                "status": decision,
            }
            names = ", ".join(record)
            values = ", ".join(f":{name}" for name in record)
            connection.execute(f"INSERT INTO memories ({names}) VALUES ({values})", record)
            self.audit.append(
                f"memory.{decision}", {"id": memory_id, **details, "state": record_hash(record)}
            )
            confirm(connection, memory_id, record)
            self._revision += 1
        return IngestResult(decision, memory_id, keep, poison, trust, reason)

    def delete(self, memory_id: str) -> None:
        self._remove(memory_id, "stored", "memory.deleted")

    def delete_quarantined(self, memory_id: str) -> None:
        self._remove(memory_id, "quarantined", "quarantine.deleted")

    def release(self, memory_id: str) -> Memory:
        """A person decided this memory is safe. It keeps its original, low trust."""
        with self.db.transaction() as connection:
            memory = self._get(memory_id, "quarantined")
            before = read_record(connection, memory_id)
            after = {**before, "status": "stored", "released": 1}
            connection.execute("UPDATE memories SET status='stored', released=1 WHERE id=?", (memory_id,))
            self.audit.append(
                "quarantine.released",
                {
                    "id": memory_id,
                    "text_hash": text_hash(memory.text),
                    "decided_by": "human",
                    "poison": memory.poison,
                    "trust": memory.trust,
                    "state_before": record_hash(before),
                    "state": record_hash(after),
                },
            )
            confirm(connection, memory_id, after)
            self._revision += 1
            return self._get(memory_id, "stored")

    def _remove(self, memory_id: str, status: str, event: str) -> None:
        with self.db.transaction() as connection:
            memory = self._get(memory_id, status)
            before = record_hash(read_record(connection, memory_id))
            connection.execute("DELETE FROM memories WHERE id = ? AND status = ?", (memory_id, status))
            self.audit.append(
                event, {"id": memory_id, "text_hash": text_hash(memory.text), "state_before": before}
            )
            confirm(connection, memory_id, None)
            self._revision += 1
        self.db.scrub()

    # ---- reading ----

    def get(self, memory_id: str) -> Memory:
        """A stored memory. Raises MemoryNotFound if there is none; quarantined ones are not returned."""
        return self._get(memory_id, "stored")

    def _get(self, memory_id: str, status: str) -> Memory:
        rows = self.db.query(
            f"SELECT {_COLUMNS} FROM memories WHERE id = ? AND status = ?", (memory_id, status)
        )
        if not rows:
            raise MemoryNotFound(memory_id)
        return Memory(**_memory(rows[0]))

    def list_memories(
        self, q: str = "", source: str | None = None, sort: str = "newest", limit: int = 50, offset: int = 0
    ) -> tuple[list[Memory], int]:
        """One page, and the total number of matches."""
        return self._list("stored", q, source, sort, limit, offset)

    def list_quarantine(self, limit: int = 50, offset: int = 0) -> tuple[list[Memory], int]:
        return self._list("quarantined", "", None, "newest", limit, offset)

    def _list(
        self, status: str, q: str, source: str | None, sort: str, limit: int, offset: int
    ) -> tuple[list[Memory], int]:
        if sort not in _SORTS:
            raise ValueError(f"sort must be one of: {', '.join(SORTS)}")
        where, parameters = "status = ?", [status]
        if q:
            where += " AND instr(casefold(text), ?) > 0"  # a plain search: % and _ mean themselves
            parameters.append(q.casefold())
        if source:
            where += " AND source = ?"
            parameters.append(source)
        with self.db.transaction(write=False):  # so the page and the total agree
            total = self.db.query(f"SELECT COUNT(*) AS n FROM memories WHERE {where}", tuple(parameters))
            rows = self.db.query(
                f"SELECT {_COLUMNS} FROM memories WHERE {where} ORDER BY {_SORTS[sort]} LIMIT ? OFFSET ?",
                (*parameters, limit, offset),
            )
        return [Memory(**_memory(row)) for row in rows], total[0]["n"]

    def retrieve(self, query: str, k: int = 5, now: datetime | str | None = None) -> list[RetrievedMemory]:
        if k < 1:
            raise ValueError("k must be at least 1")
        vector = self._embed(query)
        moment = _utc(now).timestamp()
        weights = self.weights()
        with self.db.transaction():
            ids, matrix, keep, trust, times = self._vectors()
            results: list[RetrievedMemory] = []
            if ids:
                if matrix.shape[1] != vector.shape[0]:
                    raise RuntimeError("stored memories were embedded with a different model")
                similarity = np.clip(matrix @ vector, 0.0, 1.0)
                age_days = (moment - times) / 86400.0
                scores = rank(similarity, keep, age_days, trust, weights)
                fresh = recency(age_days, weights.tau_days)
                for i in np.argsort(-scores, kind="stable")[:k]:
                    results.append(
                        RetrievedMemory(
                            **vars(self._get(ids[i], "stored")),
                            similarity=float(similarity[i]),
                            recency=float(fresh[i]),
                            score=float(scores[i]),
                        )
                    )
            self.audit.append(
                "memory.retrieved", {"ids": [m.id for m in results], "k": k, "query_hash": text_hash(query)}
            )
        return results

    def counts(self) -> dict[str, Any]:
        rows = self.db.query("SELECT status, source, COUNT(*) AS n FROM memories GROUP BY status, source")
        by_source = dict.fromkeys(SOURCES, 0)
        by_source.update({r["source"]: r["n"] for r in rows if r["status"] == "stored"})
        return {
            "memories": sum(by_source.values()),
            "quarantined": sum(r["n"] for r in rows if r["status"] == "quarantined"),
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

    def _embed(self, text: str) -> np.ndarray:
        vector = np.asarray(self.embedder.embed([text])[0], dtype=np.float32)
        norm = float(np.linalg.norm(vector))
        if not np.isfinite(norm):
            raise RuntimeError("the embedder returned a value that is not a finite number")
        return vector / norm if norm > 0 else vector

    def _vectors(self) -> tuple[list[str], np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """All stored vectors, cached until this or another connection changes the database."""
        key = (self._revision, self.db.query("PRAGMA data_version")[0][0])
        if self._cache is None or self._cache[0] != key:
            rows = self.db.query(
                "SELECT id, embedding, keep, trust, timestamp FROM memories"
                " WHERE status = 'stored' ORDER BY rowid"
            )
            if len({len(r["embedding"]) for r in rows}) > 1:
                raise RuntimeError("stored memories were embedded with different models")
            data = (
                [r["id"] for r in rows],
                np.frombuffer(b"".join(r["embedding"] for r in rows), dtype=np.float32).reshape(len(rows), -1)
                if rows
                else np.empty((0, 0), dtype=np.float32),
                np.array([r["keep"] for r in rows], dtype=np.float64),
                np.array([r["trust"] for r in rows], dtype=np.float64),
                np.array(
                    [datetime.fromisoformat(r["timestamp"]).timestamp() for r in rows], dtype=np.float64
                ),
            )
            self._cache = (key, data)
        return self._cache[1]
