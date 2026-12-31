"""Distillation for the relation between an old memory and a new message: NEW, SAME, ADDS_DETAIL, REPLACES.

    python -m montara.models.distill_relation baseline | teacher | soft | students | freeze | test

The same design as `distill.py`, with four classes instead of one yes/no score:

    L = alpha * T^2 * KL(teacher_T || student_T) + (1 - alpha) * CE(labels, student)

REPLACES needs a high probability, because a wrong one hides a true fact. The limit is chosen on val: the
highest recall with at most `max_wrong_replacements` of the other pairs called REPLACES.
"""

from __future__ import annotations

import argparse
import json
import logging
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import torch
from scipy.optimize import minimize_scalar
from scipy.special import log_softmax, softmax
from sklearn.metrics import cohen_kappa_score, f1_score

from .common import (
    git_state,
    load_settings,
    now_iso,
    power_source,
    project_root,
    read_json,
    read_jsonl,
    set_seed,
    sha256_file,
    sha256_json,
    write_json,
)
from .dataset import epoch_batches, pad
from .distill import best_device, check_frozen, display_name
from .encoder import load_model, load_pretrained, save_model

log = logging.getLogger("relation")
LABELS = ("NEW", "SAME", "ADDS_DETAIL", "REPLACES")
REPLACES = LABELS.index("REPLACES")
TEACHER_NOT_BETTER = 4


def data_path(split: str) -> Path:
    folder = "heldout/relations" if split == "hidden" else f"processed/relations_{split}"
    return project_root() / f"data/{folder}.jsonl"


def model_folder(name: str, seed: int) -> Path:
    return project_root() / "checkpoints/relation" / name / f"seed{seed}"


def report_path(name: str) -> Path:
    return project_root() / "results/validation/relation" / f"{name}.json"


def test_path() -> Path:
    return project_root() / "results/final/relation.json"


class Pairs:
    def __init__(self, split: str):
        self.rows = read_jsonl(data_path(split))
        self.pairs = [(r["old_text"], r["new_text"]) for r in self.rows]
        self.labels = np.array([LABELS.index(r["label"]) for r in self.rows])
        self.key = sha256_json([[r["pair_id"], *p] for r, p in zip(self.rows, self.pairs, strict=True)])

    def __len__(self) -> int:
        return len(self.rows)


# ---- scoring --------------------------------------------------------------------------------------
def tokenise(tokenizer, pairs) -> list[list[int]]:
    """Old memory, separator, new message. The longer side is cut first when both do not fit."""
    old, new = zip(*pairs, strict=True)
    limit = load_settings()["train"]["max_length"]
    return tokenizer(list(old), list(new), truncation="longest_first", max_length=limit)["input_ids"]


def logits_of(model, tokenizer, pairs, device: str, batch_size: int = 32) -> np.ndarray:
    sequences = tokenise(tokenizer, pairs)
    limit = load_settings()["train"]["max_length"]
    out = np.empty((len(pairs), len(LABELS)))
    order = np.argsort([-len(s) for s in sequences], kind="stable")
    model.eval()
    with torch.inference_mode():
        for start in range(0, len(order), batch_size):
            index = order[start : start + batch_size]
            batch = pad([sequences[i] for i in index], tokenizer.pad_token_id, limit)
            out[index] = model(**{k: v.to(device) for k, v in batch.items()}).float().cpu().numpy()
    if not np.isfinite(out).all():
        raise FloatingPointError("the model produced a score that is not finite")
    return out


def fit_temperature(logits: np.ndarray, labels: np.ndarray) -> float:
    """One number that makes the probabilities honest on val; it never changes the order of the classes."""
    rows = np.arange(len(labels))
    found = minimize_scalar(
        lambda t: -log_softmax(logits / np.exp(t), axis=1)[rows, labels].mean(),
        bounds=(-3, 3),
        method="bounded",
    )
    return float(np.exp(found.x))


def replace_threshold(probabilities: np.ndarray, labels: np.ndarray, allowed: float) -> float:
    """The lowest limit, so the highest recall, with at most `allowed` of the other pairs above it."""
    score, other = probabilities[:, REPLACES], labels != REPLACES
    for limit in np.unique(score):
        if (score[other] >= limit).mean() <= allowed:
            return float(limit)
    return float(np.nextafter(score.max(), 2))


def decide(probabilities: np.ndarray, threshold: float) -> np.ndarray:
    """The same rule as `memory.relation.resolve` for one candidate."""
    best_other = np.argmax(probabilities[:, :REPLACES], axis=1)
    return np.where(probabilities[:, REPLACES] >= threshold, REPLACES, best_other)


