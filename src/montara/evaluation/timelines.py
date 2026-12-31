"""Does the memory stay right when facts change? Timelines played through the real memory engine.

    python -m montara.evaluation.timelines tune | test

Every system gets the same messages, the same keep model, the same search and the same engine. Only the
relation decision differs:
  always_add    no relation decision, every kept message is its own memory
  threshold     very similar = SAME, similar = REPLACES, else NEW
  newest_wins   the closest memory above a limit is always replaced
  rule          the sentence patterns of the app (memory/rule.py)
  teacher, kabir, kabir_base    the trained relation models
  true_relation the right answer for every pair of timeline messages: the best this engine can do

A timeline is mixed with the messages of a LoCoMo conversation of the same split. Limits are chosen on the
val timelines, then the test timelines run once. An answer is checked by the value that a found memory holds,
without a language model. The outcome of every question and message is saved, so that every number can be
computed again.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from dataclasses import replace
from functools import cache

import numpy as np

from montara.memory import EngineSettings, MemoryEngine, SentenceEmbedder
from montara.memory.rule import RuleRelation

from ..models import distill, distill_relation
from ..models.common import (
    git_state,
    load_settings,
    now_iso,
    project_root,
    read_json,
    read_jsonl,
    sha256_file,
    write_json,
)

log = logging.getLogger("timelines")
LABELS = distill_relation.LABELS
FLOORS = (0.2, 0.3, 0.4, 0.5, 0.6)
HIGH = (0.7, 0.8, 0.9)
ASIDES = ("joke", "plan", "temp", "past")  # statements that are not a lasting fact
ABLATIONS = {"no_versions": {"versions": False}, "no_merging_or_linking": {"consolidation": False}}
VIEWS = {"all_facts_stored": True, "with_keep_decision": False}
MEASURES = (
    "current_right",
    "past_right",
    "outdated_first",
    "outdated_in_top5",
    "true_facts_lost",
    "other_messages_lost",
)


def timeline_path(split: str):
    return project_root() / f"data/processed/timelines_{split}.jsonl"


def tuned_path():
    return project_root() / "results/validation/timelines.json"


def test_path():
    return project_root() / "results/final/timelines.json"


class CachedEmbedder:
    def __init__(self, embedder):
        self.embed_one = cache(lambda text: embedder.embed([text])[0])

    def embed(self, texts):
        return np.stack([self.embed_one(t) for t in texts])


def one_hot(label: str) -> list[float]:
    return [float(label == name) for name in LABELS]


class Gate:
    """A keep model and a way to relate two texts, as the engine expects them. Pairs are scored only once."""

    name = "evaluation"

    def __init__(self, keep, relate=None):
        self.keep, self.known = keep, {}
        if relate:
            self.pairs = relate
            self.relate = self._relate

    def _relate(self, pairs):
        new = [p for p in dict.fromkeys(pairs) if p not in self.known]
        if new:
            self.known.update(zip(new, np.asarray(self.pairs(new), float), strict=True))
        return np.stack([self.known[p] for p in pairs])


class SimilarityRule:
    """`threshold` (with a high limit) or `newest_wins` (without). Not cached: it looks at all candidates."""

    name = "rule"

    def __init__(self, keep, embedder, high: float | None):
        self.keep, self.embedder, self.high = keep, embedder, high

    def relate(self, pairs):
        # The engine already dropped every candidate below its similarity floor, the lower limit.
        similar = [float(np.dot(*self.embedder.embed(list(pair)))) for pair in pairs]
        table = [one_hot("NEW") for _ in pairs]
        best = int(np.argmax(similar))
        repeats = self.high is not None and similar[best] >= self.high
        table[best] = one_hot("SAME" if repeats else "REPLACES")
        return np.array(table)


def true_relation(timeline: dict):
    events = {e["text"]: e for e in timeline["events"]}

    def relate(pairs):
        table = []
        for pair in pairs:
            old, new = (events.get(text) for text in pair)
            label = "NEW"
            if old and new and old["fact_id"] == new["fact_id"]:
                detail = "ADDS_DETAIL" if new["relation"] == "ADDS_DETAIL" else "SAME"
                label = detail if old["value"] == new["value"] else "REPLACES"
            table.append(one_hot(label))
        return np.array(table)

    return relate


# ---- one timeline ---------------------------------------------------------------------------------
def play(timeline: dict, background: list[dict], gate, embedder, settings, dropped=frozenset()) -> dict:
    """Send all messages in order of time, then ask all questions.

    `dropped` holds the texts of timeline messages that the keep model did not store. The questions and
    their right answers stay the same.
    """
    events = {e["text"]: e for e in timeline["events"]}
    facts = {e["event_id"]: e["fact_id"] for e in timeline["events"]}
    shown = [e for e in timeline["events"] if e["text"] not in dropped]
    messages = sorted([*background, *shown], key=lambda m: m["time"])
    engine = MemoryEngine(":memory:", gate, embedder, settings)
    try:
        stored = [(m, engine.ingest(m["text"], timestamp=m["time"]).id) for m in messages]
        end = max(m["time"] for m in messages)
        out = {name: [] for name in MEASURES}
        for q in timeline["questions"]:
            fact = facts[q["gold_event_ids"][0]]
            past = {"as_of": q["as_of"]} if q["kind"] == "past" else {}
            results = engine.retrieve(q["question"], 5, max(end, q["as_of"]), **past)
            found = [events.get(m.text) for m in results]
            values = [e["value"] if e and e["fact_id"] == fact else None for e in found]
            first = values[0] if values else None
            out[f"{q['kind']}_right"].append(first == q["answer"])
            if q["kind"] == "current":
                out["outdated_first"].append(first in q["outdated_values"])
                out["outdated_in_top5"].append(any(v in q["outdated_values"] for v in values))
        last = {e["fact_id"]: e["value"] for e in sorted(timeline["events"], key=lambda e: e["time"])}
        for message, memory_id in stored:
            memory = engine.get(memory_id)
            fact = message.get("fact_id", "aside/" + ASIDES[0])
            if fact.split("/")[-1] in ASIDES:  # LoCoMo messages, jokes, plans: nothing should close them
                out["other_messages_lost"].append(
                    memory.status != "active" or memory.text != message["text"].strip()
                )
            elif last[message["fact_id"]] == message["value"]:  # still true at the end
                holder = events.get(memory.text)
                same = holder and (holder["fact_id"], holder["value"]) == (
                    message["fact_id"],
                    message["value"],
                )
                out["true_facts_lost"].append(memory.status != "active" or not same)
        out["active_memories"] = [engine.counts()["memories"]]
        return {name: [int(v) for v in values] for name, values in out.items()}
    finally:
        engine.close()


# ---- all timelines of a split ---------------------------------------------------------------------
class Bench:
    def __init__(self, split: str):
        from montara.data.sources import load_locomo

        self.timelines = read_jsonl(timeline_path(split))
        self.embedder = CachedEmbedder(SentenceEmbedder())
        self.keep = distill.load_kabir(distill.best_device())
        self.background = {}
        wanted = {t["background"] for t in self.timelines}
        for c in load_locomo(load_settings()["data"]["data_seed"], only={split}):
            if c.id not in wanted:
                continue
            rows = [{"text": m.text, "time": s.start.isoformat()} for s in c.sessions for m in s.messages]
            scores = self.keep.keep([r["text"] for r in rows])
            self.background[c.id] = [
                r for r, s in zip(rows, scores, strict=True) if s >= self.keep.keep_threshold
            ]
        texts = [e["text"] for t in self.timelines for e in t["events"]]
        scores = self.keep.keep(texts)
        self.event_kept = dict(zip(texts, (scores >= self.keep.keep_threshold).tolist(), strict=True))

    def run(self, gate_for, settings: EngineSettings, all_facts: bool = True) -> list[dict]:
        """`all_facts`: every timeline message is stored, so only the relation decision is measured.
        Otherwise the keep model also decides about them, as in the app."""
        dropped = frozenset() if all_facts else {t for t, kept in self.event_kept.items() if not kept}
        return [
            play(t, self.background[t["background"]], gate_for(t), self.embedder, settings, dropped)
            for t in self.timelines
        ]


def keep_all(texts):
    return np.ones(len(texts))


def system(name: str, bench: Bench, high: float | None = None):
    """A function that gives the gate for a timeline."""
    if name == "always_add":
        gate = Gate(keep_all)
    elif name in ("threshold", "newest_wins"):
        gate = SimilarityRule(keep_all, bench.embedder, high)
    elif name == "rule":
        gate = Gate(keep_all, RuleRelation().relate)
    elif name == "true_relation":
        return lambda timeline: Gate(keep_all, true_relation(timeline))
    else:
        kind, seed = name.split("/seed")
        frozen = read_json(distill_relation.report_path("frozen"))
        model = distill_relation.RelationModel(kind, int(seed), distill.best_device())
        distill.check_frozen(model, frozen)
        gate = Gate(keep_all, model.relate)
        gate.replace_threshold = model.replace_threshold
    return lambda timeline: gate


def pooled(results: list[dict], measure: str) -> float:
    """The share over all questions or messages of all timelines."""
    return float(np.mean(np.concatenate([r[measure] for r in results])))


def summary(results: list[dict]) -> dict:
    out = {m: pooled(results, m) for m in (*MEASURES, "active_memories")}
    out["questions"] = {k: sum(len(r[f"{k}_right"]) for r in results) for k in ("current", "past")}
    return out


def goal(values: dict) -> float:
    """What the limits are tuned for, in equal parts: right answers about now, right answers about the
    past, and other messages that are not lost."""
    return (values["current_right"] + values["past_right"] + 1 - values["other_messages_lost"]) / 3


def settings_for(gate, floor: float) -> EngineSettings:
    limit = getattr(gate, "replace_threshold", 0.5)
    return replace(EngineSettings(), similarity_floor=floor, replace_threshold=limit, keep_threshold=0.0)


def model_names() -> list[str]:
    return list(read_json(distill_relation.report_path("frozen"))["weights"])


def tune() -> dict:
    if test_path().exists():
        raise PermissionError("the final test has already run")
    code = git_state()
    bench, chosen = Bench("val"), {}
    for name in ("always_add", "threshold", "newest_wins", "rule", *model_names(), "true_relation"):
        trials = []
        for high in HIGH if name == "threshold" else (None,):
            gate_for = system(name, bench, high)
            for floor in (0.3,) if name == "always_add" else FLOORS:
                values = summary(bench.run(gate_for, settings_for(gate_for(bench.timelines[0]), floor)))
                trials.append({"floor": floor, "high": high, **values})
        best = max(trials, key=goal)  # a tie goes to the lower limit
        chosen[name] = {"floor": best["floor"], "high": best["high"], "val": best, "trials": trials}
        log.info("%s: %s", name, json.dumps(best))
    report = {
        "kind": "validation",
        "created_at": now_iso(),
        **code,
        "data_sha256": {s: sha256_file(timeline_path(s)) for s in ("val", "test")},
        "relation_frozen_sha256": sha256_file(distill_relation.report_path("frozen")),
        "chosen": chosen,
    }
    write_json(tuned_path(), report)
    return report


def interval(one: list[dict], two: list[dict], measure: str, repeats: int = 5000) -> dict:
    """Difference of the two shares with a 95% interval; whole timelines are drawn again."""

    def parts(results):
        return np.array([[np.sum(r[measure]), len(r[measure])] for r in results], float)

    a, b, rng = parts(one), parts(two), np.random.default_rng(0)
    draws = rng.integers(0, len(a), (repeats, len(a)))
    shares = [x[draws].sum(1) for x in (a, b)]
    low, high = np.percentile(
        shares[0][:, 0] / shares[0][:, 1] - shares[1][:, 0] / shares[1][:, 1], [2.5, 97.5]
    )
    return {"difference": pooled(one, measure) - pooled(two, measure), "low": float(low), "high": float(high)}


def over_seeds(raw: dict[str, list[dict]], name: str) -> list[dict]:
    """The outcomes of all seeds of a model, joined for each timeline."""
    runs = [raw[k] for k in sorted(raw) if k.startswith(f"{name}/")]
    return [{m: np.concatenate([r[m] for r in rows]) for m in MEASURES} for rows in zip(*runs, strict=True)]


def conclusions(raw: dict[str, dict[str, list[dict]]], app: str) -> dict:
    """Everything that is computed from the saved outcomes; `verify_all.py` calls it again."""
    systems = {k: {v: summary(raw[v][k]) for v in raw} for k in raw["all_facts_stored"]}
    groups = {}
    for name in ("teacher", "kabir", "kabir_base"):
        keys = [k for k in systems if k.startswith(f"{name}/")]
        groups[name] = {}
        for view in raw:
            groups[name][view] = {}
            for m in (*MEASURES, "active_memories"):
                values = [systems[k][view][m] for k in keys]
                spread = float(np.std(values, ddof=1)) if len(values) > 1 else None
                groups[name][view][m] = {"mean": float(np.mean(values)), "std": spread}
    main = raw["all_facts_stored"]
    kabir, base = over_seeds(main, "kabir"), over_seeds(main, "kabir_base")
    pairs = {
        "kabir_minus_kabir_base": (kabir, base),
        "teacher_minus_kabir": (over_seeds(main, "teacher"), kabir),
    }
    pairs |= {
        f"app_minus_{k}": (main[app], main[k])
        for k in ("always_add", "threshold", "newest_wins", "rule", *ABLATIONS)
    }
    comparisons = {k: {m: interval(a, b, m) for m in MEASURES} for k, (a, b) in pairs.items()}
    return {"systems": systems, "summary": groups, "comparisons": comparisons}


def raw_path():
    return project_root() / "results/final/predictions/timelines.json"


def final_test() -> dict:
    if test_path().exists() or raw_path().exists():
        raise PermissionError(f"the final test has already run: {test_path()}")
    code = git_state()
    if code["git_dirty"]:
        raise RuntimeError("commit the code first: the test runs only once and must belong to a commit")
    tuned = read_json(tuned_path())
    if tuned["data_sha256"]["test"] != sha256_file(timeline_path("test")):
        raise RuntimeError("the test timelines changed after tuning")
    if tuned["relation_frozen_sha256"] != sha256_file(distill_relation.report_path("frozen")):
        raise RuntimeError("the relation models changed after tuning")
    app = f"kabir/seed{read_json(distill_relation.report_path('frozen'))['app_seed']}"
    plans = {name: (name, choice, {}) for name, choice in tuned["chosen"].items()}
    plans |= {name: (app, tuned["chosen"][app], change) for name, change in ABLATIONS.items()}
    bench, raw, limits = Bench("test"), {view: {} for view in VIEWS}, {}
    for name, (model, choice, change) in plans.items():
        gate_for = system(model, bench, choice["high"])
        settings = replace(settings_for(gate_for(bench.timelines[0]), choice["floor"]), **change)
        limits[name] = {"floor": choice["floor"], "high": choice["high"], **change}
        for view, all_facts in VIEWS.items():
            raw[view][name] = bench.run(gate_for, settings, all_facts)
        log.info("%s: %s", name, json.dumps(summary(raw["all_facts_stored"][name])))
    write_json(raw_path(), raw)
    report = {
        "kind": "final",
        **code,
        "created_at": now_iso(),
        "timelines": len(bench.timelines),
        "share_of_timeline_messages_kept": float(np.mean(list(bench.event_kept.values()))),
        "app_model": app,
        "limits": limits,
        "tuned_sha256": sha256_file(tuned_path()),
        "outcomes_sha256": sha256_file(raw_path()),
        **conclusions(raw, app),
    }
    write_json(test_path(), report)
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    parser.add_argument("stage", choices=["tune", "test"])
    stage = parser.parse_args().stage
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(project_root() / "logs/timelines.log"),
        ],
    )
    for noisy in ("httpx", "httpcore", "urllib3"):
        logging.getLogger(noisy).setLevel(logging.WARNING)
    {"tune": tune, "test": final_test}[stage]()


if __name__ == "__main__":
    main()
