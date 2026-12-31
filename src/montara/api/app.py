"""FastAPI application: every route in CONTRACTS.md A5 and section 5, plus the built dashboard."""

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

from montara.memory import (
    DatabaseTampered,
    EngineSettings,
    IngestResult,
    InvalidChange,
    LocalLLM,
    MemoryEngine,
    MemoryNotFound,
    SentenceEmbedder,
    has_visible_text,
)
from montara.memory.conversation import Conversation
from montara.memory.records import utc
from montara.memory.settings import ENGINE_JSON, PROJECT_ROOT

from .attack_lab import BACKGROUND, SCENARIOS, AttackMessage, Scenario, contains, run_attack
from .gate import NO_RELATION, GateUnavailable, LazyGate
from .security import LocalOnly

log = logging.getLogger(__name__)
CHAT_MEMORIES = 5
VERSION = version("montara")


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


def _date(value: str) -> str:
    try:
        return utc(value).isoformat()
    except ValueError as error:
        raise ValueError("must be a date such as 2026-03-01 or 2026-03-01T18:30:00+05:30") from error


Date = Annotated[str, Field(min_length=8, max_length=40), AfterValidator(_date)]
Status = Literal["active", "closed", "archived", "all"]
Limit = Annotated[int, Query(ge=1, le=200)]
Offset = Annotated[int, Query(ge=0, le=1_000_000_000)]


class Body(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class MessageIn(Body):
    text: Text
    source: Source = "user"
    timestamp: Date | None = None  # when it was said; now if missing


class ChatIn(Body):
    message: Text
    as_of: Date | None = None
    include_past: bool = False


class UnmergeIn(Body):
    source_id: Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]


