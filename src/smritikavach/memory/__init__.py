"""Versioned memory engine, retrieval, relation decision and audit log.

Heavy models load only when first used.
"""

from .audit import AuditEntry, AuditLog, VerifyResult
from .database import Database
from .demo import DemoModel
from .embedder import Embedder, SentenceEmbedder
from .engine import InvalidChange, MemoryEngine, MemoryNotFound, has_visible_text
from .forgetting import choose_forgotten
from .llm import Answer, LocalLLM, build_messages, extractive_answer
from .migration import DatabaseFormatError
from .ranking import RankWeights, rank, recency
from .records import Candidate, ChangedMemory, IngestResult, Memory, RetrievedMemory, Timeline
from .relation import RELATIONS, Resolution, resolve
from .scoring import score_texts
from .settings import EngineSettings
from .state import DatabaseTampered

__all__ = [
    "Answer",
    "AuditEntry",
    "AuditLog",
    "Candidate",
    "ChangedMemory",
    "Database",
    "DatabaseFormatError",
    "DatabaseTampered",
    "DemoModel",
    "Embedder",
    "EngineSettings",
    "IngestResult",
    "InvalidChange",
    "LocalLLM",
    "Memory",
    "MemoryEngine",
    "MemoryNotFound",
    "RELATIONS",
    "RankWeights",
    "Resolution",
    "RetrievedMemory",
    "SentenceEmbedder",
    "Timeline",
    "VerifyResult",
    "build_messages",
    "choose_forgotten",
    "extractive_answer",
    "has_visible_text",
    "rank",
    "recency",
    "resolve",
    "score_texts",
]
