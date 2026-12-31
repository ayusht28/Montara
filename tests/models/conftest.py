import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

from model_fixture_data import build  # noqa: E402


@pytest.fixture
def root(tmp_path, monkeypatch):
    """A throwaway project folder, so that no test writes to the real results or checkpoints."""
    monkeypatch.setenv("MONTARA_ROOT", str(tmp_path))
    monkeypatch.delenv("MONTARA_SMOKE", raising=False)
    (tmp_path / "logs").mkdir()
    return tmp_path


@pytest.fixture
def smoke_root(root, monkeypatch):
    monkeypatch.setenv("MONTARA_SMOKE", "1")
    build(root / "data/processed/smoke")
    return root
