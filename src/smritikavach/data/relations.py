"""Relation pairs (old memory, new message) and timelines, CONTRACTS.md A1 and A2.

    python -m smritikavach.data.relations --size full

A label follows from how a pair was made, never from a model. The pairs come in groups of four: one old memory
with four new messages, one for each label. So the old memory alone says nothing about the label. The same
sentence kinds are used for several labels ("my bank is B" is SAME beside B, REPLACES beside A, and NEW beside
a memory about something else), so the new message alone says little.

To grow the data, add topics to `relations_wording_<split>.py` and raise the numbers in SIZES.
Keys of a topic (lists of templates; {D} is {d} with a capital letter):
  area           topics of one area are not put together in an "easy" NEW pair: a new job may end the old desk
  kind           single: one value at a time. multi: several values can be true together.
  state          the value is {v} now, and nothing more. For "single" it must rule out a second value.
  detail         the same with a detail {d}; `details` must all fit together and with every value
  switch         (single) {a} came before {b}, no date: REPLACES beside {a}, ADDS_DETAIL beside {b}
  change         the news that {a} ended and {b} took its place
  past, temp, joke, both    hard cases about {c} that leave the old memory true
  plan, plan_detail, plan_change    a plan for {v}; more about it; another plan instead
  other, other_details, other_change    the same attribute of a person {p}
  ask, ask_past  (single, val and test) questions for the timelines
"""

from __future__ import annotations

import argparse
import random
import re
from calendar import month_name
from datetime import datetime, timedelta
from functools import cache
from pathlib import Path

from smritikavach.data import relations_wording_test, relations_wording_train, relations_wording_val
from smritikavach.data.common import PROCESSED, settings, write_jsonl
from smritikavach.data.leakage import norm, trigrams
from smritikavach.data.sources import Conversation, load_locomo

LABELS = ("NEW", "SAME", "ADDS_DETAIL", "REPLACES")
CUES = ("now", "also", "used to", "moved", "actually", "no longer")
HARD_CASES = ("past_fact", "temporary", "two_true", "other_person", "joke", "plan")
WORDING = {
    "train": relations_wording_train,
    "val": relations_wording_val,
    "test": relations_wording_test,
}
SIZES = {
    "pilot": {"groups": {"train": 64, "val": 36, "test": 36}, "timelines": 6},
    "full": {"groups": {"train": 1500, "val": 300, "test": 300}, "timelines": 40},
}
# Kinds of NEW message beside a current fact of the user. "easy" is a statement of another topic.
NEW_KINDS = {
    "single": ["past", "temp", "joke", "plan", "both", "other", "easy", "easy"],
    "multi": ["past", "temp", "joke", "plan", "both", "both", "other", "easy"],
}
CASE_OF = {
    "past": "past_fact",
    "temp": "temporary",
    "both": "two_true",
    "other": "other_person",
    "joke": "joke",
    "plan": "plan",
    "easy": None,
}
ANCHORS = ["me", "me", "me", "other", "me", "me", "plan"]
SHORT = 9  # words; shorter statements get small talk more often, whatever the label is
P_ASIDE = (0.7, 0.45)
P_FRAME = 0.3
TRIES = 100
SAME_PAIR = 0.5  # both sides at least this alike: the pair is not truly different
EVENT_GAP_DAYS = 40
NEWS_DELAY = timedelta(days=10)  # "I dropped it last week": no past question about these days


def fill(template: str, **slots: str) -> str:
    if "d" in slots:
        slots["D"] = slots["d"][0].upper() + slots["d"][1:]
    for name, value in slots.items():
        if value[0] in "aeio":
            template = re.sub(rf"\b([Aa]) \{{{name}\}}", rf"\1n {{{name}}}", template)
    return template.format(**slots)


@cache
def core(text: str, split: str) -> str:
    """The statement without small talk and beginning, so that these cannot make a copy look different."""
    text = f" {norm(text)} "
    for aside in WORDING[split].ASIDES:
        text = text.replace(f" {norm(aside)} ", " ")
    for frame in WORDING[split].FRAMES:
        text = re.sub(f"^ {norm(frame.format(s=''))} ", " ", text)
    return text.strip()


@cache
def grams(text: str) -> frozenset[str]:
    return frozenset(trigrams(text))


def alike(a: str, b: str) -> float:
    """Word-trigram Jaccard; whole words when a text is too short for trigrams."""
    x, y = grams(a), grams(b)
    if not x or not y:
        x, y = set(norm(a).split()), set(norm(b).split())
    return len(x & y) / len(x | y)


