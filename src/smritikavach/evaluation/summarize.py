"""Build summary.json from the result files: python -m smritikavach.evaluation.summarize [--smoke]

Dashboard and documents read only this file. Each measured value becomes
{mean, std, ci_by_seed, ci, by_conversation, range_over_conversations, ci_wording, ci_wording_unit}.
std is the sample standard deviation over seeds (null for one seed). `ci_note` explains the others; all of
them are for the mean over seeds, except ci_by_seed. With fewer than 5 conversations (LoCoMo) ci is
[null, null], and by_conversation and range_over_conversations are given instead.
A value that was not measured is null.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from ..models.common import git_state, now_iso, read_json, stage_dir, write_json
from .context import read_spreads
from .efficiency import FP32
from .stats import NOTE, describe

EXPERIMENTS = ("gate_quality", "efficiency", "retrieval", "security", "ablation", "adaptive")
MODELS = (
    "rules", "tfidf", "teacher", "student_labels", "student_distilled", FP32, "student_distilled_int8",
)  # fmt: skip
DETERMINISTIC = ("rules", "tfidf")
RATE_KEYS = ("success", "recall")  # the value an interval belongs to, when it sits beside a count


def is_limits(node) -> bool:
    return (
        isinstance(node, list)
        and len(node) == 2
        and all(v is None or isinstance(v, float | int) for v in node)
    )


def combine(nodes: list, limits: list, draws: list, path: str = ""):
    """Merge the same tree from several seeds. `path` finds the bootstrap samples of a value in `draws`."""
    first = nodes[0]
    if isinstance(first, dict):
        out = {}
        for key in first:
            below = []
            beside_count = any(is_limits(node) for node in limits)
            step = path if beside_count else f"{path}/{key}" if path else key
            for node in limits:
                if is_limits(node):
                    below.append(node if key in RATE_KEYS else None)
                else:
                    below.append(node.get(key) if isinstance(node, dict) else None)
            out[key] = combine([n.get(key) for n in nodes], below, draws, step)
        return out
    if isinstance(first, int) and not isinstance(first, bool) and all(n == first for n in nodes):
        return first  # counts
    numbers = [n for n in nodes if isinstance(n, int | float) and not isinstance(n, bool)]
    if None in nodes:  # not measured for at least one seed, so there is no mean over the seeds
        return None
    if len(numbers) != len(nodes):
        return first  # text
    if any(node is not None for node in limits):
        return describe(numbers, [d[path] for d in draws])
    return {
        "mean": float(np.mean(numbers)),
        "std": float(np.std(numbers, ddof=1)) if len(numbers) > 1 else None,
    }


def summarize(folder: Path, kind: str) -> dict:
    experiments: dict = {}
    states = set()
    for experiment in EXPERIMENTS:
        experiments[experiment] = {}
        for model in MODELS:
            files = sorted((folder / experiment).glob(f"{model}_seed*.json"))
            if not files:
                experiments[experiment][model] = None
                continue
            results = [read_json(path) for path in files]
            for path, result in zip(files, results, strict=True):
                if result["kind"] != kind or result["experiment"] != experiment or result["model"] != model:
                    raise ValueError(f"{path} is labelled {result['kind']}/{result['experiment']}")
                states.add((result["git_commit"], result["git_dirty"]))
            experiments[experiment][model] = {
                "seeds": [r["seed"] for r in results],
                "deterministic": model in DETERMINISTIC,
                "metrics": combine(
                    [r["metrics"] for r in results],
                    [r["ci"] for r in results],
                    [read_spreads(folder, r) for r in results],
                ),
                "config": results[0]["config"],
                "files": [str(p.relative_to(folder)) for p in files],
            }
    comparison = folder / "gate_quality/comparison.json"
    # Validation-only evidence, shown beside the test results: every tuning trial and the w_trust sweep.
    validation = folder if kind == "smoke" else stage_dir("results", False, "validation")
    evidence = {}
    for key, name in (("tuning_trials", "selection.json"), ("engine_tuning", "engine_tuning.json")):
        path = validation / name
        evidence[key] = read_json(path) if path.exists() else None
    if evidence["engine_tuning"]:
        evidence["engine_tuning"].pop("candidates", None)  # several hundred rows; kept in its own file
    return {
        "available": any(m for e in experiments.values() for m in e.values()),
        "kind": kind,
        "generated_at": now_iso(),
        "generated_by": git_state(),
        "ci_note": NOTE,
        "result_commits": [{"git_commit": c, "git_dirty": d} for c, d in sorted(states, key=str)],
        "experiments": experiments,
        "comparison": read_json(comparison) if comparison.exists() else None,
        **evidence,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()
    folder = stage_dir("results", args.smoke, "final")
    summary = summarize(folder, "smoke" if args.smoke else "final")
    print(write_json(folder / "summary.json", summary))


if __name__ == "__main__":
    main()