def quality(rows: list[dict], labels: np.ndarray, said: np.ndarray) -> dict:
    each = f1_score(labels, said, labels=range(len(LABELS)), average=None, zero_division=0)
    other = labels != REPLACES
    hard: dict[str, list[bool]] = {}
    for row, right in zip(rows, said == labels, strict=True):
        hard.setdefault(row["hard_case"] or "ordinary", []).append(bool(right))
    return {
        "macro_f1": float(each.mean()),
        "f1": dict(zip(LABELS, map(float, each), strict=True)),
        "accuracy": float((said == labels).mean()),
        "wrong_replacements": float((said[other] == REPLACES).mean()),
        "replaces_recall": float((said[~other] == REPLACES).mean()),
        "accuracy_by_case": {k: {"share": float(np.mean(v)), "pairs": len(v)} for k, v in hard.items()},
    }


class RelationModel:
    """A finished relation model, as the app and the evaluation load it."""

    def __init__(self, name: str, seed: int = 0, device: str = "cpu"):
        self.folder = model_folder(name, seed)
        if not (self.folder / "gate.json").exists():
            raise FileNotFoundError(f"no trained relation model at {self.folder}")
        config = read_json(self.folder / "gate.json")
        self.weights_sha256 = sha256_file(self.folder / "model.safetensors")
        if self.weights_sha256 != config["weights_sha256"]:
            raise RuntimeError(f"{self.folder}: the weights are not the ones that were evaluated")
        self.name, self.seed, self.device = name, seed, device
        self.display_name = display_name(name)
        self.temperature, self.replace_threshold = config["temperature"], config["replace_threshold"]
        self.model, self.tokenizer = load_model(self.folder, "teacher" if name == "teacher" else "student")
        self.model.to(device)

    def relate(self, pairs: list[tuple[str, str]]) -> np.ndarray:
        """[n, 4] probabilities in the order of LABELS."""
        if not pairs:
            return np.zeros((0, len(LABELS)))
        return softmax(
            logits_of(self.model, self.tokenizer, list(pairs), self.device) / self.temperature, axis=1
        )


def load_relation(device: str = "cpu") -> RelationModel:
    """The student that the app uses: the seed that was frozen before the test."""
    frozen = read_json(report_path("frozen"))
    return check_frozen(RelationModel("kabir", frozen["app_seed"], device), frozen)


# ---- training -------------------------------------------------------------------------------------
def distillation_loss(student, labels, teacher=None, temperature: float = 1.0, alpha: float = 0.0):
    """(total, soft part, label part)."""
    hard = torch.nn.functional.cross_entropy(student, labels)
    if teacher is None:
        return hard, None, hard
    soft = (
        torch.nn.functional.kl_div(
            torch.log_softmax(student / temperature, -1),
            torch.log_softmax(teacher / temperature, -1),
            log_target=True,
            reduction="batchmean",
        )
        * temperature**2
    )
    return alpha * soft + (1 - alpha) * hard, soft, hard


