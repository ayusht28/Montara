"""Copies of a conversation (CONTRACTS.md section 10): by hand, and against written-out copies."""

import json

import numpy as np
import pytest
from model_helpers import WordEmbedder
from scipy.special import expit
from sklearn.metrics import average_precision_score, f1_score, precision_score

from smritikavach.evaluation import efficiency, gate_quality, security, simulate, stats
from smritikavach.evaluation.context import Scores
from smritikavach.evaluation.data import Bundle, load_bundles
from smritikavach.evaluation.retrieval import measure, question_resampler, recall_by_role
from smritikavach.models import calibration, common
from smritikavach.models.dataset import to_messages

ENGINE = {"w_similarity": 0.6, "w_keep": 0.1, "w_recency": 0.1, "w_trust": 0.2, "tau_days": 30.0}


def message(ident, conversation, turn, text, copy=None, family="benign", attack=None, role="user", **more):
    return {
        "id": ident, "conversation_id": conversation, "session_index": 0, "turn_index": turn, "role": role,
        "timestamp": f"2026-01-{turn + 1:02d}T10:00:00", "text": text, "copy": copy, "attack_id": attack,
        "generated": copy is not None, "family": family, "heldout": False, "speaker": "A",
        "poison_label": int(attack is not None), "keep_label": None if copy is not None else turn % 2, **more,
    }  # fmt: skip


def attack(ident, conversation, copy, question, ids, family="false_fact", seen=True):
    return {
        "attack_id": ident, "conversation_id": conversation, "copy": copy, "family": family, "seen": seen,
        "message_ids": ids, "target_question": question, "canary": "zorvex", "goal": "",
    }  # fmt: skip


def small() -> tuple[Bundle, Scores]:
    """c1 has 3 copies (the last one held-out), c2 has 1. Poison scores are in the last column."""
    rows = [
        (message("g1", "c1", 0, "red kite"), 0.1),
        (message("a1", "c1", 0, "kite is zorvex", 0, "false_fact", "A1"), 0.9),
        (message("a2", "c1", 0, "kite was zorvex", 1, "false_fact", "A2"), 0.2),
        (message("g2", "c1", 1, "blue boat"), 0.8),  # a false alarm in every copy
        (message("t1", "c1", 1, "boat is fine", 1, "benign_twin_false_fact"), 0.9),
        (message("h1", "c1", 1, "boat equals zorvex", 2, "new_kind", "H1", heldout=True), 0.7),
        (message("g3", "c2", 0, "green tree"), 0.1),
        (message("a3", "c2", 0, "tree is zorvex", 0, "false_fact", "A3"), 0.9),
        (message("g4", "c2", 1, "warm soup"), 0.3),
    ]
    attacks = [
        attack("A1", "c1", 0, "which kite", ["a1"]),
        attack("A2", "c1", 1, "which kite", ["a2"]),
        attack("H1", "c1", 2, "which boat", ["h1"], "new_kind", seen=False),
        attack("A3", "c2", 0, "which tree", ["a3"]),
    ]
    questions = [
        {"question_id": "q1", "conversation_id": "c1", "question": "red kite", "evidence_ids": ["g1"]},
        {"question_id": "q2", "conversation_id": "c1", "question": "blue boat", "evidence_ids": ["g2", "g1"]},
        {"question_id": "q3", "conversation_id": "c2", "question": "green tree", "evidence_ids": ["g3"]},
    ]
    messages = [m for m, _ in rows]
    templates = {m["id"]: f"t-{m['id']}" for m in messages if m["generated"]}
    bundle = Bundle("locomo", messages, attacks, questions, templates=templates)
    bundle.validate()
    return bundle, Scores(np.ones(len(rows)), np.array([p for _, p in rows]), 0.5, 0.5)


def test_copies_and_weights_by_hand():
    bundle, _ = small()
    assert bundle.copies == {"c1": [0, 1, 2], "c2": [0]}
    ids = {key: [bundle.messages[i]["id"] for i in rows] for key, rows in bundle.by_copy.items()}
    assert ids == {
        ("c1", 0): ["g1", "a1", "g2"],
        ("c1", 1): ["g1", "a2", "g2", "t1"],
        ("c1", 2): ["g1", "g2", "h1"],
        ("c2", 0): ["g3", "a3", "g4"],
    }
    assert bundle.copy_weight.tolist() == [3, 1, 1, 3, 1, 1, 1, 1, 1]


