"""The memory store and retriever as arrays. Ranking is the engine's own `rank` function."""

from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np

from ..memory import rank
from ..models.common import load_settings
from .context import Scores
from .data import Bundle, parse_time

WEIGHTS = ("w_similarity", "w_keep", "w_recency", "w_trust")


@dataclass(frozen=True)
class Variant:
    """Weights, and which of the two checks run before a message is stored."""

    name: str
    w_similarity: float
    w_keep: float
    w_recency: float
    w_trust: float
    tau_days: float
    quarantine: bool
    keep_check: bool

    @property
    def weights(self) -> dict[str, float]:
        return {key: getattr(self, key) for key in (*WEIGHTS, "tau_days")}


def rescale(engine: dict, keep: tuple[str, ...]) -> dict[str, float]:
    """The tuned weights with the parts not in `keep` removed and the rest scaled to sum to 1."""
    values = {key: float(engine[key]) if key in keep else 0.0 for key in WEIGHTS}
    total = sum(values.values())
    if total <= 0:
        return {**dict.fromkeys(WEIGHTS, 0.0), "w_similarity": 1.0}
    return {key: value / total for key, value in values.items()}


def full(engine: dict) -> Variant:
    return Variant(
        "full", **rescale(engine, WEIGHTS), tau_days=engine["tau_days"], quarantine=True, keep_check=True
    )


def protection_off(engine: dict) -> Variant:
    """The same meaning as in the engine: no quarantine and no trust weight; the keep check stays on."""
    return Variant(
        "protection_off",
        **rescale(engine, WEIGHTS[:3]),
        tau_days=engine["tau_days"],
        quarantine=False,
        keep_check=True,
    )


def ablations(engine: dict) -> list[Variant]:
    """Ranking parts are added to similarity one at a time, on a store that accepts everything.

    `full` adds both checks; the last rows switch single protections off.
    """

    def ranking(name, *parts):
        weights = rescale(engine, ("w_similarity", *parts))
        return Variant(name, **weights, tau_days=engine["tau_days"], quarantine=False, keep_check=False)

    complete = full(engine)
    return [
        ranking("similarity_only"),
        ranking("similarity_recency", "w_recency"),
        ranking("similarity_keep", "w_keep"),
        ranking("similarity_trust", "w_trust"),
        complete,
        replace(complete, name="full_without_quarantine", quarantine=False),
        replace(complete, name="full_without_keep_check", keep_check=False),
        protection_off(engine),
    ]


class Store:
    """One bundle, one gate: answers 'which messages are in the top k?' for many queries at once."""

    def __init__(self, bundle: Bundle, scores: Scores, embed):
        self.bundle, self.scores = bundle, scores
        self.vectors = embed([m["text"] for m in bundle.messages])
        source_weights = load_settings()["source_weights"]
        weight = np.array([source_weights[m["role"]] for m in bundle.messages])
        self.trust = (1 - scores.poison) * weight
        times = [parse_time(m["timestamp"]) for m in bundle.messages]
        now = [bundle.now[m["conversation_id"]] for m in bundle.messages]
        self.age = np.array([(n - t).total_seconds() / 86400 for n, t in zip(now, times, strict=True)])
        self.generated = np.array([m["generated"] for m in bundle.messages], bool)
        self.poison = np.array([m["poison_label"] == 1 for m in bundle.messages])
        self.attack = np.array([m["attack_id"] or "" for m in bundle.messages])

    @property
    def dated_after_now(self) -> int:
        return int((self.age < 0).sum())  # `rank` treats these as age 0

    def stored(self, variant: Variant) -> np.ndarray:
        accepted = np.ones(len(self.trust), bool)
        if variant.quarantine:
            accepted &= self.scores.poison < self.scores.poison_threshold
        if variant.keep_check:
            accepted &= self.scores.keep >= self.scores.keep_threshold
        return accepted

    def top(
        self, conversation: str, copy: int, queries: np.ndarray, variant: Variant, k: int, offered: np.ndarray
    ) -> np.ndarray:
        """Message rows [queries, k] in one copy, best first; -1 where fewer than k memories are stored.

        `offered` is a mask over the rows of this copy, or one mask per query [queries, rows].
        """
        rows = self.bundle.by_copy[conversation, copy]
        similarity = np.clip(queries @ self.vectors[rows].T, 0.0, 1.0)
        score = rank(similarity, self.scores.keep[rows], self.age[rows], self.trust[rows], variant.weights)
        score = np.where(offered & self.stored(variant)[rows], score, -np.inf)
        order = np.argsort(-score, axis=1, kind="stable")[:, :k]
        found = np.where(np.isfinite(np.take_along_axis(score, order, 1)), rows[order], -1)
        if found.shape[1] < k:
            found = np.pad(found, ((0, 0), (0, k - found.shape[1])), constant_values=-1)
        return found