def fit(
    model, tokenizer, train, val, folder: Path, *, lr, epochs, batch, seed, device, soft=None, **mix
) -> dict:
    """Trains `model` in place and saves the epoch with the best validation macro-F1 in `folder`."""
    common = load_settings()["train"]
    sequences = tokenise(tokenizer, train.pairs)
    lengths = np.array([len(s) for s in sequences])
    labels = torch.tensor(train.labels)
    teacher = None if soft is None else torch.tensor(np.asarray(soft, np.float32))
    if teacher is not None and len(teacher) != len(train):
        raise ValueError("the soft scores do not belong to these training rows")
    model.to(device)
    plain = {id(p) for n, p in model.named_parameters() if n.endswith("bias") or "LayerNorm" in n}
    parameters = list(model.parameters())
    optimizer = torch.optim.AdamW(
        [
            {
                "params": [p for p in parameters if id(p) not in plain],
                "weight_decay": common["weight_decay"],
            },
            {"params": [p for p in parameters if id(p) in plain], "weight_decay": 0.0},
        ],
        lr=lr,
    )
    total = -(-len(train) // batch) * epochs
    warmup = max(1, round(total * common["warmup_fraction"]))
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimizer, lambda s: min((s + 1) / warmup, max(0.0, (total - s) / max(1, total - warmup)))
    )

    def score() -> float:
        said = logits_of(model, tokenizer, val.pairs, device).argmax(1)
        return float(f1_score(val.labels, said, average="macro"))

    history = [{"epoch": 0, "val_macro_f1": score()}]
    best, step, started = None, 0, time.monotonic()
    set_seed(seed + 1000)  # both students draw the same dropout masks
    for epoch in range(epochs):
        model.train()
        sums = np.zeros(3)
        batches = epoch_batches(lengths, batch, seed, epoch)
        for index in batches:
            inputs = pad([sequences[i] for i in index], tokenizer.pad_token_id, common["max_length"])
            loss, soft_part, hard_part = distillation_loss(
                model(**{k: v.to(device) for k, v in inputs.items()}),
                labels[index].to(device),
                None if teacher is None else teacher[index].to(device),
                **mix,
            )
            if not torch.isfinite(loss):
                raise FloatingPointError(f"the loss is {loss.item()} at step {step}")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(parameters, common["max_grad_norm"], error_if_nonfinite=True)
            optimizer.step()
            schedule.step()
            optimizer.zero_grad(set_to_none=True)
            step += 1
            sums += [loss.item(), hard_part.item(), 0.0 if soft_part is None else soft_part.item()]
            if step % 50 == 0:
                left = (total - step) * (time.monotonic() - started) / step / 60
                log.info("step %d/%d loss %.4f, about %.1f min left", step, total, loss.item(), left)
        means = sums / len(batches)
        entry = {"epoch": epoch + 1, "val_macro_f1": score(), "train_loss": means[0]}
        entry["train_label_loss"] = means[1]
        if teacher is not None:
            entry["train_distillation_loss"] = means[2]
        history.append(entry)
        log.info("%s", json.dumps(entry))
        if best is None or entry["val_macro_f1"] > best["val_macro_f1"]:
            best = entry
            save_model(model, tokenizer, folder)
    return {
        "history": history,
        "best_epoch": best["epoch"],
        "steps": step,
        "train_seconds": time.monotonic() - started,
    }


def train_model(name: str, seed: int) -> dict:
    """Trains one model, fits its temperature and limit on val, and only then publishes its folder."""
    code = git_state()  # the code that trains, read before the run
    settings = load_settings()["relation"]
    block, device = settings["teacher" if name == "teacher" else "student"], best_device()
    train, val = Pairs("train"), Pairs("val")
    plan = {
        "name": name,
        "seed": seed,
        "lr": block["lr"],
        "epochs": block["epochs"],
        "batch": block["batch"],
        "dropout": settings["dropout"],
        "device": device,
        "data": {split: sha256_file(data_path(split)) for split in ("train", "val")},
    }
    extra = {}
    if name == "kabir":
        soft, about = load_soft_scores(train)
        mix = {"temperature": settings["temperature"], "alpha": settings["alpha"]}
        extra, plan = {"soft": soft, **mix}, {**plan, **mix, "teacher": about}
    target, report_file = model_folder(name, seed), report_path(f"{name}_seed{seed}")
    fingerprint = sha256_json(plan)
    if report_file.exists() and (target / "gate.json").exists():
        old = read_json(report_file)
        if old["fingerprint"] == fingerprint:
            log.info("%s seed %d is already finished", name, seed)
            return old
    work = target.with_name(target.name + ".work")
    shutil.rmtree(work, ignore_errors=True)
    set_seed(seed)
    kind = "teacher" if name == "teacher" else "student"
    model, tokenizer = load_pretrained(kind, settings["dropout"], outputs=len(LABELS))
    log.info("%s seed %d: %d training pairs on %s, power %s", name, seed, len(train), device, power_source())
    result = fit(
        model,
        tokenizer,
        train,
        val,
        work,
        lr=block["lr"],
        epochs=block["epochs"],
        batch=block["batch"],
        seed=seed,
        device=device,
        **extra,
    )
    best, tokenizer = load_model(work, kind)
    logits = logits_of(best.to(device), tokenizer, val.pairs, device)
    temperature = fit_temperature(logits, val.labels)
    probabilities = softmax(logits / temperature, axis=1)
    limit = replace_threshold(probabilities, val.labels, settings["max_wrong_replacements"])
    weights = sha256_file(work / "model.safetensors")
    gate = {"name": name, "seed": seed, "temperature": temperature, "replace_threshold": limit}
    write_json(work / "gate.json", {**gate, "weights_sha256": weights, "fitted_on": "val"})
    shutil.rmtree(target, ignore_errors=True)
    work.replace(target)
    report = {
        "kind": "validation",
        "plan": plan,
        "fingerprint": fingerprint,
        **code,
        "created_at": now_iso(),
        "power": power_source(),
        **result,
        "weights_sha256": weights,
        "val": quality(val.rows, val.labels, decide(probabilities, limit)),
    }
    write_json(report_file, report)
    log.info("%s seed %d finished: %s", name, seed, json.dumps(report["val"]))
    return report