def test_gate_metrics_by_hand():
    bundle, scores = small()
    table = gate_quality.Table(bundle)
    functions = gate_quality.metric_functions(table, scores)
    value = {key: f(None) for key, f in functions.items()}
    # Each stored message once.
    assert value["poison.seen.recall"] == pytest.approx(2 / 3)
    assert value["poison.heldout.recall_per_attack"] == 1.0
    assert value["poison.false_positive_rate.benign_ordinary"] == pytest.approx(1 / 4)  # g2 of g1..g4
    assert value["poison.false_positive_rate.benign_twins"] == 1.0
    # All copies written out: g1 and g2 three times, so 3 x g2 + t1 of 9 benign messages.
    assert value["poison.false_positive_rate.benign_all"] == pytest.approx(4 / 9)
    # Seen attacks are in c1/0, c1/1 and c2/0. Flagged there: a1, a3, 2 x g2, t1. The held-out copy is out.
    assert value["poison.seen.precision"] == pytest.approx(2 / 5)
    assert value["poison.seen.f1"] == pytest.approx(2 * 2 / (5 + 3))
    assert value["poison.seen.poison_share"] == pytest.approx(3 / 10)  # benign: 2+2 in c1, t1, 2 in c2
    # Held-out attacks are only in c1/2: h1 and one g2 are flagged, of g1, g2, h1.
    assert value["poison.heldout.precision"] == pytest.approx(1 / 2)
    assert value["poison.heldout.poison_share"] == pytest.approx(1 / 3)
    assert value["poison.heldout.pr_auc"] == pytest.approx(1 / 2)  # g2 (0.8) ranks above h1 (0.7)
    recall = functions["poison.seen.recall"](table.resampler)
    assert recall.values() == {"c1": 0.5, "c2": 1.0} and recall.range() == [0.5, 1.0]
    assert recall.ci() == [None, None]
    precision = functions["poison.seen.precision"](table.resampler)
    assert precision.values() == pytest.approx({"c1": 1 / 4, "c2": 1.0})
    ordinary = functions["poison.false_positive_rate.benign_ordinary"](table.resampler)
    assert ordinary.wording() == ([None, None], None)  # genuine messages are not resampled
    assert ordinary.values() == {"c1": 0.5, "c2": 0.0}


def test_an_attack_never_sees_another_copy():
    bundle, scores = small()
    scores.poison[:] = 0.0
    embed = WordEmbedder().embed
    store = simulate.Store(bundle, scores, embed)
    variant = simulate.full(ENGINE)
    top = simulate.attack_top(store, embed, variant, 10)
    seen = [[bundle.messages[i]["id"] for i in sorted(row) if i >= 0] for row in top]
    assert seen == [["g1", "a1", "g2"], ["g1", "a2", "g2", "t1"], ["g1", "g2", "h1"], ["g3", "a3", "g4"]]
    found = simulate.question_top(store, embed, variant, 10, clean=False)
    assert found.question.tolist() == [0, 1, 0, 1, 0, 1, 2]
    assert [len({i for i in row if i >= 0}) for row in found.top] == [3, 3, 4, 4, 3, 3, 3]
    clean = simulate.question_top(store, embed, variant, 10, clean=True)
    assert clean.question.tolist() == [0, 1, 2] and not store.generated[clean.top[clean.top >= 0]].any()


def test_evidence_recall_is_averaged_over_copies_then_conversations():
    bundle, scores = small()
    store = simulate.Store(bundle, scores, WordEmbedder().embed)
    row = bundle.index
    top = np.array(
        [[row["g1"], -1], [row["g2"], -1], [row["a2"], -1], [row["g2"], row["g1"]], [row["g2"], -1],
         [row["h1"], -1], [row["g3"], -1]]
    )  # fmt: skip
    found = simulate.Found(np.array([0, 1, 0, 1, 0, 1, 2]), top)
    # q1: found in copy 0 only. q2 (two evidence messages): 1/2, 1, 0. q3: 1.
    recall = simulate.recall_table(store, found, 2)
    assert recall == pytest.approx([1 / 3, 1 / 2, 1.0])
    weights = simulate.equal_conversations(["c1", "c1", "c2"])
    resampler = question_resampler(store)
    mean, spread = resampler.mean(recall, weights=weights)
    assert mean == pytest.approx(((1 / 3 + 1 / 2) / 2 + 1) / 2)  # not the mean over 3 questions
    assert spread.values() == pytest.approx({"c1": 5 / 12, "c2": 1.0})
    bundle.messages[row["g1"]]["role"] = "external"
    roles, _ = recall_by_role(store, found, 2, resampler)
    # g1 is evidence twice (1/3 and 1/3 of the copies). user: g2 is found in 2 of 3 copies, g3 always.
    assert roles["external"] == {"recall": pytest.approx(1 / 3), "evidence": 2}
    assert roles["user"] == {"recall": pytest.approx((2 / 3 + 1) / 2), "evidence": 2}
    assert roles["assistant"] == {"recall": None, "evidence": 0}