class ForgetIn(Body):
    apply: bool = False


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
    safety: bool | None = None,
    results_file: Path = PROJECT_ROOT / "results" / "final" / "distillation.json",
    dashboard_dir: Path = PROJECT_ROOT / "dashboard" / "dist",
) -> FastAPI:
    """All arguments are optional; tests use them to pass in small replacements."""
    smoke = os.environ.get("MONTARA_SMOKE") == "1" if smoke is None else smoke
    safety = os.environ.get("MONTARA_SAFETY") == "1" if safety is None else safety
    # The keep limit always belongs to the trained model, which was evaluated with it. The other limits come
    # from engine.json, or from the model while there is no engine.json.
    tuned = settings is not None or (ENGINE_JSON.exists() and not smoke)

    def use_gate_thresholds(loaded: Any) -> None:
        names = ("keep_threshold", "poison_threshold", "replace_threshold")
        own = {name: getattr(loaded, name) for name in names if hasattr(loaded, name)}
        if tuned:
            own = {k: v for k, v in own.items() if k == "keep_threshold"}
        if not hasattr(loaded, "relate"):
            own["relation"] = False
        engine.settings = replace(engine.settings, **own)

    def with_model(result: IngestResult) -> dict[str, Any]:
        """The result, and which model gave the keep score."""
        weights = lazy_gate.weights_sha256
        return {
            **asdict(result),
            "model": lazy_gate.display_name,
            "model_weights": weights and weights[:12],
            "demo": lazy_gate.demo,
            "relation_available": lazy_gate.relation_available,
            "relation_by": getattr(getattr(lazy_gate.load(), "relation_model", None), "display_name", None),
            # Where the poison score comes from. "off": it was not measured, and 0 means nothing.
            "safety_check": lazy_gate.safety_check if engine.settings.protection else "off",
        }

    lazy_gate = LazyGate(smoke, gate, use_gate_thresholds)
    if db_path is None:
        # Scores from a demo gate must never end up in the real vault.
        db_path = PROJECT_ROOT / "data" / "runtime" / ("memory-smoke.db" if smoke else "memory.db")
    embedder = embedder or SentenceEmbedder()
    llm = llm or LocalLLM()
    chosen = settings or EngineSettings.load(None if smoke else ENGINE_JSON)
    if safety:
        chosen = replace(chosen, protection=True)
    engine = MemoryEngine(db_path, lazy_gate, embedder, chosen)
    conversation = Conversation(engine, llm)
    audit = engine.audit

    app = FastAPI(title="Montara", version=VERSION, docs_url=None, redoc_url=None, openapi_url=None)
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

    @app.exception_handler(InvalidChange)
    def not_possible(_: Request, error: InvalidChange) -> JSONResponse:
        return JSONResponse({"detail": str(error)}, 409)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        ready = lazy_gate.ready
        model = lazy_gate.load() if ready else None
        relation = lazy_gate.relation_available
        return {
            "status": "ok" if ready else "degraded",
            "gate": lazy_gate.name if ready else None,
            "gate_ready": ready,
            "llm": llm.name,
            "llm_ready": llm.ready,
            "version": VERSION,
            "smoke": smoke,
            "demo": lazy_gate.demo,  # True: simple rules instead of a trained model
            "model": model
            and {
                "name": model.name,
                "display_name": lazy_gate.display_name,
                "seed": getattr(model, "seed", None),
                "weights_sha256": lazy_gate.weights_sha256,
                "keep_threshold": engine.settings.keep_threshold,
            },
            "relation_available": relation,
            "relation_model": _relation_model(model),
            "relation_detail": NO_RELATION if ready and not relation else None,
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
            "replaced": events.get("memory.closed", 0),
            "merged": events.get("memory.merged", 0),
            "linked": events.get("memory.linked", 0),
            "retrievals": events.get("memory.retrieved", 0),
            "audit_length": len(audit),
            # True while deleted text may still be on disk, because another program is reading the file
            "cleanup_pending": engine.db.cleanup_pending,
            "gate_ready": ready,
            "protection": engine.settings.protection,
            "relation": engine.settings.relation,
            "versions": engine.settings.versions,
            "consolidation": engine.settings.consolidation,
            "forgetting": engine.settings.forgetting,
            "replace_threshold": engine.settings.replace_threshold,
            "keep_threshold": engine.settings.keep_threshold,
            "poison_threshold": engine.settings.poison_threshold,
            "smoke": smoke,
        }

    @app.post("/api/messages")
    def add_message(body: MessageIn) -> dict[str, Any]:
        return with_model(engine.ingest(body.text, body.source, body.timestamp))

    @app.post("/api/chat")
    def chat(body: ChatIn) -> dict[str, Any]:
        lazy_gate.load()  # fail before anything is written
        reply = conversation.reply(body.message, body.as_of, body.include_past, CHAT_MEMORIES)
        memories, weights = reply.memories, engine.weights()
        return {
            "answer": reply.text,
            "answer_mode": reply.mode,
            "memories": [asdict(m) for m in memories],
            # score = similarity*w + keep*w + recency*w + trust*w, with the parts in each memory
            "weights": {
                "similarity": weights.w_similarity,
                "keep": weights.w_keep,
                "recency": weights.w_recency,
                "trust": weights.w_trust,
                "tau_days": weights.tau_days,
            },
            # A message can hold several statements and questions; each has its own decision.
            "ingests": [
                {**with_model(r), "text": t} for t, r in zip(reply.texts, reply.ingests, strict=True)
            ],
            "as_of": body.as_of,
            "include_past": body.include_past,
            "smoke": smoke,
        }

    @app.get("/api/memories")
    def memories(
        q: Annotated[str, Query(max_length=200)] = "",
        source: Source | None = None,
        sort: Literal["newest", "oldest", "keep", "poison", "trust"] = "newest",
        status: Status = "active",
        limit: Limit = 50,
        offset: Offset = 0,
    ) -> dict[str, Any]:
        items, total = engine.list_memories(q.strip(), source, sort, limit, offset, status)
        return {"items": [asdict(m) for m in items], "total": total, "limit": limit, "offset": offset}

    @app.get("/api/memories/{memory_id}")
    def memory(memory_id: MemoryId) -> dict[str, Any]:
        return asdict(engine.get(memory_id))

    @app.delete("/api/memories/{memory_id}")
    def delete_memory(memory_id: MemoryId) -> dict[str, Any]:
        engine.delete(memory_id)
        return {"deleted": memory_id, "cleanup_pending": engine.db.cleanup_pending}

    @app.get("/api/memories/{memory_id}/history")
    def history(memory_id: MemoryId) -> dict[str, Any]:
        versions = engine.history(memory_id)
        return {"items": [asdict(m) for m in versions], "total": len(versions)}

    @app.post("/api/memories/{memory_id}/reopen")
    def reopen(memory_id: MemoryId) -> dict[str, Any]:
        return asdict(engine.reopen(memory_id))

    @app.post("/api/memories/{memory_id}/archive")
    def archive(memory_id: MemoryId) -> dict[str, Any]:
        return asdict(engine.archive(memory_id))

    @app.post("/api/memories/{memory_id}/restore")
    def restore(memory_id: MemoryId) -> dict[str, Any]:
        return asdict(engine.restore(memory_id))

    @app.post("/api/memories/{memory_id}/unmerge")
    def unmerge(memory_id: MemoryId, body: UnmergeIn) -> dict[str, Any]:
        return asdict(engine.unmerge(memory_id, body.source_id))

    @app.get("/api/timeline")
    def timeline(
        q: Annotated[str, Query(max_length=200)] = "",
        changed_only: bool = False,
        limit: Limit = 50,
        offset: Offset = 0,
    ) -> dict[str, Any]:
        items, total = engine.timeline(q.strip(), changed_only, limit, offset)
        return {"items": [asdict(t) for t in items], "total": total, "limit": limit, "offset": offset}

    @app.post("/api/forget")
    def forget(body: ForgetIn) -> dict[str, Any]:
        """Without `apply`, only shows what would be archived. Nothing is ever deleted here."""
        items = engine.forget(apply=body.apply)
        return {"applied": body.apply, "items": [asdict(m) for m in items], "total": len(items)}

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

    @app.get("/api/results/distillation")
    def results() -> dict[str, Any]:
        try:
            text = results_file.read_text(encoding="utf-8")
            summary = json.loads(text, parse_constant=lambda _: None)  # NaN is shown as "Not measured"
        except FileNotFoundError:
            return {"available": False}
        except ValueError as error:
            raise HTTPException(500, "The results file cannot be read.") from error
        if not isinstance(summary, dict) or summary.get("kind") != "final":
            return {"available": False}
        relation = results_file.with_name("relation.json")
        if relation.exists():  # the second decision has its own final test
            try:
                second = json.loads(relation.read_text(encoding="utf-8"), parse_constant=lambda _: None)
            except ValueError as error:
                raise HTTPException(500, "The results file cannot be read.") from error
            if isinstance(second, dict) and second.get("kind") == "final":
                summary["relation"] = {"models": second.get("models"), "summary": second.get("summary")}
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


def _relation_model(model: Any) -> dict[str, Any] | None:
    """What decides the relation: the rule or the trained model. None with the demo rules."""
    trained = getattr(model, "relation_model", None)
    return trained and {
        "kind": getattr(trained, "kind", "model"),
        "display_name": trained.display_name,
        "seed": trained.seed,
        "weights_sha256": trained.weights_sha256,
        "replace_threshold": trained.replace_threshold,
    }


def _gate_problem(gate: LazyGate) -> str | None:
    try:
        gate.load()
    except GateUnavailable as error:
        return str(error)
    return None
