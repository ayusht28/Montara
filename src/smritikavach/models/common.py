"""Paths, settings, provenance and small helpers shared by training and evaluation."""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import math
import os
import random
import subprocess
from pathlib import Path

import numpy as np
import yaml

HEADS = ("keep", "poison")
TRAINED_MODELS = ("teacher", "student_labels", "student_distilled")
GATE_NAMES = ("rules", "tfidf", *TRAINED_MODELS, "student_distilled_int8")

# Used when configs/base.yaml has no value for the key. Everything under `train:` there wins.
TRAIN_DEFAULTS = {
    "seeds": [0, 1, 2],
    "max_length": 128,
    "grid": {"T": [1, 2, 4], "alpha": [0.5, 0.9]},
    "control_grid": {"label_smoothing": [0.0, 0.05, 0.1], "dropout": [0.1, 0.2]},
    # Settings held fixed while the learning rate is chosen.
    "lr_stage": {
        "student_labels": {"label_smoothing": 0.0, "dropout": 0.1},
        "student_distilled": {"T": 2, "alpha": 0.5},
    },
    "weight_decay": 0.01,
    "warmup_fraction": 0.1,
    "max_grad_norm": 1.0,
    "max_pos_weight": 10.0,
    "checkpoint_minutes": 10,
    # Teacher and student differ in size; both students always share one block.
    "teacher": {"lr_grid": [1e-5, 2e-5], "epochs": 4, "micro_batch": 8, "accumulation": 2},
    "student": {"lr_grid": [3e-5, 6e-5, 1e-4], "epochs": 6, "micro_batch": 32, "accumulation": 1},
}
SMOKE_OVERRIDES = {
    "teacher": {"lr_grid": [3e-5], "epochs": 50, "micro_batch": 8, "accumulation": 2, "max_steps": 24},
    "student": {"lr_grid": [1e-4], "epochs": 50, "micro_batch": 16, "accumulation": 1, "max_steps": 60},
}


def project_root() -> Path:
    """The project folder; SMRITI_ROOT lets tests use a throwaway folder."""
    return Path(os.environ.get("SMRITI_ROOT") or Path(__file__).resolve().parents[3])


def is_smoke() -> bool:
    return os.environ.get("SMRITI_SMOKE") == "1"


def stage_dir(base: str, smoke: bool, full: str) -> Path:
    """checkpoints/smoke or checkpoints/<full>, results/smoke or results/<full>."""
    return project_root() / base / ("smoke" if smoke else full)


def load_settings() -> dict:
    # Pinned models and settings always come from the real repository, even under SMRITI_ROOT.
    path = project_root() / "configs/base.yaml"
    if not path.exists():
        path = Path(__file__).resolve().parents[3] / "configs/base.yaml"
    settings = yaml.safe_load(path.read_text())
    settings["train"] = _merge(TRAIN_DEFAULTS, settings.get("train") or {})
    return settings


def _merge(base: dict, override: dict) -> dict:
    out = dict(base)
    for key, value in override.items():
        out[key] = _merge(base[key], value) if isinstance(base.get(key), dict) else value
    return out


def family_settings(model: str, smoke: bool = False) -> dict:
    """Training block of the teacher or of the (shared) student."""
    kind = "teacher" if model == "teacher" else "student"
    block = dict(load_settings()["train"][kind])
    return {**block, **SMOKE_OVERRIDES[kind]} if smoke else block


def set_seed(seed: int) -> None:
    import torch

    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)  # also seeds MPS


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def sha256_json(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def git_state() -> dict:
    """Commit and dirtiness of everything that can change a result (results/ itself is excluded)."""

    def run(*args):
        return subprocess.run(["git", *args], cwd=project_root(), capture_output=True, text=True)

    head = run("rev-parse", "HEAD")
    if head.returncode != 0:
        return {"git_commit": None, "git_dirty": None}
    status = run("status", "--porcelain", "--", "src", "configs", "data/frozen_hashes.json")
    return {"git_commit": head.stdout.strip(), "git_dirty": bool(status.stdout.strip())}


def now_iso() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


def jsonable(value):
    """Plain JSON types; NaN and infinity become null, never a made-up number."""
    if isinstance(value, dict):
        return {str(k): jsonable(v) for k, v in value.items()}
    if isinstance(value, list | tuple):
        return [jsonable(v) for v in value]
    if isinstance(value, np.ndarray):
        return jsonable(value.tolist())
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, Path):
        return str(value)
    return value


def write_json(path: Path, value) -> Path:
    """Atomic write, so an interrupted run never leaves half a file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(jsonable(value), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path


def read_json(path: Path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def read_jsonl(path: Path) -> list[dict]:
    with open(path, encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def power_source() -> str:
    """'mains', 'battery' or 'unknown'."""
    import psutil

    try:
        battery = psutil.sensors_battery()
    except (AttributeError, NotImplementedError, OSError):
        return "unknown"
    if battery is None or battery.power_plugged is None:
        return "unknown"
    return "mains" if battery.power_plugged else "battery"