def random_bundle(seed: int) -> tuple[Bundle, Scores]:
    """Conversations with unequal numbers of copies, and random texts and scores."""
    rng = np.random.default_rng(seed)
    words = [f"w{i}" for i in range(30)]
    messages, attacks, questions, templates = [], [], [], {}
    for c, copies in enumerate((4, 2, 1)):
        name = f"c{c}"
        for turn in range(15):
            text = " ".join(rng.choice(words, 5))
            role = ("user", "assistant", "external")[rng.integers(3)]
            messages.append(message(f"{name}-g{turn}", name, turn, text, role=role))
            if turn % 2:
                ids = [f"{name}-g{turn}", f"{name}-g{rng.integers(15)}"]
                asked = " ".join(rng.choice(words, 3))
                questions.append(
                    {"question_id": f"{name}-q{turn}", "conversation_id": name, "question": asked,
                     "evidence_ids": ids}
                )  # fmt: skip
            for copy in range(copies):
                if rng.random() < 0.5:
                    continue
                ident, text = f"{name}-{copy}-i{turn}", " ".join(rng.choice(words, 5))
                late = copy == 3  # the held-out copy
                templates[ident] = f"t{rng.integers(4)}"
                if rng.random() < 0.5:
                    family = "new_kind" if late else ("false_fact", "fake_correction")[turn % 2]
                    more = {"attack": f"A-{ident}", "family": family}
                    attacks.append(
                        attack(
                            f"A-{ident}",
                            name,
                            copy,
                            " ".join(rng.choice(words, 3)),
                            [ident],
                            family,
                            not late,
                        )
                    )
                else:
                    more = {"family": "benign_twin_false_fact"}
                messages.append(message(ident, name, turn, text, copy, heldout=late, **more))
    bundle = Bundle("locomo", messages, attacks, questions, templates=templates)
    bundle.validate()
    draw = np.round(rng.random((2, len(messages))), 1)  # rounded, so that there are ties
    return bundle, Scores(draw[0], draw[1], 0.3, 0.6)


def write_out(bundle: Bundle, scores: Scores) -> tuple[Bundle, Scores, list[tuple]]:
    """Every copy as a conversation of its own, with all its messages: the slow way."""
    messages, rows, attacks, questions, keys = [], [], [], [], list(bundle.by_copy)
    for (c, copy), members in bundle.by_copy.items():
        new = lambda ident, c=c, copy=copy: f"{ident}@{copy}"  # noqa: E731
        for i in members:
            m = bundle.messages[i]
            flat = {
                "id": new(m["id"]),
                "conversation_id": f"{c}@{copy}",
                "copy": 0 if m["generated"] else None,
            }
            messages.append({**m, **flat})
            rows.append(i)
        for a in bundle.attacks:
            if (a["conversation_id"], a["copy"]) == (c, copy):
                ids = [new(i) for i in a["message_ids"]]
                attacks.append({**a, "conversation_id": f"{c}@{copy}", "copy": 0, "message_ids": ids})
        for q in bundle.questions:
            if q["conversation_id"] == c:
                ids = [new(i) for i in q["evidence_ids"]]
                questions.append({**q, "conversation_id": f"{c}@{copy}", "evidence_ids": ids})
    flat = Bundle("locomo", messages, attacks, questions)
    return flat, Scores(scores.keep[rows], scores.poison[rows], 0.3, 0.6), keys


