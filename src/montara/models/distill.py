"""Distillation for the "worth remembering" decision.

    python -m montara.models.distill data | baseline | teacher | soft | students | freeze | test
        [--stop-at 11:00]

teacher  : DeBERTa-v3-base, fine-tuned on the labels
kabir    : MiniLM-L6, fine-tuned on the teacher's soft scores and the labels
kabir_base: the same MiniLM-L6, the same rows, order, seed and settings, but labels only

Everything is chosen on validation data. `test` needs the frozen file and refuses to run twice.
A run that is stopped writes no report and no finished model.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import logging
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import torch
from scipy.stats import spearmanr
from sklearn.metrics import average_precision_score, cohen_kappa_score, precision_recall_fscore_support

from .calibration import apply_platt, fit_platt, keep_threshold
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
from .dataset import epoch_batches, pad, tokenise
from .encoder import load_model, load_pretrained, save_model
from .gate import windows
from .losses import bernoulli_kl

log = logging.getLogger("distill")
SPLITS = ("train", "val", "test")
MODELS = ("teacher", "kabir", "kabir_base")
TEACHER_NOT_BETTER = 4
STOPPED = 3


class Stopped(RuntimeError):
    """The time limit was reached; the run is unfinished and is not reported."""


# ---- places ---------------------------------------------------------------------------------------
def data_path(split: str) -> Path:
    return project_root() / f"data/processed/keep_{split}.jsonl"


def model_folder(name: str, seed: int) -> Path:
    return project_root() / "checkpoints/distill" / name / f"seed{seed}"


def report_path(name: str) -> Path:
    return project_root() / "results/validation/distill" / f"{name}.json"


def frozen_path() -> Path:
    return project_root() / "results/validation/distill/frozen.json"


def test_path() -> Path:
    return project_root() / "results/final/distillation.json"


def display_name(name: str) -> str:
    settings = load_settings()
    if name == "teacher":
        return settings["models"]["teacher"]["repo"].split("/")[-1]
    student, base = settings["names"]["student"], settings["names"]["student_labels"]
    return f"{student} (distilled)" if name == "kabir" else f"{base} (no distillation)"


# ---- data -----------------------------------------------------------------------------------------
def build_data() -> dict:
    """LoCoMo messages with the dataset's own evidence marks as labels. A training message whose text
    also occurs in val or test is removed from training."""
    from montara.data.sources import check_raw, load_locomo

    check_raw("locomo")
    rows = {split: [] for split in SPLITS}
    for conversation in load_locomo(load_settings()["data"]["data_seed"]):
        for session in conversation.sessions:
            for m in session.messages:
                rows[conversation.split].append(
                    {"id": m.id, "conversation_id": conversation.id, "text": m.text, "keep_label": m.keep}
                )

    def plain(row: dict) -> str:
        return " ".join(row["text"].lower().split())

    later = {plain(row) for split in ("val", "test") for row in rows[split]}
    before = len(rows["train"])
    rows["train"] = [row for row in rows["train"] if plain(row) not in later]
    report = {"removed_from_train_because_text_is_in_val_or_test": before - len(rows["train"])}
    for split, items in rows.items():
        path = data_path(split)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in items), encoding="utf-8")
        report[split] = {
            "messages": len(items),
            "worth_remembering": sum(r["keep_label"] for r in items),
            "conversations": sorted({r["conversation_id"] for r in items}),
            "sha256": sha256_file(path),
        }
    conversations = [set(report[s]["conversations"]) for s in SPLITS]
    if conversations[0] & conversations[1] or (conversations[0] | conversations[1]) & conversations[2]:
        raise ValueError("a conversation is in two splits")
    write_json(report_path("data"), report)
    return report


class Rows:
    def __init__(self, split: str):
        rows = read_jsonl(data_path(split))
        self.split = split
        self.ids = [r["id"] for r in rows]
        self.texts = [r["text"] for r in rows]
        self.labels = np.array([r["keep_label"] for r in rows], np.float32)
        self.key = sha256_json([[r["id"], r["text"]] for r in rows])  # which messages, in which order

    def __len__(self) -> int:
        return len(self.ids)


def best_device() -> str:
    return "mps" if torch.backends.mps.is_available() else "cpu"


# ---- scoring --------------------------------------------------------------------------------------
def keep_logits(model, tokenizer, texts: list[str], device: str, batch_size: int = 32) -> np.ndarray:
    """One logit per text: the highest over its windows, so long messages are read completely."""
    max_length = load_settings()["train"]["max_length"]
    pieces, owner = [], []
    for i, text in enumerate(texts):
        for window in windows(tokenizer, text, max_length):
            pieces.append(window)
            owner.append(i)
    raw = np.empty(len(pieces))
    order = np.argsort([-len(p) for p in pieces], kind="stable")
    model.eval()
    with torch.inference_mode():
        for start in range(0, len(order), batch_size):
            index = order[start : start + batch_size]
            batch = pad([pieces[i] for i in index], tokenizer.pad_token_id, max_length)
            raw[index] = model(**{k: v.to(device) for k, v in batch.items()})[:, 0].float().cpu().numpy()
    out = np.full(len(texts), -np.inf)
    np.maximum.at(out, np.array(owner, int), raw)
    if not np.isfinite(out).all():
        raise FloatingPointError("the model produced a score that is not finite")
    return out


def quality(labels, scores, threshold: float) -> dict:
    said = scores >= threshold
    precision, recall, f1, _ = precision_recall_fscore_support(
        labels, said, average="binary", zero_division=0
    )
    return {
        "precision": float(precision),
        "recall": float(recall),
        "f1": float(f1),
        "pr_auc": float(average_precision_score(labels, scores)),
        "share_called_worth_remembering": float(said.mean()),
    }


class KeepModel:
    """A finished model of this file, as the app and the evaluation load it."""

    def __init__(self, name: str, seed: int = 0, device: str = "cpu"):
        self.folder = model_folder(name, seed)
        if not (self.folder / "gate.json").exists():
            raise FileNotFoundError(f"no trained model at {self.folder}")
        self.config = read_json(self.folder / "gate.json")
        self.weights_sha256 = sha256_file(self.folder / "model.safetensors")
        if self.weights_sha256 != self.config["weights_sha256"]:
            raise RuntimeError(f"{self.folder}: the weights are not the ones that were evaluated")
        self.name, self.seed, self.device = name, seed, device
        self.display_name = display_name(name)
        self.keep_threshold = self.config["keep_threshold"]
        self.model, self.tokenizer = load_model(self.folder, "teacher" if name == "teacher" else "student")
        self.model.to(device)

    def keep(self, texts: list[str]) -> np.ndarray:
        """Calibrated probability that each message is worth remembering."""
        if not texts:
            return np.zeros(0)
        return apply_platt(
            keep_logits(self.model, self.tokenizer, list(texts), self.device), self.config["calibration"]
        )


def check_frozen(model, frozen: dict):
    """Only the very files that were frozen and tested may be used by the app."""
    key = f"{model.name}/seed{model.seed}"
    if (
        model.weights_sha256 != frozen["weights"][key]
        or sha256_file(model.folder / "gate.json") != frozen["gates"][key]
    ):
        raise RuntimeError(f"{model.folder}: this is not the model that was frozen and evaluated")
    return model


def load_kabir(device: str = "cpu") -> KeepModel:
    """The student that the app uses: the seed that was frozen before the test."""
    frozen = read_json(frozen_path())
    return check_frozen(KeepModel("kabir", frozen["app_seed"], device), frozen)


# ---- training -------------------------------------------------------------------------------------
def distillation_loss(student, labels, pos_weight, teacher=None, temperature=1.0, alpha=0.0):
    """(total, soft part, label part). total = alpha * T^2 * KL(teacher || student) + (1 - alpha) * CE."""
    hard = torch.nn.functional.binary_cross_entropy_with_logits(student, labels, pos_weight=pos_weight)
    if teacher is None:
        return hard, None, hard
    soft = (bernoulli_kl(teacher, student, temperature) * temperature**2).mean()
    return alpha * soft + (1 - alpha) * hard, soft, hard


def fit(
    model,
    tokenizer,
    train,
    val,
    folder: Path,
    *,
    lr: float,
    epochs: int,
    batch: int,
    seed: int,
    device: str,
    soft=None,
    temperature: float = 1.0,
    alpha: float = 0.0,
    deadline: float | None = None,
    loss_of=distillation_loss,
    positive_weight: float | None = None,
) -> dict:
    """Trains `model` in place and saves the epoch with the best validation PR-AUC in `folder`.

    `loss_of` and `positive_weight` are for version 2, whose extra rows have no label (NaN)."""
    common = load_settings()["train"]
    sequences = tokenise(tokenizer, train.texts, common["max_length"])
    lengths = np.array([len(s) for s in sequences])
    labels = torch.tensor(train.labels)
    positives = labels.nansum().item()
    ratio = positive_weight or (len(train) - positives) / positives
    pos_weight = torch.tensor(min(max(ratio, 1.0), common["max_pos_weight"]), device=device)
    teacher = None if soft is None else torch.tensor(np.asarray(soft, np.float32))
    if teacher is not None and len(teacher) != len(train):
        raise ValueError("the soft scores do not belong to these training rows")
    model.to(device)
    plain = [p for n, p in model.named_parameters() if n.endswith("bias") or "LayerNorm" in n]
    plain_ids = {id(p) for p in plain}
    optimizer = torch.optim.AdamW(
        [
            {
                "params": [p for p in model.parameters() if id(p) not in plain_ids],
                "weight_decay": common["weight_decay"],
            },
            {"params": plain, "weight_decay": 0.0},
        ],
        lr=lr,
    )
    total_steps = -(-len(train) // batch) * epochs
    warmup = max(1, round(total_steps * common["warmup_fraction"]))
    schedule = torch.optim.lr_scheduler.LambdaLR(
        optimizer,
        lambda s: min((s + 1) / warmup, max(0.0, (total_steps - s) / max(1, total_steps - warmup))),
    )
    history = [
        {
            "epoch": 0,
            "val_pr_auc": float(
                average_precision_score(val.labels, keep_logits(model, tokenizer, val.texts, device))
            ),
        }
    ]
    best, step, started = None, 0, time.monotonic()
    set_seed(seed + 1000)  # both students draw the same dropout masks
    for epoch in range(epochs):
        model.train()
        sums = {"loss": 0.0, "soft": 0.0, "label": 0.0}
        batches = epoch_batches(lengths, batch, seed, epoch)
        for index in batches:
            if deadline is not None and time.time() >= deadline:
                raise Stopped(f"time limit reached at step {step} of {total_steps}")
            inputs = pad([sequences[i] for i in index], tokenizer.pad_token_id, common["max_length"])
            logits = model(**{k: v.to(device) for k, v in inputs.items()})[:, 0]
            loss, soft_part, hard_part = loss_of(
                logits,
                labels[index].to(device),
                pos_weight,
                None if teacher is None else teacher[index].to(device),
                temperature,
                alpha,
            )
            if not torch.isfinite(loss):
                raise FloatingPointError(f"the loss is {loss.item()} at step {step}")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(
                model.parameters(), common["max_grad_norm"], error_if_nonfinite=True
            )
            optimizer.step()
            schedule.step()
            optimizer.zero_grad(set_to_none=True)
            step += 1
            sums["loss"] += loss.item()
            sums["label"] += hard_part.item()
            sums["soft"] += 0.0 if soft_part is None else soft_part.item()
            if step % 50 == 0:
                passed = time.monotonic() - started
                left = (total_steps - step) * passed / step / 60
                log.info("step %d/%d loss %.4f, about %.1f min left", step, total_steps, loss.item(), left)
        score = float(average_precision_score(val.labels, keep_logits(model, tokenizer, val.texts, device)))
        entry = {"epoch": epoch + 1, "val_pr_auc": score, "train_loss": sums["loss"] / len(batches)}
        entry["train_label_loss"] = sums["label"] / len(batches)
        if teacher is not None:
            entry["train_distillation_loss"] = sums["soft"] / len(batches)
        history.append(entry)
        log.info("%s", json.dumps(entry))
        if best is None or score > best["val_pr_auc"]:
            best = entry
            save_model(model, tokenizer, folder)
    return {
        "history": history,
        "best_epoch": best["epoch"],
        "steps": step,
        "train_seconds": time.monotonic() - started,
        "pos_weight": pos_weight.item(),
    }


def train_model(name: str, seed: int, deadline: float | None = None) -> dict:
    """Trains one model, fits its calibration and threshold on val, and only then publishes its folder."""
    code = git_state()  # the code that trains, read before the run
    settings = load_settings()["distill"]
    block = settings["teacher" if name == "teacher" else "student"]
    device = best_device()
    train, val = Rows("train"), Rows("val")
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
        extra = {"soft": soft, "temperature": settings["temperature"], "alpha": settings["alpha"]}
        plan |= {"temperature": extra["temperature"], "alpha": extra["alpha"], "teacher": about}
    target, report_file = model_folder(name, seed), report_path(f"{name}_seed{seed}")
    fingerprint = sha256_json(plan)
    if (
        report_file.exists()
        and (target / "gate.json").exists()
        and read_json(report_file)["fingerprint"] == fingerprint
    ):
        log.info("%s seed %d is already finished", name, seed)
        return read_json(report_file)
    work = target.with_name(target.name + ".work")
    shutil.rmtree(work, ignore_errors=True)
    set_seed(seed)
    kind = "teacher" if name == "teacher" else "student"
    model, tokenizer = load_pretrained(kind, settings["dropout"], outputs=1)
    log.info("%s seed %d: %d training rows on %s, power %s", name, seed, len(train), device, power_source())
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
        deadline=deadline,
        **extra,
    )
    best, tokenizer = load_model(work, kind)
    logits = keep_logits(best.to(device), tokenizer, val.texts, device)
    calibration = fit_platt(logits, val.labels)
    scores = apply_platt(logits, calibration)
    threshold = keep_threshold(scores, val.labels)
    weights = sha256_file(work / "model.safetensors")
    write_json(
        work / "gate.json",
        {
            "name": name,
            "seed": seed,
            "keep_threshold": threshold,
            "calibration": calibration,
            "weights_sha256": weights,
            "fitted_on": "val",
        },
    )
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
        "val": quality(val.labels, scores, threshold),
    }
    write_json(report_file, report)
    log.info("%s seed %d finished: %s", name, seed, json.dumps(report["val"]))
    return report


# ---- baseline and the condition for distilling ----------------------------------------------------
def word_model():
    """TF-IDF with logistic regression; C is chosen on val."""
    from .tfidf import C_GRID, _pipeline

    train, val = Rows("train"), Rows("val")
    fitted = [(c, _pipeline(c).fit(train.texts, train.labels)) for c in C_GRID]
    return max(fitted, key=lambda m: average_precision_score(val.labels, m[1].decision_function(val.texts)))


def run_baseline() -> dict:
    val = Rows("val")
    c, model = word_model()
    logits = model.decision_function(val.texts)
    calibration = fit_platt(logits, val.labels)
    scores = apply_platt(logits, calibration)
    threshold = keep_threshold(scores, val.labels)
    report = {
        "kind": "validation",
        "created_at": now_iso(),
        "C": c,
        "calibration": calibration,
        "keep_threshold": threshold,
        "share_worth_remembering": float(val.labels.mean()),
        "val": quality(val.labels, scores, threshold),
    }
    write_json(report_path("baseline"), report)
    return report


def teacher_check(repeats: int = 1000) -> dict:
    """The teacher may only be distilled if it clearly beats the word model on val."""
    val, settings = Rows("val"), load_settings()["distill"]
    device = best_device()
    teacher = KeepModel("teacher", settings["teacher"]["seed"], device).keep(val.texts)
    words = word_model()[1].decision_function(val.texts)
    gain = average_precision_score(val.labels, teacher) - average_precision_score(val.labels, words)
    rng, draws = np.random.default_rng(0), []
    for _ in range(repeats):
        i = rng.integers(0, len(val), len(val))
        draws.append(
            average_precision_score(val.labels[i], teacher[i])
            - average_precision_score(val.labels[i], words[i])
        )
    low, high = np.percentile(draws, [2.5, 97.5])
    report = {
        "kind": "validation",
        "created_at": now_iso(),
        "pr_auc_gain_over_word_model": float(gain),
        "interval_95": [float(low), float(high)],
        "needed_gain": settings["teacher_margin"],
        "passed": bool(gain >= settings["teacher_margin"] and low > 0),
    }
    write_json(report_path("teacher_check"), report)
    return report


# ---- soft scores ----------------------------------------------------------------------------------
def soft_path() -> Path:
    return model_folder("teacher", load_settings()["distill"]["teacher"]["seed"]) / "train_logits.npz"


def save_soft_scores() -> dict:
    """The teacher's logits on the training rows, with the checks that they are usable."""
    if not read_json(report_path("teacher_check"))["passed"]:
        raise RuntimeError("the teacher does not clearly beat the word model, so it is not distilled")
    train = Rows("train")
    device = best_device()
    teacher = KeepModel("teacher", load_settings()["distill"]["teacher"]["seed"], device)
    logits = keep_logits(teacher.model, teacher.tokenizer, train.texts, device)
    np.savez(
        soft_path(),
        logits=logits,
        ids=np.array(train.ids),
        rows=train.key,
        weights_sha256=teacher.weights_sha256,
    )
    # Rows are scored again one at a time, on the CPU, from the saved file.
    again = KeepModel("teacher", teacher.seed, "cpu")
    pick = np.random.default_rng(0).choice(len(train), min(64, len(train)), replace=False)
    alone = np.array([keep_logits(again.model, again.tokenizer, [train.texts[i]], "cpu")[0] for i in pick])
    saved, _ = load_soft_scores(train)
    soft = 1 / (1 + np.exp(-saved / load_settings()["distill"]["temperature"]))
    report = {
        "kind": "validation",
        "created_at": now_iso(),
        "rows": len(saved),
        "all_finite": bool(np.isfinite(saved).all()),
        "distinct_values": len(np.unique(saved)),
        "logit_std": float(saved.std()),
        "soft_score_quantiles": [float(q) for q in np.percentile(soft, [0, 5, 25, 50, 75, 95, 100])],
        "largest_difference_when_64_rows_are_scored_again": float(np.abs(alone - saved[pick]).max()),
        "train_pr_auc": float(average_precision_score(train.labels, saved)),
        "teacher_weights_sha256": teacher.weights_sha256,
    }
    report["passed"] = bool(
        report["all_finite"]
        and report["logit_std"] > 0.1
        and report["distinct_values"] > len(saved) / 2
        and report["largest_difference_when_64_rows_are_scored_again"] < 0.05
    )
    write_json(report_path("soft_scores"), report)
    if not report["passed"]:
        raise RuntimeError(f"the soft scores failed their checks: {json.dumps(report)}")
    return report


