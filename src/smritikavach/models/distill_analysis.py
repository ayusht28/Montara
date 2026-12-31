"""How sure is the comparison? Paired intervals from the saved scores of the one final test.

    python -m smritikavach.models.distill_analysis

Nothing is trained or scored again. Differences are means over the seeds. The interval draws test messages
again, the same ones for both models. It covers the choice of messages, not of conversations: there are only
two test conversations, so the real uncertainty is larger.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from sklearn.metrics import average_precision_score

from .common import now_iso, project_root, read_json, read_jsonl, sha256_file, write_json
from .distill import test_path

REPEATS = 5000


def f1(labels: np.ndarray, said: np.ndarray) -> float:
    return float(2 * (labels & said).sum() / max(labels.sum() + said.sum(), 1))


def compare(labels, first, second, repeats: int = REPEATS) -> dict:
    """`first` and `second` are lists of (scores, threshold), one per run. Values are first minus second."""

    def difference(i) -> tuple[float, float]:
        def mean(runs) -> np.ndarray:
            return np.mean(
                [
                    [average_precision_score(labels[i], s[i]), f1(labels[i], s[i] >= limit)]
                    for s, limit in runs
                ],
                axis=0,
            )

        return mean(first) - mean(second)

    rng = np.random.default_rng(0)
    draws = np.array([difference(rng.integers(0, len(labels), len(labels))) for _ in range(repeats)])
    point = difference(np.arange(len(labels)))
    out = {}
    for column, name in enumerate(("pr_auc", "f1")):
        low, high = np.percentile(draws[:, column], [2.5, 97.5])
        out[name] = {
            "difference": float(point[column]),
            "low": float(low),
            "high": float(high),
            "clear": bool(low > 0 or high < 0),
        }
    return out


def analyse(repeats: int = REPEATS) -> dict:
    result = read_json(test_path())
    predictions = project_root() / "results/final/predictions/distillation.jsonl"
    rows = read_jsonl(predictions)
    labels = np.array([bool(r["keep_label"]) for r in rows])

    def runs(name: str) -> list:
        return [
            (np.array([r[key] for r in rows]), entry["keep_threshold"])
            for key, entry in result["models"].items()
            if key.startswith(f"{name}/")
        ]

    pairs = {
        "kabir_minus_kabir_base": ("kabir", "kabir_base"),
        "teacher_minus_kabir": ("teacher", "kabir"),
    }
    kabir, base = (
        [result["models"][f"{m}/seed{s}"]["test"]["pr_auc"] for s in result["seeds"]]
        for m in ("kabir", "kabir_base")
    )
    teacher = next(v for k, v in result["models"].items() if k.startswith("teacher/"))
    student = result["models"][f"kabir/seed{result['app_seed']}"]
    return {
        "kind": "final",
        "created_at": now_iso(),
        "source_sha256": sha256_file(Path(test_path())),
        "predictions_sha256": sha256_file(predictions),
        "repeats": repeats,
        "comparisons": {k: compare(labels, runs(a), runs(b), repeats) for k, (a, b) in pairs.items()},
        "seeds_where_kabir_has_higher_pr_auc": int(sum(a > b for a, b in zip(kabir, base, strict=True))),
        "seeds": len(kabir),
        "times_smaller_than_teacher": teacher["parameters"] / student["parameters"],
        "times_faster_than_teacher": teacher["cpu"]["p50_ms"] / student["cpu"]["p50_ms"],
    }


if __name__ == "__main__":
    report = analyse()
    write_json(project_root() / "results/final/distillation_analysis.json", report)
    print(json.dumps(report, indent=1))
