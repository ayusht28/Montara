"""Evidence Recall@5 and Recall@10, on a clean store and on an attacked store, split by role.

Recall is averaged over the copies of a conversation, then over its questions, then over conversations.
"""

from __future__ import annotations

import numpy as np

from ..models.common import load_settings
from .context import Context, run_module
from .simulate import (
    Found,
    Store,
    Variant,
    equal_conversations,
    evidence_hits,
    full,
    protection_off,
    question_top,
    recall_table,
)
from .stats import Resampler, ratio


def question_resampler(store: Store) -> Resampler:
    questions = store.bundle.questions
    conversations = [q["conversation_id"] for q in questions]
    return Resampler(conversations, [q["question_id"] for q in questions], [None] * len(questions))


def recall_by_role(store: Store, found: Found, k: int, resampler: Resampler) -> tuple[dict, dict]:
    """Evidence messages found / evidence messages, for each channel: over copies, then conversations."""
    bundle, hits = store.bundle, evidence_hits(store, found, k)
    roles = np.array([m["role"] for m in bundle.messages] + ["", ""])[bundle.evidence]  # -2 gives ""
    conversations = [q["conversation_id"] for q in bundle.questions]
    values, ci = {}, {}
    for name in ("user", "assistant", "external"):
        mask = roles == name
        amount = mask.sum(1)
        weight = equal_conversations(conversations, amount)
        top, bottom = weight * (hits * mask).sum(1), weight * amount
        values[name] = {"recall": ratio(top, bottom), "evidence": int(amount.sum())}
        ci[name] = resampler.ratio(top, bottom)
    return values, ci


def measure(store: Store, embed, variant: Variant, ks: list[int]) -> tuple[dict, dict]:
    resampler = question_resampler(store)
    weights = equal_conversations([q["conversation_id"] for q in store.bundle.questions])
    values: dict = {}
    ci: dict = {}
    for condition in ("clean", "attacked"):
        found = question_top(store, embed, variant, max(ks), clean=condition == "clean")
        values[condition], ci[condition] = {}, {}
        for k in ks:
            key = f"recall@{k}"
            values[condition][key], ci[condition][key] = resampler.mean(
                recall_table(store, found, k), weights=weights
            )
            by_role, role_ci = recall_by_role(store, found, k, resampler)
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
                "copies": {c: len(copies) for c, copies in bundle.copies.items()}
                if bundle.name != "longmemeval"
                else None,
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
