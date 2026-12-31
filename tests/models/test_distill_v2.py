"""Version 2 of the keep decision: context, extra rows and the rule for keeping a step."""

import numpy as np
import pytest
import torch

from montara.models import distill, distill_v2


def test_context_never_shows_a_later_message_and_is_short():
    text = distill_v2.with_context(["one " * 100, "two"], "now")
    before, message = text.split(" [SEP] ")
    assert message == "now" and before.endswith("two") and len(before.split()) == distill_v2.CONTEXT_WORDS
    assert distill_v2.with_context([], "now") == "now"


def test_with_labels_everywhere_the_loss_is_that_of_version_1():
    torch.manual_seed(0)
    student, teacher = torch.randn(2, 16)
    labels, weight = (torch.arange(16) % 2).float(), torch.tensor(3.0)
    new = distill_v2.partly_labelled_loss(student, labels, weight, teacher, 2.0, 0.5)
    old = distill.distillation_loss(student, labels, weight, teacher, 2.0, 0.5)
    assert all(torch.allclose(a, b) for a, b in zip(new, old, strict=True))


def test_a_row_without_label_has_only_the_soft_part():
    student = torch.zeros(4, requires_grad=True)
    labels = torch.tensor([1.0, 0.0, float("nan"), float("nan")])
    total, _, hard = distill_v2.partly_labelled_loss(
        student, labels, torch.tensor(1.0), torch.zeros(4), 2.0, 0.5
    )
    total.backward()
    assert torch.isfinite(total) and hard.item() == pytest.approx(np.log(2))
    assert student.grad[2:].abs().sum() == 0 and student.grad[:2].abs().min() > 0
    assert distill_v2.positive_weight(np.array([1, 0, 0, np.nan])) == 2


def test_a_step_needs_the_gain_and_two_seeds():
    old = [0.6, 0.6, 0.6]
    assert distill_v2.better([0.61, 0.61, 0.6], old)
    assert not distill_v2.better([0.63, 0.6, 0.59], old)  # one seed only
    assert not distill_v2.better([0.603, 0.603, 0.603], old)  # too small
