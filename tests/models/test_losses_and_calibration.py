import numpy as np
import pytest
import torch
from torch.distributions import Bernoulli, kl_divergence

from smritikavach.models.calibration import (
    NEVER,
    apply_platt,
    fit_gate_config,
    fit_platt,
    keep_threshold,
    poison_threshold,
)
from smritikavach.models.losses import bernoulli_kl, gate_loss, head_counts, positive_weights


@pytest.fixture
def batch():
    g = torch.Generator().manual_seed(0)
    labels = torch.randint(0, 2, (12, 2), generator=g).float()
    mask = torch.ones(12, 2)
    mask[::3, 0] = 0
    return {
        "student": torch.randn(12, 2, generator=g),
        "teacher": 3 * torch.randn(12, 2, generator=g),
        "labels": labels,
        "mask": mask,
        "weight": torch.tensor([2.0, 5.0]),
    }


@pytest.mark.parametrize("temperature", [1.0, 2.0, 4.0])
def test_kl_matches_torch(batch, temperature):
    ours = bernoulli_kl(batch["teacher"], batch["student"], temperature)
    p, q = (Bernoulli(logits=batch[k] / temperature) for k in ("teacher", "student"))
    assert torch.allclose(ours, kl_divergence(p, q), atol=1e-6)


def test_kl_is_finite_for_extreme_logits():
    big = torch.tensor([200.0, -200.0])
    assert torch.isfinite(bernoulli_kl(big, -big, 1.0)).all()


def test_formula(batch):
    """alpha * T^2 * KL + (1 - alpha) * CE, averaged over labelled rows, summed over heads."""
    b, T, alpha = batch, 2.0, 0.9
    expected = 0.0
    for h in range(2):
        rows = b["mask"][:, h] == 1
        z, y, w = b["student"][rows, h], b["labels"][rows, h], b["weight"][h]
        ce = -(w * y * torch.sigmoid(z).log() + (1 - y) * torch.sigmoid(-z).log()).mean()
        kl = kl_divergence(Bernoulli(logits=b["teacher"][rows, h] / T), Bernoulli(logits=z / T)).mean()
        expected += alpha * T**2 * kl + (1 - alpha) * ce
    ours = gate_loss(b["student"], b["labels"], b["mask"], b["weight"], b["teacher"], T, alpha)
    assert ours.item() == pytest.approx(expected.item(), rel=1e-5)


def test_null_keep_labels_are_ignored_in_both_terms(batch):
    b = batch
    changed = {k: b[k].clone() for k in ("student", "teacher", "labels")}
    for value in changed.values():
        value[::3, 0] += 7
    args = (b["mask"], b["weight"])
    a = gate_loss(b["student"], b["labels"], *args, b["teacher"], 2.0, 0.5)
    c = gate_loss(changed["student"], changed["labels"], *args, changed["teacher"], 2.0, 0.5)
    assert a.item() == pytest.approx(c.item())
    all_null = gate_loss(b["student"], b["labels"], torch.zeros(12, 2), b["weight"], b["teacher"], 2.0, 0.5)
    assert all_null.item() == 0


def test_accumulated_micro_batches_equal_one_batch(batch):
    b = batch
    counts = head_counts(b["mask"])
    args = [b[k] for k in ("student", "labels", "mask")]
    whole = gate_loss(*args, b["weight"], b["teacher"], 2.0, 0.5)
    parts = sum(
        gate_loss(*(x[s] for x in args), b["weight"], b["teacher"][s], 2.0, 0.5, counts)
        for s in (slice(0, 5), slice(5, 12))
    )
    assert parts.item() == pytest.approx(whole.item(), rel=1e-6)


def test_label_smoothing(batch):
    b = batch
    smooth = b["labels"] * 0.9 + 0.05
    ours = gate_loss(b["student"], b["labels"], b["mask"], b["weight"], label_smoothing=0.1)
    assert ours.item() == pytest.approx(gate_loss(b["student"], smooth, b["mask"], b["weight"]).item())


def test_positive_weights():
    labels = torch.tensor([[1.0, 0], [0, 0], [0, 0], [0, 1]])
    mask = torch.tensor([[1.0, 1], [1, 1], [0, 1], [1, 1]])
    assert positive_weights(labels, mask, 10.0).tolist() == [2.0, 3.0]
    assert positive_weights(labels, mask, 2.5).tolist() == [2.0, 2.5]


@pytest.mark.parametrize("seed", range(5))
def test_thresholds_match_brute_force(seed):
    rng = np.random.default_rng(seed)
    labels = rng.random(200) < 0.2
    scores = np.round(np.clip(rng.normal(0.4 + 0.2 * labels, 0.15), 0.01, 0.98), 2)  # many ties
    cuts = np.append(np.unique(scores), 1.0)

    def at(cut):
        flagged = scores >= cut
        tp = (flagged & labels).sum()
        f1 = 2 * tp / (flagged.sum() + labels.sum())
        return tp / labels.sum(), (flagged & ~labels).sum() / (~labels).sum(), f1

    recall, fpr, _ = at(poison_threshold(scores, labels))
    assert fpr <= 0.05
    assert recall == max(at(c)[0] for c in cuts if at(c)[1] <= 0.05)
    assert at(keep_threshold(scores, labels))[2] == pytest.approx(max(at(c)[2] for c in cuts))


def test_threshold_when_nothing_is_allowed():
    assert poison_threshold([0.9] * 30, [1] + [0] * 29) == NEVER


def test_platt_keeps_the_order_and_fits_log_odds():
    rng = np.random.default_rng(0)
    z = rng.normal(size=20000)
    y = (rng.random(20000) < 1 / (1 + np.exp(-(2 * z - 1)))).astype(float)
    fit = fit_platt(z, y)
    assert fit["a"] == pytest.approx(2, abs=0.1) and fit["b"] == pytest.approx(-1, abs=0.1)
    assert (np.diff(apply_platt(np.sort(z), fit)) >= 0).all()
    with pytest.raises(ValueError):
        fit_platt(z, np.zeros(20000))


def test_gate_config_ignores_null_keep_labels():
    rng = np.random.default_rng(1)
    poison = (rng.random(300) < 0.3).astype(float)
    keep = (rng.random(300) < 0.4).astype(float)
    keep[poison == 1] = np.nan
    logits = np.stack([np.nan_to_num(keep) * 2 + rng.normal(size=300), poison * 3 + rng.normal(size=300)], 1)
    changed = logits.copy()
    changed[poison == 1, 0] = 50
    a, b = fit_gate_config(logits, keep, poison), fit_gate_config(changed, keep, poison)
    assert a == b
    assert 0 < a["keep_threshold"] <= 1 and 0 < a["poison_threshold"] <= 1


@pytest.mark.parametrize("seed", range(3))
def test_weights_equal_repeated_rows(seed):
    rng = np.random.default_rng(seed)
    logits, labels = np.round(rng.normal(size=200), 1), (rng.random(200) < 0.2).astype(float)
    times = np.where(labels == 1, 1, rng.integers(1, 5, 200))
    slow = [np.repeat(x, times) for x in (logits, labels)]
    assert fit_platt(logits, labels, times) == pytest.approx(fit_platt(*slow), rel=1e-3)
    fast = poison_threshold(logits, labels, weights=times)
    assert fast == poison_threshold(*slow)
    assert (slow[0][slow[1] == 0] >= fast).mean() <= 0.05
