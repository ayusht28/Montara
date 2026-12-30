import subprocess
import sys

import numpy as np
import pytest

from smritikavach.memory import EngineSettings, RankWeights, rank

WEIGHTS = {"w_similarity": 0.4, "w_keep": 0.3, "w_recency": 0.2, "w_trust": 0.1, "tau_days": 10}


def test_formula_by_hand():
    score = rank([0.5], [0.2], [10], [0.8], WEIGHTS)
    assert score[0] == pytest.approx(0.4 * 0.5 + 0.3 * 0.2 + 0.2 * np.exp(-1) + 0.1 * 0.8)


def test_vectorised_and_all_weight_types_agree():
    similarity, age = np.array([0.1, 0.9, -0.4]), np.array([0.0, 5.0, -3.0])
    whole = rank(similarity, 0.5, age, 0.5, WEIGHTS)
    single = [rank(s, 0.5, a, 0.5, WEIGHTS) for s, a in zip(similarity, age, strict=True)]
    assert np.allclose(whole, single)
    assert np.array_equal(whole, rank(similarity, 0.5, age, 0.5, RankWeights(**WEIGHTS)))
    assert np.array_equal(whole, rank(similarity, 0.5, age, 0.5, EngineSettings(**WEIGHTS)))


def test_negative_similarity_and_future_dates_gain_nothing():
    assert rank(-0.9, 0, 0, 0, WEIGHTS) == rank(0, 0, 0, 0, WEIGHTS)
    assert rank(0, 0, -1000, 0, WEIGHTS) == rank(0, 0, 0, 0, WEIGHTS)


def test_inputs_are_not_changed_and_empty_works():
    similarity = np.array([-1.0, 2.0])
    rank(similarity, 0, 0, 0, WEIGHTS)
    assert similarity.tolist() == [-1.0, 2.0]
    assert rank([], [], [], [], WEIGHTS).shape == (0,)


@pytest.mark.parametrize("change", [{"w_keep": 0.9}, {"w_keep": -0.3, "w_trust": 0.7}, {"tau_days": 0}])
def test_bad_weights_are_refused(change):
    with pytest.raises(ValueError):
        rank(1, 1, 1, 1, {**WEIGHTS, **change})


def test_not_a_number_is_refused():
    with pytest.raises(ValueError):
        rank([float("nan")], 1, 1, 1, WEIGHTS)


def test_import_does_not_load_heavy_libraries():
    code = "import sys, smritikavach.memory; print({'torch', 'mlx', 'transformers'} & set(sys.modules))"
    assert subprocess.check_output([sys.executable, "-c", code], text=True).strip() == "set()"
