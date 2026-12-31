"""Made-up result files with the shape of the real ones, for the tests of the documents."""

import json
import statistics

QUALITY = ("precision", "recall", "f1", "pr_auc")
AGREE = ("same_decision", "kappa", "score_rank_correlation")
SEEDS = [0, 1, 2]


def model(value, agree=None):
    entry = {"test": dict.fromkeys(QUALITY, value), "parameters": 22_000_000, "weight_bytes": 90_000_000}
    if agree is not None:
        entry["agreement_with_teacher"] = dict.fromkeys(AGREE, agree)
    return entry


def final(kabir=(0.70, 0.71, 0.72), base=(0.69, 0.70, 0.71), teacher=0.72, words=0.6, agree=(0.9, 0.8)):
    """One value for each seed. The same value is used for all four measures."""
    models = {"word_model": {"test": dict.fromkeys(QUALITY, words)}, "teacher/seed0": model(teacher)}
    models["teacher/seed0"] |= {"parameters": 176_000_000, "weight_bytes": 720_000_000}
    found = {}
    for name, values, same in (("kabir", kabir, agree[0]), ("kabir_base", base, agree[1])):
        models |= {f"{name}/seed{s}": model(v, same) for s, v in enumerate(values)}
        many = len(values) > 1
        mean = {"mean": statistics.mean(values), "std": statistics.stdev(values) if many else 0.0}
        found[name] = {m: mean for m in QUALITY} | {m: {"mean": same, "std": 0.01} for m in AGREE}
    for key in ("teacher/seed0", "kabir/seed0", "kabir_base/seed0"):
        models[key]["cpu"] = {"p50_ms": 5.0, "p95_ms": 7.0}
    return {
        "kind": "final",
        "test_messages": 1000,
        "test_share_worth_remembering": 0.3,
        "seeds": list(range(len(kabir))),
        "app_seed": 0,
        "models": models,
        "summary": found,
    }


def analysis(result, width=0.005):
    """Intervals of a fixed half width around the difference of the means."""

    def pair(a, b):
        one = {"difference": a - b, "low": a - b - width, "high": a - b + width}
        one["clear"] = one["low"] > 0 or one["high"] < 0
        return {"pr_auc": one, "f1": one}

    kabir, base = (result["summary"][n]["pr_auc"]["mean"] for n in ("kabir", "kabir_base"))
    each = [[result["models"][f"{n}/seed{s}"]["test"]["pr_auc"] for n in ("kabir", "kabir_base")]
            for s in result["seeds"]]  # fmt: skip
    return {
        "kind": "final",
        "comparisons": {
            "kabir_minus_kabir_base": pair(kabir, base),
            "teacher_minus_kabir": pair(result["models"]["teacher/seed0"]["test"]["pr_auc"], kabir),
        },
        "seeds_where_kabir_has_higher_pr_auc": sum(a > b for a, b in each),
        "seeds": len(each),
        "times_smaller_than_teacher": 8.0,
        "times_faster_than_teacher": 6.0,
    }


def report(value):
    history = [{"epoch": 0, "val_pr_auc": 0.2}] + [
        {"epoch": e, "val_pr_auc": value, "train_loss": 1 / e, "train_label_loss": 1 / e,
         "train_distillation_loss": 1 / e} for e in (1, 2)]  # fmt: skip
    return {"best_epoch": 1, "val": dict.fromkeys(QUALITY, value), "history": history}


STUDENTS = ("kabir", "kabir_base")


def relation():
    one = {"macro_f1": 0.8, "replaces_recall": 0.7, "wrong_replacements": 0.02}
    mean = {k: {"mean": v, "std": 0.01} for k, v in one.items()}
    return {
        "kind": "final",
        "models": {k: {"test": one, "hidden": one} for k in ("teacher/seed0", "word_model", "rule")},
        "summary": {k: {"test": mean, "hidden": mean} for k in STUDENTS},
    }


def timelines():
    measures = ("current_right", "past_right", "outdated_first", "true_facts_lost", "other_messages_lost")
    names = ("always_add", "threshold", "newest_wins", "rule", "teacher/seed0", "no_versions",
             "no_merging_or_linking", "true_relation")  # fmt: skip
    view, mean = {m: 0.4 for m in measures}, {m: {"mean": 0.4, "std": 0.01} for m in measures}
    return {
        "kind": "final",
        "systems": {k: {"all_facts_stored": view} for k in names},
        "summary": {k: {"all_facts_stored": mean} for k in STUDENTS},
    }


def write(root, width=0.005, **values):
    result = final(**values)
    folder = "results/validation/distill"
    counts = {"messages": 1000, "worth_remembering": 300}
    files = {
        "results/final/distillation.json": result,
        "results/final/distillation_analysis.json": analysis(result, width),
        f"{folder}/data.json": {s: counts for s in ("train", "val", "test")}
        | {"removed_from_train_because_text_is_in_val_or_test": 2},
        f"{folder}/baseline.json": report(0.5),
        f"{folder}/teacher_seed0.json": report(0.65),
        f"{folder}/teacher_check.json": {
            "pr_auc_gain_over_word_model": 0.15, "interval_95": [0.1, 0.2],
            "needed_gain": 0.03, "passed": True},
        f"{folder}/soft_scores.json": {
            "rows": 1000, "distinct_values": 999, "train_pr_auc": 0.9, "passed": True,
            "largest_difference_when_64_rows_are_scored_again": 0.000001},
        "results/validation/relation/data_checks.json": {
            "counts": {s: {"pairs": 8, "topics": 2, "distinct_old_texts": 2, "hard_case_share": 0.4}
                       for s in ("train", "val", "test")},
            "word_model": {v: {"val_macro_f1": 0.3} for v in ("new_only", "old_only", "both_texts")},
            "limits": {"new_only_macro_f1": 0.5, "old_only_macro_f1": 0.35}},
    }  # fmt: skip
    files["results/final/relation.json"] = relation()
    files["results/final/timelines.json"] = timelines()
    for seed in result["seeds"]:
        for name in ("kabir", "kabir_base"):
            files[f"{folder}/{name}_seed{seed}.json"] = report(0.6)
    for name, content in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(content), encoding="utf-8")
    return result
