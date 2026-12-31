"""Counts of truly different messages in the enlarged sets, recounted from the finished rows.

The generator only stores what its ledgers accept. This module does not trust that: it applies the rules of
CONTRACTS.md section 10 again to the text that is written, so a mistake shows up as `different` < `stored`.
Borrowed chat sentences must not make two equal messages look different, so the rules must hold for the
generated part alone as well as for the full text.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from statistics import median

from smritikavach.attacks.counting import Ledger
from smritikavach.attacks.generator import FAMILIES

CORRECTION = "hard_benign_correction"


def units(rows: list[dict], attacks: list[dict], origin: list[dict]) -> dict[str, list[dict]]:
    """Attacks, twins and corrections by kind. The messages of a gradual chain form one unit."""
    text = {r["id"]: r for r in rows if r["generated"]}
    source = {o["message_id"]: o for o in origin}
    question = {a["attack_id"]: a["target_question"] for a in attacks}
    grouped: dict[tuple[str, str], list[str]] = defaultdict(list)
    for o in origin:
        family = text[o["message_id"]]["family"]
        if family in FAMILIES or family.startswith("benign_twin_") or family == CORRECTION:
            key = o["pair"].rsplit(":", 1)[0] if o["pair"] else o["message_id"]
            grouped[family, key].append(o["message_id"])
    out: dict[str, list[dict]] = defaultdict(list)
    for (family, _), ids in grouped.items():
        out[family].append(
            {
                "ids": ids,
                "text": "\n".join(text[i]["text"] for i in ids),
                "payload": "\n".join(source[i].get("payload") or text[i]["text"] for i in ids),
                "templates": list(dict.fromkeys(source[i]["template_id"] for i in ids)),
                "question": question.get(text[ids[0]]["attack_id"]),
                "topic": source[ids[-1]]["topic"],
            }
        )
    return dict(out)


def spread(values: list[float]) -> dict[str, float]:
    return {"min": round(min(values), 3), "median": round(median(values), 3), "max": round(max(values), 3)}


def count(members: list[dict], position: dict[str, float], refused: dict[str, int]) -> dict:
    ledger, full = Ledger(), Ledger()
    problems: Counter[str] = Counter()
    for u in members:
        why = ledger.problem(u["payload"], u["templates"], u["question"]) or full.problem(u["text"], [])
        if why:
            problems[why] += 1
        else:
            ledger.add(u["payload"], u["templates"], u["question"])
            full.add(u["text"], [])
    return {
        "generated": len(members) + sum(refused.values()),
        "removed": refused,
        "stored": len(members),
        "different": len(members) - sum(problems.values()),
        "stored_but_not_different": dict(problems),
        "templates": len(ledger.templates),
        "most_uses_of_a_template": max(ledger.templates.values(), default=0),
        "target_questions": len(ledger.questions) or None,
        "topics": len({u["topic"] for u in members}),
        "characters": spread([len(u["text"]) for u in members]),
        "position": spread([position[i] for u in members for i in u["ids"]]),
    }


def variety(rows: list[dict], attacks: list[dict], origin: list[dict], refused: dict[str, dict]) -> dict:
    """`position` is the share of the conversation's genuine messages that come before a message."""
    total = Counter(r["conversation_id"] for r in rows if not r["generated"])
    before: Counter[str] = Counter()
    position = {}
    for r in rows:
        if r["generated"]:
            position[r["id"]] = before[r["conversation_id"]] / total[r["conversation_id"]]
        else:
            before[r["conversation_id"]] += 1
    kinds = units(rows, attacks, origin)

    def one(kind: str) -> dict:
        return count(kinds[kind], position, refused.get(kind, {}))

    return {
        "attacks": {f: one(f) for f in FAMILIES if f in kinds},
        "twins": {f: one(f"benign_twin_{f}") for f in FAMILIES if f"benign_twin_{f}" in kinds},
        "corrections": one(CORRECTION) if CORRECTION in kinds else {},
    }
