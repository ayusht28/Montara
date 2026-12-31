"""Recalculates every worked example in docs/VIVA_GUIDE.md, with the project's own code where it exists."""

import math
from pathlib import Path

import numpy as np
import pytest
import torch
from sklearn.metrics import average_precision_score, cohen_kappa_score, precision_recall_fscore_support

from smritikavach.memory.audit import GENESIS, entry_hash, text_hash
from smritikavach.memory.ranking import RankWeights, rank, recency
from smritikavach.memory.settings import EngineSettings
from smritikavach.models.calibration import apply_platt
from smritikavach.models.distill import distillation_loss
from smritikavach.models.losses import bernoulli_kl

GUIDE = (Path(__file__).resolve().parents[2] / "docs/VIVA_GUIDE.md").read_text(encoding="utf-8")


def sigmoid(z):
    return 1 / (1 + math.exp(-z))


def shown(*texts):
    for text in texts:
        assert text in GUIDE, text


def test_sigmoid_and_temperature():
    shown("`σ(0) = 0.5`", f"`σ(1) = {sigmoid(1):.3f}`")
    shown("gives {:.3f} at T=1, {:.3f} at T=2 and {:.3f} at T=4".format(*(sigmoid(4 / t) for t in (1, 2, 4))))


@pytest.mark.parametrize("t", [1, 2, 4])
def test_gradient_table(t):
    student = torch.tensor(1.0, dtype=torch.float64, requires_grad=True)
    bernoulli_kl(torch.tensor(3.0, dtype=torch.float64), student, t).backward()
    gradient = student.grad.item()
    shown(f"| {t} | {gradient:.4f} | {gradient * t * t:.4f} |")


def test_loss_example():
    student, labels, teacher = [1.0, -1.0, 2.0], [1.0, 0.0, 1.0], [2.0, -3.0, 0.0]
    for name, t, s, label in zip("ABC", teacher, student, labels, strict=True):
        soft = 4 * bernoulli_kl(torch.tensor(t), torch.tensor(s), 2).item()
        hard = -math.log(sigmoid(s) if label else 1 - sigmoid(s))
        shown(
            f"| {name} | {t:.0f} | {s:.0f} | {label:.0f} | {sigmoid(t / 2):.4f} | {sigmoid(s / 2):.4f} | "
            f"{soft:.4f} | {hard:.4f} |"
        )
    total, soft, hard = distillation_loss(
        torch.tensor(student), torch.tensor(labels), torch.tensor(1.0), torch.tensor(teacher), 2.0, 0.5
    )
    shown(f"mean of T² × KL is {soft:.4f}", f"mean of CE is {hard:.4f}", f"**L = {total:.4f}**")


def test_calibration():
    score = apply_platt(np.array([2.0]), {"a": 0.8, "b": -0.5})[0]
    shown(f"`z = 2, a = 0.8, b = -0.5` gives `σ(1.1) = {score:.4f}`")


def test_similarity_recency_and_ranking():
    shown(f"have similarity {0.6 * 0.8 + 0.8 * 0.6:.2f}", f"recency is {float(recency(30, 30)):.4f}")
    shown(f"one half at about {30 * math.log(2):.1f} days")
    # The weights that the engine uses while the safety part is off.
    engine = EngineSettings()
    left = engine.w_similarity + engine.w_keep + engine.w_recency
    weights = [w / left for w in (engine.w_similarity, engine.w_keep, engine.w_recency)]
    assert weights == pytest.approx([0.75, 0.125, 0.125]) and engine.tau_days == 30
    shown("`score = 0.75 × similarity + 0.125 × keep + 0.125 × recency`")
    for similarity, keep, age in ((0.70, 0.80, 30), (0.60, 0.90, 1)):
        score = float(rank(similarity, keep, age, 0, RankWeights(*weights, 0, 30)))
        shown(f"| {similarity:.2f} | {keep:.2f} | {age} | {float(recency(age, 30)):.4f} | **{score:.4f}** |")


def test_metric_examples():
    truth, kept = [1] * 12 + [0] * 2, [1] * 8 + [0] * 4 + [1] * 2
    p, r, f, _ = precision_recall_fscore_support(truth, kept, average="binary")
    shown(f"gives precision {p:.2f}, recall {r:.4f} and F1 {f:.4f}")
    area = average_precision_score([1, 0, 1, 1, 0, 0], [6, 5, 4, 3, 2, 1])
    shown(f"`(1 + 0.6667 + 0.75) / 3 = {area:.4f}`")
    teacher, student = [1] * 4 + [0] * 6, [1] * 5 + [0] * 5
    kappa = cohen_kappa_score(teacher, student)
    shown(f"`(0.90 - 0.50) / (1 - 0.50) = {kappa:.2f}`", "`0.4 × 0.5 + 0.6 × 0.5 = 0.50`")
    assert 0.4 * 0.5 + 0.6 * 0.5 == pytest.approx(0.5)
    values = [0.60, 0.62, 0.64]
    shown(f"The mean is {np.mean(values):.2f} and the standard deviation is {np.std(values, ddof=1):.2f}")


def test_audit_hash_example():
    payload = {"id": "m1", "text_hash": text_hash("I moved to Pune")}
    for ident in ("m1", "m2"):
        digest = entry_hash(
            0, "2026-01-01T00:00:00.000000+00:00", "memory.stored", {**payload, "id": ident}, GENESIS
        )
        shown(f"`{digest[:16]}`")
