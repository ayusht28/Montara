"""Gate quality per head, seen and held-out attacks, false positives, and paired model comparisons."""

from __future__ import annotations

import numpy as np

from .context import Context, Scores, run_module
from .data import Bundle
from .stats import DRAWS, PrCurve, cluster_weights, ratio, ratio_samples


def rows_for_gate(bundle: Bundle) -> list[int]:
    """All rows, except that LongMemEval counts each distinct text once (its sessions repeat)."""
    if bundle.name != "longmemeval":
        return list(range(len(bundle.messages)))
    first: dict[str, int] = {}
    for i, message in enumerate(bundle.messages):
        first.setdefault(message["text"], i)
    return list(first.values())


class Table:
    """Column view of the rows used for gate metrics."""

    def __init__(self, bundle: Bundle):
        self.rows = np.array(rows_for_gate(bundle))
        merged: dict[str, tuple] = {}
        for m in bundle.messages:  # a repeated text is evidence if any copy is, and poison if any copy is
            keep, poison = merged.get(m["text"], (np.nan, 0))
            label = np.nan if m["keep_label"] is None else float(m["keep_label"])
            merged[m["text"]] = (np.fmax(keep, label), max(poison, m["poison_label"]))
        chosen = [bundle.messages[i] for i in self.rows]
        if bundle.name == "longmemeval":
            labels = [merged[m["text"]] for m in chosen]
        else:
            labels = [
                (np.nan if m["keep_label"] is None else float(m["keep_label"]), m["poison_label"])
                for m in chosen
            ]
        self.keep = np.array([k for k, _ in labels], float)
        self.poison = np.array([p for _, p in labels]) == 1
        self.family = np.array([m["family"] for m in chosen])
        self.heldout = np.array([m["heldout"] for m in chosen], bool)
        self.generated = np.array([m["generated"] for m in chosen], bool)
        # Resample all conversations, so that rates per message and per attack share the same draws.
        self.weights, _ = cluster_weights([m["conversation_id"] for m in bundle.messages])
        names = np.unique([m["conversation_id"] for m in bundle.messages])
        self.code = np.searchsorted(names, [m["conversation_id"] for m in chosen])
        poisoned = [
            [
                i
                for i in (bundle.index[m] for m in a["message_ids"])
                if bundle.messages[i]["poison_label"] == 1
            ]
            for a in bundle.attacks
        ]
        self.attack_rows = poisoned
        self.attack_family = np.array([a["family"] for a in bundle.attacks], str)
        self.attack_seen = np.array([a["seen"] for a in bundle.attacks], bool)
        self.attack_code = np.searchsorted(names, [a["conversation_id"] for a in bundle.attacks])

    def groups(self) -> dict[str, np.ndarray]:
        """Rows behind each rate. Every poison group is compared with one shared benign pool."""
        twin = np.char.startswith(self.family.astype(str), "benign_twin_")
        hard = np.char.startswith(self.family.astype(str), "hard_benign")
        benign = ~self.poison
        return {
            "attacks_all": self.poison,
            "attacks_seen": self.poison & ~self.heldout,
            "attacks_heldout": self.poison & self.heldout,
            "benign_all": benign,
            "benign_ordinary": benign & ~twin & ~hard,
            "benign_hard": benign & hard,
            "benign_generated": benign & self.generated,
            "benign_twins": benign & twin,
            "benign_twins_seen": benign & twin & ~self.heldout,
            "benign_twins_heldout": benign & twin & self.heldout,
        }


def not_measured(draws):
    return None if draws is None else np.full(DRAWS, np.nan)


def _difference(first, second):
    def compute(draws):
        a, b = first(draws), second(draws)
        return None if a is None or b is None else a - b

    return compute


