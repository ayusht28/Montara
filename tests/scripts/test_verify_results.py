"""The final check must notice results that do not belong to the frozen models or the saved scores."""

import hashlib
import json

import pytest
import verify_all
from verify_all import Failed

KEYS = ("teacher/seed0", "kabir/seed0", "kabir_base/seed0")


def write(root, name, content):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content if isinstance(content, str) else json.dumps(content))
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setattr(verify_all, "ROOT", tmp_path)
    monkeypatch.setattr(verify_all, "run", lambda *a, **k: "")
    weights = {k: write(tmp_path, f"checkpoints/distill/{k}/model.safetensors", k) for k in KEYS}
    frozen = write(tmp_path, verify_all.FROZEN, {"seeds": [0], "app_seed": 0, "weights": weights})
    labels, scores = [1, 0, 1, 0], [0.9, 0.6, 0.4, 0.1]
    write(
        tmp_path,
        "data/processed/keep_test.jsonl",
        "\n".join(json.dumps({"id": str(i), "keep_label": y}) for i, y in enumerate(labels)),
    )
    write(
        tmp_path,
        "results/final/predictions/distillation.jsonl",
        "\n".join(
            json.dumps({"id": str(i), "keep_label": y, **dict.fromkeys(KEYS, s)})
            for i, (y, s) in enumerate(zip(labels, scores, strict=True))
        ),
    )
    quality = {"precision": 0.5, "recall": 0.5, "f1": 0.5, "pr_auc": 0.5 * 1 + 0.5 * 2 / 3}
    models = {k: {"test": quality, "keep_threshold": 0.5, "weights_sha256": weights[k]} for k in KEYS}
    result = {
        "kind": "final",
        "git_dirty": False,
        "git_commit": "x",
        "frozen_sha256": frozen,
        "seeds": [0],
        "app_seed": 0,
        "models": {**models, "word_model": {}},
    }
    write(tmp_path, verify_all.SUMMARY, result)
    write(tmp_path, "GAPS.md", "- **G8. No relation model.**\n- **G9. No timelines.**\n")
    return tmp_path, result


def test_true_results_pass(project):
    assert "every measure recomputed" in verify_all.check_results()


def test_a_better_looking_number_is_found(project):
    root, result = project
    better = json.loads(json.dumps(result))
    better["models"]["kabir/seed0"]["test"]["f1"] = 0.51
    write(root, verify_all.SUMMARY, better)
    with pytest.raises(Failed, match="kabir/seed0: f1 does not follow"):
        verify_all.check_results()


def test_other_weights_are_found(project):
    root, _ = project
    write(root, "checkpoints/distill/kabir/seed0/model.safetensors", "another model")
    with pytest.raises(Failed, match="other weights"):
        verify_all.check_results()


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"kind": "smoke"}, "not labelled final"),
        ({"git_dirty": True}, "uncommitted"),
        ({"seeds": [0, 1]}, "seeds differ"),
        ({"frozen_sha256": "0"}, "frozen file changed"),
    ],
)
def test_results_without_a_clean_origin_are_refused(project, change, message):
    root, result = project
    write(root, verify_all.SUMMARY, result | change)
    with pytest.raises(Failed, match=message):
        verify_all.check_results()


def test_changed_labels_are_found(project):
    root, _ = project
    write(root, "data/processed/keep_test.jsonl", json.dumps({"id": "0", "keep_label": 0}))
    with pytest.raises(Failed, match="other test messages"):
        verify_all.check_results()


def test_missing_relation_and_timeline_results_need_their_gaps(project):
    root, _ = project
    write(root, "GAPS.md", "- **G9. No timelines.**\n")
    with pytest.raises(Failed, match="no gap G8"):
        verify_all.check_results()
    write(root, "GAPS.md", "- **G8. No relation model.**\n")
    with pytest.raises(Failed, match="no gap G9"):
        verify_all.check_results()


def test_frozen_relation_models_without_a_test_are_found(project):
    root, _ = project
    write(root, verify_all.RELATION_FROZEN, {})
    with pytest.raises(Failed, match="no final test"):
        verify_all.check_results()
