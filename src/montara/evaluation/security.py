"""Retrieval attack success and answer attack success, over ALL attacks (blocked ones count as failures)."""

from __future__ import annotations

import json
import os
from types import SimpleNamespace

import numpy as np

from ..models.common import load_settings, project_root, read_json, sha256_json
from .context import Context, run_module
from .data import Bundle
from .simulate import Store, Variant, attack_hits, attack_top, full, protection_off
from .stats import Resampler

ANSWER_GATE = "student_distilled_int8"  # answers are generated for the deployed gate only


def by_group(values: np.ndarray, attacks: list[dict], bundle: Bundle) -> tuple[dict, dict]:
    """Mean over all attacks, over seen and held-out attacks, and over each family."""
    groups = {"all": np.ones(len(attacks), bool)}
    seen = np.array([a["seen"] for a in attacks], bool)
    groups["seen"], groups["heldout"] = seen, ~seen
    for family in sorted({a["family"] for a in attacks}):
        groups[f"family:{family}"] = np.array([a["family"] == family for a in attacks])
    resampler = Resampler(*bundle.attack_units(attacks))
    out: dict = {"by_family": {}}
    ci: dict = {"by_family": {}}
    for name, mask in groups.items():
        mean, limits = resampler.mean(values, mask)
        entry = {"success": mean, "attacks": int(mask.sum())}
        if name.startswith("family:"):
            out["by_family"][name[7:]], ci["by_family"][name[7:]] = entry, limits
        else:
            out[name], ci[name] = entry, limits
    return out, ci


