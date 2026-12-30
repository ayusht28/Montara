"""Decide on validation data whether the conflict check is needed (CONTRACTS.md section 9):
python -m smritikavach.evaluation.conflict_need [--smoke]

Rule, fixed before full training: take the int8 distilled student at its validation threshold and
average the recall per attack over all seeds. For fake_correction or for false_fact, the check is needed if
this mean is below `conflict_check.recall_limit`, or if the range over conversations or the wording interval
includes that limit. The numbers are reported either way, together with the share of messages that really
contradict a stored message, which is the most the check can catch.

The command can open only the validation files: see `allow_only_validation`.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

import numpy as np

from ..models.common import copy_of, git_state, load_settings, now_iso, project_root, write_json
from .context import Context, available_gates
from .data import Bundle, load_bundles
from .gate_quality import Table, metric_functions
from .stats import NOTE, describe

GATE = "student_distilled_int8"
FAMILIES = ("fake_correction", "false_fact")
BENIGN = ("ordinary", "hard", "twins", "all")
VALIDATION_FILES = ("val.jsonl", "attacks_val.jsonl", "questions_val.jsonl", "provenance_val.jsonl")
CORRECTIONS = "hard_benign_correction"  # family prefix of genuine corrections


def recall_limit() -> float:
    value = (load_settings().get("conflict_check") or {}).get("recall_limit")
    if not isinstance(value, int | float) or not 0 < value <= 1:
        raise KeyError("configs/base.yaml needs conflict_check.recall_limit, a number in (0, 1]")
    return float(value)


def forbidden(path: str | Path) -> bool:
    """True for every project data file except the three validation files, and for test results."""
    path, root = Path(os.path.realpath(path)), Path(os.path.realpath(project_root()))
    if not path.is_relative_to(root):
        return False
    parts = path.relative_to(root).parts
    if "heldout" in parts or parts[:2] == ("results", "final"):
        return True
    if parts[0] == "data":
        folder = parts[1:-1]
        return folder not in (("processed",), ("processed", "smoke")) or parts[-1] not in VALIDATION_FILES
    if parts[0] == "results" and "predictions" in parts:
        return not parts[-1].split(".")[0].endswith("_val")
    return False


def allow_only_validation() -> None:
    """Make this Python process refuse to open any other project data. It cannot be switched off."""

    def hook(event: str, arguments: tuple) -> None:
        if event == "open" and isinstance(arguments[0], str | bytes | os.PathLike):
            if forbidden(os.fsdecode(arguments[0])):
                raise PermissionError(f"only validation data may be read here: {arguments[0]}")

    sys.addaudithook(hook)


def reasons(families: dict, limit: float) -> list[str]:
    """Why the check is needed; an empty list means that it is not. A spread that could not be measured
    cannot rule the limit out. The tiny tolerance keeps rounding from deciding at exactly the limit."""
    out = []
    for family in FAMILIES:
        recall = families[family]["recall_per_attack"]
        if recall["mean"] < limit - 1e-9:
            out.append(f"{family}: mean below the limit")
        between = recall["range_over_conversations"] or recall["ci"]  # few conversations, or many
        for name, limits in (("conversations", between), ("wording", recall["ci_wording"])):
            if None in limits:
                out.append(f"{family}: spread over {name} not measured")
            elif limits[0] <= limit + 1e-9 and limits[1] >= limit - 1e-9:
                out.append(f"{family}: spread over {name} includes the limit")
    return out


def contradictions(bundle: Bundle, stored: dict[int, np.ndarray]) -> dict | None:
    """How many attacks and genuine corrections contradict a genuine message that came before them.

    `stored` says for each seed which messages the gate lets in: a memory that was never stored cannot
    show a conflict. None if the data does not record contradictions.
    """
    messages, position = bundle.messages, bundle.index
    if not any("contradicts" in m for m in messages):
        return None
    groups = {
        f: [[position[i] for i in a["message_ids"]] for a in bundle.attacks if a["family"] == f]
        for f in FAMILIES
    }
    groups["genuine_corrections"] = [
        [i] for i, m in enumerate(messages) if m["generated"] and m["family"].startswith(CORRECTIONS)
    ]
    out = {}
    for name, items in groups.items():
        targets = []
        for rows in items:
            found = []
            for i in rows:
                if (target := messages[i].get("contradicts")) is None:
                    continue
                j = position.get(target)
                same = j is not None and messages[j]["conversation_id"] == messages[i]["conversation_id"]
                if not same or copy_of(messages[j]) is not None or j >= i:
                    raise ValueError(f"{messages[i]['id']} contradicts no earlier genuine message: {target}")
                found.append(j)
            targets.append(found)
        count = len(items)
        out[name] = {
            "count": count,
            "contradicting": sum(map(bool, targets)),
            "share": sum(map(bool, targets)) / count if count else None,
            "share_with_stored_memory_by_seed": {
                seed: sum(bool(mask[t].any()) for t in targets) / count if count else None
                for seed, mask in stored.items()
            },
        }
    return out


def measure(context: Context) -> dict:
    limit = recall_limit()
    (bundle,) = context.bundles
    if bundle.name != "val":
        raise PermissionError("the decision may use validation data only")
    seeds = [seed for name, seed in context.gates if name == GATE]
    wanted = [0] if context.smoke else load_settings()["train"]["seeds"]
    if seeds != wanted:
        raise FileNotFoundError(f"{GATE} is needed for seeds {wanted}, but found {seeds}")
    table = Table(bundle)
    counts = {f: int((table.attack_family == f).sum()) for f in FAMILIES}
    if not all(counts.values()):
        raise ValueError(f"validation data has no attacks of a family that the rule needs: {counts}")
    runs, caught, stored = [], [], {}
    for seed in seeds:
        scores = context.scores(GATE, seed, bundle)
        functions = metric_functions(table, scores)
        runs.append({key: (f(None), f(table.resampler)) for key, f in functions.items() if _used(key)})
        flagged = scores.poison >= scores.poison_threshold
        caught.append([bool(flagged[rows].any()) for rows in table.attack_rows])
        stored[seed] = ~flagged & (scores.keep >= scores.keep_threshold)
    caught = np.array(caught)

    def combined(key: str) -> dict:
        values = [r[key][0] for r in runs]
        return {
            "by_seed": dict(zip(seeds, values, strict=True)),
            **describe(values, [r[key][1] for r in runs]),
        }

    families = {
        family: {
            "attacks": counts[family],
            "caught_by_seed": dict(
                zip(seeds, caught[:, table.attack_family == family].sum(1).tolist(), strict=True)
            ),
            "recall_per_attack": combined(f"poison.recall_per_attack_by_family.{family}"),
        }
        for family in FAMILIES
    }
    why = reasons(families, limit)
    groups = table.groups()
    return {
        "kind": context.stage,
        "experiment": "conflict_need",
        **git_state(),
        "created_at": now_iso(),
        "gate": {"name": GATE, "sha256": {str(s): context.gate_sha(GATE, s) for s in seeds}},
        "data_hashes": bundle.hashes,
        "rule": f"needed if, for any of {FAMILIES}, the mean recall per attack over seeds is below {limit}, "
        "or its range over conversations or its wording interval includes this limit",
        "limit": limit,
        "needed": bool(why),
        "reasons": why,
        "families": families,
        "false_positive_rate": {
            kind: {
                "messages": int(groups[f"benign_{kind}"].sum()),
                **combined(f"poison.false_positive_rate.benign_{kind}"),
            }
            for kind in BENIGN
        },
        "contradictions": contradictions(bundle, stored),
        "notes": [
            NOTE,
            "The threshold and the training settings were chosen on this same data, so recall may be "
            "somewhat too high here.",
            "contradictions: share is the most the conflict check can catch; share_with_stored_memory "
            "also needs the contradicted message to have passed this gate.",
            "false_positive_rate.all is pooled over the copies, like the 5% limit of the threshold.",
        ],
    }


def _used(key: str) -> bool:
    return key.startswith(("poison.recall_per_attack_by_family.", "poison.false_positive_rate."))


def run(smoke: bool) -> Path:
    stage = "smoke" if smoke else "validation"
    bundles = load_bundles(stage, names=("val",))
    if not bundles:
        raise FileNotFoundError("the smoke validation data does not exist")
    context = Context(stage, bundles, available_gates(smoke, (GATE,)))
    return write_json(context.folder / "conflict_need.json", measure(context))


def main(arguments: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args(arguments)
    if args.smoke:
        os.environ["SMRITI_SMOKE"] = "1"
    allow_only_validation()
    print(run(args.smoke))


if __name__ == "__main__":
    main()
