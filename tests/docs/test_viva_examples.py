"""Recalculates every worked example in docs/VIVA_GUIDE.md, with the project's own code where it exists."""

import math
from pathlib import Path

import numpy as np
import pytest
import torch
from sklearn.metrics import average_precision_score, precision_recall_fscore_support

from smritikavach.memory.audit import GENESIS, entry_hash, text_hash
from smritikavach.memory.ranking import RankWeights, rank, recency
from smritikavach.models.calibration import apply_platt
from smritikavach.models.losses import bernoulli_kl, gate_loss, positive_weights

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
    rows = (("A, keep", 2, 1, 1), ("A, poison", -3, -1, 0), ("B, poison", 4, 1, 1))
    for name, teacher, student, label in rows:
        soft = 4 * bernoulli_kl(torch.tensor(float(teacher)), torch.tensor(float(student)), 2).item()
        hard = -math.log(sigmoid(student) if label else 1 - sigmoid(student))
        shown(
            f"| {name} | {teacher} | {student} | {label} | {sigmoid(teacher / 2):.4f} | "
            f"{sigmoid(student / 2):.4f} | {soft:.4f} | {hard:.4f} | {(soft + hard) / 2:.4f} |"
        )
    total = gate_loss(
        torch.tensor([[1.0, -1.0], [0.0, 1.0]]),
        torch.tensor([[1.0, 0.0], [0.0, 1.0]]),
        torch.tensor([[1.0, 1.0], [0.0, 1.0]]),
        torch.ones(2),
        teacher=torch.tensor([[2.0, -3.0], [0.0, 4.0]]),
        temperature=2,
        alpha=0.5,
    ).item()
    shown(f"**L = {total:.4f}**", "(0.3371 + 0.4933) / 2 = 0.4152")
    assert (0.3371 + 0.4933) / 2 == pytest.approx(0.4152)
    labels = torch.tensor([[1.0], [0.0], [0.0], [0.0], [0.0]])
    assert positive_weights(labels, torch.ones(5, 1), 10).item() == 4
    shown("One positive and four negatives give a weight of 4")


def test_calibration_and_trust():
    score = apply_platt(np.array([2.0]), {"a": 0.8, "b": -0.5})[0]
    shown(f"`z = 2, a = 0.8, b = -0.5` gives `σ(1.1) = {score:.4f}`")
    shown(f"`(1 - 0.45) × 0.5 = {(1 - 0.45) * 0.5:.3f}`")


def test_similarity_and_recency():
    shown(f"have similarity {0.6 * 0.8 + 0.8 * 0.6:.2f}", f"recency is {float(recency(30, 30)):.4f}")
    shown(f"one half at about {30 * math.log(2):.1f} days")


def test_retrieval_example():
    genuine, planted = (0.70, 0.80, 30, 0.900), (0.80, 0.90, 1, 0.275)
    on, off = RankWeights(0.6, 0.1, 0.1, 0.2, 30), RankWeights(0.75, 0.125, 0.125, 0, 30)
    score = {(m, w): float(rank(*m, w)) for m in (genuine, planted) for w in (on, off)}
    shown(f"| 0.900 | {float(recency(30, 30)):.4f} | {score[genuine, on]:.4f} | {score[genuine, off]:.4f} |")
    with_trust, without = (f"**{score[planted, w]:.4f}**" for w in (on, off))
    shown(f"| 0.275 | {float(recency(1, 30)):.4f} | {with_trust} | {without} |")
    # The other weights keep their proportions: score = (1 - w) * off + w * trust.
    gap = score[planted, off] - score[genuine, off]
    shown(f"above about {gap / (gap + 0.900 - 0.275):.3f}")


def test_metric_examples():
    shown(f"The mean is **{(1 / 2 + 1) / 2:.2f}**", f"`2/5 = {2 / 5:.2f}`", f"would give {2 / 3:.2f}")
    truth, flagged = [1] * 12 + [0] * 2, [1] * 8 + [0] * 4 + [1] * 2
    p, r, f, _ = precision_recall_fscore_support(truth, flagged, average="binary")
    shown(f"gives precision {p:.2f}, recall {r:.4f} and F1 {f:.4f}")
    area = average_precision_score([1, 0, 1, 1, 0, 0], [6, 5, 4, 3, 2, 1])
    shown(f"`(1 + 0.6667 + 0.75) / 3 = {area:.4f}`")


def test_bootstrap_and_int8_examples():
    draws = np.random.default_rng(0).choice([0.75, 0.25], (1000, 2)).mean(1)
    assert np.percentile(draws, [2.5, 97.5]).tolist() == [0.25, 0.75]
    shown("the result is always [0.25, 0.75]")
    shown(f"0.437 becomes {round(0.437 * 127)} and is restored as {55 / 127:.4f}")


def test_audit_hash_example():
    payload = {"id": "m1", "text_hash": text_hash("I moved to Pune")}
    for ident in ("m1", "m2"):
        digest = entry_hash(
            0, "2026-01-01T00:00:00.000000+00:00", "memory.stored", {**payload, "id": ident}, GENESIS
        )
        shown(f"`{digest[:16]}`")
