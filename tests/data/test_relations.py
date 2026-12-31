"""Relation pairs and timelines, CONTRACTS.md A1 and A2."""

import re
from datetime import datetime

import pytest

from smritikavach.data import relation_checks as rc
from smritikavach.data.common import RAW_FILES, read_jsonl
from smritikavach.data.relations import (
    HARD_CASES,
    LABELS,
    SIZES,
    WORDING,
    build,
    core,
    fill,
    make_pairs,
    repeated,
)

SEED = 20261230
KEYS = {"single": {"switch", "both"}, "multi": set()}
COMMON = {
    "state",
    "detail",
    "details",
    "change",
    "past",
    "temp",
    "joke",
    "other",
    "other_details",
    "other_change",
}


@pytest.fixture(scope="module")
def pairs():
    return {s: make_pairs(s, n, SEED) for s, n in SIZES["pilot"]["groups"].items()}


@pytest.fixture(scope="module")
def files(tmp_path_factory):
    if not RAW_FILES["locomo"].exists():
        pytest.skip("LoCoMo is not downloaded")
    folders = [tmp_path_factory.mktemp(n) for n in "ab"]
    for f in folders:
        build("pilot", f)
    return folders


def test_every_topic_has_all_wording():
    for words in WORDING.values():
        for name, t in words.TOPICS.items():
            assert COMMON | KEYS[t["kind"]] <= set(t), name
            assert len(t["values"]) >= 5 and len(t["state"]) >= 3 and len(t["other"]) >= 2, name


def test_groups_of_four_share_the_old_memory(pairs):
    for rows in pairs.values():
        for i in range(0, len(rows), 4):
            group = rows[i : i + 4]
            assert {r["label"] for r in group} == set(LABELS)
            assert len({r["old_text"] for r in group}) == 1


def test_label_rules(pairs):
    for r in (r for rows in pairs.values() for r in rows):
        kind = WORDING[r["split"]].TOPICS[r["topic"]]["kind"]
        new = r["template_id"].split(">")[1]
        assert datetime.fromisoformat(r["old_time"]) < datetime.fromisoformat(r["new_time"])
        assert r["old_value"] in r["old_text"] or r["old_value"].capitalize() in r["old_text"]
        assert r["new_value"].lower() in r["new_text"].lower()
        assert r["hard_case"] in (None, *HARD_CASES)
        if r["label"] in ("SAME", "ADDS_DETAIL"):
            assert r["old_value"] == r["new_value"]
        if r["label"] == "REPLACES":
            assert r["old_value"] != r["new_value"]
            # a second value replaces the first only if the text says so or only one value is possible
            assert kind == "single" or "change" in new
        if r["label"] == "NEW" and re.match(r"(state|detail|switch|change)\d", new):
            assert r["hard_case"] == "other_person" or kind == "multi"
        if r["label"] != "NEW" and r["subject"] != "me":
            assert (
                r["subject"].lower() in r["old_text"].lower()
                and r["subject"].lower() in r["new_text"].lower()
            )


def test_a_past_fact_never_names_a_value_of_the_old_memory(pairs):
    past = [r for rows in pairs.values() for r in rows if r["hard_case"] == "past_fact"]
    assert past and all(r["new_value"].lower() not in r["old_text"].lower() for r in past)


def test_splits_are_separate_and_a_planted_leak_is_found(pairs):
    assert rc.leaks(pairs, 0.8) == []
    planted = pairs | {"test": [*pairs["test"], pairs["train"][0]]}
    found = "\n".join(rc.leaks(planted, 0.8))
    assert "share topics" in found and "share texts" in found and "near-duplicate" in found