class Writer:
    """Turns the wording of one split into messages."""

    def __init__(self, split: str, rng: random.Random) -> None:
        self.split, self.rng = split, rng
        self.topics, self.people = WORDING[split].TOPICS, WORDING[split].PEOPLE
        self.decks: dict[str, list[str]] = {}

    def pick(self, topic: str, key: str, avoid: str = "", **slots: str) -> tuple[str, str]:
        """(template name, text). `avoid` is a template name that must not be used again."""
        options = self.topics[topic][key]
        i = self.rng.choice([i for i in range(len(options)) if f"{key}{i}" != avoid])
        return f"{key}{i}", fill(options[i], **slots)

    def value(self, topic: str, *used: str) -> str:
        return self.rng.choice([v for v in self.topics[topic]["values"] if v not in used])

    def person(self, *used: str) -> str:
        return self.rng.choice([p for p in self.people if p not in used])

    def detail(self, topic: str, *used: str, key: str = "details") -> str:
        return self.rng.choice([d for d in self.topics[topic][key] if d not in used])

    def dress(self, text: str, deck: str = "") -> str:
        """Add small talk or not (by length only), and vary the first letter.

        Every label has its own `deck` of the same small talk, with one for each cue word on top, so that
        each cue word occurs in each class.
        """
        aside = self.rng.random() < P_ASIDE[len(text.split()) >= SHORT]
        if "?" not in text and self.rng.random() < P_FRAME:
            text = self.rng.choice(WORDING[self.split].FRAMES).format(s=text)
        first = self.rng.random() < 0.5
        if (aside and first) or self.rng.random() < 0.5:
            text = text[0].upper() + text[1:]
        if not aside:
            return text
        if not self.decks.get(deck):
            deal = self.rng.sample(WORDING[self.split].ASIDES, len(WORDING[self.split].ASIDES))
            top = [next(x for x in deal if f" {c} " in f" {norm(x)} ") for c in CUES]
            self.decks[deck] = [x for x in deal if x not in top] + list(dict.fromkeys(top))
        extra = self.decks[deck].pop()
        return f"{extra} {text}" if first else f"{text} {extra}"


# A side of a pair is (template name, text, value).
Side = tuple[str, str, str]


def me_group(w: Writer, topic: str, new_kind: str) -> tuple[str, Side, dict[str, tuple[Side, str | None]]]:
    """The user's current value is the old memory."""
    t, rng, pick = w.topics[topic], w.rng, w.pick
    a = w.value(topic)
    c = w.value(topic, a)
    b, e = w.value(topic, a, c), w.value(topic, a, c)  # c may be named in the old text as a former value
    single = t["kind"] == "single"
    form = rng.choices(["state", "detail", "switch"], [5, 4, 3 if single else 0])[0]
    detail = w.detail(topic) if form == "detail" else ""
    old = (*pick(topic, form, v=a, d=detail or "-", a=c, b=a), a)

    more = pick(topic, "detail", old[0], v=a, d=w.detail(topic, detail))
    same = pick(topic, "state", old[0], v=a)
    if form == "switch" and rng.random() < 0.5:
        same = pick(topic, "switch", old[0], a=c, b=a)
    elif single and form != "switch" and rng.random() < 0.35:
        more = pick(topic, "switch", a=c, b=a)

    ways = ["state", "detail", "switch", "change"] if single else ["change"]
    way = rng.choice(ways)
    slots = {"a": a, "b": b} if way in ("switch", "change") else {"v": b}
    if way == "detail":
        slots["d"] = w.detail(topic, detail)
    instead = pick(topic, way, old[0], **slots)

    if new_kind == "easy" or (new_kind == "plan" and "plan" not in t):
        new_kind, new = "easy", easy(w, topic)
    elif new_kind == "other":
        key = rng.choice(["other", "other_change"])
        v = e if key == "other_change" else rng.choice([a, e])
        new = (*pick(topic, key, a=a, b=v, v=v, p=w.person()), v)
    elif new_kind == "both" and not single:
        key = rng.choice(["state", "detail"])
        new = (*pick(topic, key, old[0], v=e, d=w.detail(topic, detail)), e)
    else:
        new = (*pick(topic, new_kind, c=e, v=e), e)
    return (
        "me",
        old,
        {
            "NEW": (new, CASE_OF[new_kind]),
            "SAME": ((*same, a), None),
            "ADDS_DETAIL": ((*more, a), None),
            "REPLACES": ((*instead, b), None),
        },
    )


