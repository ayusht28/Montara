"""Baseline 2: TF-IDF with logistic regression, one classifier per head."""

from __future__ import annotations

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import make_pipeline, make_union

from .dataset import Messages

C_GRID = (0.1, 1.0, 10.0)


def _pipeline(c: float):
    features = make_union(
        TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True),
        TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), min_df=2, sublinear_tf=True),
    )
    return make_pipeline(features, LogisticRegression(alpha=1 / c, class_weight="balanced", max_iter=2000))


def fit_tfidf(train: Messages, val: Messages) -> tuple[dict, dict]:
    """({'keep': pipeline, 'poison': pipeline}, selection log). C is chosen by validation PR-AUC."""
    models, log = {}, {}
    for head in ("keep", "poison"):
        y_train, y_val = getattr(train, head), getattr(val, head)
        use_train, use_val = ~np.isnan(y_train), ~np.isnan(y_val)
        x_train = [t for t, u in zip(train.texts, use_train, strict=True) if u]
        x_val = [t for t, u in zip(val.texts, use_val, strict=True) if u]
        weight = val.weight if head == "poison" else np.ones(len(val))
        scored = []
        for c in C_GRID:
            model = _pipeline(c).fit(x_train, y_train[use_train])
            quality = average_precision_score(
                y_val[use_val], model.decision_function(x_val), sample_weight=weight[use_val]
            )
            scored.append((quality, -c, model))
        best = max(scored, key=lambda item: item[:2])
        models[head] = best[2]
        log[head] = {"val_pr_auc": {str(-c): ap for ap, c, _ in scored}, "C": -best[1]}
    return models, log


def tfidf_logits(models: dict, texts: list[str]) -> np.ndarray:
    return np.stack([models[h].decision_function(texts) for h in ("keep", "poison")], axis=1)
