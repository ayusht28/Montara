"""The relation student is really distilled, and its decisions follow the rule that the engine uses."""

import json
import random
import shutil

import numpy as np
import pytest
import torch
import yaml
from model_helpers import REPO, needs_student
from test_distill import same, tiny

from smritikavach.memory.relation import resolve
from smritikavach.models import common, distill_relation

LABELS = distill_relation.LABELS


def test_loss_is_the_formula():
    student = torch.tensor([[0.2, 1.0, -0.5, 0.0]], requires_grad=True)
    teacher = torch.tensor([[2.0, 0.0, -1.0, 0.5]])
    total, soft, hard = distill_relation.distillation_loss(student, torch.tensor([0]), teacher, 2.0, 0.5)
    p, q = torch.softmax(teacher / 2, -1), torch.softmax(student / 2, -1)
    assert soft.item() == pytest.approx(4 * (p * (p / q).log()).sum().item(), rel=1e-5)
    assert hard.item() == pytest.approx(-torch.log_softmax(student, -1)[0, 0].item(), rel=1e-6)
    assert total.item() == pytest.approx(0.5 * soft.item() + 0.5 * hard.item(), rel=1e-6)


def test_limit_allows_only_few_wrong_replacements_and_the_rule_is_the_engines():
    rng = np.random.default_rng(0)
    table = rng.dirichlet(np.ones(4), 500)
    labels = rng.integers(0, 4, 500)
    limit = distill_relation.replace_threshold(table, labels, 0.02)
    said = distill_relation.decide(table, limit)
    assert (said[labels != 3] == 3).mean() <= 0.02
    lower = np.sort(table[:, 3][table[:, 3] < limit])[-1]
    assert (table[labels != 3, 3] >= lower).mean() > 0.02  # the next lower limit allows too many
    for row, answer in zip(table, said, strict=True):
        assert resolve([row], {"replace_threshold": limit}).action == LABELS[answer]


@pytest.fixture
def project(root, monkeypatch):
    settings = yaml.safe_load((REPO / "configs/base.yaml").read_text())
    settings["relation"] |= {
        "teacher": {"seed": 0, "lr": 0.003, "epochs": 3, "batch": 16},
        "student": {"seeds": [0], "lr": 0.003, "epochs": 2, "batch": 16},
    }
    settings["latency"] |= {"warmup": 1, "repeats": 3}
    (root / "configs").mkdir()
    (root / "configs/base.yaml").write_text(yaml.safe_dump(settings))
    rng, words = (
        random.Random(0),
        {"NEW": "weather", "SAME": "again", "ADDS_DETAIL": "and", "REPLACES": "moved"},
    )
    for split, size in (("train", 160), ("val", 64), ("test", 64), ("hidden", 32)):
        rows = [
            {
                "pair_id": f"{split}{i}",
                "topic": f"t{i % 8}",
                "hard_case": "joke" if i % 8 == 0 else None,
                "old_text": f"I live in town {rng.randrange(99)}.",
                "new_text": f"{words[LABELS[i % 4]]} {rng.randrange(999)}",
                "label": LABELS[i % 4],
            }
            for i in range(size)
        ]
        path = distill_relation.data_path(split)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(distill_relation, "load_pretrained", tiny)
    monkeypatch.setattr(distill_relation, "best_device", lambda: "cpu")
    distill_relation.train_model("teacher", 0)
    common.write_json(distill_relation.report_path("teacher_check"), {"passed": True})
    distill_relation.save_soft_scores()
    return root


@needs_student
def test_alpha_zero_is_labels_only_training(project, tmp_path):
    train, val = distill_relation.Pairs("train"), distill_relation.Pairs("val")
    soft, _ = distill_relation.load_soft_scores(train)

    def run(folder, **extra):
        common.set_seed(0)
        model, tokenizer = tiny("student", outputs=4)
        result = distill_relation.fit(
            model, tokenizer, train, val, tmp_path / folder, lr=0.003, epochs=2, batch=16, seed=0,
            device="cpu", **extra,
        )  # fmt: skip
        return model.state_dict(), result

    plain, _ = run("a")
    zero, _ = run("b", soft=soft, temperature=2.0, alpha=0.0)
    half, result = run("c", soft=soft, temperature=2.0, alpha=0.5)
    assert same(plain, zero) and not same(plain, half)
    losses = [h["train_distillation_loss"] for h in result["history"][1:]]
    assert np.isfinite(losses).all() and losses[-1] < losses[0]


@needs_student
def test_whole_run_tests_once_and_the_app_loads_the_tested_file(project):
    teacher = distill_relation.model_folder("teacher", 0) / "model.safetensors"
    before = common.sha256_file(teacher)
    for name in ("kabir", "kabir_base"):
        distill_relation.train_model(name, 0)
    assert common.sha256_file(teacher) == before
    distill_relation.freeze()
    report = distill_relation.final_test()
    app = distill_relation.load_relation()
    assert app.weights_sha256 == report["models"]["kabir/seed0"]["weights_sha256"]
    assert report["pairs"] == {"test": 64, "hidden": 32}
    table = app.relate(distill_relation.Pairs("test").pairs)
    np.testing.assert_allclose(table.sum(1), 1)
    saved = common.read_jsonl(project / "results/final/predictions/relation_test.jsonl")
    np.testing.assert_allclose(table, [r["kabir/seed0"] for r in saved], atol=1e-6)
    with pytest.raises(PermissionError, match="already run"):
        distill_relation.final_test()
    shutil.rmtree(app.folder)  # another finished model in the same place
    shutil.copytree(distill_relation.model_folder("kabir_base", 0), app.folder)
    with pytest.raises(RuntimeError, match="not the model that was frozen"):
        distill_relation.load_relation()


@needs_student
def test_data_changed_after_the_freeze_stops_the_test(project):
    for name in ("kabir", "kabir_base"):
        distill_relation.train_model(name, 0)
    distill_relation.freeze()
    path = distill_relation.data_path("hidden")
    path.write_text(path.read_text().replace("REPLACES", "NEW", 1))
    with pytest.raises(RuntimeError, match="hidden data changed"):
        distill_relation.final_test()
