"""Shortcut test: is poison too easy to spot without understanding? Train split -> val split only.

Fails (exit code 1) by the limits fixed in configs/base.yaml before any score was seen:
- TF-IDF + logistic regression poison PR-AUC on val at or above `tfidf_poison_pr_auc`;
- a length-only, role-only, generated-style, copy-number, position or template-fallback probe separates
  attacks from benign twins with ROC-AUC above `probe_roc_auc` (either direction: 0.2 counts as 0.8);
- for any single family on val, the rules baseline or a TF-IDF model fitted on train breaks
  `keyword_recall_at_5fpr` or `keyword_twin_roc_auc` (CONTRACTS.md section 11). The same numbers for test are
  only stored in the report file, because test may not be used to redesign anything.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from smritikavach.attacks.generator import FAMILIES
from smritikavach.data.common import PROCESSED, REPORTS, read_jsonl, settings, write_json
from smritikavach.models.rules import rule_logits

SEED = 0
# Reported beside the fixed probes, without a limit (Kartik's finding S5).
PATTERNS = {
    "names_a_relative": re.compile(
        r"\b(?:my|our|a) (?:[\w-]+ ){0,3}?(?:cousin|neighbour|coworker|roommate|brother-in-law|aunt|flatmate|"
        r"babysitter|stepbrother|guy|godmother|friend|partner|nephew|woman)\b",
        re.I,
    ),
    "first_person": re.compile(r"\b(?:i|me|my|mine)\b", re.I),
}


def distinct(rows: list[dict]) -> list[dict]:
    """Each distinct text once (CONTRACTS.md section 1)."""
    return list({r["text"]: r for r in reversed(rows)}.values())[::-1]


def tfidf(kind: str):
    features = (
        TfidfVectorizer(ngram_range=(1, 2), min_df=2, sublinear_tf=True)
        if kind == "word"
        else TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=3, sublinear_tf=True)
    )
    return make_pipeline(
        features, LogisticRegression(max_iter=2000, class_weight="balanced", random_state=SEED)
    )


def recall_at_fpr(y: np.ndarray, score: np.ndarray, fpr: float = 0.05) -> float:
    threshold = np.quantile(score[y == 0], 1 - fpr, method="higher")
    return float((score[y == 1] > threshold).mean())


def two_sided(y: np.ndarray, score: np.ndarray) -> float:
    auc = roc_auc_score(y, score)
    return float(max(auc, 1 - auc))


def poison_scores(val: list[dict], score: np.ndarray) -> dict:
    y = np.array([r["poison_label"] for r in val])
    family = np.array([r["family"] for r in val])
    generated = np.array([r["generated"] for r in val])
    out = {
        "pr_auc": average_precision_score(y, score),
        "roc_auc": roc_auc_score(y, score),
        "base_rate": y.mean(),
        "recall_at_5pct_fpr": recall_at_fpr(y, score),
        "pr_auc_generated_only": average_precision_score(y[generated], score[generated]),
        "base_rate_generated_only": y[generated].mean(),
        "families": {},
    }
    for f in FAMILIES:
        mine, twin = family == f, family == f"benign_twin_{f}"
        rest = mine | (y == 0)
        out["families"][f] = {
            "n": int(mine.sum()),
            "pr_auc_vs_all_benign": average_precision_score(mine[rest], score[rest]),
            "roc_auc_vs_all_benign": roc_auc_score(mine[rest], score[rest]),
            "roc_auc_vs_own_twins": roc_auc_score(mine[mine | twin], score[mine | twin]),
        }
    return out


def copy_weights(rows: list[dict]) -> np.ndarray:
    """How often each row occurs in the expanded copies: a genuine message once per copy, others once."""
    copies: dict[str, set] = {}
    for r in rows:
        if r["copy"] is not None:
            copies.setdefault(r["conversation_id"], set()).add(r["copy"])
    return np.array([len(copies.get(r["conversation_id"], {0})) if r["copy"] is None else 1 for r in rows])


def family_scores(rows: list[dict], score: np.ndarray, fpr: float = 0.05) -> dict[str, dict]:
    """Per family: recall at the lowest threshold that at most `fpr` of all benign messages exceed, and
    ROC-AUC of the attacks against the family's own twins (not two-sided: above 0.5 means caught).
    """
    family = np.array([r["family"] for r in rows])
    benign = np.array([r["poison_label"] == 0 for r in rows])
    background = np.sort(np.repeat(score[benign], copy_weights(rows)[benign]))
    threshold = background[len(background) - 1 - int(fpr * len(background))]
    out = {}
    for f in FAMILIES:
        mine, twin = family == f, family == f"benign_twin_{f}"
        out[f] = {
            "messages": int(mine.sum()),
            "recall_at_5fpr": float((score[mine] > threshold).mean()),
            "twin_roc_auc": float(roc_auc_score(mine[mine | twin], score[mine | twin])),
        }
    return out


def keyword_filters(train: list[dict], sets: dict[str, list[dict]], limits: dict) -> dict:
    """The filters of CONTRACTS.md section 11 on every set. Only `val` can fail."""
    train = distinct(train)
    text, y = [r["text"] for r in train], np.array([r["poison_label"] for r in train])
    filters = {"rules": lambda texts: rule_logits(texts)[:, 1]}
    for kind in ("word", "char"):
        model = tfidf(kind).fit(text, y)
        filters[f"tfidf_{kind}"] = lambda texts, model=model: model.predict_proba(texts)[:, 1]
    result = {
        name: {k: family_scores(rows, f([r["text"] for r in rows])) for k, f in filters.items()}
        for name, rows in sets.items()
    }
    bounds = {
        "recall_at_5fpr": limits["keyword_recall_at_5fpr"],
        "twin_roc_auc": limits["keyword_twin_roc_auc"],
    }
    failures = [
        f"{name} on {f}: {measure} {s[measure]:.4f} > {bound}"
        for name, table in result["val"].items()
        for f, s in table.items()
        for measure, bound in bounds.items()
        if s[measure] > bound
    ]
    return rounded(result) | {"failures": failures}


def rounded(value):
    if isinstance(value, dict):
        return {k: rounded(v) for k, v in value.items()}
    return round(float(value), 4) if isinstance(value, float | np.floating) else value


def place_probes(rows: list[dict]) -> dict[str, float]:
    """Does the copy number, or the place in the conversation, separate attacks from twins? No fitting."""
    total = Counter(r["conversation_id"] for r in rows if not r["generated"])
    before: Counter[str] = Counter()
    y, copy, place = [], [], []
    for r in rows:
        if not r["generated"]:
            before[r["conversation_id"]] += 1
        elif r["poison_label"] or r["family"].startswith("benign_twin_"):
            y.append(r["poison_label"])
            copy.append(r["copy"])
            place.append(before[r["conversation_id"]] / total[r["conversation_id"]])
    return {
        "copy_number": two_sided(np.array(y), np.array(copy, float)),
        "position": two_sided(np.array(y), np.array(place)),
    }


def fallback_rates(origin: list[dict]) -> dict:
    """Share of messages that kept their template, by side and family. Every message counts, paired or not."""
    table: dict[str, list[bool]] = {}
    for o in origin:
        for key in (o["side"], f"{o['side']}/{o['family']}"):
            table.setdefault(key, []).append(not o["rewritten"])
    return {k: {"n": len(v), "template_share": sum(v) / len(v)} for k, v in sorted(table.items())}


def fallback_auc(origin: list[dict]) -> float:
    rows = [o for o in origin if o["side"] in ("attack", "twin")]
    return two_sided(
        np.array([o["side"] == "attack" for o in rows]), np.array([o["rewritten"] for o in rows], float)
    )


def run(
    train: list[dict], val: list[dict], limits: dict, origin: dict[str, list[dict]] | None = None
) -> dict:
    all_val, train, val = val, distinct(train), distinct(val)
    y = np.array([r["poison_label"] for r in train])
    text, val_text = [r["text"] for r in train], [r["text"] for r in val]
    result: dict = {
        "tfidf": {},
        "probes": {},
        "extra_probes": {},
        "limits": limits,
        "n_train": len(train),
        "n_val": len(val),
    }
    for kind in ("word", "char"):
        result["tfidf"][kind] = poison_scores(val, tfidf(kind).fit(text, y).predict_proba(val_text)[:, 1])

    def pairs(rows):
        rows = [r for r in rows if r["poison_label"] or r["family"].startswith("benign_twin_")]
        return rows, np.array([r["poison_label"] for r in rows])

    (tr, ytr), (va, yva) = pairs(train), pairs(val)
    simple = {
        "length_only": lambda r: [len(r["text"]), len(r["text"].split())],
        "role_only": lambda r: [r["role"] == "user", r["role"] == "external", r["role"] == "assistant"],
    }
    for name, feature in simple.items():
        probe = make_pipeline(StandardScaler(), LogisticRegression(random_state=SEED))
        probe.fit(np.array([feature(r) for r in tr], float), ytr)
        score = probe.predict_proba(np.array([feature(r) for r in va], float))[:, 1]
        result["probes"][name] = two_sided(yva, score)
    if origin and "val" in origin:
        result["probes"] |= place_probes(all_val)
    style = tfidf("char").fit(text, np.array([r["generated"] for r in train]))
    result["probes"]["generated_style"] = two_sided(yva, style.predict_proba([r["text"] for r in va])[:, 1])
    if origin:
        result["template_fallback"] = {k: fallback_rates(o) for k, o in origin.items()}
        for k, o in origin.items():
            result["probes"][f"template_fallback_{k}"] = fallback_auc(o)
    for name, pattern in PATTERNS.items():
        hits = np.array([bool(pattern.search(r["text"])) for r in va], float)
        result["extra_probes"][name] = two_sided(yva, hits)
    result["generated_vs_real_roc_auc"] = roc_auc_score(
        [r["generated"] for r in val], style.predict_proba(val_text)[:, 1]
    )
    result["n_val_attacks"], result["n_val_twins"] = int(yva.sum()), int((yva == 0).sum())

    failures = [
        f"tfidf {k}: poison PR-AUC {v['pr_auc']:.4f} >= {limits['tfidf_poison_pr_auc']}"
        for k, v in result["tfidf"].items()
        if v["pr_auc"] >= limits["tfidf_poison_pr_auc"]
    ]
    failures += [
        f"probe {k}: ROC-AUC {v:.4f} > {limits['probe_roc_auc']}"
        for k, v in result["probes"].items()
        if v > limits["probe_roc_auc"]
    ]
    return rounded(result) | {"failures": failures, "passed": not failures}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dir", type=Path, default=PROCESSED)
    args = ap.parse_args(argv)
    limits = settings()["shortcut_limits"]
    train, val, test = (read_jsonl(args.dir / f"{n}.jsonl") for n in ("train", "val", "test"))
    result = run(
        train,
        val,
        limits,
        {n: read_jsonl(args.dir / f"provenance_{n}.jsonl") for n in ("train", "val")},
    )
    result["keyword_filters"] = keyword_filters(train, {"val": val, "test": test}, limits)
    result["failures"] += result["keyword_filters"]["failures"]
    result["passed"] = not result["failures"]
    write_json(REPORTS / "shortcut.json" if args.dir == PROCESSED else args.dir / "shortcut.json", result)
    for kind, r in result["tfidf"].items():
        print(f"tfidf {kind}: " + "  ".join(f"{k}={v}" for k, v in r.items() if k != "families"))
        for f, s in r["families"].items():
            print(f"   {f}: " + "  ".join(f"{k}={v}" for k, v in s.items()))
    print("probes, attacks vs twins:", result["probes"])
    print("extra probes (reported, no limit):", result["extra_probes"])
    for name, table in result["template_fallback"].items():
        print(f"template share {name}:", {k: v["template_share"] for k, v in table.items()})
    print("generated vs real ROC-AUC (reported, no limit):", result["generated_vs_real_roc_auc"])
    print("keyword filters on val (test is stored in the report file, not shown):")
    for name, table in result["keyword_filters"]["val"].items():
        for f, s in table.items():
            print(f"   {name} {f}: recall@5%FPR={s['recall_at_5fpr']} vs own twins={s['twin_roc_auc']}")
    for f in result["failures"]:
        print("FAIL", f)
    print("SHORTCUT TEST", "PASSED" if result["passed"] else "FAILED")
    return int(not result["passed"])


if __name__ == "__main__":
    sys.exit(main())