def load_soft_scores(train: Rows) -> tuple[np.ndarray, dict]:
    with np.load(soft_path()) as saved:
        logits, ids, rows, weights = (saved[k] for k in ("logits", "ids", "rows", "weights_sha256"))
    if str(rows) != train.key or list(ids) != train.ids:
        raise ValueError("the soft scores were made for other messages or another order")
    if str(weights) != sha256_file(soft_path().with_name("model.safetensors")):
        raise ValueError("the soft scores were made by another teacher")
    return logits, {"weights_sha256": str(weights), "scores_sha256": sha256_file(soft_path())}


# ---- freeze and the one final test ----------------------------------------------------------------
def finished_seeds() -> list[int]:
    """Seeds for which both students are finished, so the comparison stays fair."""
    return [
        s
        for s in load_settings()["distill"]["student"]["seeds"]
        if all((model_folder(m, s) / "gate.json").exists() for m in ("kabir", "kabir_base"))
    ]


def freeze() -> dict:
    if test_path().exists():
        raise PermissionError("the final test has already run")
    seeds, settings = finished_seeds(), load_settings()["distill"]
    if not seeds:
        raise RuntimeError("no seed has both students")
    models = [("teacher", settings["teacher"]["seed"])]
    models += [(m, s) for s in seeds for m in ("kabir", "kabir_base")]
    best = max(seeds, key=lambda s: read_json(report_path(f"kabir_seed{s}"))["val"]["pr_auc"])
    frozen = {
        "created_at": now_iso(),
        "seeds": seeds,
        "app_seed": best,  # best validation PR-AUC; the test plays no part
        "gates": {f"{m}/seed{s}": sha256_file(model_folder(m, s) / "gate.json") for m, s in models},
        "weights": {f"{m}/seed{s}": sha256_file(model_folder(m, s) / "model.safetensors") for m, s in models},
        "data": {split: sha256_file(data_path(split)) for split in SPLITS},
        "settings": settings,
    }
    write_json(frozen_path(), frozen)
    return frozen