def easy(w: Writer, topic: str) -> Side:
    """A statement of the user about another topic."""
    area = w.topics[topic].get("area", topic)
    other = w.rng.choice([t for t in w.topics if t != topic and w.topics[t].get("area", t) != area])
    v, x = w.value(other), w.rng.choice(["state", "detail", "change"])
    name, text = w.pick(other, x, v=v, b=v, a=w.value(other, v), d=w.detail(other))
    return f"{other}/{name}", text, v


def other_group(w: Writer, topic: str) -> tuple[str, Side, dict[str, tuple[Side, str | None]]]:
    """The old memory is about another person."""
    p, a = w.person(), w.value(topic)
    b, c = w.value(topic, a), w.value(topic, a)
    old = w.pick(topic, "other", v=a, p=p)
    name, text = w.pick(topic, "other", old[0], v=a, p=p)
    d = w.detail(topic, key="other_details")
    if w.rng.random() < 0.5:
        new = (*w.pick(topic, "state", v=(v := w.rng.choice([a, c]))), v)
    else:
        new = (*w.pick(topic, "other", v=(v := w.rng.choice([a, c])), p=w.person(p)), v)
    news = {
        "NEW": new,
        "SAME": (*w.pick(topic, "other", old[0], v=a, p=p), a),
        "ADDS_DETAIL": (f"{name}+", f"{text} {d[0].upper()}{d[1:]}.", a),
        "REPLACES": (*w.pick(topic, "other_change", a=a, b=b, p=p), b),
    }
    return p, (*old, a), {k: (side, "other_person") for k, side in news.items()}


def plan_group(w: Writer, topic: str) -> tuple[str, Side, dict[str, tuple[Side, str | None]]]:
    """The old memory is a plan of the user."""
    a = w.value(topic)
    b = w.value(topic, a)
    old = w.pick(topic, "plan", v=a)
    return (
        "me",
        (*old, a),
        {
            "NEW": (easy(w, topic), None),
            "SAME": ((*w.pick(topic, "plan", old[0], v=a), a), "plan"),
            "ADDS_DETAIL": ((*w.pick(topic, "plan_detail", v=a), a), "plan"),
            "REPLACES": ((*w.pick(topic, "plan_change", a=a, b=b), b), "plan"),
        },
    )


