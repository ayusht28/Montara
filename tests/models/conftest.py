import os
import subprocess
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
os.environ.setdefault("HF_HOME", str(REPO / ".cache/hf"))
os.environ["HF_HUB_OFFLINE"] = "1"
sys.path.insert(0, str(Path(__file__).parent))

from fixture_data import build  # noqa: E402

HUB = REPO / ".cache/hf/hub"
HAS_STUDENT = any(HUB.glob("models--nreimers--MiniLM-L6-H384-uncased/snapshots/*/*.safetensors"))
needs_student = pytest.mark.skipif(not HAS_STUDENT, reason="student weights are not in .cache/hf")


@pytest.fixture
def root(tmp_path, monkeypatch):
    """A throwaway project folder, so that no test writes to the real results or checkpoints."""
    monkeypatch.setenv("SMRITI_ROOT", str(tmp_path))
    monkeypatch.delenv("SMRITI_SMOKE", raising=False)
    (tmp_path / "logs").mkdir()
    return tmp_path


@pytest.fixture
def smoke_root(root, monkeypatch):
    monkeypatch.setenv("SMRITI_SMOKE", "1")
    build(root / "data/processed/smoke")
    return root


def child_env(root) -> dict:
    return {**os.environ, "SMRITI_ROOT": str(root), "PYTHONPATH": str(REPO / "src")}


def start_module(module, *args, root):
    return subprocess.Popen(
        [sys.executable, "-m", module, *map(str, args)],
        env=child_env(root),
        cwd=REPO,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
    )