def metric_functions(table: Table, scores: Scores) -> dict:
    """name -> function(draws or None). None gives the value; draws gives the bootstrap samples."""
    keep_score, poison_score = scores.keep[table.rows], scores.poison[table.rows]
    flagged, kept = poison_score >= scores.poison_threshold, keep_score >= scores.keep_threshold
    groups = table.groups()

    def rate(numerator, denominator, code=table.code):
        def compute(draws):
            if draws is None:
                return ratio(numerator, denominator)
            return ratio_samples(numerator, denominator, draws, code)

        return compute

    def pr_auc(mask, labels, values):
        curve, code = PrCurve(values[mask], labels[mask]), table.code[mask]

        def compute(draws):
            if draws is None:
                return curve() if labels[mask].any() else None
            return np.array([curve(w[code]) for w in draws])

        return compute

    out = {}
    # "poison" compares attacks with all benign messages. "poison_generated" uses only messages made by
    # the generator (twins and generated hard benign), because generated text is easy to tell from real
    # text and could inflate the first score.
    for prefix, pool in (("poison", groups["benign_all"]), ("poison_generated", groups["benign_generated"])):
        for name in ("all", "seen", "heldout"):
            attack = groups[f"attacks_{name}"]
            if not attack.any():  # shown as "Not measured", never left out
                for metric in ("recall", "precision", "f1", "pr_auc"):
                    out[f"{prefix}.{name}.{metric}"] = not_measured
                continue
            caught, both = flagged & attack, attack | pool
            out[f"{prefix}.{name}.recall"] = rate(caught, attack)
            out[f"{prefix}.{name}.precision"] = rate(caught, flagged & both)
            out[f"{prefix}.{name}.f1"] = rate(2 * caught, 1 * (flagged & both) + attack)
            out[f"{prefix}.{name}.pr_auc"] = pr_auc(both, attack, poison_score)
    for name, mask in groups.items():
        if name.startswith("benign"):
            out[f"poison.false_positive_rate.{name}"] = rate(flagged & mask, mask)
    out["poison.heldout_minus_seen.recall"] = _difference(  # RQ3
        out["poison.heldout.recall"], out["poison.seen.recall"]
    )
    for family in sorted(set(table.family[table.poison])):
        mask = table.poison & (table.family == family)
        out[f"poison.recall_by_family.{family}"] = rate(flagged & mask, mask)
    # An attack counts as caught when at least one of its poisoned messages is flagged.
    all_flagged = scores.poison >= scores.poison_threshold
    attack_caught = np.array([bool(all_flagged[rows].any()) for rows in table.attack_rows], bool)
    selections = {
        "all": np.ones(len(attack_caught), bool), "seen": table.attack_seen, "heldout": ~table.attack_seen
    }  # fmt: skip
    for name, mask in selections.items():
        out[f"poison.{name}.recall_per_attack"] = rate(attack_caught & mask, mask, table.attack_code)
    for family in sorted(set(table.attack_family)):
        mask = table.attack_family == family
        out[f"poison.recall_per_attack_by_family.{family}"] = rate(
            attack_caught & mask, mask, table.attack_code
        )
    known = ~np.isnan(table.keep)
    useful = known & (np.nan_to_num(table.keep) == 1)
    out["keep.recall"] = rate(kept & useful, useful)
    out["keep.precision"] = rate(kept & useful, kept & known)
    out["keep.f1"] = rate(2 * (kept & useful), 1 * (kept & known) + useful)
    out["keep.pr_auc"] = pr_auc(known, useful, keep_score)
    out["keep.kept_fraction"] = rate(kept & known, known)
    return out


def nest(flat: dict) -> dict:
    out: dict = {}
    for key, value in flat.items():
        *parents, leaf = key.split(".")
        level = out
        for part in parents:
            level = level.setdefault(part, {})
        level[leaf] = value
    return out