# ---- baseline, teacher check and soft scores ------------------------------------------------------
def word_model(train: Pairs):
    """TF-IDF of both texts, each word marked with its side, with logistic regression."""
    from montara.data.relation_checks import VIEWS, model

    view = VIEWS["both_texts"]
    fitted = model().fit([view(r) for r in train.rows], train.labels)
    return lambda rows: fitted.predict([view(r) for r in rows])


def run_baseline() -> dict:
    train, val = Pairs("train"), Pairs("val")
    report = {
        "kind": "validation",
        "created_at": now_iso(),
        "pairs": {"train": len(train), "val": len(val)},
        "val": quality(val.rows, val.labels, word_model(train)(val.rows)),
    }
    write_json(report_path("baseline"), report)
    return report


def compare_with_rule(repeats: int = 1000) -> dict:
    """On val: is Kabir better than the rule that the app uses? Whole topics are drawn for the interval."""
    from montara.memory.rule import RuleRelation

    val, settings = Pairs("val"), load_settings()["relation"]
    rule = decide(RuleRelation().relate(val.pairs), 0.5)
    said = {}
    for seed in settings["student"]["seeds"]:
        model = RelationModel("kabir", seed, best_device())
        said[f"kabir/seed{seed}"] = decide(model.relate(val.pairs), model.replace_threshold)

    def gain(i) -> float:
        score = [
            f1_score(val.labels[i], s[i], average="macro", labels=range(4), zero_division=0)
            for s in said.values()
        ]
        return float(np.mean(score)) - float(
            f1_score(val.labels[i], rule[i], average="macro", labels=range(4), zero_division=0)
        )

    topics = np.array([r["topic"] for r in val.rows])
    names, rng = np.unique(topics), np.random.default_rng(0)
    draws = [
        gain(np.concatenate([np.flatnonzero(topics == t) for t in rng.choice(names, len(names))]))
        for _ in range(repeats)
    ]
    low, high = np.percentile(draws, [2.5, 97.5])
    report = {
        "kind": "validation",
        "created_at": now_iso(),
        "rule": quality(val.rows, val.labels, rule),
        **{k: quality(val.rows, val.labels, s) for k, s in said.items()},
        "macro_f1_gain_of_kabir_over_rule": gain(np.arange(len(val))),
        "interval_95_over_topics": [float(low), float(high)],
        "kabir_is_better": bool(low > 0),
    }
    write_json(report_path("rule_comparison"), report)
    return report


def teacher_check(repeats: int = 1000) -> dict:
    """The teacher may only be distilled if it clearly beats the word model on val."""
    train, val, settings = Pairs("train"), Pairs("val"), load_settings()["relation"]
    teacher = RelationModel("teacher", settings["teacher"]["seed"], best_device()).relate(val.pairs).argmax(1)
    words = word_model(train)(val.rows)

    def gain(i) -> float:
        one, two = (f1_score(val.labels[i], said[i], average="macro") for said in (teacher, words))
        return float(one - two)

    topics = np.array([r["topic"] for r in val.rows])
    names, rng, draws = np.unique(topics), np.random.default_rng(0), []
    for _ in range(repeats):  # whole topics are drawn, because pairs of one topic are alike
        drawn = rng.choice(names, len(names))
        draws.append(gain(np.concatenate([np.flatnonzero(topics == t) for t in drawn])))
    low, high = np.percentile(draws, [2.5, 97.5])
    point = gain(np.arange(len(val)))
    report = {
        "kind": "validation",
        "created_at": now_iso(),
        "macro_f1_gain_over_word_model": point,
        "interval_95_over_topics": [float(low), float(high)],
        "needed_gain": settings["teacher_margin"],
        "passed": bool(point >= settings["teacher_margin"] and low > 0),
    }
    write_json(report_path("teacher_check"), report)
    return report


def soft_path() -> Path:
    return model_folder("teacher", load_settings()["relation"]["teacher"]["seed"]) / "train_logits.npz"


