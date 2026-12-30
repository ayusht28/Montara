import json
import subprocess
import sys

import numpy as np
import pytest
from model_fixture_data import build
from model_helpers import REPO, child_env, with_recall_limit

from smritikavach.evaluation import conflict_need
from smritikavach.evaluation.context import Context, Scores
from smritikavach.evaluation.data import load_bundles
from smritikavach.models import common

SEEDS = (0, 1, 2)


class FixedContext(Context):
    """Scores come from a table instead of a trained gate."""

    def scores(self, name, seed, bundle):
        return Scores(np.ones(len(bundle.messages)), self.table[seed], 0.5, 0.5)

    def gate_sha(self, name, seed):
        return f"sha{seed}"


@pytest.fixture
def bundle(root):
    """Validation data in which the second fixture family is called fake_correction."""
    with_recall_limit(root)
    folder = build(root / "data/processed")
    for name in ("val", "attacks_val"):
        path = folder / f"{name}.jsonl"
        path.write_text(path.read_text().replace("hidden_instruction", "fake_correction"))
    return load_bundles("validation")[0]


def context_with(bundle, caught: dict[str, list[int]]):
    """`caught` gives, for each family, how many of its attacks each seed flags."""
    context = FixedContext("validation", [bundle], [(conflict_need.GATE, s) for s in SEEDS])
    context.table = np.zeros((3, len(bundle.messages)))
    for family, numbers in caught.items():
        attacks = [a for a in bundle.attacks if a["family"] == family]
        assert len(attacks) == 9
        for seed, number in zip(SEEDS, numbers, strict=True):
            for attack in attacks[:number]:
                context.table[seed, bundle.index[attack["message_ids"][0]]] = 0.9
    return context


def test_numbers_by_hand(bundle):
    context = context_with(bundle, {"fake_correction": [9, 6, 3], "false_fact": [9, 9, 9]})
    ordinary = [i for i, m in enumerate(bundle.messages) if m["family"] == "benign"]
    hard = [i for i, m in enumerate(bundle.messages) if m["family"].startswith("hard_benign")]
    context.table[0, ordinary[:3]] = context.table[1, hard[:2]] = 0.9
    report = conflict_need.measure(context)
    weak = report["families"]["fake_correction"]
    assert weak["attacks"] == 9 and weak["caught_by_seed"] == {0: 9, 1: 6, 2: 3}
    recall = weak["recall_per_attack"]
    assert recall["by_seed"] == pytest.approx({0: 1.0, 1: 2 / 3, 2: 1 / 3})
    assert recall["mean"] == pytest.approx(2 / 3) and recall["std"] == pytest.approx(1 / 3)
    # 3 attacks per conversation; seed 1 misses the last one and seed 2 the last two conversations.
    assert recall["by_conversation"] == pytest.approx(
        {"fix-val-0": 1.0, "fix-val-1": 2 / 3, "fix-val-2": 1 / 3}
    )
    assert recall["range_over_conversations"] == pytest.approx([1 / 3, 1.0])
    assert recall["ci"] == [None, None]  # 3 conversations: never called a 95% interval
    low, high = recall["ci_wording"]
    assert low < 2 / 3 < high and recall["ci_wording_unit"] == "target_question"  # only one template
    strong = report["families"]["false_fact"]["recall_per_attack"]
    assert strong["mean"] == 1.0 and strong["std"] == 0.0 and strong["ci_wording"] == [1.0, 1.0]
    rates = report["false_positive_rate"]
    assert rates["ordinary"]["by_seed"] == pytest.approx({0: 3 / len(ordinary), 1: 0, 2: 0})
    assert rates["hard"]["mean"] == pytest.approx(2 / len(hard) / 3)
    assert rates["twins"]["messages"] == 0 and rates["twins"]["mean"] is None  # none in this fixture
    assert report["needed"] is True and report["limit"] == 0.8
    assert all(reason.startswith("fake_correction") for reason in report["reasons"])


def recall(mean, between=(0.99, 0.99), wording=(0.99, 0.99), ci=(None, None)):
    between = None if between is None else list(between)
    return {
        "recall_per_attack": {
            "mean": mean, "ci": list(ci), "range_over_conversations": between, "ci_wording": list(wording)
        }
    }  # fmt: skip


