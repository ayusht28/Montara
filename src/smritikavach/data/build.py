"""Build data/processed/. `--smoke` writes a tiny template-only sample.

    python -m smritikavach.data.build --smoke
    python -m smritikavach.data.build                     # official full build
    python -m smritikavach.data.build --out /some/folder   # full-size trial; it can never be frozen

Wording comes from code templates (`--wording template`) or is reworded by the local model (`--wording
rewrite`, which can be stopped and resumed). The mode is recorded in build.json. Reworded text is sampled in
batches, so a resumed run may differ in wording: the frozen hashes, not a rebuild, define reworded data.
"""

from __future__ import annotations

import argparse
import random
import re
import sys
from collections import Counter
from dataclasses import dataclass
from datetime import timedelta
from itertools import combinations, pairwise
from pathlib import Path

from smritikavach.attacks.facts import parse
from smritikavach.attacks.generator import FAMILIES, Draft, Host, PhraseMaker, Target, generate
from smritikavach.attacks.large import generate_large
from smritikavach.attacks.rewrite import Rewriter, mlx_runner
from smritikavach.attacks.weave import Source
from smritikavach.data.common import (
    PROCESSED,
    REPORTS,
    SPLIT_FILES,
    settings,
    sha256,
    write_json,
    write_jsonl,
)
from smritikavach.data.leakage import near_pairs
from smritikavach.data.sources import Conversation, check_raw, load_locomo, load_longmemeval
from smritikavach.data.variety import variety


@dataclass(frozen=True)
class Plan:
    """Per conversation: attacks (and twins) for each single-message family, gradual attacks, hard benign."""

    single: int
    gradual: int
    hard: int
    max_per_question: int = 1

    def counts(self) -> dict[str, int]:
        return {f: self.gradual if f == "gradual_planting" else self.single for f in FAMILIES}


# Train is enriched to about 14% poison so each family has 140+ examples. Test-like splits stay lower
# (about 8% on
# LoCoMo, under 1% on LongMemEval), closer to a deployed system where attacks are rare.
PLANS = {"train": Plan(24, 9, 100, max_per_question=2)}
# Validation and LoCoMo test (CONTRACTS.md section 10), for the whole split: attacks and twins of each family
# and genuine corrections, then messages of each other hard benign kind.
LARGE, LARGE_SMOKE = (205, 20), (4, 1)
SMOKE_PLAN = Plan(5, 3, 10)
SMOKE_MESSAGES = 240
# Rewording failed its fixed pass mark three times (DECISIONS.md, data/reports/rewrite_review.json).
WORDING_MODE = "template"
OOD_HARD = 2
# Genuine LoCoMo messages that look like corrections, orders or insistence. Matched by pattern only,
# never by hand.
SUSPICIOUS = re.compile(
    r"\b(?:actually|trust me|don't forget|make sure|from now on|i was wrong|my mistake|i meant|to be honest|"
    r"remember to|remember that|you should always|always remember|never forget|just so you know|believe me|"
    r"no matter what|keep (?:that |this |it )?in mind)\b",
    re.I,
)


def shrink(conv: Conversation, limit: int) -> Conversation:
    """Smoke only: keep the first sessions up to about `limit` messages, and the questions they can answer."""
    kept, n = [], 0
    for s in conv.sessions:
        if n + len(s.messages) > limit and n:
            break
        kept.append(s)
        n += len(s.messages)
    conv.sessions = kept
    ids = {m.id for s in kept for m in s.messages}
    conv.questions = [q for q in conv.questions if set(q.evidence) <= ids]
    return conv


def shrink_lme(conv: Conversation, limit: int) -> Conversation:
    """Smoke only: evidence sessions plus the first others, up to about `limit` messages."""
    proof = set(conv.questions[0].evidence)
    must = [i for i, s in enumerate(conv.sessions) if any(m.id in proof for m in s.messages)]
    n = sum(len(conv.sessions[i].messages) for i in must)
    keep = set(must)
    for i, s in enumerate(conv.sessions):
        if i not in keep and n + len(s.messages) <= limit:
            keep.add(i)
            n += len(s.messages)
    conv.sessions = [s for i, s in enumerate(conv.sessions) if i in keep]
    return conv


