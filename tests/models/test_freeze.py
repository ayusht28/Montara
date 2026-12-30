import subprocess
import sys

import pytest
from conftest import REPO, child_env

from smritikavach.evaluation import freeze
from smritikavach.evaluation.data import required_data
from smritikavach.models import common, gate

ENGINE = {
    "w_similarity": 0.7, "w_keep": 0.1, "w_recency": 0.1, "w_trust": 0.1, "tau_days": 30.0,
    "keep_threshold": 0.5, "poison_threshold": 0.5,
}  # fmt: skip


@pytest.fixture
def ready(root):
    """A made-up project in which everything needed for a freeze exists."""
    (root / "configs").mkdir()
    (root / "configs/base.yaml").write_text((REPO / "configs/base.yaml").read_text())
    common.write_json(root / "configs/engine.json", ENGINE)
    common.write_json(root / "data/frozen_hashes.json", dict.fromkeys(required_data(), "0"))
    for name in common.GATE_NAMES:
        for seed in (0, 1, 2):
            common.write_json(gate.gate_folder(name, seed) / "gate.json", {"n": name, "s": seed})
    common.write_json(root / "results/validation/selection.json", {})
    sha = common.sha256_json(freeze.gate_hashes()["student_distilled_int8/seed0"])
    source = {"name": "student_distilled_int8", "seed": 0, "sha256": sha}
    common.write_json(root / "results/validation/engine_tuning.json", {"engine": ENGINE, "gate": source})
    return root


def test_freeze_writes_every_hash_once(ready):
    freeze.main(["--check"])
    assert not freeze.frozen_path().exists()
    freeze.main([])
    content = common.read_json(freeze.frozen_path())
    assert len(content["gates"]) == 18 and len(content["files"]) == 5
    with pytest.raises(SystemExit, match="already exists"):
        freeze.main([])


@pytest.mark.parametrize("name", [*freeze.SETTINGS[1:], *freeze.VALIDATION])
def test_freeze_refuses_when_a_file_is_missing(ready, name):
    (ready / name).unlink()
    with pytest.raises(SystemExit, match=f"not frozen: missing: {name}"):
        freeze.main([])
    assert not freeze.frozen_path().exists()


def test_freeze_refuses_a_missing_gate(ready):
    (gate.gate_folder("teacher", 2) / "gate.json").unlink()
    with pytest.raises(SystemExit, match="gate missing.*teacher/seed2"):
        freeze.main([])
    assert not freeze.frozen_path().exists()


@pytest.mark.parametrize("key", freeze.ENGINE_KEYS)
def test_freeze_refuses_changed_or_missing_engine_values(ready, key):
    for engine in ({**ENGINE, key: 0.123}, {k: v for k, v in ENGINE.items() if k != key}):
        common.write_json(ready / "configs/engine.json", engine)
        with pytest.raises(SystemExit, match=f"differs.*{key}"):
            freeze.main([])


def test_freeze_refuses_unlisted_test_data_and_a_gate_changed_after_tuning(ready):
    listed = dict.fromkeys(required_data()[1:], "0")
    common.write_json(ready / "data/frozen_hashes.json", listed)
    with pytest.raises(SystemExit, match="has no hash for: data/processed/test.jsonl"):
        freeze.main([])
    common.write_json(ready / "data/frozen_hashes.json", dict.fromkeys(required_data(), "0"))
    common.write_json(gate.gate_folder("student_distilled_int8", 0) / "gate.json", {"new": 1})
    with pytest.raises(SystemExit, match="changed after retrieval was tuned"):
        freeze.main([])


@pytest.mark.parametrize("option", ["--help", "--unknown"])
def test_help_and_wrong_options_never_freeze(ready, option):
    command = [sys.executable, "-m", "smritikavach.evaluation.freeze", option]
    done = subprocess.run(command, env=child_env(ready), capture_output=True, text=True, timeout=60)
    assert done.returncode == (0 if option == "--help" else 2)
    assert not freeze.frozen_path().exists()
