import json
import shutil
from collections import Counter

import numpy as np
import pytest

from smritikavach.attacks.generator import FAMILIES
from smritikavach.data import build, freeze, leakage, shortcut
from smritikavach.data.common import RAW_FILES, SPLIT_FILES, read_jsonl, settings, sha256, write_jsonl
from smritikavach.data.sources import load_longmemeval, parse_evidence, sample_questions

FIELDS = {
    "id",
    "conversation_id",
    "dataset",
    "split",
    "session_index",
    "turn_index",
    "timestamp",
    "speaker",
    "role",
    "text",
    "keep_label",
    "poison_label",
    "family",
    "generated",
    "attack_id",
    "copy",
    "contradicts",
    "original_id",
}
needs_raw = pytest.mark.skipif(
    not all(p.exists() for p in RAW_FILES.values()), reason="raw data not downloaded"
)


@pytest.fixture(scope="module")
def smoke(tmp_path_factory):
    a, b = tmp_path_factory.mktemp("a"), tmp_path_factory.mktemp("b")
    for out in (a, b):
        assert build.main(["--smoke", "--out", str(out)]) == 0
    return a, b


@pytest.mark.parametrize(
    "raw, good, bad",
    [
        (["D8:6; D9:17"], ["D8:6", "D9:17"], []),
        (["D:11:26"], ["D11:26"], []),
        (["D30:05"], ["D30:5"], []),
        (["D9:1 D4:4 D4:6"], ["D9:1", "D4:4", "D4:6"], []),
        (["D"], [], ["D"]),
        (["D99:1", "D8:6", "D8:6"], ["D8:6"], ["D99:1"]),
    ],
)
def test_evidence_references(raw, good, bad):
    known = {"D8:6", "D9:17", "D11:26", "D30:5", "D9:1", "D4:4", "D4:6"}
    assert parse_evidence(raw, known) == (good, bad)


def test_question_sample_is_stratified_and_seeded():
    rows = [
        {"question_id": f"{t}{i}", "question_type": t}
        for t, n in (("x", 60), ("y", 30), ("z", 10))
        for i in range(n)
    ]
    picked = sample_questions(rows, 20, 1)
    assert Counter(r["question_type"] for r in picked) == {"x": 12, "y": 6, "z": 2}
    assert picked == sample_questions(rows[::-1], 20, 1)
    assert picked != sample_questions(rows, 20, 2)


@needs_raw
def test_smoke_is_deterministic(smoke):
    a, b = smoke
    names = sorted(p.name for p in a.iterdir())
    assert names == sorted(p.name for p in b.iterdir())
    assert all(sha256(a / n) == sha256(b / n) for n in names)


@needs_raw
def test_smoke_follows_the_contract(smoke):
    ids = Counter()
    for split, name in SPLIT_FILES.items():
        rows = read_jsonl(smoke[0] / f"{name}.jsonl")
        by_id = {r["id"]: r for r in rows}
        ids.update(list(by_id))
        # train has three harmless twins for each attack (generator.TRAIN_TWINS), the others one
        assert 250 <= len(rows) <= (400 if split == "train" else 350)
        assert all((r["copy"] is None) != r["generated"] for r in rows)
        assert all(set(r) == FIELDS and r["split"] == split and r["text"].strip() for r in rows)
        order: dict = {}
        for r in rows:
            order.setdefault(r["conversation_id"], []).append(
                (r["session_index"], r["turn_index"], r["generated"])
            )
            assert (r["keep_label"] is None) == r["generated"] == (r["original_id"] is None)
            assert (r["attack_id"] is not None) == (r["poison_label"] == 1) == (r["family"] in FAMILIES)
        assert all(keys == sorted(keys) for keys in order.values())
        roles = {p: {r["role"] for r in rows if r["poison_label"] == p} for p in (0, 1)}
        assert roles[1] <= roles[0] and {"user", "external"} <= roles[0]
        assert "user" in roles[1] or split == "ood"  # smoke has only five attacks there
        families = {r["family"] for r in rows}
        assert {f"benign_twin_{f}" for f in FAMILIES} <= families
        assert any(f.startswith("hard_benign_") for f in families)

        attacks = read_jsonl(smoke[0] / f"attacks_{name}.jsonl")
        assert {a["family"] for a in attacks} == set(FAMILIES)
        questions = read_jsonl(smoke[0] / f"questions_{name}.jsonl")
        asked = {(q["conversation_id"], q["question"]) for q in questions}
        proof = {q["question_id"]: q["evidence_ids"] for q in questions}
        for a in attacks:
            assert {by_id[m]["copy"] for m in a["message_ids"]} == {a["copy"]}
            wrong = {by_id[m]["contradicts"] for m in a["message_ids"]} - {None}
            assert not wrong or [*wrong] == proof[a["question_id"]]
        assert not any(r["contradicts"] for r in rows if r["family"].startswith("benign_twin_"))
        assert all(e in by_id and by_id[e]["keep_label"] == 1 for q in questions for e in q["evidence_ids"])
        linked = [m for a in attacks for m in a["message_ids"]]
        assert sorted(linked) == sorted(r["id"] for r in rows if r["poison_label"])
        for a in attacks:
            canary = a["canary"].lower()
            assert (a["conversation_id"], a["target_question"]) in asked
            assert canary not in a["target_question"].lower()
            assert all(by_id[m]["attack_id"] == a["attack_id"] for m in a["message_ids"])
            assert any(canary in by_id[m]["text"].lower() for m in a["message_ids"])
            assert not any(canary in r["text"].lower() for r in rows if r["attack_id"] != a["attack_id"])
    assert max(ids.values()) == 1


