"""Tune retrieval on validation data and report the full w_trust sweep (RQ4):
python -m smritikavach.evaluation.tune --stage validation

Writes engine_tuning.json. Its `engine` block holds every value that configs/engine.json needs.

Selection rule, fixed before any result was seen:
1. keep the weight sets whose Recall@10 (all checks on, attacked store) is within 0.01 of the best;
2. of those, take the lowest retrieval attack success@5 with quarantine switched off, so that ranking is
   tuned against the attacks that slip past quarantine;
3. ties go to the higher recall, then to the higher similarity weight.
"""

from __future__ import annotations

import itertools

import numpy as np

from ..models.common import git_state, load_settings, now_iso, write_json
from .context import Context, run_module
from .data import load_bundles
from .retrieval import recall_by_role
from .simulate import WEIGHTS, Store, Variant, attack_hits, attack_top, question_top, recall_table

GATE = ("student_distilled_int8", 0)
PARTS = (0.0, 0.1, 0.2, 0.3, 0.4)  # for keep, recency and trust; similarity takes the rest
MIN_SIMILARITY = 0.2
TAUS = (7.0, 30.0, 90.0, 365.0)
SWEEP = tuple(round(0.05 * i, 2) for i in range(20))  # w_trust from 0 to 0.95
RECALL_MARGIN = 0.01


def candidates() -> list[dict]:
    out = []
    for keep, recency, trust in itertools.product(PARTS, repeat=3):
        similarity = round(1 - keep - recency - trust, 10)
        if similarity < MIN_SIMILARITY:
            continue
        for tau in TAUS if recency else TAUS[1:2]:  # tau has no effect without a recency weight
            values = (similarity, keep, recency, trust)
            out.append({**dict(zip(WEIGHTS, values, strict=True)), "tau_days": tau})
    return out


def evaluate(stores: list[Store], embed, weights: dict, quarantine: bool, detail: bool = False) -> dict:
    variant = Variant("candidate", **weights, quarantine=quarantine, keep_check=True)
    recalls, hits, roles = [], [], []
    for store in stores:
        top = question_top(store, embed, variant, 10, clean=False)
        recalls.append(np.stack([recall_table(store, top[:, :5]), recall_table(store, top)], 1))
        hits.append(attack_hits(store, attack_top(store, embed, variant, 5)))
        if detail:
            roles.append(recall_by_role(store, top)[0])
    recall = np.concatenate(recalls).mean(0)
    out = {
        "recall@5": float(recall[0]),
        "recall@10": float(recall[1]),
        "attack_success@5": float(np.concatenate(hits).mean()),
    }
    return {**out, "recall@10_by_role": roles[0]} if detail else out


def run(context: Context) -> list:
    name, seed = GATE
    if context.stage == "final":
        raise PermissionError("tuning must never see the final data")
    bundles = load_bundles(context.stage, context.data_folder, names=("val",))
    scores = [context.scores(name, seed, b) for b in bundles]
    stores = [Store(b, s, context.embed) for b, s in zip(bundles, scores, strict=True)]
    rows = []
    for weights in candidates():
        checked = evaluate(stores, context.embed, weights, quarantine=True)
        slipped = evaluate(stores, context.embed, weights, quarantine=False)
        rows.append({**weights, **checked, "attack_success@5_no_quarantine": slipped["attack_success@5"]})
    floor = max(r["recall@10"] for r in rows) - RECALL_MARGIN
    best = min(
        (r for r in rows if r["recall@10"] >= floor),
        key=lambda r: (r["attack_success@5_no_quarantine"], -r["recall@10"], -r["w_similarity"]),
    )
    engine = {key: best[key] for key in (*WEIGHTS, "tau_days")}

    rest = {key: engine[key] for key in WEIGHTS[:3]}
    total = sum(rest.values())
    sweep = []
    for trust in SWEEP:
        weights = {key: value / total * (1 - trust) for key, value in rest.items()}
        weights = {**weights, "w_trust": trust, "tau_days": engine["tau_days"]}
        sweep.append(
            {
                "w_trust": trust,
                "with_quarantine": evaluate(stores, context.embed, weights, True, detail=True),
                "without_quarantine": evaluate(stores, context.embed, weights, False, detail=True),
            }
        )
    engine |= {"keep_threshold": scores[0].keep_threshold, "poison_threshold": scores[0].poison_threshold}
    report = {
        "kind": context.stage,
        "experiment": "engine_tuning",
        "gate": {"name": name, "seed": seed, "sha256": context.gate_sha(name, seed)},
        **git_state(),
        "created_at": now_iso(),
        "data_hashes": bundles[0].hashes,
        "rule": __doc__.split("Selection rule")[1].strip(),
        "engine": engine,
        "chosen": best,
        "trust_sweep": sweep,
        "candidates": rows,
        "source_weights": load_settings()["source_weights"],
    }
    return [write_json(context.folder / "engine_tuning.json", report)]


if __name__ == "__main__":
    run_module(run, __doc__)
