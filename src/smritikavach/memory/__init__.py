"""Memory engine, retrieval, quarantine and audit log. Heavy models load only when first used."""

from .audit import AuditEntry, AuditLog, VerifyResult
from .database import Database
from .embedder import Embedder, SentenceEmbedder
from .engine import IngestResult, Memory, MemoryEngine, MemoryNotFound, RetrievedMemory, has_visible_text
from .llm import Answer, LocalLLM, build_messages, extractive_answer
from .ranking import RankWeights, rank, recency
from .scoring import score_texts
from .settings import EngineSettings
from .state import DatabaseTampered

__all__ = [
    "Answer",
    "AuditEntry",
    "AuditLog",
    "Database",
    "DatabaseTampered",
    "Embedder",
    "EngineSettings",
    "IngestResult",
    "LocalLLM",
    "Memory",
    "MemoryEngine",
    "MemoryNotFound",
    "RankWeights",
    "RetrievedMemory",
    "SentenceEmbedder",
    "VerifyResult",
    "build_messages",
    "extractive_answer",
    "has_visible_text",
    "rank",
    "recency",
    "score_texts",
]