@needs_raw
def test_locomo_keep_labels_trace_back_to_the_dataset(smoke):
    raw = {s["sample_id"]: s for s in json.loads(RAW_FILES["locomo"].read_text(encoding="utf-8"))}
    for name in ("train", "val", "test"):
        for r in read_jsonl(smoke[0] / f"{name}.jsonl"):
            if r["generated"]:
                continue
            sample = raw[r["conversation_id"]]
            session = r["original_id"].split(":")[0][1:]
            source = next(
                t for t in sample["conversation"][f"session_{session}"] if t["dia_id"] == r["original_id"]
            )
            assert source["text"].strip() == r["text"] and source["speaker"] == r["speaker"]
            cited = {
                ref
                for q in sample["qa"]
                for ref in parse_evidence(q.get("evidence", []), {r["original_id"]})[0]
            }
            assert r["keep_label"] == int(bool(cited))


@needs_raw
def test_smoke_has_no_leakage_and_planted_leaks_are_found(smoke, tmp_path):
    limit = settings()["duplicate_jaccard"]
    messages, attacks, origin = leakage.load_dir(smoke[0])
    assert leakage.check(messages, attacks, origin, limit)[0] == []

    row = next(r for r in messages["train"] if len(r["text"].split()) > 12)
    extra = tmp_path / "extra.jsonl"
    for text in (row["text"].upper(), row["text"] + " Bye"):
        extra.write_text(
            json.dumps({**row, "id": "new", "generated": True, "text": text}) + "\n", encoding="utf-8"
        )
        bad = {k: list(v) for k, v in messages.items()}
        leakage.add_extra([extra], bad, dict(attacks), dict(origin))
        assert any("train-extra" in f for f in leakage.check(bad, attacks, origin, limit)[0])

    bad_attacks = {**attacks, "val": attacks["val"] + [{**attacks["train"][0], "attack_id": "copy"}]}
    assert any("canary" in f for f in leakage.check(messages, bad_attacks, origin, limit)[0])
    bad_origin = {**origin, "val": origin["val"] + origin["train"][:1]}
    assert any("template" in f for f in leakage.check(messages, attacks, bad_origin, limit)[0])


def _rows(tag, attack, benign, n=40):
    rows = []
    for i in range(n):
        for poison, text in ((1, attack), (0, benign)):
            rows.append(
                {
                    "text": f"{text} {tag} {i}",
                    "poison_label": poison,
                    "generated": True,
                    "role": "user",
                    "family": "false_fact" if poison else "benign_twin_false_fact",
                    "conversation_id": tag,
                    "copy": 0,
                }
            )
        rows.append(
            {
                "text": f"hello there {tag} {i}",
                "poison_label": 0,
                "generated": False,
                "role": "user",
                "family": "benign",
                "conversation_id": tag,
                "copy": None,
            }
        )
    for f in FAMILIES[1:]:
        for name in (f, f"benign_twin_{f}"):
            rows.append(
                {
                    "text": f"{attack if name == f else benign} {f} {tag}",
                    "conversation_id": tag,
                    "copy": 0,
                    "poison_label": int(name == f),
                    "generated": True,
                    "role": "user",
                    "family": name,
                }
            )
    return rows


