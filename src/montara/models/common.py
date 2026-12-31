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

# configs/base.yaml is the only source of settings. These keys must be there: a missing one is an error.
_BLOCK = ("lr_grid", "epochs", "micro_batch", "accumulation")
REQUIRED_SETTINGS = (
    "models.teacher", "models.student", "models.embedder", "models.answerer", "data.data_seed",
    "train.seeds", "train.max_length", "train.weight_decay", "train.warmup_fraction", "train.max_grad_norm",
    "train.max_pos_weight", "train.checkpoint_minutes", "train.grid.T", "train.grid.alpha",
    "train.control_grid.label_smoothing", "train.control_grid.dropout",
    "train.lr_stage.student_labels.label_smoothing", "train.lr_stage.student_labels.dropout",
    "train.lr_stage.student_distilled.T", "train.lr_stage.student_distilled.alpha",
    *(f"train.{kind}.{key}" for kind in ("teacher", "student") for key in _BLOCK),
    "source_weights.user", "source_weights.assistant", "source_weights.external", "retrieval.k",
    "adaptive.query_limit", "latency.threads", "latency.warmup", "latency.repeats",
    "answer_sample.longmemeval_attacks", "answer_sample.seed", "answer_sample.k",
)  # fmt: skip
# Tiny runs that only prove the code works. Their numbers are never reported.
SMOKE_OVERRIDES = {
    "teacher": {"lr_grid": [3e-5], "epochs": 50, "micro_batch": 8, "accumulation": 2, "max_steps": 24},
    "student": {"lr_grid": [1e-4], "epochs": 50, "micro_batch": 16, "accumulation": 1, "max_steps": 60},
}


def project_root() -> Path:
    """The project folder; MONTARA_ROOT lets tests use a throwaway folder."""
    return Path(os.environ.get("MONTARA_ROOT") or Path(__file__).resolve().parents[3])


def is_smoke() -> bool:
    return os.environ.get("MONTARA_SMOKE") == "1"


def stage_dir(base: str, smoke: bool, full: str) -> Path:
    """checkpoints/smoke or checkpoints/<full>, results/smoke or results/<full>."""
    return project_root() / base / ("smoke" if smoke else full)


def load_settings() -> dict:
    # Pinned models and settings always come from the real repository, even under MONTARA_ROOT.
    path = project_root() / "configs/base.yaml"
    if not path.exists():
        path = Path(__file__).resolve().parents[3] / "configs/base.yaml"
    settings = yaml.safe_load(path.read_text())
    missing = [key for key in REQUIRED_SETTINGS if not _has(settings, key)]
    if missing:
        raise KeyError(f"{path} has no value for: {', '.join(missing)}")
    return settings


def _has(settings, dotted: str) -> bool:
    for part in dotted.split("."):
        if not isinstance(settings, dict) or settings.get(part) is None:
            return False
        settings = settings[part]
    return True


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


def copy_of(row: dict) -> int | None:
    """The copy of the conversation that an inserted message belongs to; None for a genuine message,
    which is in every copy. Files older than CONTRACTS.md section 10 have no field: one copy, 0."""
    if "copy" not in row:
        return 0 if row["generated"] else None
    if (row["copy"] is None) == bool(row["generated"]):
        raise ValueError(f"{row['id']}: inserted messages need a copy number, genuine ones must have null")
    return row["copy"]


def conversation_copies(rows: list[dict]) -> dict[str, list[int]]:
    """conversation_id -> its copy numbers. A conversation without inserted messages is one copy, 0."""
    found: dict[str, set[int]] = {}
    for row in rows:
        copies = found.setdefault(row["conversation_id"], set())
        if (copy := copy_of(row)) is not None:
            copies.add(copy)
    return {conversation: sorted(copies) or [0] for conversation, copies in found.items()}


def copy_weights(rows: list[dict]) -> np.ndarray:
    """In how many copies each stored message occurs. Pooled values use these weights, which gives the
    same result as writing out every copy, without scoring a text twice."""
    copies = conversation_copies(rows)
    return np.array([len(copies[r["conversation_id"]]) if copy_of(r) is None else 1 for r in rows], float)
