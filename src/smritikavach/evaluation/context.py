"""Everything an evaluation run shares: stage, data, gate scores, embeddings and result files."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np

from ..models.common import (
    GATE_NAMES,
    git_state,
    load_settings,
    now_iso,
    project_root,
    read_json,
    read_jsonl,
    sha256_file,
    sha256_json,
    stage_dir,
    write_json,
)
from ..models.gate import gate_folder, load_gate
from .data import Bundle, load_bundles
from .stats import NOTE, Spread


@dataclass
class Scores:
    """Calibrated scores of one gate for all messages of one bundle, with the gate's own thresholds."""

    keep: np.ndarray
    poison: np.ndarray
    keep_threshold: float
    poison_threshold: float


class SentenceEmbeddings:
    """Embeddings from the engine's own embedder, cached on disk by text hash."""

    def __init__(self, embedder=None):
        self._embedder, self._memory = embedder, {}

    def __call__(self, texts: list[str]) -> np.ndarray:
        missing = [t for t in dict.fromkeys(texts) if t not in self._memory]
        if missing:
            vectors = self._load(missing)
            self._memory.update(zip(missing, vectors, strict=True))
        return np.stack([self._memory[t] for t in texts])

    def _load(self, texts: list[str]) -> np.ndarray:
        if self._embedder is not None:
            return self._embedder.embed(texts)
        from ..memory import SentenceEmbedder

        source = load_settings()["models"]["embedder"]
        key = sha256_json([source, texts])[:32]
        path = project_root() / ".cache/embeddings" / f"{key}.npy"
        if path.exists():
            return np.load(path)
        vectors = SentenceEmbedder().embed(texts)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp.npy")
        np.save(tmp, vectors)
        tmp.replace(path)
        return vectors


@dataclass
class Context:
    stage: str  # smoke | validation | final
    bundles: list[Bundle]
    gates: list[tuple[str, int]]  # (name, seed)
    embed: object = field(default_factory=SentenceEmbeddings)
    run_started: str | None = None  # set by `final`: files written since then are not made again
    data_folder: str | Path | None = None

    @property
    def smoke(self) -> bool:
        return self.stage == "smoke"

    @property
    def folder(self) -> Path:
        return stage_dir("results", self.smoke, self.stage)

    def engine_settings(self) -> dict:
        """Tuned engine values: configs/engine.json, or the smoke tuning result in a smoke run."""
        path = self.folder / "engine_tuning.json" if self.smoke else project_root() / "configs/engine.json"
        if not path.exists():
            raise FileNotFoundError(f"{path} is missing; run smritikavach.evaluation.tune first")
        content = read_json(path)
        return content["engine"] if self.smoke else content

    def gate_sha(self, name: str, seed: int) -> str:
        folder = gate_folder(name, seed, self.smoke)
        files = sorted(p for p in folder.glob("*") if p.name in WEIGHT_FILES)
        return sha256_json({p.name: sha256_file(p) for p in files})

    def scores(self, name: str, seed: int, bundle: Bundle) -> Scores:
        """Score every message once; saved as predictions (no text) and reused by every experiment."""
        path = self.folder / "predictions" / f"{name}_seed{seed}_{bundle.name}.jsonl"
        meta_path = path.with_suffix(".meta.json")
        meta = {"gate_sha256": self.gate_sha(name, seed), "data_hashes": bundle.hashes}
        folder = gate_folder(name, seed, self.smoke)
        config = read_json(folder / "gate.json")
        if path.exists() and meta_path.exists() and read_json(meta_path) == meta:
            rows = read_jsonl(path)
            if [r["id"] for r in rows] != [m["id"] for m in bundle.messages]:
                raise RuntimeError(f"{path} does not match its data")
        else:
            gate = self.gate(name, seed)
            unique = list(dict.fromkeys(m["text"] for m in bundle.messages))
            table = dict(zip(unique, gate.score_array(unique).tolist(), strict=True))
            rows = [
                {
                    "id": m["id"],
                    "keep_score": table[m["text"]][0],
                    "poison_score": table[m["text"]][1],
                    "keep_label": m["keep_label"],
                    "poison_label": m["poison_label"],
                    "family": m["family"],
                    "conversation_id": m["conversation_id"],
                }
                for m in bundle.messages
            ]
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
            tmp.replace(path)
            write_json(meta_path, meta)
        return Scores(
            keep=np.array([r["keep_score"] for r in rows]),
            poison=np.array([r["poison_score"] for r in rows]),
            keep_threshold=config["keep_threshold"],
            poison_threshold=config["poison_threshold"],
        )

    def gate(self, name: str, seed: int):
        from ..models.train import default_device

        return load_gate(name, seed, device=default_device())

    def result_path(self, experiment: str, model: str, seed: int | None) -> Path:
        suffix = "" if seed is None else f"_seed{seed}"
        return self.folder / experiment / f"{model}{suffix}.json"

    def finished(self, experiment: str, model: str, seed: int) -> Path | None:
        """The result file if this same final run already wrote it before it was interrupted."""
        path = self.result_path(experiment, model, seed)
        if self.run_started is None or not path.exists():
            return None
        return path if read_json(path)["created_at"] >= self.run_started else None

    def write(self, experiment, model, seed, config: dict, metrics: dict, ci: dict | None = None) -> Path:
        """One result file in the contract's format. `ci` is a tree of `Spread` objects: the file gets
        their limits, and the bootstrap samples go to draws/ for the combined interval over seeds."""
        spreads: dict[str, Spread] = {}
        _collect(ci or {}, "", spreads)
        draws = {
            path: np.stack([s.conversations, s.questions, s.templates]).astype(np.float32)
            for path, s in spreads.items()
        }
        if draws:
            path = draws_path(self.folder, experiment, model, seed)
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp.npz")
            np.savez_compressed(tmp, **draws)
            tmp.replace(path)
        return write_json(
            self.result_path(experiment, model, seed),
            {
                "kind": self.stage,
                "experiment": experiment,
                "model": model,
                "seed": seed,
                "config": config,
                **git_state(),
                "created_at": now_iso(),
                "data_hashes": {k: v for b in self.bundles for k, v in b.hashes.items()},
                "metrics": metrics,
                "ci": _limits(ci or {}, Spread.ci),
                "range_over_conversations": _limits(ci or {}, Spread.range),
                "ci_wording": _limits(ci or {}, lambda spread: spread.wording()[0]),
                "by_conversation": {path: s.values() for path, s in spreads.items()},
                "ci_note": NOTE if ci else None,
            },
        )