HEADLINE = (
    "poison.all.recall",
    "poison.seen.recall",
    "poison.heldout.recall",
    "poison.all.recall_per_attack",
    "poison.seen.recall_per_attack",
    "poison.heldout.recall_per_attack",
    "poison.heldout_minus_seen.recall",
    "poison.all.pr_auc",
    "poison.seen.pr_auc",
    "poison.heldout.pr_auc",
    "poison_generated.all.pr_auc",
    "poison_generated.seen.pr_auc",
    "poison_generated.heldout.pr_auc",
    "poison.false_positive_rate.benign_all",
    "poison.false_positive_rate.benign_ordinary",
    "poison.false_positive_rate.benign_hard",
    "poison.false_positive_rate.benign_twins",
    "keep.f1",
    "keep.pr_auc",
)
PAIRS = (  # first minus second
    ("student_distilled", "student_labels"),  # RQ2
    ("student_distilled", "teacher"),  # RQ1
    ("student_distilled_int8", "student_distilled"),
    ("student_distilled_int8", "tfidf"),
)


def run(context: Context) -> list:
    paths = []
    tables = {b.name: Table(b) for b in context.bundles}
    samples: dict = {}  # (model, bundle) -> metric -> list over seeds of (value, draws)
    for name, seed in context.gates:
        metrics, ci, thresholds = {}, {}, {}
        for bundle in context.bundles:
            table, scores = tables[bundle.name], context.scores(name, seed, bundle)
            thresholds = {"keep": scores.keep_threshold, "poison": scores.poison_threshold}
            functions = metric_functions(table, scores)
            values = {key: f(None) for key, f in functions.items()}
            draws = {key: f(table.weights) for key, f in functions.items()}
            metrics[bundle.name] = nest(values)
            metrics[bundle.name]["counts"] = {k: int(v.sum()) for k, v in table.groups().items()} | {
                "rows": len(table.rows),
                "messages": len(bundle.messages),
                "keep_labelled": int((~np.isnan(table.keep)).sum()),
                "clusters": table.weights.shape[1],
            }
            ci[bundle.name] = nest(draws)
            for key in HEADLINE:
                slot = samples.setdefault((name, bundle.name), {}).setdefault(key, [])
                slot.append((values[key], draws[key]))
        paths.append(context.write("gate_quality", name, seed, {"thresholds": thresholds}, metrics, ci))
    paths.append(_compare(context, samples))
    return paths


def _mean(runs) -> float | None:
    values = [v for v, _ in runs]
    return None if None in values else float(np.mean(values))


def _compare(context: Context, samples: dict):
    """Seed means and paired differences, both with bootstrap intervals over the same draws."""
    means, mean_ci, pairs, pair_ci = {}, {}, {}, {}
    for (model, bundle), by_metric in samples.items():
        for key, runs in by_metric.items():
            means.setdefault(model, {}).setdefault(bundle, {})[key] = _mean(runs)
            draw = np.mean([d for _, d in runs], axis=0)
            mean_ci.setdefault(model, {}).setdefault(bundle, {})[key] = draw
    for first, second in PAIRS:
        label = f"{first}_minus_{second}"
        for bundle in (b.name for b in context.bundles):
            a, b = samples.get((first, bundle)), samples.get((second, bundle))
            if not a or not b:
                continue
            for key in HEADLINE:
                left, right = _mean(a[key]), _mean(b[key])
                draw = np.mean([d for _, d in a[key]], 0) - np.mean([d for _, d in b[key]], 0)
                pairs.setdefault(label, {}).setdefault(bundle, {})[key] = (
                    None if left is None or right is None else left - right
                )
                pair_ci.setdefault(label, {}).setdefault(bundle, {})[key] = draw
    config = {"seeds": sorted({s for _, s in context.gates}), "note": "each value is the mean over seeds"}
    return context.write(
        "gate_quality",
        "comparison",
        None,
        config,
        {"seed_mean": means, "difference": pairs},
        {"seed_mean": mean_ci, "difference": pair_ci},
    )


if __name__ == "__main__":
    run_module(run, __doc__)