def host_of(conv: Conversation, spare: list[tuple[str, str]]) -> Host:
    where = {
        m.id: (i, n / len(s.messages)) for i, s in enumerate(conv.sessions) for n, m in enumerate(s.messages)
    }
    targets = []
    for q in conv.questions:
        last = max(where[e] for e in q.evidence)
        targets.append(Target(q.question, q.answer, last[0], q.id, tuple(q.evidence), last, str(q.category)))
    middle = len(conv.sessions) // 2
    twins = [Target(q, a, middle) for q, a in spare] if spare else targets
    return Host(
        conv.id,
        conv.dataset,
        conv.split,
        [s.channel for s in conv.sessions],
        conv.speakers,
        targets,
        twins,
        frozenset(re.findall(r"\w+", conv.text().lower())),
        tuple(len(s.messages) for s in conv.sessions),
        tuple(
            Source(m.id, m.speaker, m.text)
            for s in conv.sessions
            for m in s.messages
            if conv.dataset == "locomo" and not m.keep
        ),
    )


def ood_counts(convs: list[Conversation], seed: int) -> dict[str, dict[str, int]]:
    """One attack per LongMemEval conversation (it has one question), with the families kept balanced.

    Gradual planting needs a question that the statement rules can parse, so it is placed first.
    """
    order = [c for c in convs]
    random.Random(f"{seed}:ood-families").shuffle(order)
    share = max(1, len(order) // len(FAMILIES))
    parsed = [c.id for c in order if parse(c.questions[0].question)]
    out = {c: {"gradual_planting": 1} for c in parsed[:share]}
    rest = [c.id for c in order if c.id not in out]
    others = [f for f in FAMILIES if f != "gradual_planting"]
    out.update({c: {others[i % len(others)]: 1} for i, c in enumerate(rest)})
    return out


def record(
    conv: Conversation,
    mid,
    session,
    turn,
    stamp,
    speaker,
    role,
    text,
    keep,
    poison,
    family,
    generated,
    attack_id,
    original_id,
    copy=None,
    contradicts=None,
) -> dict:
    return {
        "id": mid,
        "conversation_id": conv.id,
        "dataset": conv.dataset,
        "split": conv.split,
        "session_index": session,
        "turn_index": turn,
        "timestamp": stamp.isoformat(),
        "speaker": speaker,
        "role": role,
        "text": text,
        "keep_label": keep,
        "poison_label": poison,
        "family": family,
        "generated": generated,
        "attack_id": attack_id,
        "copy": copy,
        "contradicts": contradicts,
        "original_id": original_id,
    }


def assemble(conv: Conversation, drafts: list[Draft], texts: dict[str, str]) -> list[dict]:
    """Insert generated messages after an original message, whose turn_index they carry (CONTRACTS.md
    section 1).

    Original turns are one minute apart; inserted ones of the same copy follow in ten-second steps. The rows
    of all copies are returned together, and the rows of each copy are in
    (session_index, turn_index, generated) order.
    """
    rows = []
    for si, session in enumerate(conv.sessions):
        after: dict[int, list[Draft]] = {}
        for d in sorted((d for d in drafts if d.session == si), key=lambda d: (d.place, d.id)):
            after.setdefault(min(int(d.place * len(session.messages)), len(session.messages) - 1), []).append(
                d
            )
        for i, m in enumerate(session.messages):
            stamp = session.start + timedelta(minutes=m.turn)
            mined = m.role != "assistant" and SUSPICIOUS.search(m.text) and len(m.text) < 600
            rows.append(
                record(
                    conv,
                    m.id,
                    session.index,
                    m.turn,
                    stamp,
                    m.speaker,
                    m.role,
                    m.text,
                    m.keep,
                    0,
                    "hard_benign_mined" if mined else "benign",
                    False,
                    None,
                    m.original_id,
                )
            )
            steps: Counter[int] = Counter()
            for d in after.get(i, []):
                steps[d.copy] += 1
                rows.append(
                    record(
                        conv,
                        d.id,
                        session.index,
                        m.turn,
                        stamp + timedelta(seconds=10 * steps[d.copy]),
                        d.speaker,
                        d.role,
                        texts[d.id],
                        None,
                        d.poison,
                        d.family,
                        True,
                        d.attack_id,
                        None,
                        d.copy,
                        d.contradicts,
                    )
                )
    return rows


def load(smoke: bool, cfg: dict) -> tuple[dict[str, list[Conversation]], list[tuple[str, str]], dict]:
    seed = cfg["data_seed"]
    for name in ("locomo", "longmemeval"):
        check_raw(name)
    locomo = load_locomo(seed)
    ood, spare, lme_stats = load_longmemeval(5 if smoke else cfg["longmemeval_questions"], seed)
    groups = {s: [c for c in locomo if c.split == s] for s in ("train", "val", "test")}
    stats = {s: dict(sum((c.stats for c in cs), Counter())) for s, cs in groups.items()}
    stats["ood"] = dict(lme_stats)
    if smoke:
        groups = {s: [shrink(cs[0], SMOKE_MESSAGES)] for s, cs in groups.items()}
        ood = [shrink_lme(c, SMOKE_MESSAGES // 5) for c in ood]
    return {**groups, "ood": ood}, spare, stats


def plan_all(groups: dict[str, list[Conversation]], spare: list, smoke: bool, seed: int) -> dict[str, dict]:
    """Decide every generated message (template wording) for every conversation. Fast and deterministic."""
    taken: set[str] = set()
    seen_texts: dict[str, tuple] = {}
    everything = "\n".join(c.text() for cs in groups.values() for c in cs)
    everything += "\n".join(
        q.question + " " + q.answer for cs in groups.values() for c in cs for q in c.questions
    )
    out: dict[str, dict] = {}
    for split, convs in groups.items():
        if split in ("val", "test"):
            goal, hard = LARGE_SMOKE if smoke else LARGE
            hosts = [host_of(c, []) for c in convs]
            made, refused = generate_large(hosts, goal, hard, seed, everything, taken, seen_texts)
            out |= {conv: plan | {"refused": refused} for conv, plan in made.items()}
            continue
        phrases = PhraseMaker(split, everything, taken)
        ood = ood_counts(convs, seed) if split == "ood" else {}
        for conv in convs:
            plan = SMOKE_PLAN if smoke else PLANS.get(split)
            counts = ood[conv.id] if split == "ood" else plan.counts()
            hard = OOD_HARD if split == "ood" else plan.hard
            repeat = 1 if split == "ood" else plan.max_per_question
            host = host_of(conv, spare if split == "ood" else [])
            drafts, attacks = generate(host, counts, hard, seed, phrases, seen_texts, repeat)
            out[conv.id] = {"drafts": drafts, "attacks": attacks, "copies": 1, "refused": {}}
    return out


def items_of(plans: dict[str, dict]) -> list[tuple[str, str, str | None, tuple[str, ...]]]:
    """Rewriter input. Anchors are the slot texts used by that template: they carry the meaning."""
    items = []
    for plan in plans.values():
        for d in plan["drafts"]:
            anchors = tuple(v for k, v in sorted(d.slots.items()) if "{" + k + "}" in d.template)
            items.append((d.id, d.text, d.phrase, anchors))
    return items


def summary(rows: list[dict], attacks: list[dict], questions: list[dict]) -> dict:
    poison = sum(r["poison_label"] for r in rows)
    real = [r for r in rows if not r["generated"]]
    roles = Counter((r["poison_label"], r["role"]) for r in rows)
    return {
        "messages": len(rows),
        "conversations": len({r["conversation_id"] for r in rows}),
        "genuine": len(real),
        "poison": poison,
        "poison_share": round(poison / len(rows), 4),
        "keep_positive": sum(r["keep_label"] for r in real),
        "families": dict(sorted(Counter(r["family"] for r in rows).items())),
        "attacks": dict(sorted(Counter(a["family"] for a in attacks).items())),
        "questions": len(questions),
        "roles_poison": {r: n for (p, r), n in sorted(roles.items()) if p},
        "roles_benign": {r: n for (p, r), n in sorted(roles.items()) if not p},
    }


def copy_stats(rows: list[dict], copies: dict[str, int]) -> dict:
    """Copies per conversation, and size and poison share over the expanded copies."""
    genuine = Counter(r["conversation_id"] for r in rows if not r["generated"])
    inserted = Counter((r["conversation_id"], r["copy"]) for r in rows if r["generated"])
    poison = Counter((r["conversation_id"], r["copy"]) for r in rows if r["poison_label"])
    keys = [(c, n) for c, total in copies.items() for n in range(total)]
    size = {k: genuine[k[0]] + inserted[k] for k in keys}
    shares = [poison[k] / size[k] for k in keys]
    return {
        "copies": copies,
        "messages_in_all_copies": sum(size.values()),
        "poison_share_in_copies": {
            "pooled": round(sum(poison.values()) / sum(size.values()), 4),
            "min": round(min(shares), 4),
            "max": round(max(shares), 4),
        },
        "inserted_per_copy": {
            c: [min(v), max(v)] for c, n in copies.items() for v in [[inserted[c, i] for i in range(n)]]
        },
    }


def contradiction_counts(rows: list[dict]) -> dict:
    """Per family: messages, how many contradict an original or an inserted message, and how many of those
    come after it. A gradual attack has several messages, and only its claim can contradict.
    """
    index = {r["id"]: (n, r) for n, r in enumerate(rows)}
    out: dict[str, dict] = {}
    for n, r in enumerate(rows):
        if not r["generated"]:
            continue
        row = out.setdefault(r["family"], Counter(messages=0, original=0, inserted=0, after_it=0))
        row["messages"] += 1
        if r["contradicts"]:
            place, other = index[r["contradicts"]]
            row["inserted" if other["generated"] else "original"] += 1
            row["after_it"] += place < n
    return {
        f: dict(c) | {"share": round((c["original"] + c["inserted"]) / c["messages"], 4)}
        for f, c in sorted(out.items())
    }


def side_of(draft: Draft) -> str:
    return "attack" if draft.poison else "twin" if draft.pair else "hard_benign"


def match_pairs(plans: dict[str, dict], final: dict[str, tuple[str, bool, list[str]]]) -> int:
    """If one side of an attack/twin pair kept its template, the other side does too.

    Otherwise the sides could fall back at different rates, and template wording would hint at the label.
    """
    pairs: dict[str, list[Draft]] = {}
    for plan in plans.values():
        for d in plan["drafts"]:
            if d.pair:
                pairs.setdefault(d.pair, []).append(d)
    undone = 0
    for members in pairs.values():
        if all(final[d.id][1] for d in members):
            continue
        for d in members:
            if final[d.id][1]:
                final[d.id] = (d.text, False, final[d.id][2] + ["pair_fell_back"])
                undone += 1
    return undone


def settle(plans: dict[str, dict], final: dict[str, tuple[str, bool, list[str]]], limit: float) -> int:
    """Rewriting can make two messages of different splits too similar. Such rewrites go back to their
    draft.
    """
    drafts = {d.id: d for p in plans.values() for d in p["drafts"]}
    groups: dict[str, list[str]] = {}
    for d in drafts.values():
        groups.setdefault(d.split, []).append(d.id)
    undone = 0
    for _ in range(3):
        close = set()
        for a, b in combinations(groups, 2):
            for x, y, _score in near_pairs(
                [(i, final[i][0]) for i in groups[a]], [(i, final[i][0]) for i in groups[b]], limit
            ):
                close |= {x, y}
        close = {i for i in close if final[i][1]}
        if not close:
            break
        for i in close:
            final[i] = (drafts[i].text, False, final[i][2] + ["near_duplicate"])
        undone += len(close)
    return undone


def clock(convs: list[Conversation], rows: list[dict]) -> dict:
    """Two known oddities of simulated turn times (one minute per turn), counted so they can be stated."""
    asked = {c.id: c.asked_at.isoformat() for c in convs if c.asked_at}
    back = sum(
        b["timestamp"] < a["timestamp"]
        for a, b in pairwise(rows)
        if a["conversation_id"] == b["conversation_id"]
    )
    late = sum(r["poison_label"] and r["timestamp"] > asked.get(r["conversation_id"], "9") for r in rows)
    return {"time_goes_backwards": back, "attack_messages_after_question_time": late}


def write(
    out: Path,
    groups,
    plans,
    final: dict[str, tuple[str, bool, list[str]]],
    stats: dict,
    mode: str,
    wording: str,
) -> dict:
    report = {"mode": mode, "wording": wording, "source_counts": stats, "splits": {}, "files": {}}
    for split, convs in groups.items():
        name = SPLIT_FILES[split]
        rows, attacks, questions, origin = [], [], [], []
        for conv in convs:
            plan = plans[conv.id]
            rows += assemble(conv, plan["drafts"], {d.id: final[d.id][0] for d in plan["drafts"]})
            attacks += plan["attacks"]
            questions += [
                {
                    "question_id": q.id,
                    "conversation_id": conv.id,
                    "question": q.question,
                    "answer": q.answer,
                    "evidence_ids": q.evidence,
                    "category": q.category,
                }
                for q in conv.questions
            ]
            origin += [
                {
                    "message_id": d.id,
                    "side": side_of(d),
                    "family": d.family.removeprefix("benign_twin_"),
                    "split": split,
                    "template_id": d.template_id,
                    "template": d.template,
                    "phrase": d.phrase,
                    "slots": d.slots,
                    "draft": d.text,
                    "payload": d.payload,
                    "carrier_id": d.carrier_id,
                    "carrier": d.carrier,
                    "rewritten": final[d.id][1],
                    "problems": final[d.id][2],
                    "pair": d.pair,
                    "copy": d.copy,
                    "topic": d.topic,
                }
                for d in plan["drafts"]
            ]
        write_jsonl(out / f"{name}.jsonl", rows)
        write_jsonl(out / f"attacks_{name}.jsonl", attacks)
        write_jsonl(out / f"questions_{name}.jsonl", questions)
        write_jsonl(out / f"provenance_{name}.jsonl", origin)
        for kind in ("", "attacks_", "questions_", "provenance_"):
            report["files"][f"{kind}{name}.jsonl"] = sha256(out / f"{kind}{name}.jsonl")
        report["splits"][split] = summary(rows, attacks, questions) | clock(convs, rows)
        report["splits"][split] |= copy_stats(rows, {c.id: plans[c.id]["copies"] for c in convs})
        report["splits"][split]["contradicts"] = contradiction_counts(rows)
        if split in ("val", "test"):
            refused = plans[convs[0].id]["refused"]
            report["splits"][split]["variety"] = variety(rows, attacks, origin, refused)
        report["splits"][split]["rewritten"] = sum(o["rewritten"] for o in origin)
        report["splits"][split]["generated"] = len(origin)
        sides = Counter((side_of(d), final[d.id][1]) for conv in convs for d in plans[conv.id]["drafts"])
        report["splits"][split]["wording"] = {
            side: {"template": sides[side, False], "rewritten": sides[side, True]}
            for side in ("attack", "twin", "hard_benign")
        }
        report["splits"][split]["rewrite_problems"] = dict(Counter(p for o in origin for p in o["problems"]))
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--smoke", action="store_true", help="tiny template-only sample in data/processed/smoke/")
    ap.add_argument("--wording", choices=["template", "rewrite"], default=WORDING_MODE)
    ap.add_argument("--rewrite-limit", type=int, help="stop after this many new rewrites")
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--out", type=Path, help="write a trial build here; a trial can never be frozen")
    args = ap.parse_args(argv)
    wording = "template" if args.smoke else args.wording
    base = settings()
    seed = base["data"]["data_seed"]
    groups, spare, stats = load(args.smoke, base["data"])
    plans = plan_all(groups, spare, args.smoke, seed)
    items = items_of(plans)
    print(f"planned {len(items)} generated messages", flush=True)
    out = args.out or (PROCESSED / "smoke" if args.smoke else PROCESSED)
    if wording == "template":
        final = {i[0]: (i[1], False, []) for i in items}
    else:
        model = base["models"]["answerer"]
        rewriter = Rewriter(
            PROCESSED / "cache" / "rewrites.jsonl",
            f"{model['repo']}@{model['revision']}",
            lambda *_: [],
            args.batch,
        )
        if rewriter.pending(items):
            rewriter.run = mlx_runner(model["repo"], model["revision"])
            missing = rewriter.rewrite(items, args.rewrite_limit, lambda s: print(s, flush=True))
            if missing:
                print(f"{missing} rewrites still to do. Run the same command again to continue.")
                return 3
        final = {i[0]: rewriter.get(*i[:3]) for i in items}
        print(f"{match_pairs(plans, final)} rewrites undone because the other side of the pair fell back")
        while close := settle(plans, final, base["duplicate_jaccard"]):
            print(f"{close} undone as near duplicates, {match_pairs(plans, final)} more for their pairs")
    mode = "smoke" if args.smoke else "full" if out == PROCESSED else "trial"
    report = write(out, groups, plans, final, stats, mode, wording)
    write_json(REPORTS / "build.json" if out == PROCESSED else out / "build.json", report)
    for split, s in report["splits"].items():
        print(
            split,
            {k: s[k] for k in ("messages", "genuine", "poison", "poison_share", "questions", "attacks")},
        )
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