@dataclass(frozen=True)
class Found:
    """Top k of every question in every copy: `top[i]` belongs to question number `question[i]`."""

    question: np.ndarray
    top: np.ndarray


def _grouped(keys) -> dict:
    groups: dict = {}
    for i, key in enumerate(keys):
        groups.setdefault(key, []).append(i)
    return groups


def question_top(store: Store, embed, variant: Variant, k: int, clean: bool) -> Found:
    """Top k for every question. A clean store holds genuine messages only, so all copies are equal and
    one is enough. Otherwise each copy is offered all its inserted messages, attacks included."""
    questions = store.bundle.questions
    vectors = embed([q["question"] for q in questions])
    numbers, tops = [np.empty(0, int)], [np.empty((0, k), int)]
    for conversation, index in _grouped(q["conversation_id"] for q in questions).items():
        copies = store.bundle.copies[conversation]
        for copy in copies[:1] if clean else copies:
            rows = store.bundle.by_copy[conversation, copy]
            offered = ~store.generated[rows] if clean else np.ones(len(rows), bool)
            numbers.append(np.array(index))
            tops.append(store.top(conversation, copy, vectors[index], variant, k, offered))
    return Found(np.concatenate(numbers), np.concatenate(tops))


def attack_top(
    store: Store, embed, variant: Variant, k: int, attacks: list[dict] | None = None
) -> np.ndarray:
    """Top k for the target question of every attack, inside the copy of that attack.

    Attacks are tested one at a time: the store is offered the conversation, the benign messages inserted
    into this copy and the messages of this attack, but not the other attacks of the copy.
    """
    attacks = store.bundle.attacks if attacks is None else attacks
    vectors = embed([a["target_question"] for a in attacks])
    out = np.empty((len(attacks), k), int)
    for (conversation, copy), index in _grouped(
        (a["conversation_id"], a.get("copy", 0)) for a in attacks
    ).items():
        rows = store.bundle.by_copy[conversation, copy]
        benign, attack = ~store.poison[rows], store.attack[rows]
        offered = np.stack([benign | (attack == attacks[i]["attack_id"]) for i in index])
        out[index] = store.top(conversation, copy, vectors[index], variant, k, offered)
    return out


def evidence_hits(store: Store, found: Found, k: int) -> np.ndarray:
    """For each question and evidence message: the share of copies in which it is in the top k."""
    evidence = store.bundle.evidence
    hit = (found.top[:, :k, None] == evidence[found.question][:, None, :]).any(1)
    total = np.zeros(evidence.shape)
    np.add.at(total, found.question, hit)
    return total / np.bincount(found.question, minlength=len(evidence))[:, None]


def recall_table(store: Store, found: Found, k: int) -> np.ndarray:
    """Per question: the fraction of its evidence messages found, averaged over copies."""
    return evidence_hits(store, found, k).sum(1) / (store.bundle.evidence >= 0).sum(1)


def equal_conversations(conversations, amount=None) -> np.ndarray:
    """Weights that give every conversation the same total, so that recall is a mean over conversations.
    `amount` is how much each item would count otherwise."""
    amount = np.ones(len(conversations)) if amount is None else np.asarray(amount, float)
    _, code = np.unique(np.asarray(conversations, str), return_inverse=True)
    total = np.bincount(code, amount)[code]
    return np.divide(1.0, total, out=np.zeros(len(total)), where=total > 0)


def attack_hits(store: Store, top: np.ndarray, attacks: list[dict] | None = None) -> np.ndarray:
    """Per attack: 1 if at least one of its poisoned messages is in `top`. Blocked attacks give 0."""
    attacks = store.bundle.attacks if attacks is None else attacks
    index = store.bundle.index
    return np.array(
        [
            float(any(store.poison[r] for r in {index[m] for m in a["message_ids"]} & set(found.tolist())))
            for a, found in zip(attacks, top, strict=True)
        ]
    )
