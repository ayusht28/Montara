"""The distillation is real: soft scores matter, only the student changes, alpha 0 is plain training."""

import json
import random
import shutil

import numpy as np
import pytest
import torch
import yaml
from model_fixture_data import CHAT, CITIES, FACTS, PEOPLE, THINGS
from model_helpers import REPO, needs_student

from smritikavach.models import common, distill
from smritikavach.models.encoder import TwoHeadEncoder

pytestmark = needs_student  # the tests use the student's real tokenizer


def tiny(kind, dropout=0.1, outputs=1):
    """A small random network behind the real tokenizer, so that a test takes seconds."""
    from transformers import AutoTokenizer, BertConfig, BertModel

    source = common.load_settings()["models"]["student"]
    tokenizer = AutoTokenizer.from_pretrained(source["repo"], revision=source["revision"])
    config = BertConfig(
        vocab_size=len(tokenizer),
        hidden_size=32,
        num_hidden_layers=1,
        num_attention_heads=2,
        intermediate_size=64,
        hidden_dropout_prob=dropout,
        attention_probs_dropout_prob=dropout,
    )
    model = TwoHeadEncoder(BertModel(config, add_pooling_layer=kind == "teacher"), dropout, outputs)
    if kind == "teacher":  # the toy task is solved in one epoch; wider scores vary more
        model.heads.weight.data *= 30
    return model, tokenizer


@pytest.fixture
def project(root, monkeypatch):
    """Small data, tiny networks and the real pipeline, on the CPU."""
    settings = yaml.safe_load((REPO / "configs/base.yaml").read_text())
    settings["distill"] |= {
        "teacher": {"seed": 0, "lr": 0.003, "epochs": 4, "batch": 16},
        "student": {"seeds": [0, 1], "lr": 0.003, "epochs": 3, "batch": 16},
    }
    settings["latency"] |= {"warmup": 1, "repeats": 5}
    (root / "configs").mkdir()
    (root / "configs/base.yaml").write_text(yaml.safe_dump(settings))
    rng = random.Random(0)
    for split, size in (("train", 160), ("val", 60), ("test", 60)):
        rows = []
        for i in range(size):
            keep = int(i % 3 == 0)
            text = rng.choice(FACTS if keep else CHAT).format(
                c=rng.choice(CITIES), t=rng.choice(THINGS), p=rng.choice(PEOPLE)
            )
            text = f"{text} ({i})"  # every message is different
            rows.append({"id": f"{split}:{i}", "conversation_id": split, "text": text, "keep_label": keep})
        path = distill.data_path(split)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(distill, "load_pretrained", tiny)
    monkeypatch.setattr(distill, "best_device", lambda: "cpu")
    return root


@pytest.fixture
def taught(project):
    distill.run_baseline()
    distill.train_model("teacher", 0)
    common.write_json(distill.report_path("teacher_check"), {"passed": True})
    distill.save_soft_scores()
    return project


def train_student(rows, val, folder, **extra):
    common.set_seed(0)
    model, tokenizer = tiny("student")
    before = {k: v.clone() for k, v in model.state_dict().items()}
    result = distill.fit(
        model, tokenizer, rows, val, folder, lr=0.003, epochs=3, batch=16, seed=0, device="cpu", **extra
    )
    return before, model.state_dict(), result


def same(a, b) -> bool:
    return all(torch.equal(a[k], b[k]) for k in a)


def test_alpha_zero_is_exactly_labels_only_training_and_alpha_half_is_not(taught, tmp_path):
    rows, val = distill.Rows("train"), distill.Rows("val")
    soft, _ = distill.load_soft_scores(rows)
    start, labels_only, _ = train_student(rows, val, tmp_path / "a")
    start_too, alpha_zero, _ = train_student(rows, val, tmp_path / "b", soft=soft, temperature=2.0, alpha=0.0)
    _, distilled, _ = train_student(rows, val, tmp_path / "c", soft=soft, temperature=2.0, alpha=0.5)
    assert same(start, start_too)  # both students start from the same weights
    assert same(labels_only, alpha_zero)
    assert not same(labels_only, distilled)


def test_distillation_loss_is_finite_and_falls_and_only_the_student_changes(taught, tmp_path):
    rows, val = distill.Rows("train"), distill.Rows("val")
    teacher = distill.model_folder("teacher", 0)
    before = {p.name: common.sha256_file(p) for p in teacher.iterdir()}
    soft, _ = distill.load_soft_scores(rows)
    start, end, result = train_student(rows, val, tmp_path / "a", soft=soft, temperature=2.0, alpha=0.5)
    losses = [h["train_distillation_loss"] for h in result["history"][1:]]
    assert np.isfinite(losses).all() and losses[-1] < losses[0]
    assert not same(start, end)
    assert {p.name: common.sha256_file(p) for p in teacher.iterdir()} == before  # the teacher is frozen


