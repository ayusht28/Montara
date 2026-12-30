"""Shared helpers. The file name is unique: `conftest` can mean another folder's file in a full test run."""

import os
import subprocess
import sys
import threading
from pathlib import Path

import numpy as np
import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
os.environ.setdefault("HF_HOME", str(REPO / ".cache/hf"))
os.environ["HF_HUB_OFFLINE"] = "1"
sys.path.insert(0, str(Path(__file__).parent))

from smritikavach.models import common  # noqa: E402

HUB = REPO / ".cache/hf/hub"
HAS_STUDENT = any(HUB.glob("models--nreimers--MiniLM-L6-H384-uncased/snapshots/*/*.safetensors"))
needs_student = pytest.mark.skipif(not HAS_STUDENT, reason="student weights are not in .cache/hf")


class WordEmbedder:
    """Bag-of-words vectors: quick, repeatable, and similar texts are close."""

    def embed(self, texts):
        out = np.zeros((len(texts), 64), np.float32)
        for row, text in zip(out, texts, strict=True):
            for word in text.lower().replace("?", "").replace(".", "").split():
                row[int(common.sha256_json(word), 16) % 64] += 1
        return out / np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)


def with_recall_limit(root, limit=0.8) -> None:
    """The real settings, with the values that the conflict decision and the freeze need."""
    settings = yaml.safe_load((REPO / "configs/base.yaml").read_text())
    settings["conflict_check"] = {**(settings.get("conflict_check") or {}), "recall_limit": limit}
    settings["answer_sample"].setdefault("locomo_per_family", 40)
    (root / "configs").mkdir(exist_ok=True)
    (root / "configs/base.yaml").write_text(yaml.safe_dump(settings))


def child_env(root) -> dict:
    return {**os.environ, "SMRITI_ROOT": str(root), "PYTHONPATH": str(REPO / "src")}


def start_module(module, *args, root, limit=180):
    """Start a module as its own process. It is killed after `limit` seconds, so no test waits forever."""
    process = subprocess.Popen(
        [sys.executable, "-m", module, *map(str, args)],
        env=child_env(root),
        cwd=REPO,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
    timer = threading.Timer(limit, process.kill)
    timer.daemon = True
    timer.start()
    return process
