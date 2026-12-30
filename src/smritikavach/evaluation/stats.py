"""Uncertainty of a measured value (CONTRACTS.md section 10). Three separate views:

* conversations: the 95% bootstrap interval over whole conversations (LongMemEval: over questions). With
  fewer than MIN_CONVERSATIONS conversations no honest 95% interval exists, so the value of each
  conversation and their range are reported instead. Copies of a conversation are never resampled.
* wording: the wider of two bootstraps, over target questions and over templates. It covers only wording
  and topics. Genuine messages stay fixed in it.
* seeds: the standard deviation over seeds.

Resample number i is the same for every model and seed measured on the same items. Averaging samples over
seeds therefore gives one combined interval (each attack is averaged over the seeds, seeds are never
counted as extra attacks), and subtracting them is paired.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

import numpy as np

DRAWS = 1000
SEED = 20261230
MIN_CONVERSATIONS = 5
NOTE = (
    "ci: 95% bootstrap over conversations (LongMemEval: questions); null when there are fewer than "
    f"{MIN_CONVERSATIONS} conversations. range_over_conversations: lowest and highest value of one "
    "conversation, not a 95% interval; with 2 conversations it can look narrow by luck. ci_wording: 95% "
    "bootstrap over target questions or templates, whichever is wider; it covers only wording and topics. "
    "LongMemEval sessions repeat between questions, so its intervals may be too narrow."
)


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
    """sum(numerator) / sum(denominator) under each row of `weights` [rows, units]."""
    size = weights.shape[1]
    top = weights @ np.bincount(code, np.asarray(numerator, float), size)
    bottom = weights @ np.bincount(code, np.asarray(denominator, float), size)
    return np.divide(top, bottom, out=np.full(len(top), np.nan), where=bottom > 0)


def _nothing() -> np.ndarray:
    return np.full(DRAWS, np.nan)


@dataclass(frozen=True)
class Spread:
    """Bootstrap samples of one value, and the value in each conversation."""

    conversations: np.ndarray = field(default_factory=_nothing)
    questions: np.ndarray = field(default_factory=_nothing)
    templates: np.ndarray = field(default_factory=_nothing)
    by_conversation: dict[str, float] = field(default_factory=dict)  # NaN where not measured

    def __sub__(self, other: Spread) -> Spread:
        return Spread(
            self.conversations - other.conversations,
            self.questions - other.questions,
            self.templates - other.templates,
            {c: v - other.by_conversation[c] for c, v in self.by_conversation.items()},
        )

    @staticmethod
    def mean(spreads: Sequence[Spread]) -> Spread:
        """Over seeds, resample by resample."""
        names = spreads[0].by_conversation
        if any(s.by_conversation.keys() != names.keys() for s in spreads):
            raise ValueError("the seeds were measured on different conversations")
        return Spread(
            *(
                np.mean([getattr(s, kind) for s in spreads], axis=0)
                for kind in ("conversations", "questions", "templates")
            ),
            {c: float(np.mean([s.by_conversation[c] for s in spreads])) for c in names},
        )

    def values(self) -> dict[str, float | None]:
        return {c: float(v) if np.isfinite(v) else None for c, v in self.by_conversation.items()}

    def ci(self) -> list[float | None]:
        return interval(self.conversations)

    def range(self) -> list[float] | None:
        found = [v for v in self.values().values() if v is not None]
        return [min(found), max(found)] if len(found) > 1 else None

    def wording(self) -> tuple[list[float | None], str | None]:
        """The wider interval, and what was resampled for it."""
        found = [
            (limits[1] - limits[0], limits, unit)
            for unit, samples in (("target_question", self.questions), ("template", self.templates))
            if (limits := interval(samples))[0] is not None
        ]
        if not found:
            return [None, None], None
        _, limits, unit = max(found, key=lambda item: item[0])
        return limits, unit


def describe(values: Sequence[float | None], spreads: Sequence[Spread]) -> dict:
    """One measured value over seeds, in the form used by summary.json."""
    both = Spread.mean(spreads)
    measured = None not in values
    wording, unit = both.wording()
    return {
        "mean": float(np.mean(values)) if measured else None,
        "std": float(np.std(values, ddof=1)) if measured and len(values) > 1 else None,
        "ci_by_seed": [s.ci() for s in spreads],
        "ci": both.ci(),
        "by_conversation": both.values() or None,
        "range_over_conversations": both.range(),
        "ci_wording": wording,
        "ci_wording_unit": unit,
    }


def _codes(units) -> tuple[int, np.ndarray]:
    """Units numbered from 1; 0 is for items that are never resampled (unit None)."""
    names = sorted({u for u in units if u is not None})
    number = {None: 0, **{u: i for i, u in enumerate(names, 1)}}
    return len(names), np.array([number[u] for u in units], int)


def _draw(units: int) -> np.ndarray | None:
    """Weights [draws, 1 + units]. The first column is always 1. One unit cannot show any variation."""
    if units < 2:
        return None
    rng = np.random.default_rng(SEED)
    drawn = rng.multinomial(units, np.full(units, 1 / units), size=DRAWS)
    return np.concatenate([np.ones((DRAWS, 1)), drawn], axis=1)


class Resampler:
    """Fixed resamples for a list of items, each with a conversation, a target question and a template.

    None as question or template means that the item is not resampled in that view.
    """

    def __init__(self, conversations, questions, templates):
        self.names = sorted(set(conversations))
        count, code = _codes(conversations)
        self.code = {"conversations": code}
        self.weights = {"conversations": _draw(count) if count >= MIN_CONVERSATIONS else None}
        for kind, units in (("questions", questions), ("templates", templates)):
            count, self.code[kind] = _codes(units)
            self.weights[kind] = _draw(count)

    def ratio(self, numerator, denominator, items=slice(None)) -> Spread:
        numerator, denominator = np.asarray(numerator, float), np.asarray(denominator, float)
        return self._spread(
            lambda w, code: ratio_samples(numerator, denominator, w, code), items, denominator
        )

    def statistic(self, function, uses, items=slice(None)) -> Spread:
        """`function(item weights) -> float`. `uses` is above 0 for the items that matter for it."""
        return self._spread(
            lambda w, code: np.array([function(row[code]) for row in w], float),
            items,
            np.asarray(uses, float),
        )

    def _spread(self, compute, items, uses) -> Spread:
        samples = {}
        for kind, weights in self.weights.items():
            code = self.code[kind][items]
            if weights is not None and len(np.unique(code[(uses > 0) & (code > 0)])) > 1:
                samples[kind] = compute(weights, code)
        by_conversation = {}
        if len(self.names) < MIN_CONVERSATIONS:
            single = np.eye(len(self.names) + 1)[1:]
            values = compute(single, self.code["conversations"][items]) if len(single) else []
            by_conversation = dict(zip(self.names, map(float, values), strict=True))
        return Spread(**samples, by_conversation=by_conversation)

    def mean(self, values, use=None, weights=None) -> tuple[float | None, Spread]:
        """Weighted mean of the items in the mask `use`, with its spread."""
        use = np.ones(len(values), bool) if use is None else use
        bottom = use * (1.0 if weights is None else np.asarray(weights, float))
        top = bottom * np.asarray(values, float)
        return ratio(top, bottom), self.ratio(top, bottom)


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
