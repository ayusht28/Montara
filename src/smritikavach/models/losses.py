"""Training losses, PROJECT.md section 6.

    L = sum over heads of  alpha * T^2 * KL(teacher_T || student_T) + (1 - alpha) * CE(labels, student)

Each head has one logit, so KL is between Bernoulli distributions and CE is binary cross-entropy.
Rows without a keep label are masked in both the soft and the hard keep term.
"""

from __future__ import annotations

import torch
import torch.nn.functional as F


def bernoulli_kl(teacher: torch.Tensor, student: torch.Tensor, temperature: float) -> torch.Tensor:
    """Elementwise KL(sigmoid(teacher/T) || sigmoid(student/T)), computed from logits for stability."""
    t, s = teacher / temperature, student / temperature
    p = torch.sigmoid(t)
    return p * (F.logsigmoid(t) - F.logsigmoid(s)) + (1 - p) * (F.logsigmoid(-t) - F.logsigmoid(-s))


def head_counts(mask: torch.Tensor) -> torch.Tensor:
    """Labelled rows per head; at least 1 so an all-null batch gives zero loss, not a division by zero."""
    return mask.sum(0).clamp(min=1.0)


def gate_loss(
    student: torch.Tensor,
    labels: torch.Tensor,
    mask: torch.Tensor,
    pos_weight: torch.Tensor,
    teacher: torch.Tensor | None = None,
    temperature: float = 1.0,
    alpha: float = 0.0,
    counts: torch.Tensor | None = None,
    label_smoothing: float = 0.0,
) -> torch.Tensor:
    """All tensors are [batch, 2] in (keep, poison) order; pos_weight and counts are [2].

    `counts` holds the labelled rows of the whole accumulation group. Dividing by it makes the summed
    micro-batch gradients equal to the gradient of one large batch even though null labels are uneven.
    """
    counts = head_counts(mask) if counts is None else counts
    labels = labels * (1 - label_smoothing) + label_smoothing / 2
    hard = F.binary_cross_entropy_with_logits(student, labels, pos_weight=pos_weight, reduction="none")
    if teacher is None:
        per_item = hard
    else:
        soft = bernoulli_kl(teacher, student, temperature) * temperature**2
        per_item = alpha * soft + (1 - alpha) * hard
    return ((per_item * mask).sum(0) / counts).sum()


def positive_weights(labels: torch.Tensor, mask: torch.Tensor, cap: float) -> torch.Tensor:
    """Class-imbalance weight negatives/positives per head, from training labels only, limited to [1, cap]."""
    pos = (labels * mask).sum(0)
    neg = ((1 - labels) * mask).sum(0)
    return (neg / pos.clamp(min=1.0)).clamp(min=1.0, max=cap)