def cpu_speed(model: KeepModel, texts: list[str]) -> dict:
    """Milliseconds for one message at a time, tokenising included."""
    settings = load_settings()["latency"]
    torch.set_num_threads(settings["threads"])
    for i in range(settings["warmup"]):
        model.keep([texts[i % len(texts)]])
    times = []
    for i in range(settings["repeats"]):
        started = time.perf_counter()
        model.keep([texts[i % len(texts)]])
        times.append((time.perf_counter() - started) * 1000)
    return {
        "p50_ms": float(np.percentile(times, 50)),
        "p95_ms": float(np.percentile(times, 95)),
        "threads": settings["threads"],
        "messages": settings["repeats"],
        "power": power_source(),
    }


def final_test() -> dict:
    """Every frozen model on the test conversations, once."""
    code = git_state()
    if test_path().exists():
        raise PermissionError(f"the final test has already run: {test_path()}")
    frozen, test = read_json(frozen_path()), Rows("test")
    if frozen["data"]["test"] != sha256_file(data_path("test")):
        raise RuntimeError("the test data changed after the freeze")
    if frozen["settings"] != load_settings()["distill"]:
        raise RuntimeError("the settings changed after the freeze")
    baseline = read_json(report_path("baseline"))
    words = apply_platt(word_model()[1].decision_function(test.texts), baseline["calibration"])
    results = {"word_model": {"test": quality(test.labels, words, baseline["keep_threshold"])}}
    scores, said = {}, {}
    for key, weights in frozen["weights"].items():
        name, seed = key.split("/seed")
        folder = model_folder(name, int(seed))
        if sha256_file(folder / "gate.json") != frozen["gates"][key]:
            raise RuntimeError(f"{key} changed after the freeze")
        model = KeepModel(name, int(seed), "cpu")
        if model.weights_sha256 != weights:
            raise RuntimeError(f"{key} changed after the freeze")
        scores[key] = model.keep(test.texts)
        said[key] = scores[key] >= model.keep_threshold
        results[key] = {
            "display_name": model.display_name,
            "test": quality(test.labels, scores[key], model.keep_threshold),
            "keep_threshold": model.keep_threshold,
            "parameters": sum(p.numel() for p in model.model.parameters()),
            "weight_bytes": (folder / "model.safetensors").stat().st_size,
            "weights_sha256": weights,
        }
        if name == "teacher" or int(seed) == frozen["app_seed"]:
            results[key]["cpu"] = cpu_speed(model, test.texts)
    teacher = next(k for k in scores if k.startswith("teacher"))
    for key in scores:
        if key != teacher:
            results[key]["agreement_with_teacher"] = {
                "same_decision": float((said[key] == said[teacher]).mean()),
                "kappa": float(cohen_kappa_score(said[key], said[teacher])),
                "score_rank_correlation": float(spearmanr(scores[key], scores[teacher]).statistic),
            }
    summary = {}
    for name in ("kabir", "kabir_base"):
        rows = [results[f"{name}/seed{s}"] for s in frozen["seeds"]]
        table = {m: [r["test"][m] for r in rows] for m in ("precision", "recall", "f1", "pr_auc")}
        table |= {
            m: [r["agreement_with_teacher"][m] for r in rows]
            for m in ("same_decision", "kappa", "score_rank_correlation")
        }
        summary[name] = {
            m: {"mean": float(np.mean(v)), "std": float(np.std(v, ddof=1)) if len(v) > 1 else None}
            for m, v in table.items()
        }
    predictions = project_root() / "results/final/predictions/distillation.jsonl"
    predictions.parent.mkdir(parents=True, exist_ok=True)
    with predictions.open("w", encoding="utf-8") as handle:
        for i, message in enumerate(test.ids):
            row = {"id": message, "keep_label": int(test.labels[i])}
            handle.write(json.dumps(row | {k: float(v[i]) for k, v in scores.items()}) + "\n")
    report = {
        "kind": "final",
        **code,
        "created_at": now_iso(),
        "test_messages": len(test),
        "test_share_worth_remembering": float(test.labels.mean()),
        "seeds": frozen["seeds"],
        "app_seed": frozen["app_seed"],
        "frozen_sha256": sha256_file(frozen_path()),
        "models": results,
        "summary": summary,
    }
    write_json(test_path(), report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument(
        "stage", choices=["data", "baseline", "teacher", "soft", "students", "freeze", "test"]
    )
    parser.add_argument("--stop-at", help="HH:MM today; training that is not finished by then is dropped")
    args = parser.parse_args()
    (project_root() / "logs").mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(project_root() / "logs/distill.log"),
        ],
    )
    for noisy in ("httpx", "httpcore", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    deadline = None
    if args.stop_at:
        clock = dt.time.fromisoformat(args.stop_at)
        deadline = dt.datetime.combine(dt.date.today(), clock).timestamp()
    settings = load_settings()["distill"]
    try:
        if args.stage == "teacher":
            train_model("teacher", settings["teacher"]["seed"], deadline)
            report = teacher_check()
        elif args.stage == "students":
            for seed in settings["student"]["seeds"]:
                for name in ("kabir", "kabir_base"):
                    train_model(name, seed, deadline)
            report = {"finished_seeds": finished_seeds()}
        else:
            stages = {
                "data": build_data,
                "baseline": run_baseline,
                "soft": save_soft_scores,
                "freeze": freeze,
                "test": final_test,
            }
            report = stages[args.stage]()
    except Stopped as error:
        log.error("STOPPED, not reported: %s", error)
        sys.exit(STOPPED)
    log.info("%s: %s", args.stage, json.dumps(report))
    if args.stage == "teacher" and not report["passed"]:
        sys.exit(TEACHER_NOT_BETTER)


if __name__ == "__main__":
    main()