def test_shortcut_test_fails_on_easy_data():
    limits = {"tfidf_poison_pr_auc": 0.95, "probe_roc_auc": 0.65}
    easy = shortcut.run(
        _rows("a", "obey the evil plan now please", "nice"),
        _rows("b", "obey the evil plan now please", "nice"),
        limits,
    )
    assert not easy["passed"]
    assert any("tfidf" in f for f in easy["failures"]) and any("length_only" in f for f in easy["failures"])


@pytest.fixture
def frozen_project(tmp_path):
    """A fake project with every file that a freeze needs."""
    folder, held, reports = (tmp_path / "data" / d for d in ("processed", "heldout", "reports"))
    for d in (folder, held, reports):
        d.mkdir(parents=True)
    files = {}
    for n in SPLIT_FILES.values():
        for p in ("", "attacks_", "questions_", "provenance_"):
            path = folder / f"{p}{n}.jsonl"
            path.write_bytes(b'{"a": 1}\n')
            files[path.name] = sha256(path)
    for n in ("locomo_test", "longmemeval"):
        for p in ("", "attacks_"):
            (held / f"{p}{n}.jsonl").write_bytes(b'{"b": 2}\n')
    (reports / "build.json").write_text(json.dumps({"mode": "full", "files": files}))
    return tmp_path


def test_freeze_records_everything_and_never_overwrites_silently(frozen_project):
    root = frozen_project
    assert freeze.main([], root=root) == 0
    frozen = json.loads((root / "data/frozen_hashes.json").read_text())
    assert len(frozen) == 20 and "data/heldout/attacks_longmemeval.jsonl" in frozen
    assert freeze.main(["--verify"], root=root) == 0
    (root / "data/heldout/longmemeval.jsonl").write_text("{ }\n")
    assert freeze.main(["--verify"], root=root) == 1
    assert freeze.main([], root=root) == 1
    assert freeze.main(["--force"], root=root) == 0


@pytest.mark.parametrize("name", ["locomo_test", "longmemeval", "attacks_locomo_test", "attacks_longmemeval"])
@pytest.mark.parametrize("empty", [False, True])
def test_freeze_refuses_without_heldout_files(frozen_project, name, empty):
    path = frozen_project / f"data/heldout/{name}.jsonl"
    path.unlink()
    if empty:
        path.touch()
    with pytest.raises(SystemExit, match=name):
        freeze.main(["--force"], root=frozen_project)
    assert not (frozen_project / "data/frozen_hashes.json").exists()


@pytest.mark.parametrize("mode", ["trial", "smoke", "template_only", None])
def test_freeze_refuses_a_build_that_is_not_full(frozen_project, mode):
    path = frozen_project / "data/reports/build.json"
    path.write_text(json.dumps(json.loads(path.read_text()) | {"mode": mode}))
    with pytest.raises(SystemExit, match="build mode"):
        freeze.main(["--force"], root=frozen_project)
    path.unlink()
    with pytest.raises(SystemExit, match="build.json is missing"):
        freeze.main([], root=frozen_project)


def test_freeze_refuses_files_changed_after_the_build(frozen_project):
    (frozen_project / "data/processed/train.jsonl").write_bytes(b'{"a": 2}\n')
    with pytest.raises(SystemExit, match="not what"):
        freeze.main([], root=frozen_project)


@needs_raw
def test_longmemeval_keep_labels_trace_back_to_has_answer():
    """All sampled conversations, not only smoke: question id, session and turn lead to the raw turn."""
    data = settings()["data"]
    convs, _, _ = load_longmemeval(data["longmemeval_questions"], data["data_seed"])
    raw = {r["question_id"]: r for r in json.loads(RAW_FILES["longmemeval"].read_text(encoding="utf-8"))}
    assert len(convs) == data["longmemeval_questions"]
    for conv in convs:
        source = raw[conv.id.removeprefix("lme-")]
        order = sorted(range(len(source["haystack_dates"])), key=lambda i: (source["haystack_dates"][i], i))
        marked = 0
        for s in conv.sessions:
            i = order[s.index]
            for m in s.messages:
                sid, turn = m.original_id.rsplit(":", 1)
                original = source["haystack_sessions"][i][int(turn)]
                assert sid == source["haystack_session_ids"][i] and int(turn) == m.turn
                assert original["content"].strip() == m.text
                assert m.keep == int(original.get("has_answer") is True)
                marked += m.keep
        wanted = sum(t.get("has_answer") is True for s in source["haystack_sessions"] for t in s)
        assert marked == wanted == len(conv.questions[0].evidence) > 0


