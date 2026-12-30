"""Cluster bootstrap: whole conversations (LoCoMo) or questions (LongMemEval) are resampled.

Resample number i is the same set of conversations for every model and seed measured on the same items.
Averaging samples over seeds therefore gives one combined interval, and subtracting them is paired.
"""

from __future__ import annotations

import numpy as np

DRAWS = 1000
SEED = 20261230


def cluster_weights(clusters, draws: int = DRAWS, seed: int = SEED) -> tuple[np.ndarray, np.ndarray]:
    """(weights [draws, clusters], cluster number of each item). The same input gives the same draws,
    so two models on the same items can be compared draw by draw."""
    names, code = np.unique(np.asarray(clusters), return_inverse=True)
    if len(names) < 2:  # one cluster cannot show any variation: no interval, not a zero-width one
        return np.full((draws, len(names)), np.nan), code
    rng = np.random.default_rng(seed)
    return rng.multinomial(len(names), np.full(len(names), 1 / len(names)), size=draws).astype(float), code


def interval(samples: np.ndarray) -> list[float | None]:
    samples = np.asarray(samples, float)
    samples = samples[np.isfinite(samples)]
    if not len(samples):
        return [None, None]
    return [float(v) for v in np.percentile(samples, [2.5, 97.5])]


def ratio(numerator, denominator) -> float | None:
    """sum(numerator) / sum(denominator), or None when nothing was measured."""
    bottom = float(np.sum(denominator))
    return float(np.sum(numerator)) / bottom if bottom else None


def ratio_samples(numerator, denominator, weights: np.ndarray, code: np.ndarray) -> np.ndarray:
    """Bootstrap samples of sum(numerator) / sum(denominator)."""
    size = weights.shape[1]
    top = weights @ np.bincount(code, np.asarray(numerator, float), size)
    bottom = weights @ np.bincount(code, np.asarray(denominator, float), size)
    return np.divide(top, bottom, out=np.full(len(top), np.nan), where=bottom > 0)


def mean_with_draws(values, clusters) -> tuple[float | None, np.ndarray]:
    """The mean, and its bootstrap samples (NaN where no interval is possible)."""
    values = np.asarray(values, float)
    if not len(values):
        return None, np.full(DRAWS, np.nan)
    weights, code = cluster_weights(clusters)
    return float(values.mean()), ratio_samples(values, np.ones(len(values)), weights, code)


class PrCurve:
    """Average precision that can be recomputed quickly under item weights (equals scikit-learn's)."""

    def __init__(self, scores, labels):
        scores = np.asarray(scores, float)
        self.order = np.argsort(-scores, kind="stable")
        ordered = scores[self.order]
        self.positive = np.asarray(labels, float)[self.order]
        self.ends = np.flatnonzero(np.append(ordered[1:] != ordered[:-1], True))  # last item of each tie

    def __call__(self, weights=None) -> float:
        w = np.ones(len(self.order)) if weights is None else np.asarray(weights, float)[self.order]
        tp = np.cumsum(w * self.positive)[self.ends]
        total = np.cumsum(w)[self.ends]
        if not tp[-1]:
            return float("nan")
        precision = np.divide(tp, total, out=np.zeros(len(tp)), where=total > 0)
        return float(np.sum(np.diff(tp, prepend=0.0) * precision) / tp[-1])
