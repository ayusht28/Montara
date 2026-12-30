import subprocess
import sys

import pytest
from model_helpers import child_env, with_recall_limit

from smritikavach.evaluation import freeze
from smritikavach.evaluation.data import required_data
from smritikavach.models import common, gate

ENGINE = {
    "w_similarity": 0.7, "w_keep": 0.1, "w_recency": 0.1, "w_trust": 0.1, "tau_days": 30.0,
    "keep_threshold": 0.5, "poison_threshold": 0.5,
}  # fmt: skip


def listed_data() -> dict:
    return dict.fromkeys([*required_data(), "data/processed/val.jsonl"], "0")


def decision(recall=0.9, limit=0.8, **changes) -> dict:
    """A conflict_need.json that fits the gates in the made-up project."""
    hashes = freeze.gate_hashes()
    gates = {str(s): common.sha256_json(hashes[f"student_distilled_int8/seed{s}"]) for s in (0, 1, 2)}
    return {
        "kind": "validation",
        "gate": {"name": "student_distilled_int8", "sha256": gates},
        "data_hashes": {"data/processed/val.jsonl": "0"},
        "limit": limit,
        "needed": recall < limit,
        "families": {
            family: {
                "recall_per_attack": {
                    "mean": mean,
                    "ci": [None, None],
                    "range_over_conversations": [mean, mean],
                    "ci_wording": [mean, mean],
                }
            }
            for family, mean in (("fake_correction", recall), ("false_fact", 0.95))
        },
        **changes,
    }


@pytest.fixture
def ready(root):
    """A made-up project in which everything needed for a freeze exists."""
    with_recall_limit(root)
    common.write_json(root / "configs/engine.json", ENGINE)
    common.write_json(root / "data/frozen_hashes.json", listed_data())
    for name in common.GATE_NAMES:
        for seed in (0, 1, 2):
            common.write_json(gate.gate_folder(name, seed) / "gate.json", {"n": name, "s": seed})
    common.write_json(root / "results/validation/selection.json", {})
    sha = common.sha256_json(freeze.gate_hashes()["student_distilled_int8/seed0"])
    source = {"name": "student_distilled_int8", "seed": 0, "sha256": sha}
    common.write_json(root / "results/validation/engine_tuning.json", {"engine": ENGINE, "gate": source})
    common.write_json(root / freeze.CONFLICT_NEED, decision())
    return root


def test_freeze_writes_every_hash_once(ready):
    freeze.main(["--check"])
    assert not freeze.frozen_path().exists()
    freeze.main([])
    content = common.read_json(freeze.frozen_path())
    assert len(content["gates"]) == 18 and len(content["files"]) == 6
    with pytest.raises(SystemExit, match="already exists"):
        freeze.main([])


@pytest.mark.parametrize("name", [*freeze.SETTINGS[1:], *freeze.VALIDATION, freeze.CONFLICT_NEED])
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
    common.write_json(ready / "data/frozen_hashes.json", listed_data())
    common.write_json(gate.gate_folder("student_distilled_int8", 0) / "gate.json", {"new": 1})
    with pytest.raises(SystemExit, match="changed after retrieval was tuned"):
        freeze.main([])


@pytest.mark.parametrize("option", ["--help", "--unknown"])
def test_help_and_wrong_options_never_freeze(ready, option):
    command = [sys.executable, "-m", "smritikavach.evaluation.freeze", option]
    done = subprocess.run(command, env=child_env(ready), capture_output=True, text=True, timeout=60)
    assert done.returncode == (0 if option == "--help" else 2)
    assert not freeze.frozen_path().exists()


def refused(match):
    with pytest.raises(SystemExit, match=match):
        freeze.main([])
    assert not freeze.frozen_path().exists()


@pytest.mark.parametrize("seed", [0, 1, 2])
def test_freeze_refuses_a_decision_older_than_a_gate(ready, seed):
    common.write_json(gate.gate_folder("student_distilled_int8", seed) / "gate.json", {"trained": "again"})
    if seed == 0:  # keep the retrieval tuning valid, so that only the decision is out of date
        tuning = common.read_json(ready / "results/validation/engine_tuning.json")
        tuning["gate"]["sha256"] = common.sha256_json(freeze.gate_hashes()["student_distilled_int8/seed0"])
        common.write_json(ready / "results/validation/engine_tuning.json", tuning)
    refused("conflict_need.json is older than the gates")


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"kind": "smoke"}, "labelled 'smoke'"),
        ({"data_hashes": {"data/processed/val.jsonl": "1"}}, "measured on other data"),
        ({"limit": 0.7}, "does not follow the rule"),
        ({"needed": True}, "does not follow the rule"),  # edited by hand
    ],
)
def test_freeze_refuses_a_decision_that_does_not_fit(ready, changes, message):
    common.write_json(ready / freeze.CONFLICT_NEED, decision(**changes))
    refused(message)


def test_a_needed_check_needs_its_validation_report(ready):
    need = decision(recall=0.5)
    assert need["needed"]
    common.write_json(ready / freeze.CONFLICT_NEED, need)
    refused("the conflict check is needed, but results/validation/conflict_check.json is missing")
    for report in (
        {"kind": "smoke", "gate": need["gate"]},
        {"kind": "validation", "gate": {"name": "student_distilled_int8", "sha256": {}}},
        {"kind": "validation"},
    ):
        common.write_json(ready / freeze.CONFLICT_CHECK, report)
        refused("not a validation report about the current gates")
    common.write_json(ready / freeze.CONFLICT_CHECK, {"kind": "validation", "gate": need["gate"]})
    freeze.main([])
    assert freeze.CONFLICT_CHECK in common.read_json(freeze.frozen_path())["files"]


def test_freeze_applies_the_whole_rule_again(ready):
    """A mean above the limit is not enough when an interval includes the limit."""
    need = decision()
    need["families"]["false_fact"]["recall_per_attack"]["ci_wording"] = [0.78, 0.99]
    common.write_json(ready / freeze.CONFLICT_NEED, need)
    refused("does not follow the rule")
    common.write_json(ready / freeze.CONFLICT_NEED, {**need, "needed": True})
    refused("the conflict check is needed")


@pytest.mark.parametrize(
    ("section", "key"), [("answer_sample", "locomo_per_family"), ("conflict_check", "recall_limit")]
)
def test_freeze_refuses_missing_settings(ready, section, key):
    path = ready / "configs/base.yaml"
    path.write_text("".join(x for x in path.read_text().splitlines(True) if key not in x))
    refused(f"{section}.{key}")
