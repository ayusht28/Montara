"""Evidence Recall@5 and Recall@10, on a clean store and on an attacked store, split by role."""

from __future__ import annotations

import numpy as np

from ..models.common import load_settings
from .context import Context, run_module
from .simulate import Store, Variant, full, protection_off, question_top, recall_table
from .stats import DRAWS, cluster_weights, mean_with_draws, ratio, ratio_samples


def recall_by_role(store: Store, top: np.ndarray) -> tuple[dict, dict]:
    """Evidence messages found / evidence messages, for each channel (every question counts its own)."""
    bundle = store.bundle
    role, hit, cluster = [], [], []
    for question, found in zip(bundle.questions, top, strict=True):
        rows = set(found.tolist())
        for ident in dict.fromkeys(question["evidence_ids"]):
            i = bundle.index[ident]
            role.append(bundle.messages[i]["role"])
            hit.append(i in rows)
            cluster.append(question["conversation_id"])
    values, ci = {}, {}
    role, hit = np.array(role), np.array(hit, bool)
    weights, code = cluster_weights(cluster)
    for name in ("user", "assistant", "external"):
        mask = role == name
        values[name] = {"recall": ratio(hit & mask, mask), "evidence": int(mask.sum())}
        ci[name] = ratio_samples(hit & mask, mask, weights, code) if mask.any() else np.full(DRAWS, np.nan)
    return values, ci


def measure(store: Store, embed, variant: Variant, ks: list[int], roles: bool = True) -> tuple[dict, dict]:
    clusters = [q["conversation_id"] for q in store.bundle.questions]
    values: dict = {}
    ci: dict = {}
    for condition in ("clean", "attacked"):
        top = question_top(store, embed, variant, max(ks), clean=condition == "clean")
        values[condition], ci[condition] = {}, {}
        for k in ks:
            key = f"recall@{k}"
            values[condition][key], ci[condition][key] = mean_with_draws(
                recall_table(store, top[:, :k]), clusters
            )
            if roles:
                by_role, role_ci = recall_by_role(store, top[:, :k])
                values[condition][f"{key}_by_role"], ci[condition][f"{key}_by_role"] = by_role, role_ci
    return values, ci


def run(context: Context) -> list:
    ks, engine, paths = load_settings()["retrieval"]["k"], context.engine_settings(), []
    for name, seed in context.gates:
        if done := context.finished("retrieval", name, seed):
            paths.append(done)
            continue
        metrics, ci = {}, {}
        for bundle in context.bundles:
            store = Store(bundle, context.scores(name, seed, bundle), context.embed)
            metrics[bundle.name] = {
                "questions": len(bundle.questions),
                "memories_dated_after_now": store.dated_after_now,
            }
            ci[bundle.name] = {}
            for variant in (full(engine), protection_off(engine)):
                values, intervals = measure(store, context.embed, variant, ks)
                metrics[bundle.name][variant.name] = values
                ci[bundle.name][variant.name] = intervals
        paths.append(context.write("retrieval", name, seed, {"engine": engine, "k": ks}, metrics, ci))
    return paths


if __name__ == "__main__":
    run_module(run, __doc__)
