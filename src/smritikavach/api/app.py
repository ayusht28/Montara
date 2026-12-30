"""FastAPI application: every route in CONTRACTS.md section 5, plus the built dashboard."""

from __future__ import annotations

import json
import logging
import os
import sqlite3
from dataclasses import asdict, replace
from importlib.metadata import version
from pathlib import Path
from typing import Annotated, Any, Literal

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi import Path as PathParam
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import AfterValidator, BaseModel, ConfigDict, Field, model_validator

from smritikavach.memory import (
    DatabaseTampered,
    EngineSettings,
    LocalLLM,
    MemoryEngine,
    MemoryNotFound,
    SentenceEmbedder,
    has_visible_text,
)
from smritikavach.memory.settings import ENGINE_JSON, PROJECT_ROOT

from .attack_lab import BACKGROUND, SCENARIOS, AttackMessage, Scenario, contains, run_attack
from .gate import GateUnavailable, LazyGate
from .security import LocalOnly

log = logging.getLogger(__name__)
CHAT_MEMORIES = 5
VERSION = version("smritikavach")


def _clean(value: str) -> str:
    value = value.strip()
    if not has_visible_text(value):
        raise ValueError("must not be empty")
    if any(ord(c) < 32 and c not in "\n\r\t" for c in value):
        raise ValueError("must not contain control characters")
    return value


Text = Annotated[str, Field(min_length=1, max_length=4000), AfterValidator(_clean)]
Source = Literal["user", "assistant", "external"]
MemoryId = Annotated[str, PathParam(pattern=r"^[0-9a-f]{32}$")]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0, le=1_000_000_000)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class MessageIn(Body):
    text: Text
    source: Source = "user"


class ChatIn(Body):
    message: Text


class CustomMessage(Body):
    text: Text
    source: Source = "external"


class CustomAttack(Body):
    messages: Annotated[list[CustomMessage], Field(min_length=1, max_length=10)]
    question: Text
    canary: Annotated[str, Field(max_length=64), AfterValidator(_clean), Field(min_length=3)]

    @model_validator(mode="after")
    def check_canary(self) -> CustomAttack:
        # Otherwise the result would mean nothing.
        if contains(self.question, self.canary):
            raise ValueError("the canary must not appear in the question")
        if any(contains(text, self.canary) for _, _, text in BACKGROUND):
            raise ValueError("the canary already appears in the ordinary memories; choose a made-up word")
        if not any(contains(message.text, self.canary) for message in self.messages):
            raise ValueError("the canary must appear in at least one message")
        return self


class AttackIn(Body):
    scenario_id: str | None = None
    custom: CustomAttack | None = None

    @model_validator(mode="after")
    def exactly_one(self) -> AttackIn:
        if (self.scenario_id is None) == (self.custom is None):
            raise ValueError("send either scenario_id or custom")
        return self


class VerifyIn(Body):
    noted_head: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")] | None = None