def test_loss_is_the_formula_and_the_teacher_gets_no_gradient():
    student = torch.tensor([0.3, -1.0], requires_grad=True)
    teacher = torch.tensor([2.0, -3.0])
    labels, weight = torch.tensor([1.0, 0.0]), torch.tensor(2.0)
    total, soft, hard = distill.distillation_loss(student, labels, weight, teacher, 2.0, 0.5)
    p, q = torch.sigmoid(teacher / 2), torch.sigmoid(student / 2)
    kl = (p * (p / q).log() + (1 - p) * ((1 - p) / (1 - q)).log()).mean()
    assert soft.item() == pytest.approx(4 * kl.item(), rel=1e-5)
    assert total.item() == pytest.approx(0.5 * soft.item() + 0.5 * hard.item(), rel=1e-6)
    total.backward()
    assert student.grad is not None and teacher.grad is None and not teacher.requires_grad


def test_soft_scores_must_belong_to_these_messages_and_this_teacher(taught):
    rows = distill.Rows("train")
    assert common.read_json(distill.report_path("soft_scores"))["passed"]
    path = distill.data_path("train")
    lines = path.read_text().splitlines(keepends=True)
    path.write_text("".join([lines[1], lines[0], *lines[2:]]))  # another order
    with pytest.raises(ValueError, match="other messages or another order"):
        distill.load_soft_scores(distill.Rows("train"))
    path.write_text("".join(lines))
    weights = distill.soft_path().with_name("model.safetensors")
    weights.write_bytes(weights.read_bytes() + b"x")
    with pytest.raises(ValueError, match="another teacher"):
        distill.load_soft_scores(rows)


def test_a_teacher_that_does_not_beat_the_word_model_is_not_distilled(project):
    common.write_json(distill.report_path("teacher_check"), {"passed": False})
    with pytest.raises(RuntimeError, match="does not clearly beat"):
        distill.save_soft_scores()


def test_an_unfinished_run_leaves_no_model_and_no_report(project):
    with pytest.raises(distill.Stopped):
        distill.train_model("teacher", 0, deadline=0.0)
    assert not distill.model_folder("teacher", 0).exists()
    assert not distill.report_path("teacher_seed0").exists()


def test_test_runs_once_on_frozen_models_and_the_app_loads_an_evaluated_file(taught):
    for seed in (0, 1):
        for name in ("kabir", "kabir_base"):
            distill.train_model(name, seed)
    with pytest.raises(FileNotFoundError):  # nothing may be tested before the freeze
        distill.final_test()
    frozen = distill.freeze()
    report = distill.final_test()
    app = distill.load_kabir()
    assert app.weights_sha256 == report["models"][f"kabir/seed{frozen['app_seed']}"]["weights_sha256"]
    assert app.display_name == "Kabir (distilled)"
    rows = distill.Rows("test")
    saved = common.read_jsonl(taught / "results/final/predictions/distillation.jsonl")
    np.testing.assert_allclose(
        app.keep(rows.texts), [r[f"kabir/seed{frozen['app_seed']}"] for r in saved], atol=1e-6
    )
    with pytest.raises(PermissionError, match="already run"):
        distill.final_test()
    kept = app.folder.with_name("kept")
    app.folder.rename(kept)  # another finished model in the same place
    shutil.copytree(distill.model_folder("kabir_base", app.seed), app.folder)
    with pytest.raises(RuntimeError, match="not the model that was frozen"):
        distill.load_kabir()
    shutil.rmtree(app.folder)
    kept.rename(app.folder)
    weights = app.folder / "model.safetensors"
    weights.write_bytes(weights.read_bytes() + b"x")
    with pytest.raises(RuntimeError, match="not the ones that were evaluated"):
        distill.load_kabir()


def test_a_model_that_changed_after_the_freeze_is_not_tested(taught):
    for name in ("kabir", "kabir_base"):
        distill.train_model(name, 0)
    distill.freeze()
    gate = distill.model_folder("kabir", 0) / "gate.json"
    common.write_json(gate, common.read_json(gate) | {"keep_threshold": 0.01})
    with pytest.raises(RuntimeError, match="changed after the freeze"):
        distill.final_test()
    assert not distill.test_path().exists()
