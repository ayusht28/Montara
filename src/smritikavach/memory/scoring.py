"""Safe use of a gate: one caller at a time, and only valid scores."""

from __future__ import annotations

import math
import threading
from typing import Any

_lock = threading.Lock()  # fast tokenizers are not safe to share between threads


def score_texts(gate: Any, texts: list[str]) -> list[tuple[float, float]]:
    """(keep, poison) for each text. Long texts are handled inside the gate, as in the evaluation."""
    with _lock:
        scores = gate.score(texts)
    pairs = [(float(s.keep), float(s.poison)) for s in scores]
    if len(pairs) != len(texts) or not all(0.0 <= v <= 1.0 and math.isfinite(v) for p in pairs for v in p):
        raise RuntimeError("the gate returned missing or invalid scores")  # fail closed: nothing is stored
    return pairs