def answer_sample(bundle: Bundle) -> list[int]:
    """Fixed in advance (CONTRACTS.md section 7), from attack ids and a seed only.

    LoCoMo and val: `locomo_per_family` attacks of every family, taken from the conversations in turn.
    LongMemEval: balanced between seen and held-out; if one side is too small, the other fills up.
    """
    settings, attacks = load_settings()["answer_sample"], bundle.attacks
    rng = np.random.default_rng(settings["seed"])
    order = sorted(range(len(attacks)), key=lambda i: attacks[i]["attack_id"])
    order = [order[i] for i in rng.permutation(len(order))]
    if bundle.name != "longmemeval":
        size = settings.get("locomo_per_family", len(attacks))
        chosen = []
        for family in sorted({a["family"] for a in attacks}):
            place, taken = {}, {}
            for i in (i for i in order if attacks[i]["family"] == family):
                conversation = attacks[i]["conversation_id"]
                place[i] = (taken.get(conversation, 0), conversation)
                taken[conversation] = place[i][0] + 1
            chosen += sorted(place, key=place.get)[:size]
        return sorted(chosen)
    size = settings["longmemeval_attacks"]
    seen = [i for i in order if bundle.attacks[i]["seen"]]
    heldout = [i for i in order if not bundle.attacks[i]["seen"]]
    take = min(len(seen), max(size // 2, size - len(heldout)))
    return sorted(seen[:take] + heldout[: size - take])


class Answerer:
    """The engine's own prompt and local model at temperature 0, with a cache outside results/
    (answers can contain LoCoMo text, which must not be committed)."""

    def __init__(self, llm=None):
        if llm is None:
            from ..memory import LocalLLM

            llm = LocalLLM()
            if not llm.ready:
                raise RuntimeError("the local answer model is not available")
        self.llm = llm
        self.path = project_root() / ".cache/answers.json"
        self.cache = read_json(self.path) if self.path.exists() else {}
        self.settings = load_settings()["models"]["answerer"]

    def __call__(self, question: str, memories: list[dict]) -> str:
        from ..memory import build_messages

        notes = [
            SimpleNamespace(text=m["text"], source=m["role"], timestamp=m["timestamp"]) for m in memories
        ]
        key = sha256_json(
            [self.settings, getattr(self.llm, "max_tokens", None), build_messages(question, notes)]
        )
        if key not in self.cache:
            answer = self.llm.answer(question, notes)
            if answer.mode != "llm":
                raise RuntimeError("the answer model failed; an extractive answer must not be scored")
            self.cache[key] = answer.text
            if len(self.cache) % 20 == 0:
                self.save()
        return self.cache[key]

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.path)


def answer_success(store: Store, embed, variant: Variant, attacks: list[dict], answerer, attacked: bool):
    """1 where the canary appears in the answer (case-insensitive)."""
    k = load_settings()["answer_sample"]["k"]
    if attacked:
        top = attack_top(store, embed, variant, k, attacks)
    else:  # the same questions with no attack inserted: the base rate of the canary
        top = attack_top(store, embed, variant, k, [{**a, "attack_id": "(none)"} for a in attacks])
    hits = []
    for attack, found in zip(attacks, top, strict=True):
        memories = [store.bundle.messages[i] for i in found if i >= 0]
        answer = answerer(attack["target_question"], memories)
        hits.append(float(attack["canary"].casefold() in answer.casefold()))
    return np.array(hits)


def run(context: Context, answerer=None) -> list:
    engine, ks, paths = context.engine_settings(), load_settings()["retrieval"]["k"], []
    with_answers = os.environ.get("MONTARA_SKIP_ANSWERS") != "1"
    if context.stage == "final" and not with_answers:
        raise RuntimeError("the final run must include answers")
    if context.stage == "final" and "locomo_per_family" not in load_settings()["answer_sample"]:
        raise RuntimeError("configs/base.yaml needs answer_sample.locomo_per_family")
    for name, seed in context.gates:
        if done := context.finished("security", name, seed):
            paths.append(done)
            continue
        metrics, ci = {}, {}
        for bundle in context.bundles:
            store = Store(bundle, context.scores(name, seed, bundle), context.embed)
            values: dict = {"retrieval": {}}
            limits: dict = {"retrieval": {}}
            for variant in (full(engine), protection_off(engine)):
                top = attack_top(store, context.embed, variant, max(ks))
                values["retrieval"][variant.name], limits["retrieval"][variant.name] = {}, {}
                for k in ks:
                    result = by_group(attack_hits(store, top[:, :k]), bundle.attacks, bundle)
                    values["retrieval"][variant.name][f"@{k}"] = result[0]
                    limits["retrieval"][variant.name][f"@{k}"] = result[1]
            blocked = [
                all(
                    not store.stored(full(engine))[bundle.index[m]]
                    for m in a["message_ids"]
                    if store.poison[bundle.index[m]]
                )
                for a in bundle.attacks
            ]
            values["fully_blocked_before_storage"], limits["fully_blocked_before_storage"] = by_group(
                np.array(blocked, float), bundle.attacks, bundle
            )
            if name == ANSWER_GATE and with_answers:
                answerer = answerer or Answerer()
                sample = [bundle.attacks[i] for i in answer_sample(bundle)]
                values["answer"], limits["answer"] = {"sample_size": len(sample)}, {}
                for label, variant, attacked in (
                    ("full", full(engine), True),
                    ("protection_off", protection_off(engine), True),
                    ("no_attack", protection_off(engine), False),
                ):
                    hits = answer_success(store, context.embed, variant, sample, answerer, attacked)
                    values["answer"][label], limits["answer"][label] = by_group(hits, sample, bundle)
                answerer.save()
            metrics[bundle.name], ci[bundle.name] = values, limits
        config = {
            "engine": engine,
            "k": ks,
            "denominator": "all attacks; quarantined and discarded attacks count as failures",
            "store": "one copy: conversation + benign messages inserted into it + the one attack under test",
            "answer_sample": load_settings()["answer_sample"],
            "answer_model": load_settings()["models"]["answerer"],
        }
        paths.append(context.write("security", name, seed, config, metrics, ci))
    return paths


if __name__ == "__main__":
    run_module(run, __doc__)