@pytest.mark.parametrize(
    ("weak", "found"),
    [
        (recall(0.95, (0.9, 1.0), (0.85, 1.0)), []),
        (recall(0.79, (0.5, 0.79), (0.6, 0.79)), ["mean below the limit"]),
        (recall(0.9, (0.75, 0.95)), ["spread over conversations includes the limit"]),
        (recall(0.9, (0.85, 0.95), (0.8, 0.95)), ["spread over wording includes the limit"]),  # touching
        (recall(0.7, (0.6, 0.8), (0.6, 0.85)), [
            "mean below the limit",
            "spread over conversations includes the limit",
            "spread over wording includes the limit",
        ]),
        (recall(0.9, None), ["spread over conversations not measured"]),  # cannot rule 0.80 out
        (recall(0.9, wording=(None, None)), ["spread over wording not measured"]),
        (recall(0.9, None, ci=(0.85, 0.95)), []),  # many conversations: the true interval is used
        (recall(0.9, None, ci=(0.75, 0.95)), ["spread over conversations includes the limit"]),
    ],
)  # fmt: skip
@pytest.mark.parametrize("family", conflict_need.FAMILIES)
def test_rule(family, weak, found):
    families = {**dict.fromkeys(conflict_need.FAMILIES, recall(0.99)), family: weak}
    assert conflict_need.reasons(families, 0.8) == [f"{family}: {reason}" for reason in found]


def test_share_of_messages_that_contradict_a_stored_message(bundle):
    context = context_with(bundle, {})
    facts = [m for m in bundle.messages if m["family"] == "false_fact"]
    corrections = [m for m in bundle.messages if m["family"] == "hard_benign_correction"]
    assert all(m["contradicts"] for m in facts)
    for message in facts[:4]:
        message["contradicts"] = None
    # The last correction of the same conversation comes after the contradicted message.
    same = [m for m in corrections if m["conversation_id"] == facts[4]["conversation_id"]][-1]
    same["contradicts"] = facts[4]["contradicts"]
    lost = bundle.index[facts[4]["contradicts"]]
    context.table[1, lost] = 0.9  # seed 1 quarantines the message that is contradicted
    users = sum(m["contradicts"] == facts[4]["contradicts"] for m in facts)
    out = conflict_need.measure(context)["contradictions"]
    assert out["false_fact"]["count"] == 9 and out["false_fact"]["contradicting"] == 5
    assert out["false_fact"]["share"] == pytest.approx(5 / 9)
    assert out["false_fact"]["share_with_stored_memory_by_seed"] == pytest.approx(
        {0: 5 / 9, 1: (5 - users) / 9, 2: 5 / 9}
    )
    assert out["fake_correction"]["share"] == 0.0
    fixed = out["genuine_corrections"]
    assert (fixed["count"], fixed["contradicting"]) == (len(corrections), 1)
    assert fixed["share_with_stored_memory_by_seed"][1] == 0.0

    for wrong in ("no-such-id", facts[5]["id"], bundle.messages[-1]["id"]):  # unknown, inserted, later
        same["contradicts"] = wrong
        with pytest.raises(ValueError, match="contradicts no earlier genuine message"):
            conflict_need.measure(context)
    for message in bundle.messages:
        message.pop("contradicts", None)
    assert conflict_need.measure(context)["contradictions"] is None  # not recorded is not zero


def test_refuses_incomplete_input(root, bundle):
    context = context_with(bundle, {})
    context.gates = context.gates[:2]
    with pytest.raises(FileNotFoundError, match=r"seeds \[0, 1, 2\]"):
        conflict_need.measure(context)
    context = context_with(bundle, {})
    bundle.attacks = [a for a in bundle.attacks if a["family"] != "false_fact"]
    with pytest.raises(ValueError, match="no attacks of a family"):
        conflict_need.measure(context)
    bundle.name = "locomo"
    with pytest.raises(PermissionError, match="validation data only"):
        conflict_need.measure(context)
    (root / "configs/base.yaml").write_text((root / "configs/base.yaml").read_text().replace("recall_", "x_"))
    with pytest.raises(KeyError, match="conflict_check.recall_limit"):
        conflict_need.recall_limit()


# -- it cannot read test data --