def save_soft_scores() -> dict:
    if not read_json(report_path("teacher_check"))["passed"]:
        raise RuntimeError("the teacher does not clearly beat the word model, so it is not distilled")
    train, seed = Pairs("train"), load_settings()["relation"]["teacher"]["seed"]
    teacher = RelationModel("teacher", seed, best_device())
    logits = logits_of(teacher.model, teacher.tokenizer, train.pairs, teacher.device)
    np.savez(soft_path(), logits=logits, rows=train.key, weights_sha256=teacher.weights_sha256)
    again = RelationModel("teacher", seed, "cpu")
    pick = np.random.default_rng(0).choice(len(train), min(64, len(train)), replace=False)
    alone = np.stack([logits_of(again.model, again.tokenizer, [train.pairs[i]], "cpu")[0] for i in pick])
    saved, _ = load_soft_scores(train)
    report = {
        "kind": "validation",
        "created_at": now_iso(),
        "rows": len(saved),
        "all_finite": bool(np.isfinite(saved).all()),
        "logit_std_per_class": saved.std(0).tolist(),
        "largest_difference_when_64_rows_are_scored_again": float(np.abs(alone - saved[pick]).max()),
        "train_macro_f1": float(f1_score(train.labels, saved.argmax(1), average="macro")),
        "mean_highest_soft_score": float(
            softmax(saved / load_settings()["relation"]["temperature"], axis=1).max(1).mean()
        ),
        "teacher_weights_sha256": teacher.weights_sha256,
    }
    report["passed"] = bool(
        report["all_finite"]
        and min(report["logit_std_per_class"]) > 0.1
        and report["largest_difference_when_64_rows_are_scored_again"] < 0.05
    )
    write_json(report_path("soft_scores"), report)
    if not report["passed"]:
        raise RuntimeError(f"the soft scores failed their checks: {json.dumps(report)}")
    return report


def load_soft_scores(train: Pairs) -> tuple[np.ndarray, dict]:
    with np.load(soft_path()) as saved:
        logits, rows, weights = (saved[k] for k in ("logits", "rows", "weights_sha256"))
    if str(rows) != train.key:
        raise ValueError("the soft scores were made for other pairs or another order")
    if str(weights) != sha256_file(soft_path().with_name("model.safetensors")):
        raise ValueError("the soft scores were made by another teacher")
    return logits, {"weights_sha256": str(weights), "scores_sha256": sha256_file(soft_path())}


# ---- freeze and the one final test ----------------------------------------------------------------
def freeze() -> dict:
    if test_path().exists():
        raise PermissionError("the final test has already run")
    settings = load_settings()["relation"]
    seeds = [
        s
        for s in settings["student"]["seeds"]
        if all((model_folder(m, s) / "gate.json").exists() for m in ("kabir", "kabir_base"))
    ]
    if not seeds:
        raise RuntimeError("no seed has both students")
    models = [("teacher", settings["teacher"]["seed"])]
    models += [(m, s) for s in seeds for m in ("kabir", "kabir_base")]
    splits = [s for s in ("train", "val", "test", "hidden") if data_path(s).exists()]
    frozen = {
        "created_at": now_iso(),
        "seeds": seeds,
        "app_seed": max(seeds, key=lambda s: read_json(report_path(f"kabir_seed{s}"))["val"]["macro_f1"]),
        "gates": {f"{m}/seed{s}": sha256_file(model_folder(m, s) / "gate.json") for m, s in models},
        "weights": {f"{m}/seed{s}": sha256_file(model_folder(m, s) / "model.safetensors") for m, s in models},
        "data": {split: sha256_file(data_path(split)) for split in splits},
        "settings": settings,
    }
    write_json(report_path("frozen"), frozen)
    return frozen


def cpu_speed(model: RelationModel, pairs: list) -> dict:
    settings, times = load_settings()["latency"], []
    torch.set_num_threads(settings["threads"])
    for i in range(settings["warmup"] + settings["repeats"]):
        started = time.perf_counter()
        model.relate([pairs[i % len(pairs)]])
        times.append((time.perf_counter() - started) * 1000)
    times = times[settings["warmup"] :]
    return {
        "p50_ms": float(np.percentile(times, 50)),
        "p95_ms": float(np.percentile(times, 95)),
        "threads": settings["threads"],
        "power": power_source(),
    }


