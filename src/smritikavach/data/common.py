"""Paths, settings and small file helpers for the data pipeline."""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterable
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[3]
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "data" / "reports"
RAW_FILES = {
    "locomo": ROOT / "data/raw/locomo/locomo10.json",
    "longmemeval": ROOT / "data/raw/longmemeval/longmemeval_s_cleaned.json",
}
SPLIT_FILES = {"train": "train", "val": "val", "test": "test", "ood": "longmemeval"}


def settings() -> dict:
    return yaml.safe_load((ROOT / "configs/base.yaml").read_text(encoding="utf-8"))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        while block := fh.read(1 << 20):
            digest.update(block)
    return digest.hexdigest()


def read_jsonl(path: Path) -> list[dict]:
    with Path(path).open(encoding="utf-8") as fh:
        return [json.loads(line) for line in fh if line.strip()]


def _atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def write_jsonl(path: Path, rows: Iterable[dict]) -> None:
    _atomic(path, "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))


def write_json(path: Path, value: object) -> None:
    _atomic(path, json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n")
