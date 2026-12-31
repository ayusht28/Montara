import numpy as np

from smritikavach.models.distill_analysis import compare, f1


def test_f1_is_the_usual_formula():
    assert f1(np.array([True, True, False]), np.array([True, False, True])) == 0.5


def test_equal_models_give_no_clear_difference_and_a_better_one_does():
    rng = np.random.default_rng(1)
    labels = rng.random(400) < 0.3
    good, noise = labels + rng.normal(0, 0.3, 400), rng.normal(0, 1, 400)
    same = compare(labels, [(good, 0.5)], [(good, 0.5)], repeats=100)
    assert same["pr_auc"] == {"difference": 0.0, "low": 0.0, "high": 0.0, "clear": False}
    better = compare(labels, [(good, 0.5)], [(noise, 0.5)], repeats=100)
    assert better["pr_auc"]["clear"] and better["f1"]["low"] > 0
    worse = compare(labels, [(noise, 0.5)], [(good, 0.5)], repeats=100)
    assert worse["pr_auc"]["difference"] == -better["pr_auc"]["difference"]
