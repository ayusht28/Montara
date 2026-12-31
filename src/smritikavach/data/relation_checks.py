"""Check the relation data against CONTRACTS.md A2. Exit code 1 if a limit is broken.

    python -m smritikavach.data.relation_checks [--dir data/processed]

The word models are fitted on train and scored on val. Test is never scored here.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter
from itertools import combinations
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline

from smritikavach.data.common import PROCESSED, read_jsonl, settings, sha256, write_json, write_jsonl
from smritikavach.data.leakage import near_pairs, norm
from smritikavach.data.relations import CUES, HARD_CASES, LABELS, WORDING, repeated

SPLITS = ("train", "val", "test")
# CONTRACTS.md A2, used until configs/base.yaml has a `relations` entry
MIN_NEW_PER_CASE, FULL = 20, 500  # each hard case can be reported once a split has 500 pairs
LIMITS = {
    "new_only_macro_f1": 0.50,
    "old_only_macro_f1": 0.35,
    "hard_case_share": 0.30,
    "leakage_jaccard": 0.8,
}
VIEWS = {
    "new_only": lambda r: r["new_text"],
    "old_only": lambda r: r["old_text"],
    "both_texts": lambda r: f"{marked(r['old_text'], 'o')} {marked(r['new_text'], 'n')}",
}


def marked(text: str, side: str) -> str:
    return " ".join(f"{side}_{w}" for w in norm(text).split())


def model():
    return make_pipeline(
        TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, token_pattern=r"\w+"),
        LogisticRegression(max_iter=2000),
    )


def word_scores(train: list[dict], val: list[dict]) -> dict[str, dict[str, float]]:
    y, y_val = [r["label"] for r in train], np.array([r["label"] for r in val])
    topics = [r["topic"] for r in train]
    val_topics = np.array([r["topic"] for r in val])
    blocks = [np.flatnonzero(val_topics == t) for t in np.unique(val_topics)]  # whole topics are drawn again
    out = {}
    for name, view in VIEWS.items():
        x = [view(r) for r in train]
        guess = model().fit(x, y).predict([view(r) for r in val])
        rng = np.random.default_rng(0)
        draws = [
            np.concatenate([blocks[i] for i in rng.integers(0, len(blocks), len(blocks))])
            for _ in range(1000)
        ]
        spread = [f1_score(y_val[i], guess[i], average="macro") for i in draws]
        unseen = cross_val_predict(model(), x, y, groups=topics, cv=GroupKFold(10))
        out[name] = {
            "val_macro_f1": round(float(f1_score(y_val, guess, average="macro")), 3),
            "val_interval_95": [round(float(v), 3) for v in np.percentile(spread, [2.5, 97.5])],
            "train_unseen_topics_macro_f1": round(float(f1_score(y, unseen, average="macro")), 3),
        }
    return out


def cue_counts(rows: list[dict]) -> dict[str, dict[str, int]]:
    return {
        cue: {
            label: sum(r["label"] == label and f" {cue} " in f" {norm(r['new_text'])} " for r in rows)
            for label in LABELS
        }
        for cue in CUES
    }


def slot_values(split: str) -> set[str]:
    words = WORDING[split]
    return {norm(v) for t in words.TOPICS.values() for v in t["values"]} | {norm(p) for p in words.PEOPLE}


def template_texts(split: str) -> set[str]:
    words = WORDING[split]
    lists = [x for t in words.TOPICS.values() for k, x in t.items() if isinstance(x, list) and k != "values"]
    return {norm(s) for x in lists for s in x} | {norm(a) for a in words.ASIDES + words.FRAMES}


def leaks(data: dict[str, list[dict]], limit: float) -> list[str]:
    found = []
    for a, b in combinations(SPLITS, 2):
        for name, shared in (
            ("topics", {r["topic"] for r in data[a]} & {r["topic"] for r in data[b]}),
            ("template ids", {r["template_id"] for r in data[a]} & {r["template_id"] for r in data[b]}),
            ("template texts", template_texts(a) & template_texts(b)),
            ("slot values", slot_values(a) & slot_values(b)),
        ):
            if shared:
                found.append(f"{a}/{b} share {name}: {sorted(shared)[:5]}")
        left, right = (
            sorted({(r[k], r[k]) for r in data[s] for k in ("old_text", "new_text")}) for s in (a, b)
        )
        if same := {norm(t) for t, _ in left} & {norm(t) for t, _ in right}:
            found.append(f"{a}/{b} share texts: {sorted(same)[:5]}")
        found += [
            f"{a}/{b} near-duplicate {s:.2f}: {x!r}, {y!r}" for x, y, s in near_pairs(left, right, limit)
        ]
        texts = {}
        for s in (a, b):  # the wording files too, not only the sentences that were drawn
            drawn = {norm(r[k]) for r in data[s] for k in ("old_text", "new_text")}
            texts[s] = " ".join(f" {t} " for t in sorted(drawn | template_texts(s)))
        for own, text in ((a, b), (b, a)):
            if hits := [v for v in slot_values(own) if f" {v} " in texts[text]]:
                found.append(f"slot values of {own} occur in {text}: {sorted(hits)[:5]}")
    return found


def check(data: dict[str, list[dict]], limits: dict, score: bool = True) -> dict:
    failures = leaks(data, limits["leakage_jaccard"])
    counts = {}
    for split, rows in data.items():
        labels = Counter(r["label"] for r in rows)
        hard = Counter(r["hard_case"] for r in rows if r["hard_case"])
        different: list[dict] = []
        for r in rows:
            if not repeated(r, different):
                different.append(r)
        counts[split] = {
            "pairs": len(rows),
            "truly_different": len(different),
            "distinct_old_texts": len({r["old_text"] for r in rows}),
            "distinct_new_texts": len({r["new_text"] for r in rows}),
            "distinct_template_pairs": len({r["template_id"] for r in rows}),
            "topics": len({r["topic"] for r in rows}),
            "labels": dict(sorted(labels.items())),
            "hard_cases": dict(sorted(hard.items())),
            "hard_case_share": round(hard.total() / len(rows), 3),
            "hard_new": dict(
                sorted(Counter(r["hard_case"] or "easy" for r in rows if r["label"] == "NEW").items())
            ),
        }
        if len(set(labels.values())) != 1 or set(labels) != set(LABELS):
            failures.append(f"{split}: classes are not equal: {dict(labels)}")
        if hard.total() / len(rows) < limits["hard_case_share"]:
            failures.append(f"{split}: hard cases below {limits['hard_case_share']}")
        least = MIN_NEW_PER_CASE if len(rows) >= FULL else 1
        if few := [c for c in HARD_CASES if counts[split]["hard_new"].get(c, 0) < least]:
            failures.append(f"{split}: fewer than {least} NEW pairs for {few}")
        if len(different) < len(rows):
            failures.append(f"{split}: {len(rows) - len(different)} pairs are not truly different")
    cues = {split: cue_counts(rows) for split, rows in data.items()}
    for cue, by_label in cues["train"].items():
        failures += [f"train: '{cue}' never occurs in {k}" for k, n in by_label.items() if not n]
    for cue in CUES:
        for label in LABELS:
            if not cues["val"][cue][label] + cues["test"][cue][label]:
                failures.append(f"val and test: '{cue}' never occurs in {label}")
    scores = word_scores(data["train"], data["val"]) if score else {}
    for view in ("new_only", "old_only") if score else ():
        if (got := scores[view]["val_macro_f1"]) > limits[f"{view}_macro_f1"]:
            failures.append(f"word model, {view}: {got} is above {limits[f'{view}_macro_f1']}")
    return {"limits": limits, "counts": counts, "cues": cues, "word_model": scores, "failures": failures}


def log(folder: Path, result: dict) -> None:
    """Keep every val score, also of versions that failed."""
    path = folder / "relation_score_log.jsonl"
    entry = {
        "sha256": {s: sha256(folder / f"relations_{s}.jsonl")[:16] for s in SPLITS},
        "pairs": {s: c["pairs"] for s, c in result["counts"].items()},
        "word_model": result["word_model"],
        "failures": result["failures"],
    }
    rows = read_jsonl(path) if path.exists() else []
    if all(entry["sha256"] != r["sha256"] for r in rows):
        write_jsonl(path, [*rows, entry])


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--dir", type=Path, default=PROCESSED)
    ap.add_argument("--no-scores", action="store_true", help="only the checks that do not look at val scores")
    args = ap.parse_args(argv)
    folder = args.dir
    data = {s: read_jsonl(folder / f"relations_{s}.jsonl") for s in SPLITS}
    result = check(data, LIMITS | settings().get("relations", {}), not args.no_scores)
    if not args.no_scores:
        write_json(folder / "relation_checks.json", result)
        if folder == PROCESSED:  # counts and scores only, no texts: this copy belongs to the results
            write_json(PROCESSED.parents[1] / "results/validation/relation/data_checks.json", result)
        log(folder, result)
    for split, c in result["counts"].items():
        print(split, json.dumps(c))
    print("cues in train", json.dumps(result["cues"]["train"]))
    for view, s in result["word_model"].items():
        print(view, json.dumps(s))
    print("\n".join(f"FAIL {f}" for f in result["failures"]) or "all limits hold")
    return bool(result["failures"])


if __name__ == "__main__":
    raise SystemExit(main())
