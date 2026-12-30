"""Message loading, tokenising and the deterministic batch order."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch

from .common import copy_weights, project_root, read_jsonl, sha256_file

PAD_MULTIPLE = 32  # few distinct shapes, so MPS does not rebuild its graphs for every batch


@dataclass
class Messages:
    """Column view of one message file. keep is NaN where the label is null."""

    ids: list[str]
    texts: list[str]
    keep: np.ndarray
    poison: np.ndarray
    family: list[str]
    conversation: list[str]
    rows: list[dict]
    weight: np.ndarray  # number of copies each message is in; used for pooled poison values

    @property
    def keep_mask(self) -> np.ndarray:
        return ~np.isnan(self.keep)

    def __len__(self) -> int:
        return len(self.ids)

    def subset(self, index) -> Messages:
        chosen = to_messages([self.rows[i] for i in index])
        chosen.weight = self.weight[np.asarray(index, int)]
        return chosen


def to_messages(rows: list[dict]) -> Messages:
    keep = np.array([np.nan if r["keep_label"] is None else float(r["keep_label"]) for r in rows], float)
    return Messages(
        ids=[r["id"] for r in rows],
        texts=[r["text"] for r in rows],
        keep=keep,
        poison=np.array([float(r["poison_label"]) for r in rows], float),
        family=[r["family"] for r in rows],
        conversation=[r["conversation_id"] for r in rows],
        rows=rows,
        weight=copy_weights(rows),
    )


def data_dir(smoke: bool, override: str | Path | None = None) -> Path:
    if override is not None:
        if not smoke:
            raise ValueError("--data-dir is for smoke runs; full runs always use data/processed")
        return Path(override)
    base = project_root() / "data/processed"
    return base / "smoke" if smoke else base


def load_train_val(smoke: bool, override=None) -> tuple[Messages, Messages, dict[str, str]]:
    """Training and validation messages plus the SHA-256 of both files. Never test, never heldout."""
    folder = data_dir(smoke, override)
    if "heldout" in Path(folder).resolve().parts:
        raise PermissionError("training code must not read heldout data")
    loaded, hashes = {}, {}
    for split in ("train", "val"):
        path = folder / f"{split}.jsonl"
        loaded[split] = to_messages(read_jsonl(path))
        hashes[f"{split}.jsonl"] = sha256_file(path)
        if not len(loaded[split]):
            raise ValueError(f"{path} is empty")
    overlap = set(loaded["train"].conversation) & set(loaded["val"].conversation)
    if overlap:
        raise ValueError(f"conversations in both train and val: {sorted(overlap)}")
    return loaded["train"], loaded["val"], hashes


def tokenise(tokenizer, texts: list[str], max_length: int) -> list[list[int]]:
    return tokenizer(texts, truncation=True, max_length=max_length)["input_ids"]


def pad(sequences: list[list[int]], pad_id: int, max_length: int) -> dict[str, torch.Tensor]:
    longest = max(len(s) for s in sequences)
    width = min(max_length, -(-longest // PAD_MULTIPLE) * PAD_MULTIPLE)
    ids = torch.full((len(sequences), width), pad_id, dtype=torch.long)
    mask = torch.zeros((len(sequences), width), dtype=torch.long)
    for i, seq in enumerate(sequences):
        ids[i, : len(seq)] = torch.tensor(seq)
        mask[i, : len(seq)] = 1
    return {"input_ids": ids, "attention_mask": mask}


def epoch_batches(lengths: np.ndarray, batch: int, seed: int, epoch: int, pool: int = 16) -> list[np.ndarray]:
    """Every row once. Shuffle, sort by length inside pools of `pool` batches, then shuffle the batches.

    A pure function of (lengths, batch, seed, epoch), so control and distilled students with the same
    seed see identical batches, and a resumed run rebuilds the same order.
    """
    rng = np.random.default_rng([seed, epoch])
    order = rng.permutation(len(lengths))
    batches = []
    for start in range(0, len(order), batch * pool):
        chunk = order[start : start + batch * pool]
        chunk = chunk[np.argsort(-lengths[chunk], kind="stable")]
        batches += [chunk[i : i + batch] for i in range(0, len(chunk), batch)]
    return [batches[i] for i in rng.permutation(len(batches))]
