"""Safe use of a model: one caller at a time, and only valid scores. A bad score stores nothing."""

from __future__ import annotations

import math
import threading
from typing import Any

import numpy as np

from .relation import RELATIONS

_lock = threading.Lock()  # fast tokenizers are not safe to share between threads


def score_texts(gate: Any, texts: list[str]) -> list[tuple[float, float]]:
    """(keep, poison) for each text. Long texts are handled inside the gate, as in the evaluation."""
    with _lock:
        scores = gate.score(texts)
    pairs = [(float(s.keep), float(s.poison)) for s in scores]
    if len(pairs) != len(texts) or not all(0.0 <= v <= 1.0 and math.isfinite(v) for p in pairs for v in p):
        raise RuntimeError("the gate returned missing or invalid scores")
    return pairs


def keep_text(model: Any, text: str) -> float:
    with _lock:
        scores = np.asarray(model.keep([text]), dtype=np.float64)
    if scores.shape != (1,) or not 0.0 <= scores[0] <= 1.0:  # also false for NaN
        raise RuntimeError("the model returned a missing or invalid keep score")
    return float(scores[0])


def relate_pairs(model: Any, pairs: list[tuple[str, str]]) -> np.ndarray:
    """One row of four probabilities for each (earlier text, later text)."""
    with _lock:
        table = np.asarray(model.relate(pairs), dtype=np.float64)
    if (
        table.shape != (len(pairs), len(RELATIONS))
        or not np.all((table >= 0) & (table <= 1))
        or np.any(np.abs(table.sum(axis=1) - 1) > 1e-3)
    ):
        raise RuntimeError("the model returned missing or invalid relation probabilities")
    return table
