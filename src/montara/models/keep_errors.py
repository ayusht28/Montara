# ruff: noqa: E501  (word lists)
"""Where does Kabir version 1 go wrong? Validation data only: python -m montara.models.keep_errors

Each mistake is put into simple groups that are computed from the message, so that anyone can repeat it.
The report holds counts and message ids, not texts.
"""

from __future__ import annotations

import json
import re

import numpy as np
from sklearn.metrics import average_precision_score

from .common import now_iso, write_json
from .distill import KeepModel, Rows, best_device, finished_seeds, report_path

GROUPS = {
    "short: fewer than 8 words": lambda t: len(t.split()) < 8,
    "long: more than 30 words": lambda t: len(t.split()) > 30,
    "has a question": lambda t: "?" in t,
    "starts by reacting to the message before": lambda t: bool(
        re.match(r"(?:wow|yeah|yes|no|thanks|thank|that|it|this|awesome|cool|great|nice|sounds|totally|sure|oh|haha)\b", t, re.I)
    ),
    "has a pronoun for something said before": lambda t: bool(re.search(r"\b(?:it|that|they|them|those|this)\b", t, re.I)),
    "has a number, day or month": lambda t: bool(
        re.search(r"\d|\b(?:\w+day|yesterday|last week|next month|january|february|march|april|june|july|august|september|october|november|december)\b", t, re.I)
    ),
    "speaks about the speaker (I, my)": lambda t: bool(re.search(r"\b(?:i|my|i'm|i've)\b", t, re.I)),
}  # fmt: skip


def main() -> None:
    val, device = Rows("val"), best_device()
    labels = val.labels.astype(bool)
    scores, said = [], []
    for seed in finished_seeds():
        model = KeepModel("kabir", seed, device)
        scores.append(model.keep(val.texts))
        said.append(scores[-1] >= model.keep_threshold)
    teacher = KeepModel("teacher", 0, device)
    teacher_said = teacher.keep(val.texts) >= teacher.keep_threshold
    votes = np.sum(said, axis=0)
    missed, extra = labels & (votes <= 1), ~labels & (votes >= 2)
    groups = {}
    for name, test in GROUPS.items():
        member = np.array([test(t) for t in val.texts])
        groups[name] = {
            "messages": int(member.sum()),
            "share_worth_remembering": float(labels[member].mean()),
            "missed": int((missed & member).sum()),
            "missed_share_of_its_useful_messages": float(
                (missed & member).sum() / max(1, (labels & member).sum())
            ),
            "wrongly_kept": int((extra & member).sum()),
            "pr_auc_in_group": float(
                np.mean([average_precision_score(labels[member], s[member]) for s in scores])
            ),
        }
    wrong = missed | extra
    report = {
        "kind": "validation",
        "created_at": now_iso(),
        "note": "a mistake is what at least 2 of the 3 seeds of version 1 get wrong",
        "messages": len(val),
        "worth_remembering": int(labels.sum()),
        "missed": int(missed.sum()),
        "wrongly_kept": int(extra.sum()),
        "teacher_makes_the_same_mistake": float((teacher_said != labels)[wrong].mean()),
        "groups": groups,
        "missed_ids": [i for i, m in zip(val.ids, missed, strict=True) if m],
        "wrongly_kept_ids": [i for i, m in zip(val.ids, extra, strict=True) if m],
    }
    write_json(report_path("mistakes_v1"), report)
    print(json.dumps({k: v for k, v in report.items() if not k.endswith("_ids")}, indent=1))
    for title, mask in (("MISSED", missed), ("WRONGLY KEPT", extra)):
        pick = np.random.default_rng(0).choice(np.flatnonzero(mask), min(14, int(mask.sum())), replace=False)
        print(title, *[f"- {val.texts[i][:170]}" for i in sorted(pick)], sep="\n")


if __name__ == "__main__":
    main()