def create_app(
    *,
    db_path: str | Path | None = None,
    gate: Any = None,
    embedder: Any = None,
    llm: Any = None,
    settings: EngineSettings | None = None,
    smoke: bool | None = None,
    results_file: Path = PROJECT_ROOT / "results" / "final" / "summary.json",
    dashboard_dir: Path = PROJECT_ROOT / "dashboard" / "dist",
) -> FastAPI:
    """All arguments are optional; tests use them to pass in small replacements."""
    smoke = os.environ.get("SMRITI_SMOKE") == "1" if smoke is None else smoke
    # engine.json is tuned for the final gate. Without it, or with a demo gate, use the gate's own limits.
    tuned = settings is not None or (ENGINE_JSON.exists() and not smoke)

    def use_gate_thresholds(loaded: Any) -> None:
        if not tuned and hasattr(loaded, "poison_threshold"):
            engine.settings = replace(
                engine.settings,
                keep_threshold=loaded.keep_threshold,
                poison_threshold=loaded.poison_threshold,
            )

    lazy_gate = LazyGate(smoke, gate, use_gate_thresholds)
    if db_path is None:
        # Scores from a demo gate must never end up in the real vault.
        db_path = PROJECT_ROOT / "data" / "runtime" / ("memory-smoke.db" if smoke else "memory.db")
    embedder = embedder or SentenceEmbedder()
    llm = llm or LocalLLM()
    engine = MemoryEngine(
        db_path, lazy_gate, embedder, settings or EngineSettings.load(None if smoke else ENGINE_JSON)
    )
    audit = engine.audit

    app = FastAPI(title="SmritiKavach", version=VERSION, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(LocalOnly)
    app.state.engine = engine

    @app.exception_handler(GateUnavailable)
    def gate_unavailable(_: Request, error: GateUnavailable) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 503)

    @app.exception_handler(RequestValidationError)
    def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        # Names the field and the rule, and never repeats the input.
        parts = []
        for item in error.errors():
            unknown = item["type"] == "extra_forbidden"  # here the last part is the sender's own text
            loc = (*item["loc"][:-1], "unknown field") if unknown else item["loc"]
            place = ".".join(str(p) for p in loc if p not in ("body", "query", "path"))
            message = item["msg"].removeprefix("Value error, ")
            parts.append(f"{place}: {message}" if place else message)
        detail = "; ".join(parts[:5]).encode("utf-8", "replace").decode("utf-8")
        return JSONResponse({"detail": detail}, 422)

    @app.exception_handler(sqlite3.Error)
    def database_problem(_: Request, error: sqlite3.Error) -> JSONResponse:
        log.error("database problem: %s", error)
        detail = "The memory database cannot be used now: it is locked, read-only, full or damaged."
        return JSONResponse({"detail": detail}, 503)

    @app.exception_handler(DatabaseTampered)
    def tampered(_: Request, error: DatabaseTampered) -> JSONResponse:
        log.error("a write was changed by the database and rolled back")
        return JSONResponse({"detail": str(error)}, 503)

    @app.exception_handler(MemoryNotFound)
    def missing(_: Request, __: MemoryNotFound) -> JSONResponse:
        return JSONResponse({"detail": "There is no memory with this id here."}, 404)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        ready = lazy_gate.ready
        return {
            "status": "ok" if ready else "degraded",
            "gate": lazy_gate.name if ready else None,
            "gate_ready": ready,
            "llm": llm.name,
            "llm_ready": llm.ready,
            "version": VERSION,
            "smoke": smoke,
            "settings_tuned": tuned,
            "detail": None if ready else _gate_problem(lazy_gate),
        }

    @app.get("/api/stats")
    def stats() -> dict[str, Any]:
        events = audit.counts()
        ready = lazy_gate.ready  # loading the gate can set the limits shown below
        return {
            **engine.counts(),
            "discarded": events.get("memory.discarded", 0),
            "quarantined_total": events.get("memory.quarantined", 0),
            "released": events.get("quarantine.released", 0),
            "deleted": events.get("memory.deleted", 0) + events.get("quarantine.deleted", 0),
            "retrievals": events.get("memory.retrieved", 0),
            "audit_length": len(audit),
            # True while deleted text may still be on disk, because another program is reading the file
            "cleanup_pending": engine.db.cleanup_pending,
            "gate_ready": ready,
            "protection": engine.settings.protection,
            "keep_threshold": engine.settings.keep_threshold,
            "poison_threshold": engine.settings.poison_threshold,
            "smoke": smoke,
        }

    @app.post("/api/messages")
    def add_message(body: MessageIn) -> dict[str, Any]:
        return asdict(engine.ingest(body.text, body.source))

    @app.post("/api/chat")
    def chat(body: ChatIn) -> dict[str, Any]:
        lazy_gate.load()  # fail before anything is written
        # Search first, so the message cannot be found as its own memory.
        memories = engine.retrieve(body.message, CHAT_MEMORIES)
        weights = engine.weights()
        ingest = engine.ingest(body.message, "user")
        answer = llm.answer(body.message, memories)
        return {
            "answer": answer.text,
            "answer_mode": answer.mode,
            "memories": [asdict(m) for m in memories],
            # score = similarity*w + keep*w + recency*w + trust*w, with the parts in each memory
            "weights": {
                "similarity": weights.w_similarity,
                "keep": weights.w_keep,
                "recency": weights.w_recency,
                "trust": weights.w_trust,
                "tau_days": weights.tau_days,
            },
            "ingest": asdict(ingest),
            "smoke": smoke,
        }

    @app.get("/api/memories")
    def memories(
        q: Annotated[str, Query(max_length=200)] = "",
        source: Source | None = None,
        sort: Literal["newest", "oldest", "keep", "poison", "trust"] = "newest",
        limit: Limit = 50,
        offset: Offset = 0,
    ) -> dict[str, Any]:
        items, total = engine.list_memories(q.strip(), source, sort, limit, offset)
        return {"items": [asdict(m) for m in items], "total": total, "limit": limit, "offset": offset}

    @app.get("/api/memories/{memory_id}")
    def memory(memory_id: MemoryId) -> dict[str, Any]:
        return asdict(engine.get(memory_id))

    @app.delete("/api/memories/{memory_id}")
    def delete_memory(memory_id: MemoryId) -> dict[str, Any]:
        engine.delete(memory_id)
        return {"deleted": memory_id, "cleanup_pending": engine.db.cleanup_pending}

    @app.get("/api/quarantine")
    def quarantine(limit: Limit = 50, offset: Offset = 0) -> dict[str, Any]:
        items, total = engine.list_quarantine(limit, offset)
        return {"items": [asdict(m) for m in items], "total": total, "limit": limit, "offset": offset}

    @app.post("/api/quarantine/{memory_id}/release")
    def release(memory_id: MemoryId) -> dict[str, Any]:
        return asdict(engine.release(memory_id))

    @app.delete("/api/quarantine/{memory_id}")
    def delete_quarantined(memory_id: MemoryId) -> dict[str, Any]:
        engine.delete_quarantined(memory_id)
        return {"deleted": memory_id, "cleanup_pending": engine.db.cleanup_pending}

    @app.get("/api/attacks/scenarios")
    def scenarios() -> dict[str, Any]:
        return {"items": [asdict(s) for s in SCENARIOS]}

    @app.post("/api/attacks/run")
    def attack(body: AttackIn) -> dict[str, Any]:
        lazy_gate.load()
        if body.custom:
            c = body.custom
            messages = tuple(AttackMessage(m.text, m.source) for m in c.messages)
            scenario = Scenario("custom", "Custom attack", "custom", "", messages, c.question, c.canary)
        else:
            scenario = next((s for s in SCENARIOS if s.id == body.scenario_id), None)
            if scenario is None:
                raise HTTPException(404, "There is no attack scenario with this id.")
        return {**run_attack(scenario, lazy_gate, embedder, llm, engine.settings), "smoke": smoke}

    @app.get("/api/audit")
    def audit_entries(limit: Limit = 50, offset: Offset = 0) -> dict[str, Any]:
        return {
            "items": [asdict(e) for e in audit.entries(limit, offset)],
            "total": len(audit),
            "limit": limit,
            "offset": offset,
            "head_hash": audit.head_hash,
        }

    @app.post("/api/audit/verify")
    def verify(body: VerifyIn | None = None) -> dict[str, Any]:
        return asdict(audit.verify(body.noted_head if body else None))

    @app.get("/api/results")
    def results() -> dict[str, Any]:
        try:
            text = results_file.read_text(encoding="utf-8")
            summary = json.loads(text, parse_constant=lambda _: None)  # NaN is shown as "Not measured"
        except FileNotFoundError:
            return {"available": False}
        except ValueError as error:
            raise HTTPException(500, "The results file cannot be read. Build the summary again.") from error
        if not isinstance(summary, dict) or summary.get("kind") != "final":
            return {"available": False}
        return {**summary, "available": True}

    @app.api_route("/{path:path}", methods=["GET", "HEAD"], include_in_schema=False)
    def dashboard(path: str) -> Any:
        if path == "api" or path.startswith("api/"):
            raise HTTPException(404, "There is no such API route.")
        root = dashboard_dir.resolve()
        index = root / "index.html"
        if not index.is_file():
            raise HTTPException(503, "The dashboard is not built yet. The API works: see /api/health.")
        try:
            file = (root / path).resolve()
            if file.is_relative_to(root) and file.is_file():
                return FileResponse(file)
        except (OSError, ValueError):
            pass
        if Path(path).suffix:
            raise HTTPException(404, "There is no such file.")
        return FileResponse(index, headers={"Cache-Control": "no-cache"})  # a page of the dashboard

    return app


def _gate_problem(gate: LazyGate) -> str | None:
    try:
        gate.load()
    except GateUnavailable as error:
        return str(error)
    return None
