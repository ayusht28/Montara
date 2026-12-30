"""Train one gate model.

python -m smritikavach.models.train --model teacher|student_labels|student_distilled --seed 0
    [--lr 3e-5] [--T 2 --alpha 0.5 | --label-smoothing 0.05 --dropout 0.2]
    [--fresh] [--smoke [--data-dir DIR]] [--no-promote]

The run lives in checkpoints/runs/ (or checkpoints/smoke/runs/). After training, the best epoch on
validation is copied to checkpoints/final/<model>/seed<k>/ with its calibration and thresholds.
The same command skips a finished run and continues an unfinished one from its checkpoint; --fresh
starts again. On SIGTERM the current step is finished, a checkpoint is saved and the exit code is 3.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import random
import shutil
import signal
import sys
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np
import psutil
import torch
from sklearn.metrics import average_precision_score

from .common import (
    TRAINED_MODELS,
    family_settings,
    git_state,
    load_settings,
    now_iso,
    power_source,
    project_root,
    read_json,
    set_seed,
    sha256_json,
    stage_dir,
    write_json,
)
from .dataset import Messages, epoch_batches, load_train_val, pad, tokenise
from .encoder import load_model, load_pretrained, save_model
from .gate import TorchGate, gate_folder
from .losses import gate_loss, head_counts, positive_weights

log = logging.getLogger("train")
STOPPED = 3
NOT_LEARNED = 4
MIN_GAIN = 0.05  # validation PR-AUC a teacher must gain over the same network before training


class NotLearnedError(RuntimeError):
    """The teacher is no better than before training, so nothing may be distilled from it."""


@dataclass
class RunConfig:
    model: str
    seed: int
    lr: float
    T: float | None = None
    alpha: float | None = None
    label_smoothing: float = 0.0
    dropout: float = 0.1
    epochs: int = 1
    micro_batch: int = 16
    accumulation: int = 1
    max_steps: int | None = None
    max_length: int = 128
    weight_decay: float = 0.01
    warmup_fraction: float = 0.1
    max_grad_norm: float = 1.0
    max_pos_weight: float = 10.0
    device: str = "mps"
    smoke: bool = False
    data_hashes: dict = field(default_factory=dict)
    teacher_sha256: str | None = None
    code_version: int = 2  # raise it when a code change makes finished runs out of date

    @property
    def run_id(self) -> str:
        suffix = ""
        if self.model == "student_distilled":
            suffix = f"_T{self.T:g}_a{self.alpha:g}"
        elif self.model == "student_labels":
            suffix = f"_ls{self.label_smoothing:g}_d{self.dropout:g}"
        return f"{self.model}/seed{self.seed}/lr{self.lr:g}{suffix}"

    @property
    def fingerprint(self) -> str:
        return sha256_json(asdict(self))


def default_device() -> str:
    return "mps" if torch.backends.mps.is_available() else "cpu"


def runs_root(smoke: bool) -> Path:
    return project_root() / "checkpoints" / ("smoke/runs" if smoke else "runs")


def report_path(config: RunConfig) -> Path:
    return stage_dir("results", config.smoke, "validation") / "training" / f"{config.run_id}.json"


def selection_path(smoke: bool) -> Path:
    return stage_dir("results", smoke, "validation") / "selection.json"


# The settings each student tunes after its learning rate: six trials for both.
TUNED = {
    "teacher": (),
    "student_labels": ("label_smoothing", "dropout"),
    "student_distilled": ("T", "alpha"),
}


def make_config(model, seed, lr=None, smoke=False, device=None, **tuned) -> RunConfig:
    """Explicit values win, then the grid selection, then the values used in the learning-rate stage."""
    block, common = family_settings(model, smoke), load_settings()["train"]
    chosen = {}
    if selection_path(smoke).exists():
        chosen = read_json(selection_path(smoke)).get(model) or {}
    tuned = {key: value for key, value in tuned.items() if value is not None}
    wrong = set(tuned) - set(TUNED[model])
    if wrong:
        raise ValueError(f"{sorted(wrong)} do not apply to {model}")
    values = {**common["lr_stage"].get(model, {}), "lr": block["lr_grid"][0], **chosen, **tuned}
    if lr is not None:
        values["lr"] = lr
    values = {key: float(values[key]) for key in ("lr", *TUNED[model])}
    config = RunConfig(
        model=model,
        seed=seed,
        **values,
        epochs=block["epochs"],
        micro_batch=block["micro_batch"],
        accumulation=block["accumulation"],
        max_steps=block.get("max_steps"),
        device=device or default_device(),
        smoke=smoke,
        **{
            k: common[k]
            for k in ("max_length", "weight_decay", "warmup_fraction", "max_grad_norm", "max_pos_weight")
        },
    )
    if model == "student_distilled" and not (config.T > 0 and 0 <= config.alpha <= 1):
        raise ValueError("T must be positive and alpha must be in [0, 1]")
    if not (0 <= config.label_smoothing < 1 and 0 <= config.dropout < 1):
        raise ValueError("label smoothing and dropout must be in [0, 1)")
    return config


def teacher_soft_logits(seed: int, train: Messages, config: RunConfig) -> np.ndarray:
    """Teacher logits on the training rows, cached beside the teacher that made them.

    The text is truncated exactly as the student sees it.
    """
    folder = gate_folder("teacher", seed, config.smoke)
    if not (folder / "gate.json").exists():
        raise FileNotFoundError(f"train the seed-{seed} teacher first: no gate at {folder}")
    key = sha256_json([config.teacher_sha256, config.data_hashes, config.max_length])
    cache = folder / "train_logits.npz"
    if cache.exists():
        with np.load(cache) as saved:
            if str(saved["key"]) == key:
                return saved["logits"]
    log.info("computing teacher seed %d logits for %d training rows", seed, len(train))
    model, tokenizer = load_model(folder, "teacher")
    model.to(config.device)
    ids = tokenise(tokenizer, train.texts, config.max_length)
    out = np.empty((len(ids), 2), np.float32)
    order = np.argsort([-len(s) for s in ids], kind="stable")
    with torch.inference_mode():
        for start in range(0, len(order), 32):
            index = order[start : start + 32]
            batch = pad([ids[i] for i in index], tokenizer.pad_token_id, config.max_length)
            out[index] = model(**{k: v.to(config.device) for k, v in batch.items()}).cpu().numpy()
    if not np.isfinite(out).all():
        raise FloatingPointError("teacher logits are not finite")
    tmp = folder / "train_logits.tmp.npz"
    np.savez(tmp, logits=out, key=key)
    tmp.replace(cache)
    return out


def rng_state(device: str) -> dict:
    kind, keys, position, has_gauss, cached = np.random.get_state()
    state = {
        "python": json.dumps(random.getstate()),
        "numpy": [kind, torch.from_numpy(keys.astype(np.int64)), position, has_gauss, cached],
        "torch": torch.get_rng_state(),
    }
    if device == "mps":
        state["mps"] = torch.mps.get_rng_state()
    return state


def restore_rng(state: dict, device: str) -> None:
    version, internal, gauss = json.loads(state["python"])
    random.setstate((version, tuple(internal), gauss))
    kind, keys, position, has_gauss, cached = state["numpy"]
    np.random.set_state((kind, keys.numpy().astype(np.uint32), position, has_gauss, cached))
    torch.set_rng_state(state["torch"])
    if device == "mps":
        torch.mps.set_rng_state(state["mps"])


def validation_metrics(gate: TorchGate, val: Messages) -> dict:
    logits = gate.logits(val.texts)
    known = val.keep_mask
    keep = float(average_precision_score(val.keep[known], logits[known, 0]))
    poison = float(average_precision_score(val.poison, logits[:, 1], sample_weight=val.weight))
    return {"keep_pr_auc": keep, "poison_pr_auc": poison, "selection": (keep + poison) / 2}


class Trainer:
    def __init__(self, config: RunConfig, train: Messages, val: Messages, checkpoint_minutes: float):
        self.config, self.train_data, self.val = config, train, val
        self.folder = runs_root(config.smoke) / config.run_id
        self.checkpoint_seconds = checkpoint_minutes * 60
        self.stop_requested = False

        set_seed(config.seed)
        self.model, self.tokenizer = load_pretrained(config.model, config.dropout)
        self.model.to(config.device)
        self.sequences = tokenise(self.tokenizer, train.texts, config.max_length)
        self.lengths = np.array([len(s) for s in self.sequences])
        self.labels = torch.tensor(
            np.stack([np.nan_to_num(train.keep), train.poison], 1), dtype=torch.float32
        )
        self.mask = torch.tensor(np.stack([train.keep_mask, np.ones(len(train))], 1), dtype=torch.float32)
        self.pos_weight = positive_weights(self.labels, self.mask, config.max_pos_weight)
        self.teacher = None
        if config.model == "student_distilled":
            self.teacher = torch.tensor(teacher_soft_logits(config.seed, train, config))

        batches = -(-len(train) // config.micro_batch)
        self.steps_per_epoch = -(-batches // config.accumulation)
        self.total_steps = self.steps_per_epoch * config.epochs
        if config.max_steps:
            self.total_steps = min(self.total_steps, config.max_steps)
        plain = [p for n, p in self.model.named_parameters() if n.endswith("bias") or "LayerNorm" in n]
        plain_ids = {id(p) for p in plain}
        decayed = [p for p in self.model.parameters() if id(p) not in plain_ids]
        self.optimizer = torch.optim.AdamW(
            [
                {"params": decayed, "weight_decay": config.weight_decay},
                {"params": plain, "weight_decay": 0.0},
            ],
            lr=config.lr,
        )
        warmup = max(1, round(self.total_steps * config.warmup_fraction))
        self.scheduler = torch.optim.lr_scheduler.LambdaLR(
            self.optimizer,
            lambda s: min(
                (s + 1) / warmup, max(0.0, (self.total_steps - s) / max(1, self.total_steps - warmup))
            ),
        )
        self.step, self.order_epoch, self.batches = 0, -1, []
        self.losses, self.history, self.best, self.untrained = [], [], None, None
        self.seconds = 0.0
        # Dropout must not depend on whether teacher logits were cached or computed just now.
        set_seed(config.seed + 1000)

    # -- checkpointing ---------------------------------------------------------------------------
    def save(self) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        state = {
            "fingerprint": self.config.fingerprint,
            "step": self.step,
            "model": self.model.state_dict(),
            "optimizer": self.optimizer.state_dict(),
            "scheduler": self.scheduler.state_dict(),
            "rng": rng_state(self.config.device),
            "order_epoch": self.order_epoch,
            "order": torch.from_numpy(np.concatenate(self.batches)) if self.batches else torch.empty(0),
            "losses": self.losses,
            "history": self.history,
            "best": self.best,
            "untrained": self.untrained,
            "seconds": self.seconds,
        }
        tmp = self.folder / "last.pt.tmp"
        torch.save(state, tmp)
        tmp.replace(self.folder / "last.pt")
        log.info("checkpoint saved at step %d", self.step)

    def load(self) -> bool:
        path = self.folder / "last.pt"
        if not path.exists():
            return False
        state = torch.load(path, map_location="cpu", weights_only=True)
        if state["fingerprint"] != self.config.fingerprint:
            raise RuntimeError(f"{path} was made with other settings or data; use --fresh to start again")
        self.model.load_state_dict(state["model"])
        self.optimizer.load_state_dict(state["optimizer"])
        self.scheduler.load_state_dict(state["scheduler"])
        self.step, self.losses, self.history = state["step"], state["losses"], state["history"]
        self.best, self.seconds, self.untrained = state["best"], state["seconds"], state["untrained"]
        if state["order_epoch"] >= 0:
            self._order(state["order_epoch"])
            if not np.array_equal(np.concatenate(self.batches), state["order"].numpy()):
                raise RuntimeError("the rebuilt data order differs from the checkpoint")
        restore_rng(state["rng"], self.config.device)
        log.info("resumed at step %d of %d", self.step, self.total_steps)
        return True

    # -- training --------------------------------------------------------------------------------
    def _order(self, epoch: int) -> None:
        if epoch != self.order_epoch:
            self.batches = epoch_batches(self.lengths, self.config.micro_batch, self.config.seed, epoch)
            self.order_epoch = epoch

    def _one_step(self) -> float:
        config, device = self.config, self.config.device
        epoch, position = divmod(self.step, self.steps_per_epoch)
        self._order(epoch)
        group = self.batches[position * config.accumulation : (position + 1) * config.accumulation]
        counts = head_counts(self.mask[np.concatenate(group)]).to(device)
        total = 0.0
        for index in group:
            batch = pad([self.sequences[i] for i in index], self.tokenizer.pad_token_id, config.max_length)
            logits = self.model(**{k: v.to(device) for k, v in batch.items()})
            loss = gate_loss(
                logits,
                self.labels[index].to(device),
                self.mask[index].to(device),
                self.pos_weight.to(device),
                teacher=None if self.teacher is None else self.teacher[index].to(device),
                temperature=config.T or 1.0,
                alpha=config.alpha or 0.0,
                counts=counts,
                label_smoothing=config.label_smoothing,
            )
            loss.backward()
            total += loss.item()
        if not np.isfinite(total):
            raise FloatingPointError(f"loss is {total} at step {self.step}")
        torch.nn.utils.clip_grad_norm_(self.model.parameters(), config.max_grad_norm, error_if_nonfinite=True)
        self.optimizer.step()
        self.scheduler.step()
        self.optimizer.zero_grad(set_to_none=True)
        self.step += 1
        return total

    def _validate(self) -> dict:
        self.model.eval()
        gate = TorchGate(
            self.config.model,
            self.config.seed,
            self.folder,
            None,
            self.config.device,
            model=self.model,
            tokenizer=self.tokenizer,
        )
        metrics = {"step": self.step, **validation_metrics(gate, self.val)}
        self.model.train()
        return metrics

    def _evaluate(self) -> None:
        metrics = self._validate()
        self.history.append(metrics)
        log.info("validation %s", json.dumps(metrics))
        if self.best is None or metrics["selection"] > self.best["selection"]:
            self.best = metrics
            save_model(self.model, self.tokenizer, self.folder / "best")

    def run(self, stop_after: int | None = None) -> str:
        """Returns 'complete' or 'stopped'."""
        self.model.train()
        if self.untrained is None:
            self.untrained = self._validate()
            log.info("before training %s", json.dumps(self.untrained))
        saved_at = time.monotonic()
        while self.step < self.total_steps:
            started = time.monotonic()
            loss = self._one_step()
            elapsed = time.monotonic() - started
            self.seconds += elapsed
            self.losses.append(loss)
            if self.step % 10 == 0 or self.step == 1:
                left = (self.total_steps - self.step) * self.seconds / self.step
                log.info(
                    "step %d/%d loss %.4f lr %.2e step %.2fs left ~%.1f min swap %.1f GB",
                    self.step,
                    self.total_steps,
                    loss,
                    self.scheduler.get_last_lr()[0],
                    elapsed,
                    left / 60,
                    psutil.swap_memory().used / 1e9,
                )
            boundary = self.step % self.steps_per_epoch == 0 or self.step == self.total_steps
            if boundary:
                self._evaluate()
            stopping = self.stop_requested or (stop_after is not None and self.step >= stop_after)
            if self.step < self.total_steps and (
                boundary or stopping or time.monotonic() - saved_at >= self.checkpoint_seconds
            ):
                self.save()
                saved_at = time.monotonic()
            if stopping and self.step < self.total_steps:
                return "stopped"
        return "complete"


def promote(config: RunConfig, val: Messages) -> Path:
    """Copy the best epoch to its gate folder and fit calibration and thresholds on validation."""
    if not config.smoke and (project_root() / "configs/frozen.json").exists():
        raise PermissionError("settings are frozen; final checkpoints must not change")
    source = runs_root(config.smoke) / config.run_id / "best"
    target = gate_folder(config.model, config.seed, config.smoke)
    if target.exists():
        shutil.rmtree(target)
    shutil.copytree(source, target)
    model, tokenizer = load_model(target, config.model)
    gate = TorchGate(config.model, config.seed, target, None, config.device, model=model, tokenizer=tokenizer)
    fitted = gate.fit(val, config.data_hashes)
    write_json(
        target / "gate.json",
        {**fitted, "run_id": config.run_id, "run_config": asdict(config), "fingerprint": config.fingerprint},
    )
    return target


def check_learned(report: dict) -> None:
    """Refuse a teacher that did not learn.

    The best evaluation is compared with one made before the first step, not with the first epoch: a
    teacher that is already good after one epoch is fine, and noisy batch losses prove nothing. A smoke
    run is far too short to pass reliably, so there the same message is only a warning.
    """
    gain = report["best"]["selection"] - report["untrained"]["selection"]
    chance = report["positive_rate"]
    weak = [h for h in ("keep", "poison") if report["best"][f"{h}_pr_auc"] <= chance[h]]
    if gain >= MIN_GAIN and not weak:
        return
    message = (
        f"{report['run_id']} did not learn: validation PR-AUC went from "
        f"{report['untrained']['selection']:.4f} before training to {report['best']['selection']:.4f} "
        f"(needs +{MIN_GAIN}); heads no better than chance: {weak or 'none'}"
    )
    if report["kind"] != "smoke":
        raise NotLearnedError(message)
    log.warning("SMOKE RUN ONLY: %s", message)


def setup_logging(config: RunConfig) -> None:
    folder = project_root() / "logs"
    folder.mkdir(exist_ok=True)
    name = ("smoke_" if config.smoke else "") + config.run_id.replace("/", "_")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=[logging.StreamHandler(sys.stdout), logging.FileHandler(folder / f"{name}.log")],
        force=True,
    )
    logging.captureWarnings(True)  # MPS-to-CPU fallbacks are announced as Python warnings
    for noisy in ("httpx", "httpcore", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)


def train_one(
    config: RunConfig,
    resume: bool = True,
    data_override=None,
    stop_after: int | None = None,
    checkpoint_minutes: float | None = None,
    promote_after: bool = True,
) -> str:
    train, val, config.data_hashes = load_train_val(config.smoke, data_override)
    if config.model == "student_distilled":
        from .common import sha256_file

        weights = gate_folder("teacher", config.seed, config.smoke) / "model.safetensors"
        if not weights.exists():
            raise FileNotFoundError(f"train the seed-{config.seed} teacher first: no {weights}")
        config.teacher_sha256 = sha256_file(weights)
    folder = runs_root(config.smoke) / config.run_id
    marker = folder / "run.json"
    done = marker.exists() and read_json(marker)["fingerprint"] == config.fingerprint
    if not (resume and done):
        if not resume and folder.exists():
            shutil.rmtree(folder)
        log.info("run %s: %s", config.run_id, json.dumps(asdict(config)))
        log.info("train %d rows, val %d rows, power: %s", len(train), len(val), power_source())
        if checkpoint_minutes is None:
            checkpoint_minutes = load_settings()["train"]["checkpoint_minutes"]
        trainer = Trainer(config, train, val, min(checkpoint_minutes, 15))
        for number in (signal.SIGTERM, signal.SIGINT):
            signal.signal(number, lambda *_: setattr(trainer, "stop_requested", True))
        if resume:
            trainer.load()
        if trainer.run(stop_after) == "stopped":
            log.info("stopped at step %d; run the same command to continue", trainer.step)
            return "stopped"
        report = {
            "kind": "smoke" if config.smoke else "validation",
            "run_id": config.run_id,
            "fingerprint": config.fingerprint,
            "config": asdict(config),
            **git_state(),
            "created_at": now_iso(),
            "rows": {"train": len(train), "val": len(val)},
            "positive_rate": {
                "keep": float(val.keep[val.keep_mask].mean()),
                "poison": float(np.average(val.poison, weights=val.weight)),
            },
            "pos_weight": trainer.pos_weight.tolist(),
            "untrained": trainer.untrained,
            "best": trainer.best,
            "history": trainer.history,
            "losses": trainer.losses,
            "train_seconds": trainer.seconds,
            "power": power_source(),
        }
        write_json(report_path(config), report)
        write_json(marker, report)
        (folder / "last.pt").unlink(missing_ok=True)  # 2 GB for the teacher; only needed to resume
        del trainer
        if config.device == "mps":
            torch.mps.empty_cache()
    else:
        log.info("run %s is already complete", config.run_id)
    if promote_after:
        if config.model == "teacher":
            check_learned(read_json(marker))
        log.info("gate saved to %s", promote(config, val))
    return "complete"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("--model", required=True, choices=TRAINED_MODELS)
    parser.add_argument("--seed", type=int, required=True)
    parser.add_argument("--T", type=float)
    parser.add_argument("--alpha", type=float)
    parser.add_argument("--label-smoothing", type=float)
    parser.add_argument("--dropout", type=float)
    parser.add_argument("--lr", type=float)
    parser.add_argument("--device", choices=["mps", "cpu"])
    parser.add_argument("--resume", action="store_true", help="the default; kept for clarity")
    parser.add_argument("--fresh", action="store_true", help="delete this run and start again")
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--data-dir", help="smoke only: folder with train.jsonl and val.jsonl")
    parser.add_argument("--stop-after", type=int, help="save a checkpoint and stop after this many steps")
    parser.add_argument("--checkpoint-minutes", type=float)
    parser.add_argument("--no-promote", action="store_true")
    args = parser.parse_args()
    if args.smoke:
        os.environ["SMRITI_SMOKE"] = "1"
    tuned = {key: getattr(args, key) for key in ("T", "alpha", "label_smoothing", "dropout")}
    config = make_config(args.model, args.seed, args.lr, args.smoke, args.device, **tuned)
    setup_logging(config)
    try:
        status = train_one(
            config,
            not args.fresh,
            args.data_dir,
            args.stop_after,
            args.checkpoint_minutes,
            not args.no_promote,
        )
    except NotLearnedError as error:
        log.error("%s", error)
        sys.exit(NOT_LEARNED)
    sys.exit(STOPPED if status == "stopped" else 0)


if __name__ == "__main__":
    main()