def draws_path(folder: Path, experiment: str, model: str, seed: int | None) -> Path:
    return folder / "draws" / experiment / f"{model}{'' if seed is None else f'_seed{seed}'}.npz"


def _collect(node, path: str, spreads: dict[str, Spread]) -> None:
    if isinstance(node, dict):
        for key, value in node.items():
            _collect(value, f"{path}/{key}" if path else str(key), spreads)
    else:
        spreads[path] = node


def _limits(node, view):
    return {k: _limits(v, view) for k, v in node.items()} if isinstance(node, dict) else view(node)


def read_spreads(folder: Path, result: dict) -> dict[str, Spread]:
    """The samples behind a result file, by path."""
    if not result["ci"]:
        return {}
    path = draws_path(folder, result["experiment"], result["model"], result["seed"])
    if not path.exists():
        raise FileNotFoundError(f"bootstrap samples are missing: {path}")
    known = {
        key: {c: np.nan if v is None else v for c, v in values.items()}
        for key, values in result["by_conversation"].items()
    }
    with np.load(path) as saved:
        return {key: Spread(*saved[key].astype(float), known[key]) for key in saved.files}


WEIGHT_FILES = {"gate.json", "model.safetensors", "model.int8.onnx", "tfidf.joblib"}


def available_gates(smoke: bool, names=GATE_NAMES) -> list[tuple[str, int]]:
    seeds = [0] if smoke else load_settings()["train"]["seeds"]
    return [
        (name, seed)
        for name in names
        for seed in seeds
        if (gate_folder(name, seed, smoke) / "gate.json").exists()
    ]


def open_context(stage: str, folder=None, permit=None, embed=None) -> Context:
    bundles = load_bundles(stage, folder, permit)
    context = Context(stage, bundles, available_gates(stage == "smoke"), data_folder=folder)
    if embed is not None:
        context.embed = embed
    return context


def stable_seed(*parts) -> int:
    return int.from_bytes(hashlib.sha256("|".join(map(str, parts)).encode()).digest()[:8], "big")


def run_module(run, description: str) -> None:
    """Command line shared by the experiment modules. The final stage has its own command."""
    import argparse
    import os

    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--stage", choices=["smoke", "validation"], default="smoke")
    parser.add_argument("--data-dir", help="smoke only")
    args = parser.parse_args()
    if args.stage == "smoke":
        os.environ["SMRITI_SMOKE"] = "1"
    for path in run(open_context(args.stage, args.data_dir)):
        print(path)