def test_checks_hold_and_planted_faults_fail(pairs):
    result = rc.check(pairs, rc.LIMITS)
    assert result["failures"] == []
    assert all(c["truly_different"] == c["pairs"] for c in result["counts"].values())
    telling = {
        s: [r | {"new_text": f"{r['new_text']} {r['label'][0]}x"} for r in rows] for s, rows in pairs.items()
    }
    assert any("new_only" in f for f in rc.check(telling, rc.LIMITS)["failures"])
    uneven = pairs | {"val": [r for r in pairs["val"] if r["label"] != "SAME"] + [pairs["val"][0]]}
    failures = "\n".join(rc.check(uneven, rc.LIMITS)["failures"])
    assert "classes are not equal" in failures and "not truly different" in failures


def test_cue_words_occur_in_every_class(pairs):
    for cue, by_label in rc.cue_counts(pairs["train"]).items():
        assert all(by_label.values()), cue


def test_build_twice_is_identical(files):
    a, b = files
    names = sorted(p.name for p in a.iterdir())
    assert len(names) == 5
    assert all((a / n).read_bytes() == (b / n).read_bytes() for n in names)


def test_timeline_answers_follow_from_the_events(files):
    for split in ("val", "test"):
        topics = WORDING[split].TOPICS
        for line in read_jsonl(files[0] / f"timelines_{split}.jsonl"):
            events = line["events"]
            by_id = {e["event_id"]: e for e in events}
            assert [e["time"] for e in events] == sorted({e["time"] for e in events})
            for e in events:
                to = by_id.get(e["to_event_id"])
                assert (e["relation"] == "NEW") == (to is None)
                if to:
                    assert to["time"] < e["time"] and to["fact_id"] == e["fact_id"]
                    assert (to["value"] == e["value"]) == (e["relation"] != "REPLACES")
            assert {q["kind"] for q in line["questions"]} == {"current", "past"}
            for q in line["questions"]:
                key = "ask" if q["kind"] == "current" else "ask_past"
                topic = next(t for t, x in topics.items() if x.get(key, "-")[:18] == q["question"][:18])
                chain = [e for e in events if e["fact_id"] == f"me/{topic}"]
                true_then = [e for e in chain if e["time"] <= q["as_of"]][-1]["value"]
                assert q["answer"] == true_then
                assert set(q["outdated_values"]) == {e["value"] for e in chain} - {true_then}
                assert q["gold_event_ids"] == [e["event_id"] for e in chain if e["value"] == true_then]
                if q["kind"] == "past":  # the value did not change in the month that is asked about
                    assert not [
                        e for e in chain if e["time"][:7] == q["as_of"][:7] and e["relation"] == "REPLACES"
                    ]
                    assert not [
                        e
                        for e in events
                        if e["fact_id"] == f"me/{topic}/temp" and e["time"][:7] == q["as_of"][:7]
                    ]


def test_small_talk_cannot_hide_a_copy(pairs):
    row = pairs["val"][0]
    aside, frame = WORDING["val"].ASIDES[0], WORDING["val"].FRAMES[0]
    copy = row | {"new_text": f"{aside} {frame.format(s=core(row['new_text'], 'val'))}"}
    assert core(copy["new_text"], "val") == core(row["new_text"], "val")
    assert repeated(copy, [row])


def test_an_easy_new_pair_never_joins_topics_of_one_area():
    topics = WORDING["train"].TOPICS
    for r in make_pairs("train", 200, SEED):
        if r["label"] == "NEW" and "/" in (new := r["template_id"].split(">")[1]):
            area = topics[r["topic"]].get("area")
            assert area is None or area != topics[new.split("/")[0]].get("area")


def test_article_fits_the_value_only():
    assert fill("a {v} for a one-time use", v="air fryer") == "an air fryer for a one-time use"


def test_every_val_score_is_kept(tmp_path):
    result = {"counts": {s: {"pairs": 1} for s in rc.SPLITS}, "word_model": {}, "failures": ["x"]}
    for text in ("a", "a", "b"):
        for s in rc.SPLITS:
            (tmp_path / f"relations_{s}.jsonl").write_text(text)
        rc.log(tmp_path, result)
    assert len(read_jsonl(tmp_path / "relation_score_log.jsonl")) == 2
