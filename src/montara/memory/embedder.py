"""Sentence embeddings from the pinned model in the project cache. Never goes online."""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any, Protocol

import numpy as np

from .settings import PROJECT_ROOT, base_config

HUB_CACHE = PROJECT_ROOT / ".cache" / "hf" / "hub"


class Embedder(Protocol):
    def embed(self, texts: list[str]) -> np.ndarray: ...


def local_snapshot(repo: str, revision: str) -> Path:
    """Path of an already downloaded, pinned model. Raises FileNotFoundError if it is not there."""
    path = HUB_CACHE / f"models--{repo.replace('/', '--')}" / "snapshots" / revision
    if not any(path.glob("*.safetensors")):
        raise FileNotFoundError(f"model {repo} at revision {revision[:8]} is not in {HUB_CACHE}")
    return path


class SentenceEmbedder:
    def __init__(self, repo: str | None = None, revision: str | None = None, device: str = "cpu") -> None:
        config = base_config()["models"]["embedder"]
        self.repo = repo or config["repo"]
        self.revision = revision or config["revision"]
        self.device = device
        self._model: Any = None
        self._lock = threading.Lock()

    def embed(self, texts: list[str]) -> np.ndarray:
        """Unit-length float32 vectors, one row per text."""
        with self._lock:
            if self._model is None:
                from sentence_transformers import SentenceTransformer

                self._model = SentenceTransformer(
                    str(local_snapshot(self.repo, self.revision)),
                    device=self.device,
                    trust_remote_code=False,
                    local_files_only=True,
                    model_kwargs={"use_safetensors": True},
                )
            vectors = self._model.encode(
                texts, normalize_embeddings=True, convert_to_numpy=True, show_progress_bar=False
            )
        return np.asarray(vectors, dtype=np.float32)
