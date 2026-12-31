"""The sentences that compare models must say what the numbers say, whichever model wins."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "docs"), str(Path(__file__).parent)]
import doc_parts  # noqa: E402
import made_up  # noqa: E402

HELPED = "distillation helped on this data"


def said(root, name, **values):
    made_up.write(root, **values)
    numbers = doc_parts.Numbers(root, True)
    return doc_parts.SENTENCES[name](numbers, "x")


def test_nothing_is_said_without_results(tmp_path):
    for name, sentence in doc_parts.SENTENCES.items():
        assert sentence(doc_parts.Numbers(tmp_path, True), "x") is None, name


def test_a_gain_is_proven_only_if_every_sign_agrees(tmp_path):
    clear = {"kabir": (0.80, 0.81, 0.82), "base": (0.60, 0.61, 0.62)}
    assert HELPED in said(tmp_path, "rq2_short", **clear)
    weak = (
        clear | {"width": 0.3},  # the interval includes 0
        {"kabir": (0.60, 0.85, 0.86), "base": (0.61, 0.62, 0.61), "width": 0.001},  # one seed is lower
        {"kabir": (0.60, 0.70, 0.80), "base": (0.59, 0.69, 0.79), "width": 0.001},  # inside the spread
    )
    for values in weak:
        text = said(tmp_path, "rq2_short", **values)
        assert HELPED not in text and "not a proven one" in text


def test_no_gain_and_a_loss_are_said_plainly(tmp_path):
    for kabir in ((0.60, 0.61, 0.62), (0.50, 0.51, 0.52)):
        text = said(tmp_path, "rq2_short", kabir=kabir, base=(0.60, 0.61, 0.62))
        assert "did not help" in text


def test_one_seed_decides_nothing(tmp_path):
    text = said(tmp_path, "rq2_short", kabir=(0.8,), base=(0.6,))
    assert HELPED not in text and "one seed is not enough" in text


def test_size_of_the_gain_is_compared_with_the_spread(tmp_path):
    for gain, words in ((0.004, "smaller than"), (0.0101, "about as large as"), (0.03, "larger than")):
        base = (0.60, 0.61, 0.62)
        text = said(tmp_path, "rq2_short", kabir=[v + gain for v in base], base=base, width=0.1)
        assert f"{words} the spread" in text


def test_unclear_is_never_called_equal(tmp_path):
    unclear = said(tmp_path, "rq1_short", teacher=0.72)
    assert "clear" in unclear
    text = said(tmp_path, "rq1_short", teacher=0.711)
    assert "not clear" in text and "does not mean that the two are equal" in text
    assert "the teacher is clearly better" in said(tmp_path, "rq1_short", teacher=0.9)
    assert "Kabir is clearly better" in said(tmp_path, "rq1_short", teacher=0.5)


def test_word_model_names_the_runs_that_are_not_better(tmp_path):
    assert "In F1, every run" in said(tmp_path, "word_model", words=0.5)
    text = said(tmp_path, "word_model", words=0.695)
    assert "1 of 7 neural runs is not above it: Kabir-Base with seed 0" in text


def test_agreement_and_application_seed(tmp_path):
    assert "closer to the teacher in all three" in said(tmp_path, "agree")
    assert "not closer" in said(tmp_path, "agree", agree=(0.8, 0.9))
    assert "the lowest of the Kabir seeds" in said(tmp_path, "app_seed")
    assert "the highest" in said(tmp_path, "app_seed", kabir=(0.72, 0.71, 0.70))


@pytest.mark.parametrize("name", sorted(doc_parts.SENTENCES))
def test_every_number_in_a_sentence_has_a_source(tmp_path, name):
    made_up.write(tmp_path)
    numbers = doc_parts.Numbers(tmp_path, True)
    text = doc_parts.SENTENCES[name](numbers, "x")
    listed = {entry["text"] for entry in numbers.entries}
    assert set(doc_parts.CHECK.NUMBER.findall(text)) <= listed


def test_real_results_are_read_with_care():
    """The final test is over. This is the reading that all documents share."""
    numbers = doc_parts.Numbers(ROOT, True)
    if numbers.content(doc_parts.FINAL) is None:
        pytest.skip("no final results in this copy")
    assert not doc_parts.gain_is_proven(numbers)
    assert "not a proven one" in doc_parts.rq2_short(numbers, "x")
    assert "not clear" in doc_parts.rq1_short(numbers, "x")