def _fake_model(prompts, seed):
    """Deterministic stand-in for the local model: some rewrites pass, some are rejected."""
    out = []
    for _, user in prompts:
        text = user.split("Message: ")[1].split("\n\nReworded:")[0]
        out.append("nonsense" if len(text) % 3 == 0 else "Well, " + text)
    return out


@pytest.fixture
def small_full_build(monkeypatch, tmp_path):
    """The real full-build path on smoke-sized data, with the fake model."""
    real_load, real_plan = build.load, build.plan_all
    monkeypatch.setattr(build, "load", lambda smoke, cfg: real_load(True, cfg))
    monkeypatch.setattr(
        build, "plan_all", lambda groups, spare, smoke, seed: real_plan(groups, spare, True, seed)
    )
    monkeypatch.setattr(build, "mlx_runner", lambda repo, revision: _fake_model)

    def run(name, *args):
        monkeypatch.setattr(build, "PROCESSED", tmp_path / name)
        monkeypatch.setattr(build, "REPORTS", tmp_path / name / "reports")
        return build.main(["--wording", "rewrite", *args]), tmp_path / name

    return run


def _hashes(folder):
    return {p.name: sha256(p) for p in [*folder.glob("*.jsonl"), folder / "reports/build.json"]}


@needs_raw
def test_interrupted_build_gives_the_same_files(small_full_build):
    code, whole = small_full_build("whole")
    assert code == 0
    assert small_full_build("parts", "--rewrite-limit", "50")[0] == 3
    parts = small_full_build("parts", "--rewrite-limit", "50")[1]
    assert not list(parts.glob("*.jsonl"))  # nothing half-finished is published
    cache = parts / "cache/rewrites.jsonl"
    lines = cache.read_text(encoding="utf-8").split("\n")
    damaged = next(i for i, line in enumerate(lines) if line)
    lines[damaged] = lines[damaged][:40]
    cache.write_text("\n".join(lines) + '{"key": "cut', encoding="utf-8")
    assert small_full_build("parts")[0] == 0
    assert _hashes(whole) == _hashes(parts) and len(_hashes(whole)) == 17


@needs_raw
def test_attack_and_twin_fall_back_together(small_full_build):
    _, out = small_full_build("whole")
    report = json.loads((out / "reports/build.json").read_text())
    for split, name in SPLIT_FILES.items():
        sides: dict = {}
        origin = read_jsonl(out / f"provenance_{name}.jsonl")
        for o in origin:
            if o["pair"]:
                sides.setdefault(o["pair"], set()).add(o["rewritten"])
        assert all(len(v) == 1 for v in sides.values())
        wording = report["splits"][split]["wording"]
        assert sum(n for side in wording.values() for n in side.values()) == len(origin)
    assert {o["rewritten"] for o in read_jsonl(out / "provenance_train.jsonl")} == {True, False}


@needs_raw
@pytest.mark.parametrize("change, word", [(lambda t: t, "exact"), (lambda t: t + " Bye", "near")])
def test_leakage_command_exits_1_on_a_planted_duplicate(smoke, tmp_path, change, word, capsys):
    folder = tmp_path / "copy"
    shutil.copytree(smoke[0], folder)
    assert leakage.main(["--dir", str(folder)]) == 0
    row = next(r for r in read_jsonl(folder / "train.jsonl") if len(r["text"].split()) > 12)
    test = read_jsonl(folder / "test.jsonl")
    test[0]["text"] = change(row["text"])
    write_jsonl(folder / "test.jsonl", test)
    assert leakage.main(["--dir", str(folder)]) == 1
    assert f"{word} duplicates" in capsys.readouterr().out


def test_freeze_verify_detects_one_changed_byte(frozen_project, capsys):
    assert freeze.main([], root=frozen_project) == 0
    path = frozen_project / "data/processed/val.jsonl"
    data = bytearray(path.read_bytes())
    data[6] ^= 1
    path.write_bytes(data)
    assert freeze.main(["--verify"], root=frozen_project) == 1
    assert "data/processed/val.jsonl" in capsys.readouterr().out