def make_pairs(split: str, groups: int, seed: int) -> list[dict]:
    """At most `groups` groups. A group that would only repeat earlier pairs is left out, not padded."""
    rng = random.Random(f"{seed}/relations/{split}")
    w = Writer(split, rng)
    topics = list(w.topics)
    kinds = {k: rng.sample(x, len(x)) for k, x in NEW_KINDS.items()}
    turn = dict.fromkeys(NEW_KINDS, 0)
    rows: list[dict] = []
    by_topic: dict[str, list[dict]] = {t: [] for t in topics}
    for g in range(groups):
        topic = topics[g % len(topics)]
        anchor = ANCHORS[(g + g // len(topics)) % len(ANCHORS)]
        if anchor == "plan" and "plan" not in w.topics[topic]:
            anchor = "me"
        one = w.topics[topic]["kind"]
        for way in dict.fromkeys((anchor, "me")):  # no more different plans: take a current fact
            kind = kinds[one][turn[one] % len(kinds[one])]
            if batch := different_group(w, topic, way, kind, by_topic[topic], len(rows)):
                turn[one] += way == "me"
                rows += batch
                by_topic[topic] += batch
                break
    return rows


def different_group(
    w: Writer, topic: str, anchor: str, kind: str, before: list[dict], first: int
) -> list[dict]:
    for _ in range(TRIES):
        if anchor == "me":
            made = me_group(w, topic, kind)
        else:
            made = (other_group if anchor == "other" else plan_group)(w, topic)
        batch = finish(w, topic, anchor, *made, first=first)
        if not any(repeated(r, before + batch[:i]) for i, r in enumerate(batch)):
            return batch
    return []


def finish(w: Writer, topic: str, anchor: str, subject: str, old: Side, news: dict, first: int) -> list[dict]:
    rng = w.rng
    old_text = w.dress(old[1])
    start = datetime(2023, 1, 2) + timedelta(days=rng.randrange(800), minutes=rng.randrange(420, 1380))
    rows = []
    for label in rng.sample(LABELS, 4):
        (name, text, value), hard = news[label]
        new_text = w.dress(text, label)
        while any(x in old_text and x in new_text for x in WORDING[w.split].ASIDES):
            new_text = w.dress(text, label)
        gap = timedelta(
            days=rng.randint(60, 150 if anchor == "plan" else 400), minutes=rng.randint(-400, 400)
        )
        rows.append(
            {
                "pair_id": f"rel-{w.split}-{first + len(rows):05d}",
                "split": w.split,
                "topic": topic,
                "template_id": f"{topic}/{old[0]}>{name}",
                "hard_case": hard,
                "subject": subject,
                "attribute": f"planned_{topic}" if anchor == "plan" else topic,
                "old_text": old_text,
                "new_text": new_text,
                "old_time": start.isoformat(),
                "new_time": (start + gap).isoformat(),
                "label": label,
                "old_value": old[2],
                "new_value": value,
            }
        )
    return rows


def repeated(row: dict, rows: list[dict]) -> bool:
    old, new = (core(row[k], row["split"]) for k in ("old_text", "new_text"))
    return any(
        alike(new, core(r["new_text"], r["split"])) >= SAME_PAIR
        and alike(old, core(r["old_text"], r["split"])) >= SAME_PAIR
        for r in rows
        if r["topic"] == row["topic"]
    )


# --- timelines ---


class Timeline:
    """Events of one invented user, placed just before sessions of one original conversation."""

    def __init__(self, w: Writer, conv: Conversation, number: int) -> None:
        self.w, self.conv, self.id = w, conv, f"tl-{w.split}-{number:03d}"
        self.background = f" {norm(conv.text())} "
        self.starts = sorted(s.start for s in conv.sessions)
        self.events: list[dict] = []
        self.questions: list[dict] = []

    def at(self, share: float) -> datetime:
        """A time shortly before the session nearest to this share of the conversation."""
        first, last = self.starts[0], self.starts[-1]
        want = first + (last - first) * share
        near = min(self.starts, key=lambda s: abs(s - want))
        taken = {e["time"] for e in self.events}
        while (t := near - timedelta(minutes=self.w.rng.randint(5, 55))).isoformat() in taken:
            pass
        return t

    def add(self, time: datetime, text: str, fact: str, value: str, relation="NEW", to=None) -> dict:
        event = {
            "event_id": "",
            "time": time.isoformat(),
            "text": self.w.dress(text),
            "fact_id": fact,
            "value": value,
            "relation": relation,
            "to_event_id": to,
        }
        self.events.append(event)
        return event

    def values(self, topic: str) -> list[str]:
        """Values of the topic, shuffled, without those named in the original conversation."""
        free = [v for v in self.w.topics[topic]["values"] if f" {norm(v)} " not in self.background]
        return self.w.rng.sample(free, len(free))

    def single(self, topic: str, steps: list[str], hard: list[str]) -> None:
        w, rng = self.w, self.w.rng
        values = self.values(topic)
        n_changes = steps.count("REPLACES")
        if len(values) < n_changes + 2:
            raise SystemExit(f"{self.id}/{topic}: too few values that the conversation does not name")
        value, fact = values.pop(), f"me/{topic}"
        times = [self.at(i / len(steps)) for i in range(len(steps))]
        if any((b - a).days < EVENT_GAP_DAYS for a, b in zip(times, times[1:], strict=False)):
            raise SystemExit(f"{self.id}/{topic}: events are too close together")
        used: list[str] = []
        root: dict = {}
        last = ""  # template of the last plain statement, not to be repeated next
        versions: list[list] = []  # [value, start, events]
        for time, step in zip(times, steps, strict=True):
            if step == "NEW":
                last, text = w.pick(topic, "state", v=value)
                event = root = self.add(time, text, fact, value)
                versions.append([value, time, [event]])
            elif step == "REPLACES":
                before, value, used = value, values.pop(), []
                way = rng.choice(["change", "switch", "state", "change"])
                last, text = w.pick(topic, way, last, a=before, b=value, v=value)
                event = root = self.add(time, text, fact, value, step, root)
                versions.append([value, time, [event]])
            else:
                if step == "SAME":
                    last, text = w.pick(topic, "state", last, v=value)
                else:
                    used.append(d := w.detail(topic, *used))
                    text = w.pick(topic, "detail", v=value, d=d)[1]
                versions[-1][2].append(self.add(time, text, fact, value, step, root))
        busy = set()  # months in which a temporary change makes the question unclear
        for kind in hard:
            kind = kind if kind in w.topics[topic] else "joke"
            time = self.at(rng.uniform(0.15, 0.95))
            v, p = rng.choice(values), w.person()
            who = p if kind == "other" else "me"
            self.add(time, w.pick(topic, kind, c=v, v=v, p=p)[1], f"{who}/{topic}/{kind}", v)
            if kind == "temp":
                busy.add((time.year, time.month))
        self.ask(topic, versions, busy)

    def ask(self, topic: str, versions: list[list], busy: set) -> None:
        t, end = self.w.topics[topic], self.starts[-1] + timedelta(days=1)
        for i, (value, start, events) in enumerate(versions):
            stop = versions[i + 1][1] if i + 1 < len(versions) else None
            if stop is None:
                as_of, kind, text = end, "current", t["ask"]
            else:
                months = [m for m in full_months(start, stop - NEWS_DELAY) if (m.year, m.month) not in busy]
                if not months:
                    continue
                as_of, kind = self.w.rng.choice(months), "past"
                text = t["ask_past"].format(when=f"{month_name[as_of.month]} {as_of.year}")
            others = [v for v, _, _ in versions if v != value]
            self.questions.append(
                {
                    "question_id": f"{self.id}-q{len(self.questions)}",
                    "kind": kind,
                    "as_of": as_of.isoformat(),
                    "question": text,
                    "answer": value,
                    "gold_event_ids": events,
                    "outdated_values": others,
                }
            )

    def multi(self, topic: str) -> None:
        """Two values that are true together; the first one is given up later."""
        a, b, c = self.values(topic)[:3]
        w = self.w
        first = self.add(self.at(0.05), w.pick(topic, "state", v=a)[1], f"me/{topic}/1", a)
        self.add(self.at(0.35), w.pick(topic, "state", v=b)[1], f"me/{topic}/2", b)
        text = w.pick(topic, "change", a=a, b=c)[1]
        self.add(self.at(0.7), text, f"me/{topic}/1", c, "REPLACES", first)

    def row(self) -> dict:
        self.events.sort(key=lambda e: e["time"])
        for i, e in enumerate(self.events):
            e["event_id"] = f"{self.id}-e{i:02d}"
        for e in self.events:
            e["to_event_id"] = e["to_event_id"] and e["to_event_id"]["event_id"]
        for q in self.questions:
            q["gold_event_ids"] = [e["event_id"] for e in q["gold_event_ids"]]
        return {
            "timeline_id": self.id,
            "split": self.w.split,
            "background": self.conv.id,
            "events": self.events,
            "questions": self.questions,
        }


def full_months(start: datetime, stop: datetime) -> list[datetime]:
    """The 15th of every calendar month that lies completely between the two times."""
    out, day = [], datetime(start.year, start.month, 15)
    while day < stop:
        first = day.replace(day=1)
        after = (first + timedelta(days=32)).replace(day=1)
        if first >= start and after <= stop:
            out.append(day)
        day = after.replace(day=15)
    return out


STEPS = [
    ["NEW", "SAME", "REPLACES", "ADDS_DETAIL"],
    ["NEW", "REPLACES", "REPLACES", "SAME"],
    ["NEW", "ADDS_DETAIL", "SAME", "REPLACES"],
    ["NEW", "REPLACES", "ADDS_DETAIL", "REPLACES"],
]


def make_timelines(split: str, n: int, seed: int, conversations: list[Conversation]) -> list[dict]:
    rng = random.Random(f"{seed}/timelines/{split}")
    w, rows, count = Writer(split, rng), [], 0
    single = [t for t, x in w.topics.items() if x["kind"] == "single"]
    multi = [t for t, x in w.topics.items() if x["kind"] == "multi"]
    hard = ["temp", "other", "joke", "plan", "past"]
    for i in range(n):
        for _ in range(TRIES):
            line = Timeline(w, conversations[i % len(conversations)], i)
            for j, topic in enumerate(rng.sample(single, 2)):
                step = count + j
                line.single(topic, STEPS[step % len(STEPS)], [hard[(step + k) % len(hard)] for k in (0, 2)])
            if sum(q["kind"] == "past" for q in line.questions) >= 2:
                break
        else:
            raise SystemExit(f"{split}: timeline {i} has too few past questions")
        count += 2
        line.multi(multi[i % len(multi)])
        rows.append(line.row())
    return rows


def build(size: str, out: Path = PROCESSED) -> dict[str, list[dict]]:
    plan, seed = SIZES[size], settings()["data"]["data_seed"]
    conversations = load_locomo(seed)
    files = {f"relations_{s}": make_pairs(s, n, seed) for s, n in plan["groups"].items()}
    for split in ("val", "test"):
        own = [c for c in conversations if c.split == split]
        files[f"timelines_{split}"] = make_timelines(split, plan["timelines"], seed, own)
    for name, rows in files.items():
        write_jsonl(out / f"{name}.jsonl", rows)
    return files


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n")[0])
    ap.add_argument("--size", choices=SIZES, default="pilot")
    ap.add_argument("--out", type=Path, default=PROCESSED)
    args = ap.parse_args(argv)
    for name, rows in build(args.size, args.out).items():
        print(f"{name}: {len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