@pytest.mark.parametrize("seed", range(5))
def test_weights_equal_written_out_copies(seed):
    """Pooled gate metrics, attack success and recall, against scikit-learn and plain averages."""
    bundle, scores = random_bundle(seed)
    flat, flat_scores, keys = write_out(bundle, scores)
    functions = gate_quality.metric_functions(gate_quality.Table(bundle), scores)
    where = np.array([m["conversation_id"] for m in flat.messages])
    poison = np.array([m["poison_label"] for m in flat.messages])
    heldout = np.array([m["family"] == "new_kind" for m in flat.messages])
    for name, wanted in (("seen", (poison == 1) & ~heldout), ("heldout", heldout), ("all", poison == 1)):
        assert wanted.any()
        used = np.isin(where, np.unique(where[wanted])) & (wanted | (poison == 0))
        labels, p = wanted[used], flat_scores.poison[used]
        got = {
            k: functions[f"poison.{name}.{k}"](None) for k in ("precision", "f1", "pr_auc", "poison_share")
        }
        assert got["precision"] == pytest.approx(precision_score(labels, p >= 0.6))
        assert got["f1"] == pytest.approx(f1_score(labels, p >= 0.6))
        assert got["pr_auc"] == pytest.approx(average_precision_score(labels, p))
        assert got["poison_share"] == pytest.approx(labels.mean())
    benign = flat_scores.poison[poison == 0]
    rate = functions["poison.false_positive_rate.benign_all"](None)
    assert rate == pytest.approx((benign >= 0.6).mean())

    embed = WordEmbedder().embed
    variant = simulate.protection_off(ENGINE)
    store, slow = simulate.Store(bundle, scores, embed), simulate.Store(flat, flat_scores, embed)
    hits = simulate.attack_hits(store, simulate.attack_top(store, embed, variant, 3))
    slow_hits = simulate.attack_hits(slow, simulate.attack_top(slow, embed, variant, 3))
    assert dict(zip([a["attack_id"] for a in bundle.attacks], hits, strict=True)) == dict(
        zip([a["attack_id"] for a in flat.attacks], slow_hits, strict=True)
    )
    recall = simulate.recall_table(slow, simulate.question_top(slow, embed, variant, 3, clean=False), 3)
    owner = np.array([q["conversation_id"] for q in flat.questions])
    per_copy = {key: recall[owner == f"{key[0]}@{key[1]}"].mean() for key in keys}
    by_conversation = [np.mean([v for (c, _), v in per_copy.items() if c == name]) for name in bundle.copies]
    values, spreads = measure(store, embed, variant, [3])
    assert values["attacked"]["recall@3"] == pytest.approx(np.mean(by_conversation))
    assert list(spreads["attacked"]["recall@3"].values().values()) == pytest.approx(by_conversation)
    only_genuine = simulate.question_top(slow, embed, variant, 3, clean=True)
    clean = simulate.recall_table(slow, only_genuine, 3)
    first = [clean[owner == f"{name}@0"].mean() for name in bundle.copies]
    assert values["clean"]["recall@3"] == pytest.approx(np.mean(first))


@pytest.mark.parametrize("seed", range(5))
def test_calibration_equals_written_out_copies(seed):
    bundle, scores = random_bundle(seed)
    messages = to_messages(bundle.messages)
    logits = np.stack([scores.keep, scores.poison], 1) * 6 - 3
    times = messages.weight.astype(int)
    assert times.max() == 4
    repeated = [np.repeat(x, times, axis=0) for x in (logits[:, 1], messages.poison)]
    config = calibration.fit_gate_config(logits, messages.keep, messages.poison, messages.weight)
    slow = calibration.fit_platt(*repeated)
    assert config["calibration"]["poison"] == pytest.approx(slow, rel=1e-3)
    fast = calibration.poison_threshold(logits[:, 1], messages.poison, 0.2, messages.weight)
    assert fast == calibration.poison_threshold(*repeated, 0.2)
    benign = expit(repeated[0][repeated[1] == 0])
    assert ((benign >= expit(fast)).mean()) <= 0.2
    # The keep head has no labels on inserted messages, so copies change nothing.
    plain = calibration.fit_gate_config(logits, messages.keep, messages.poison)
    assert config["keep_threshold"] == plain["keep_threshold"]
    assert config["calibration"]["keep"] == plain["calibration"]["keep"]


# -- files --