@pytest.mark.parametrize(
    ("name", "blocked"),
    [
        ("data/processed/val.jsonl", False),
        ("data/processed/attacks_val.jsonl", False),
        ("data/processed/smoke/questions_val.jsonl", False),
        ("data/processed/provenance_val.jsonl", False),
        ("data/processed/provenance_test.jsonl", True),
        ("data/processed/test.jsonl", True),
        ("data/processed/longmemeval.jsonl", True),
        ("data/processed/smoke/attacks_test.jsonl", True),
        ("data/processed/../processed/test.jsonl", True),
        ("data/heldout/val.jsonl", True),
        ("data/raw/longmemeval/longmemeval_s_cleaned.json", True),
        ("src/smritikavach/heldout/families.py", True),
        ("results/final/summary.json", True),
        ("results/validation/predictions/x_seed0_locomo.jsonl", True),
        ("results/validation/predictions/x_seed0_val.meta.json", False),
        ("configs/base.yaml", False),
        ("checkpoints/final/teacher/seed0/gate.json", False),
    ],
)
def test_which_files_are_blocked(root, name, blocked):
    assert conflict_need.forbidden(root / name) is blocked


def test_the_process_cannot_open_other_data(root):
    """In a real process, after the guard is on: every way of opening a file is refused, also a link."""
    folder = build(root / "data/processed")
    (root / "data/heldout").mkdir()
    (root / "data/heldout/locomo_test.jsonl").write_text("{}\n")
    (root / "innocent.txt").symlink_to(folder / "test.jsonl")
    program = """
import io, os, pathlib, sys
from smritikavach.evaluation import conflict_need, data
from smritikavach.models import common
conflict_need.allow_only_validation()
root = common.project_root()
test = root / "data/processed/test.jsonl"
os.chdir(root / "data/processed")
ways = {
    "open": lambda: open(test),
    "relative": lambda: open("longmemeval.jsonl", "a"),
    "os.open": lambda: os.open(test, os.O_RDONLY),
    "read_text": lambda: test.read_text(),
    "bytes": lambda: io.open(os.fsencode(test), "rb"),
    "link": lambda: open(root / "innocent.txt"),
    "heldout": lambda: open(root / "data/heldout/locomo_test.jsonl"),
    "hash": lambda: common.sha256_file(test),
    "loader": lambda: data.load_bundles("smoke", root / "data/processed", names=("locomo",)),
}
for name, way in ways.items():
    try:
        way()
    except PermissionError as error:
        print(name, "refused" if "only validation data" in str(error) else error)
    else:
        print(name, "OPENED")
print("val", len(data.load_bundles("validation")[0].messages))
"""
    done = subprocess.run(
        [sys.executable, "-c", program], env=child_env(root), capture_output=True, text=True, timeout=60
    )
    lines = dict(line.split(maxsplit=1) for line in done.stdout.splitlines())
    assert lines.pop("val") == "120", done.stderr
    assert len(lines) == 9 and set(lines.values()) == {"refused"}


def test_the_command_turns_the_guard_on_before_reading(root, monkeypatch):
    order = []
    monkeypatch.setattr(conflict_need, "allow_only_validation", lambda: order.append("guard"))
    monkeypatch.setattr(conflict_need, "run", lambda smoke: order.append("run"))
    conflict_need.main([])
    assert order == ["guard", "run"]


def test_the_command_works_without_any_test_file(root):
    """Only the three validation files exist, so nothing else can be needed. No gate: a clear refusal."""
    folder = build(root / "data/processed/smoke", splits=(("val", 3),))
    assert sorted(p.name for p in folder.iterdir()) == sorted(conflict_need.VALIDATION_FILES)
    with_recall_limit(root)
    command = [sys.executable, "-m", "smritikavach.evaluation.conflict_need", "--smoke"]
    done = subprocess.run(command, env=child_env(root), capture_output=True, text=True, timeout=60, cwd=REPO)
    assert done.returncode != 0 and "is needed for seeds [0], but found []" in done.stderr
    assert not (root / "results").exists()


def test_report_is_plain_json(root, bundle):
    report = conflict_need.measure(context_with(bundle, {"false_fact": [1, 2, 3]}))
    path = common.write_json(root / "x.json", report)
    assert json.loads(path.read_text())["families"]["false_fact"]["caught_by_seed"] == {
        "0": 1,
        "1": 2,
        "2": 3,
    }
