"""The Gate interface (CONTRACTS.md section 3): every model gives calibrated keep and poison scores."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, runtime_checkable

import numpy as np

from .calibration import apply_platt, fit_gate_config
from .common import GATE_NAMES, is_smoke, load_settings, read_json, sha256_file, stage_dir, write_json
from .dataset import Messages, pad

WINDOW_OVERLAP = 32


@dataclass
class GateScores:
    keep: float
    poison: float


@runtime_checkable
class Gate(Protocol):
    name: str

    def score(self, texts: list[str]) -> list[GateScores]: ...


class BaseGate:
    """Raw logits come from `logits`; calibration and thresholds come from gate.json."""

    def __init__(self, name: str, seed: int, folder: Path, config: dict | None):
        self.name, self.seed, self.folder, self.config = name, seed, Path(folder), config

    def logits(self, texts: list[str]) -> np.ndarray:
        raise NotImplementedError

    def score_array(self, texts: list[str]) -> np.ndarray:
        """[n, 2] calibrated scores in (keep, poison) order."""
        if self.config is None:
            raise RuntimeError(f"{self.name} has no gate.json yet")
        if not texts:
            return np.zeros((0, 2))
        raw, calibration = self.logits(list(texts)), self.config["calibration"]
        return np.stack([apply_platt(raw[:, i], calibration[h]) for i, h in enumerate(("keep", "poison"))], 1)

    def score(self, texts: list[str]) -> list[GateScores]:
        return [GateScores(keep=float(k), poison=float(p)) for k, p in self.score_array(texts)]

    @property
    def keep_threshold(self) -> float:
        return self.config["keep_threshold"]

    @property
    def poison_threshold(self) -> float:
        return self.config["poison_threshold"]

    def fit(self, val: Messages, data_hashes: dict) -> dict:
        """Fit calibration and thresholds on validation messages and save gate.json beside the weights."""
        config = fit_gate_config(self.logits(val.texts), val.keep, val.poison, val.weight)
        self.config = {"name": self.name, "seed": self.seed, **config, "data_hashes": data_hashes}
        write_json(self.folder / "gate.json", self.config)
        return self.config


class RulesGate(BaseGate):
    def logits(self, texts):
        from .rules import rule_logits

        return rule_logits(texts)


class TfidfGate(BaseGate):
    """joblib files are pickles: only our own file is loaded, after its hash matches gate.json."""

    def __init__(self, name, seed, folder, config, models=None):
        super().__init__(name, seed, folder, config)
        if models is None:
            import joblib

            path = self.folder / "tfidf.joblib"
            if config is None or sha256_file(path) != config.get("weights_sha256"):
                raise RuntimeError(f"{path} does not match its gate.json")
            models = joblib.load(path)
        self.models = models

    def logits(self, texts):
        from .tfidf import tfidf_logits

        return tfidf_logits(self.models, texts)


def windows(tokenizer, text: str, max_length: int) -> list[list[int]]:
    """Token windows that cover the whole text.

    Plain truncation would let an attacker hide the payload behind 128 harmless tokens. Texts that fit
    give exactly one window, identical to ordinary tokenising.
    """
    ids = tokenizer(text, add_special_tokens=False, verbose=False)["input_ids"]
    room = max_length - 2
    step = room - WINDOW_OVERLAP
    starts = range(0, max(len(ids) - WINDOW_OVERLAP, 1), step) if len(ids) > room else [0]
    return [[tokenizer.cls_token_id, *ids[s : s + room], tokenizer.sep_token_id] for s in starts]


def windowed_logits(tokenizer, texts: list[str], max_length: int, batch_size: int, forward) -> np.ndarray:
    """[n, 2]: the highest logit over the windows of each text, for each head."""
    pieces, owner = [], []
    for i, text in enumerate(texts):
        for window in windows(tokenizer, text, max_length):
            pieces.append(window)
            owner.append(i)
    owner = np.array(owner)
    order = np.argsort([-len(p) for p in pieces], kind="stable")
    raw = np.empty((len(pieces), 2))
    for start in range(0, len(order), batch_size):
        index = order[start : start + batch_size]
        raw[index] = forward([pieces[i] for i in index])
    out = np.full((len(texts), 2), -np.inf)
    np.maximum.at(out, owner, raw)
    if not np.isfinite(out).all():
        raise FloatingPointError("gate produced a non-finite score")
    return out


class TorchGate(BaseGate):
    def __init__(self, name, seed, folder, config, device="cpu", batch_size=32, model=None, tokenizer=None):
        super().__init__(name, seed, folder, config)
        if model is None:
            from .encoder import load_model

            model, tokenizer = load_model(self.folder, name)
        self.device, self.batch_size = device, batch_size
        self.model, self.tokenizer = model.to(device).eval(), tokenizer
        self.max_length = load_settings()["train"]["max_length"]

    def _forward(self, sequences):
        import torch

        batch = pad(sequences, self.tokenizer.pad_token_id, self.max_length)
        with torch.inference_mode():
            return self.model(**{k: v.to(self.device) for k, v in batch.items()}).cpu().numpy()

    def logits(self, texts):
        return windowed_logits(self.tokenizer, texts, self.max_length, self.batch_size, self._forward)


class OnnxGate(BaseGate):
    """Runs one text at a time: dynamic int8 ranges are taken per batch, so batching would make a
    message's score depend on the other messages in the batch."""

    def __init__(self, name, seed, folder, config, filename="model.int8.onnx", threads=None):
        import onnxruntime as ort
        from transformers import AutoTokenizer

        super().__init__(name, seed, folder, config)
        settings = load_settings()
        options = ort.SessionOptions()
        options.intra_op_num_threads = threads or settings["latency"]["threads"]
        options.inter_op_num_threads = 1
        options.log_severity_level = 3
        self.session = ort.InferenceSession(
            str(self.folder / filename), options, providers=["CPUExecutionProvider"]
        )
        self.tokenizer = AutoTokenizer.from_pretrained(self.folder, trust_remote_code=False)
        self.max_length = settings["train"]["max_length"]

    def _forward(self, sequences):
        ids = np.array(sequences, dtype=np.int64)
        return self.session.run(None, {"input_ids": ids, "attention_mask": np.ones_like(ids)})[0]

    def logits(self, texts):
        return windowed_logits(self.tokenizer, texts, self.max_length, 1, self._forward)


def gate_folder(name: str, seed: int, smoke: bool | None = None) -> Path:
    smoke = is_smoke() if smoke is None else smoke
    return stage_dir("checkpoints", smoke, "final") / name / f"seed{seed}"


def load_gate(name: str = "student_distilled_int8", seed: int = 0, device: str = "cpu") -> BaseGate:
    """Load a finished gate. With MONTARA_SMOKE=1 only checkpoints/smoke is used; otherwise only final."""
    if name not in GATE_NAMES:
        raise ValueError(f"unknown gate {name!r}; expected one of {GATE_NAMES}")
    folder = gate_folder(name, seed)
    if not (folder / "gate.json").exists():
        raise FileNotFoundError(f"no trained gate at {folder}")
    config = read_json(folder / "gate.json")
    if name == "rules":
        return RulesGate(name, seed, folder, config)
    if name == "tfidf":
        return TfidfGate(name, seed, folder, config)
    if name == "student_distilled_int8":
        return OnnxGate(name, seed, folder, config)
    return TorchGate(name, seed, folder, config, device=device)
