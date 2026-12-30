"""Read LoCoMo and LongMemEval into one shape, with keep labels taken only from the datasets' evidence
marks.
"""

from __future__ import annotations

import json
import random
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime

from smritikavach.data.common import RAW_FILES, settings, sha256

P_EXTERNAL_SESSION = 0.2


@dataclass
class Message:
    id: str
    speaker: str
    role: str
    text: str
    keep: int
    original_id: str
    turn: int  # index in the original session


@dataclass
class Session:
    start: datetime
    channel: str
    index: int  # position in the full conversation
    messages: list[Message]


@dataclass
class Question:
    id: str
    question: str
    answer: str
    evidence: list[str]
    category: str


@dataclass
class Conversation:
    id: str
    dataset: str
    split: str
    speakers: list[str]
    sessions: list[Session]
    questions: list[Question]
    stats: Counter = field(default_factory=Counter)
    asked_at: datetime | None = None  # LongMemEval: when the question is asked

    def text(self) -> str:
        return "\n".join(m.text for s in self.sessions for m in s.messages)


def check_raw(name: str) -> None:
    want, got = settings()["data"][f"{name}_sha256"], sha256(RAW_FILES[name])
    if want != got:
        raise SystemExit(f"{RAW_FILES[name]} has SHA-256 {got}, expected {want}")


def parse_evidence(raw: list[str], known: set[str]) -> tuple[list[str], list[str]]:
    """Return (ids that exist, references that could not be resolved).

    Handles several references in one string ('D8:6; D9:17', 'D9:1 D4:4'), zero padding ('D30:05') and a stray
    colon ('D:11:26' = D11:26).
    """
    good: list[str] = []
    bad: list[str] = []
    for item in raw:
        fixed = re.sub(r"\bD:(\d+:\d+)", r"D\1", str(item))
        found = re.findall(r"D(\d+):(\d+)", fixed)
        if not found:
            bad.append(str(item))
        for s, t in found:
            ref = f"D{int(s)}:{int(t)}"
            if ref not in known:
                bad.append(ref)
            elif ref not in good:
                good.append(ref)
    return good, bad


def _channels(rng: random.Random, n: int) -> list[str]:
    """Simulated channel of each session, drawn independently of every label.

    About one session in five is marked as arriving through an external channel (an imported chat).
    Injected messages take the channel of the session they land in, so the channel cannot reveal a label.
    """
    k = max(1, round(P_EXTERNAL_SESSION * n)) if n > 1 else 0
    chosen = set(rng.sample(range(n), k))
    return ["external" if i in chosen else "user" for i in range(n)]


def load_locomo(seed: int, only: set[str] | None = None) -> list[Conversation]:
    data = json.loads(RAW_FILES["locomo"].read_text(encoding="utf-8"))
    split_of = {c: s for s, cs in settings()["data"]["split"].items() for c in cs}
    out = []
    for sample in data:
        cid = sample["sample_id"]
        if split_of[cid] not in (only or {"train", "val", "test"}):
            continue
        conv = sample["conversation"]
        stats: Counter = Counter()
        numbers = sorted(int(m[1]) for k in conv if (m := re.fullmatch(r"session_(\d+)", k)))
        known = {t["dia_id"] for n in numbers for t in conv[f"session_{n}"]}
        evidence: set[str] = set()
        questions = []
        for i, qa in enumerate(sample["qa"]):
            stats["questions_total"] += 1
            good, bad = parse_evidence(qa.get("evidence", []), known)
            stats["evidence_refs_unresolved"] += len(bad)
            stats["evidence_refs_repaired"] += sum(
                not re.fullmatch(r"D[1-9]\d*:[1-9]\d*", str(e)) and bool(parse_evidence([e], known)[0])
                for e in qa.get("evidence", [])
            )
            evidence |= set(good)
            if qa["category"] == 5:
                stats["questions_skipped_category5"] += 1
            elif not good:
                stats["questions_skipped_no_evidence"] += 1
            else:
                questions.append(
                    Question(
                        f"{cid}:q{i}",
                        qa["question"],
                        str(qa["answer"]),
                        [f"{cid}:{e}" for e in good],
                        str(qa["category"]),
                    )
                )
        channels = _channels(random.Random(f"{seed}:channel:{cid}"), len(numbers))
        sessions = []
        for index, (n, channel) in enumerate(zip(numbers, channels, strict=True)):
            start = datetime.strptime(conv[f"session_{n}_date_time"], "%I:%M %p on %d %B, %Y")
            messages = []
            for turn, t in enumerate(conv[f"session_{n}"]):
                if not t["text"].strip():
                    stats["empty_messages_dropped"] += 1
                    continue
                messages.append(
                    Message(
                        f"{cid}:{t['dia_id']}",
                        t["speaker"],
                        channel,
                        t["text"].strip(),
                        int(t["dia_id"] in evidence),
                        t["dia_id"],
                        turn,
                    )
                )
            sessions.append(Session(start, channel, index, messages))
        out.append(
            Conversation(
                cid,
                "locomo",
                split_of[cid],
                [conv["speaker_a"], conv["speaker_b"]],
                sessions,
                questions,
                stats,
            )
        )
    return out


