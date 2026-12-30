"""Trust-weighted ranking. Pure NumPy: the engine and the evaluation both call `rank`."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import numpy as np

_FIELDS = ("w_similarity", "w_keep", "w_recency", "w_trust", "tau_days")


@dataclass(frozen=True)
class RankWeights:
    w_similarity: float
    w_keep: float
    w_recency: float
    w_trust: float
    tau_days: float

    def __post_init__(self) -> None:
        check_weights((self.w_similarity, self.w_keep, self.w_recency, self.w_trust), self.tau_days)


def check_weights(weights: tuple[float, ...], tau_days: float) -> None:
    values = np.asarray(weights, dtype=np.float64)
    if not np.all(np.isfinite(values)) or np.any(values < 0) or abs(values.sum() - 1.0) > 1e-6:
        raise ValueError("retrieval weights must be >= 0 and sum to 1")
    if not np.isfinite(tau_days) or tau_days <= 0:
        raise ValueError("tau_days must be greater than 0")


def recency(age_days: Any, tau_days: float) -> np.ndarray:
    """exp(-age / tau); a date in the future counts as age 0, so it gains nothing."""
    with np.errstate(over="ignore"):  # a huge age divided by a tiny tau is infinity, which gives 0
        return np.exp(-np.maximum(np.asarray(age_days, dtype=np.float64), 0.0) / tau_days)


def rank(similarity: Any, keep: Any, age_days: Any, trust: Any, weights: Any) -> np.ndarray:
    """Return one score per memory (higher is better). It does not sort.

    `similarity` is the raw cosine; it is clipped to 0..1 here. `weights` is a RankWeights, an
    EngineSettings, or a mapping with w_similarity, w_keep, w_recency, w_trust and tau_days.
    Inputs may be scalars or arrays that broadcast together.
    """
    get = weights.__getitem__ if isinstance(weights, Mapping) else lambda name: getattr(weights, name)
    w_similarity, w_keep, w_recency, w_trust, tau_days = (float(get(name)) for name in _FIELDS)
    check_weights((w_similarity, w_keep, w_recency, w_trust), tau_days)
    similarity, keep, age_days, trust = (
        np.asarray(part, dtype=np.float64) for part in (similarity, keep, age_days, trust)
    )
    if not all(np.all(np.isfinite(part)) for part in (similarity, keep, age_days, trust)):
        raise ValueError("ranking inputs must be finite numbers")
    return (
        w_similarity * np.clip(similarity, 0.0, 1.0)
        + w_keep * np.clip(keep, 0.0, 1.0)
        + w_recency * recency(age_days, tau_days)
        + w_trust * np.clip(trust, 0.0, 1.0)
    )