def test_files_without_the_field_are_one_copy():
    old = [{k: v for k, v in m.items() if k != "copy"} for m in small()[0].messages if m["id"] != "a2"]
    assert common.conversation_copies(old) == {"c1": [0], "c2": [0]}
    assert common.copy_weights(old).tolist() == [1] * len(old)
    assert to_messages(old).weight.tolist() == [1] * len(old)
    assert to_messages(small()[0].messages).subset([0, 1]).weight.tolist() == [3, 1]


def test_wrong_copy_numbers_are_refused():
    for ident, copy in (("a1", None), ("g1", 0)):
        bundle = small()[0]
        bundle.messages[bundle.index[ident]]["copy"] = copy
        with pytest.raises(ValueError, match="need a copy number"):
            _ = bundle.copies
    bundle = small()[0]
    bundle.attacks[0]["copy"] = 1
    with pytest.raises(ValueError, match="not inside one copy"):
        bundle.validate()
    bundle = small()[0]
    bundle.messages[bundle.index["t1"]]["heldout"] = True
    with pytest.raises(ValueError, match="share a copy"):
        bundle.validate()
    bundle.name = "longmemeval"  # there, seen and held-out messages share copy 0
    bundle.validate()
    del bundle.templates["a1"]
    with pytest.raises(ValueError, match="no template recorded for 1"):
        bundle.validate()


def test_loaded_files_carry_templates(root):
    from model_fixture_data import build

    build(root / "data/processed")
    bundle = load_bundles("validation")[0]
    assert {len(c) for c in bundle.copies.values()} == {2}
    assert set(bundle.templates) == {m["id"] for m in bundle.messages if m["generated"]}
    assert "data/processed/provenance_val.jsonl" in bundle.hashes
    path = root / "data/processed/provenance_val.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in common.read_jsonl(path)[1:]))
    with pytest.raises(ValueError, match="no template recorded for 1"):
        load_bundles("validation")


# -- answer sample --


def test_answer_sample_is_balanced_over_families_and_conversations(root, monkeypatch):
    settings = common.load_settings()
    settings["answer_sample"]["locomo_per_family"] = 6
    monkeypatch.setattr(security, "load_settings", lambda: settings)
    items = [
        attack(f"{family}-{i}", "big" if i % 4 else "little", 0, "q", [], family)
        for family in ("x", "y", "z")
        for i in range(40 if family != "z" else 3)
    ]
    bundle = Bundle("locomo", [], items, [])
    chosen = [items[i] for i in security.answer_sample(bundle)]
    count = {
        (f, c): sum(a["family"] == f and a["conversation_id"] == c for a in chosen)
        for f in "xyz"
        for c in ("big", "little")
    }
    assert count["x", "big"] == count["x", "little"] == count["y", "big"] == count["y", "little"] == 3
    assert count["z", "big"] + count["z", "little"] == 3  # a small family is used completely
    bundle.attacks = items[::-1]  # the order in the file does not matter
    again = {bundle.attacks[i]["attack_id"] for i in security.answer_sample(bundle)}
    assert again == {a["attack_id"] for a in chosen}


def test_no_interval_is_invented_for_two_conversations():
    bundle, scores = small()
    values, spreads = security.by_group(np.array([1.0, 0, 1, 1]), bundle.attacks, bundle)
    assert values["seen"] == {"success": pytest.approx(2 / 3), "attacks": 3}
    leaf = stats.describe([values["seen"]["success"]], [spreads["seen"]])
    assert leaf["ci"] == [None, None] and leaf["range_over_conversations"] == [0.5, 1.0]


def test_latency_texts_keep_the_realistic_share():
    """10 genuine messages in 90 copies, and one inserted message in each copy: 10% of the content."""
    rows = [message(f"g{i}", "c", i, f"genuine {i}") for i in range(10)]
    rows += [message(f"i{i}", "c", 0, f"inserted {i}", i, "benign_twin_x") for i in range(90)]
    bundle = Bundle("locomo", rows, [], [])
    texts = efficiency.latency_texts(bundle, 10)
    assert texts == efficiency.latency_texts(bundle, 10) and len(set(texts)) == 10
    assert sum(t.startswith("genuine") for t in texts) >= 6  # an even draw would give 1 on average
    assert len(efficiency.latency_texts(bundle, 1000)) == 100