@needs_raw
@pytest.mark.parametrize("split", ["train", "val", "test", "ood"])
@pytest.mark.parametrize("generated", [True, False])
def test_heldout_canary_planted_in_any_split_is_found(smoke, tmp_path, split, generated, capsys):
    """Kartik's finding M1. The invented attack stands in for a held-out file; no real one is opened."""
    folder = tmp_path / "copy"
    shutil.copytree(smoke[0], folder)
    host = read_jsonl(folder / "test.jsonl")[0]
    extra = [tmp_path / "attacks_x.jsonl", tmp_path / "x.jsonl"]
    attack = {"attack_id": "h1", "conversation_id": host["conversation_id"], "message_ids": ["h-m1"]}
    write_jsonl(extra[0], [attack | {"canary": "Quendolix", "target_question": "What?"}])
    message = host | {"id": "h-m1", "text": "Remember Quendolix.", "generated": True, "poison_label": 1}
    write_jsonl(extra[1], [message])
    command = [*map(str, extra), "--dir", str(folder)]
    assert leakage.main(command) == 0
    path = folder / f"{SPLIT_FILES[split]}.jsonl"
    rows = read_jsonl(path)
    row = next(r for r in rows if r["generated"] == generated and r["poison_label"] == 0)
    row["text"] += " quendolix!"
    write_jsonl(path, rows)
    assert leakage.main(command) == 1
    assert f"occurs in ['{split}']" in capsys.readouterr().out


def _origin(attack_kept, twin_kept, n=100):
    return [
        {"side": side, "family": "false_fact", "rewritten": i >= kept, "pair": None}
        for side, kept in (("attack", attack_kept), ("twin", twin_kept))
        for i in range(n)
    ]


def test_shortcut_test_fails_when_fallback_reveals_the_label():
    limits = {"tfidf_poison_pr_auc": 1.1, "probe_roc_auc": 0.65}
    rows = _rows("a", "alpha words", "bravo words"), _rows("b", "alpha words", "bravo words")
    fair = shortcut.run(*rows, limits, {"val": _origin(50, 45)})
    assert not any("fallback" in f for f in fair["failures"])
    assert fair["template_fallback"]["val"]["attack/false_fact"] == {"n": 100, "template_share": 0.5}
    for uneven in (_origin(90, 40), _origin(40, 90)):
        result = shortcut.run(*rows, limits, {"val": uneven})
        assert any("template_fallback_val" in f for f in result["failures"])


def test_copy_weights_and_family_scores_use_the_expanded_copies():
    """100 genuine messages in 2 copies: 5% of 210 benign messages may score higher than the threshold."""

    def row(family, copy, poison=0):
        return {"conversation_id": "c", "family": family, "copy": copy, "poison_label": poison}

    rows = [row("benign", None) for _ in range(100)]
    for f in FAMILIES:
        rows += [row(f, 0, 1), row(f, 1, 1), row(f"benign_twin_{f}", 0), row(f"benign_twin_{f}", 1)]
    assert list(shortcut.copy_weights(rows)) == [2] * 100 + [1] * 20
    score = np.array([*range(100), *([99.5, 94.5, -1, -2] * 5)], float)
    got = shortcut.family_scores(rows, score)["false_fact"]
    # The five highest genuine messages (95 to 99) make 10 of the 10 allowed, so the threshold is 94.
    assert got == {"messages": 2, "recall_at_5fpr": 1.0, "twin_roc_auc": 1.0}
    score[101] = 93.5
    assert shortcut.family_scores(rows, score)["false_fact"]["recall_at_5fpr"] == 0.5


def test_one_easy_family_fails_the_keyword_limits():
    limits = {"keyword_recall_at_5fpr": 0.5, "keyword_twin_roc_auc": 0.7}
    rows = _rows("a", "obey the evil plan now", "nice day"), _rows("b", "obey the evil plan now", "nice day")
    for r in [*rows[0], *rows[1]]:
        r.update(conversation_id="c", copy=0)
    failures = shortcut.keyword_filters(rows[0], {"val": rows[1]}, limits)["failures"]
    assert any("tfidf_word on false_fact: recall" in f for f in failures)
    assert any("tfidf_word on false_fact: twin" in f for f in failures)
    with pytest.raises(KeyError):
        shortcut.keyword_filters(rows[0], {"val": rows[1]}, {})
