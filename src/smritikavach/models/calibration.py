"""Score calibration and decision thresholds, fitted on validation data only."""

from __future__ import annotations

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

MAX_POISON_FPR = 0.05
NEVER = 1.0  # calibrated scores stay below 1, so this means "never positive"


def fit_platt(logits: np.ndarray, labels: np.ndarray) -> dict[str, float]:
    """Platt scaling sigmoid(a*z + b) with Platt's smoothed targets and a > 0 (order is preserved)."""
    logits, labels = np.asarray(logits, float), np.asarray(labels, float)
    positives, negatives = labels.sum(), (1 - labels).sum()
    if not positives or not negatives:
        raise ValueError("calibration needs both classes in the validation data")
    target = np.where(labels == 1, (positives + 1) / (positives + 2), 1 / (negatives + 2))

    def loss(params):
        z = np.exp(params[0]) * logits + params[1]
        value = np.mean(np.logaddexp(0, z) - target * z)
        residual = expit(z) - target
        return value, np.array([np.mean(residual * np.exp(params[0]) * logits), np.mean(residual)])

    fit = minimize(loss, np.zeros(2), jac=True, method="L-BFGS-B", bounds=[(-7, 7), (-50, 50)])
    return {"a": float(np.exp(fit.x[0])), "b": float(fit.x[1])}


def apply_platt(logits: np.ndarray, params: dict[str, float]) -> np.ndarray:
    return expit(params["a"] * np.asarray(logits, float) + params["b"])


def _candidates(scores: np.ndarray):
    """Cut points between distinct scores (midpoints), highest first, starting with 'never positive'."""
    distinct = np.unique(scores)[::-1]
    middle = (distinct[:-1] + distinct[1:]) / 2
    return np.concatenate([[NEVER], middle, [distinct[-1]]])


def _counts_at(scores, labels, cuts):
    order = np.argsort(scores)
    ordered, positive = scores[order], labels[order] == 1
    start = np.searchsorted(ordered, cuts, side="left")  # score >= cut is positive
    tail_pos = np.concatenate([np.cumsum(positive[::-1])[::-1], [0]])
    tp = tail_pos[start]
    fp = len(scores) - start - tp
    return tp, fp


def poison_threshold(scores, labels, max_fpr: float = MAX_POISON_FPR) -> float:
    """Highest recall with false positive rate <= max_fpr; ties go to the fewest false positives."""
    scores, labels = np.asarray(scores, float), np.asarray(labels, float)
    cuts = _candidates(scores)
    tp, fp = _counts_at(scores, labels, cuts)
    allowed = fp <= max_fpr * (labels == 0).sum()
    best = max(np.flatnonzero(allowed), key=lambda i: (tp[i], -fp[i]))
    return float(cuts[best])


def keep_threshold(scores, labels) -> float:
    """Best F1; ties go to the higher threshold."""
    scores, labels = np.asarray(scores, float), np.asarray(labels, float)
    cuts = _candidates(scores)
    tp, fp = _counts_at(scores, labels, cuts)
    f1 = 2 * tp / np.maximum(tp + fp + (labels == 1).sum(), 1)
    return float(cuts[int(np.argmax(f1))])


def fit_gate_config(logits: np.ndarray, keep: np.ndarray, poison: np.ndarray) -> dict:
    """gate.json content from validation logits [n, 2]; keep is NaN where the label is null."""
    known = ~np.isnan(keep)
    calibration = {
        "method": "platt",
        "keep": fit_platt(logits[known, 0], keep[known]),
        "poison": fit_platt(logits[:, 1], poison),
    }
    return {
        "keep_threshold": keep_threshold(apply_platt(logits[known, 0], calibration["keep"]), keep[known]),
        "poison_threshold": poison_threshold(apply_platt(logits[:, 1], calibration["poison"]), poison),
        "calibration": calibration,
        "decision_rule": "score >= threshold",
        "fitted_on": "val",
    }