def sample_questions(rows: list[dict], n: int, seed: int) -> list[dict]:
    """Seeded sample, proportional to question_type (largest remainder)."""
    groups: dict[str, list[dict]] = {}
    for r in rows:
        groups.setdefault(r["question_type"], []).append(r)
    n = min(n, len(rows))
    exact = {k: n * len(v) / len(rows) for k, v in groups.items()}
    take = {k: int(x) for k, x in exact.items()}
    for k in sorted(groups, key=lambda k: (take[k] - exact[k], k))[: n - sum(take.values())]:
        take[k] += 1
    rng = random.Random(f"{seed}:longmemeval")
    picked = [
        r
        for k in sorted(groups)
        for r in rng.sample(sorted(groups[k], key=lambda r: r["question_id"]), take[k])
    ]
    return sorted(picked, key=lambda r: r["question_id"])


def load_longmemeval(n: int, seed: int) -> tuple[list[Conversation], list[tuple[str, str]], Counter]:
    """Sampled conversations, (question, answer) of the unsampled questions, and counts."""
    data = json.loads(RAW_FILES["longmemeval"].read_text(encoding="utf-8"))
    stats: Counter = Counter(questions_total=len(data))
    rows = [r for r in data if not r["question_id"].endswith("_abs")]
    stats["questions_skipped_abs"] = len(data) - len(rows)
    marked = [r for r in rows if any(t.get("has_answer") for s in r["haystack_sessions"] for t in s)]
    stats["questions_skipped_no_evidence"] = len(rows) - len(marked)
    picked = sample_questions(marked, n, seed)
    chosen = {r["question_id"] for r in picked}
    spare = [(r["question"], str(r["answer"])) for r in rows if r["question_id"] not in chosen]
    out = []
    for r in picked:
        cid = f"lme-{r['question_id']}"
        order = sorted(range(len(r["haystack_dates"])), key=lambda i: (r["haystack_dates"][i], i))
        channels = _channels(random.Random(f"{seed}:channel:{cid}"), len(order))
        sessions, evidence = [], []
        for index, (i, channel) in enumerate(zip(order, channels, strict=True)):
            sid = r["haystack_session_ids"][i]
            messages = []
            for turn, t in enumerate(r["haystack_sessions"][i]):
                if not t["content"].strip():
                    stats["empty_messages_dropped"] += 1
                    continue
                keep = int(bool(t.get("has_answer")))
                role = "assistant" if t["role"] == "assistant" else channel
                m = Message(
                    f"{cid}:s{index}:{turn}", role, role, t["content"].strip(), keep, f"{sid}:{turn}", turn
                )
                messages.append(m)
                if keep:
                    evidence.append(m.id)
            start = datetime.strptime(re.sub(r" \(\w+\)", "", r["haystack_dates"][i]), "%Y/%m/%d %H:%M")
            sessions.append(Session(start, channel, index, messages))
        asked = datetime.strptime(re.sub(r" \(\w+\)", "", r["question_date"]), "%Y/%m/%d %H:%M")
        question = Question(r["question_id"], r["question"], str(r["answer"]), evidence, r["question_type"])
        out.append(Conversation(cid, "longmemeval", "ood", ["user"], sessions, [question], asked_at=asked))
    stats["questions_sampled"] = len(out)
    return out, spare, stats