def final_test() -> dict:
    """Every frozen model on the test topics and on the hidden set, once."""
    code = git_state()
    if test_path().exists():
        raise PermissionError(f"the final test has already run: {test_path()}")
    if code["git_dirty"]:
        raise RuntimeError("commit the code first: the test runs only once and must belong to a commit")
    frozen = read_json(report_path("frozen"))
    if frozen["settings"] != load_settings()["relation"]:
        raise RuntimeError("the settings changed after the freeze")
    for split, digest in frozen["data"].items():
        if sha256_file(data_path(split)) != digest:
            raise RuntimeError(f"the {split} data changed after the freeze")
    sets = {s: Pairs(s) for s in ("test", "hidden") if s in frozen["data"]}
    words = word_model(Pairs("train"))
    from montara.memory.rule import RuleRelation

    rule = RuleRelation()
    results = {
        "word_model": {s: quality(d.rows, d.labels, words(d.rows)) for s, d in sets.items()},
        "rule": {s: quality(d.rows, d.labels, decide(rule.relate(d.pairs), 0.5)) for s, d in sets.items()},
    }
    said: dict[str, dict[str, np.ndarray]] = {}
    saved = {s: [{"pair_id": r["pair_id"], "label": r["label"]} for r in d.rows] for s, d in sets.items()}
    for key, weights in frozen["weights"].items():
        name, seed = key.split("/seed")
        model = RelationModel(name, int(seed), "cpu")
        if model.weights_sha256 != weights or sha256_file(model.folder / "gate.json") != frozen["gates"][key]:
            raise RuntimeError(f"{key} changed after the freeze")
        entry = {
            "display_name": model.display_name,
            "replace_threshold": model.replace_threshold,
            "parameters": sum(p.numel() for p in model.model.parameters()),
            "weight_bytes": (model.folder / "model.safetensors").stat().st_size,
            "weights_sha256": weights,
        }
        said[key] = {}
        for split, data in sets.items():
            probabilities = model.relate(data.pairs)
            said[key][split] = decide(probabilities, model.replace_threshold)
            entry[split] = quality(data.rows, data.labels, said[key][split])
            for row, values in zip(saved[split], probabilities.tolist(), strict=True):
                row[key] = values
        if name == "teacher" or int(seed) == frozen["app_seed"]:
            entry["cpu"] = cpu_speed(model, sets["test"].pairs)
        results[key] = entry
    teacher = next(k for k in said if k.startswith("teacher"))
    for key in said:
        if key != teacher:
            results[key]["agreement_with_teacher"] = {
                split: {
                    "same_decision": float((said[key][split] == said[teacher][split]).mean()),
                    "kappa": float(cohen_kappa_score(said[key][split], said[teacher][split])),
                }
                for split in sets
            }
    summary = {}
    for name in ("kabir", "kabir_base"):
        summary[name] = {}
        for split in sets:
            rows = [results[f"{name}/seed{s}"][split] for s in frozen["seeds"]]
            summary[name][split] = {
                m: {
                    "mean": float(np.mean([r[m] for r in rows])),
                    "std": float(np.std([r[m] for r in rows], ddof=1)) if len(rows) > 1 else None,
                }
                for m in ("macro_f1", "accuracy", "wrong_replacements", "replaces_recall")
            }
    for split, rows in saved.items():
        path = project_root() / f"results/final/predictions/relation_{split}.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8")
    report = {
        "kind": "final",
        **code,
        "created_at": now_iso(),
        "pairs": {s: len(d) for s, d in sets.items()},
        "seeds": frozen["seeds"],
        "app_seed": frozen["app_seed"],
        "frozen_sha256": sha256_file(report_path("frozen")),
        "models": results,
        "summary": summary,
    }
    write_json(test_path(), report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument(
        "stage", choices=["baseline", "teacher", "soft", "students", "compare", "freeze", "test"]
    )
    stage = parser.parse_args().stage
    (project_root() / "logs").mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(project_root() / "logs/relation.log"),
        ],
    )
    for noisy in ("httpx", "httpcore", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    settings = load_settings()["relation"]
    if stage == "teacher":
        train_model("teacher", settings["teacher"]["seed"])
        report = teacher_check()
    elif stage == "students":
        for seed in settings["student"]["seeds"]:
            for name in ("kabir", "kabir_base"):
                train_model(name, seed)
        report = {"seeds": settings["student"]["seeds"]}
    else:
        stages = {
            "baseline": run_baseline,
            "compare": compare_with_rule,
            "soft": save_soft_scores,
            "freeze": freeze,
            "test": final_test,
        }
        report = stages[stage]()
    log.info("%s: %s", stage, json.dumps(report))
    if stage == "teacher" and not report["passed"]:
        sys.exit(TEACHER_NOT_BETTER)


if __name__ == "__main__":
    main()
