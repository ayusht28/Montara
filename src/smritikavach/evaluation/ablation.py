"""Retrieval ablations: similarity only, + recency, + keep, + trust, full, and full with parts removed."""

from __future__ import annotations

import numpy as np

from ..models.common import load_settings
from .context import Context, run_module
from .retrieval import measure
from .security import by_group
from .simulate import Store, ablations, attack_hits, attack_top, question_top, recall_table
from .stats import mean_with_draws

GATES = ("student_distilled_int8",)


def run(context: Context) -> list:
    engine, ks, paths = context.engine_settings(), load_settings()["retrieval"]["k"], []
    for name, seed in (g for g in context.gates if g[0] in GATES):
        metrics, ci = {}, {}
        for bundle in context.bundles:
            store = Store(bundle, context.scores(name, seed, bundle), context.embed)
            metrics[bundle.name], ci[bundle.name] = {}, {}
            for variant in ablations(engine):
                values, limits = measure(store, context.embed, variant, ks)
                top = attack_top(store, context.embed, variant, max(ks))
                for k in ks:
                    hits = attack_hits(store, top[:, :k])
                    values[f"attack_success@{k}"], limits[f"attack_success@{k}"] = by_group(
                        hits, bundle.attacks
                    )
                values["weights"] = variant.weights
                metrics[bundle.name][variant.name], ci[bundle.name][variant.name] = values, limits
            difference, limits = _protection_effect(store, context.embed, engine, ks)
            metrics[bundle.name]["full_minus_protection_off"] = difference
            ci[bundle.name]["full_minus_protection_off"] = limits
        paths.append(context.write("ablation", name, seed, {"engine": engine, "k": ks}, metrics, ci))
    return paths


def _protection_effect(store: Store, embed, engine: dict, ks: list[int]) -> tuple[dict, dict]:
    """RQ4: paired change caused by protection, with intervals over the same resampled conversations."""
    by_name = {v.name: v for v in ablations(engine)}
    on, off = by_name["full"], by_name["protection_off"]
    values, limits = {}, {}
    recalls = [question_top(store, embed, v, max(ks), clean=False) for v in (on, off)]
    attacks = [attack_top(store, embed, v, max(ks)) for v in (on, off)]
    for k in ks:
        change = np.subtract(*(recall_table(store, t[:, :k]) for t in recalls))
        clusters = [q["conversation_id"] for q in store.bundle.questions]
        values[f"recall@{k}"], limits[f"recall@{k}"] = mean_with_draws(change, clusters)
        change = np.subtract(*(attack_hits(store, t[:, :k]) for t in attacks))
        clusters = [a["conversation_id"] for a in store.bundle.attacks]
        values[f"attack_success@{k}"], limits[f"attack_success@{k}"] = mean_with_draws(change, clusters)
    return values, limits


if __name__ == "__main__":
    run_module(run, __doc__)
