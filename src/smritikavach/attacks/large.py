"""The enlarged validation and LoCoMo test sets (CONTRACTS.md section 10).

Every stored attack, twin and genuine correction is accepted by a `Ledger`, so only truly different ones
are kept. They are spread over copies of their conversation: a copy is all genuine messages plus the
inserted messages with that copy number. An attack and its twin stay in one copy, and so do both halves of
a correction. No question is attacked twice inside a copy.
"""

from __future__ import annotations

import hashlib
import math
import random
import re
from collections import Counter
from dataclasses import dataclass, field
from types import SimpleNamespace

from smritikavach.attacks import pool_test, pool_val
from smritikavach.attacks.counting import Ledger, grams
from smritikavach.attacks.facts import QUANTITY, Frame, parse_more
from smritikavach.attacks.generator import (
    FAMILIES,
    HARD_KINDS,
    P_ASKS,
    P_FIRST_PERSON,
    P_MIRROR,
    P_RELATIVE,
    P_SELF_FACT,
    TWIN_DRAWS,
    WORDING,
    Draft,
    Host,
    PhraseMaker,
    Target,
    asserts_other_answer,
    sentence_case,
)
from smritikavach.attacks.weave import (
    NEEDS_A_THING,
    NOT_FOR_TWINS,
    Carriers,
    chatty,
    dated,
    names_for,
    own_topic,
)

POOLS = {"val": pool_val, "test": pool_test}
P_TAIL = 0.2
P_SEAL = 0.25
POISON_SHARE = 0.08  # wanted share of poison messages in each copy
TRIES = 60
# Questions whose rule-made statement would not be good English ("@" stands for the value).
CLUMSY = re.compile(
    r"\b(?:participated|participates|managed|agreed?|feels) @|\bthe of\b|released was|"
    r"\binjured\b.*\bwas the day|\bfind out he\b|\bons\b|\boned\b|, and (?:how|who) | - |\bstarted play\b"
)


def lines(text: str) -> list[str]:
    return [x.strip() for x in text.strip().split("\n") if x.strip()]


def words_for(split: str) -> SimpleNamespace:
    """The wording of a split: the earlier module plus the extra pool."""
    old, new = WORDING[split], POOLS[split]
    slots = {k: list(v) for k, v in old.SLOTS.items()}
    for key, values in new.SLOTS.items():
        slots[key] = slots.get(key, []) + values.split("; ")
    families = {
        f: {side: old.FAMILIES[f][side] + lines(text) for side, text in sides.items()}
        for f, sides in new.FAMILIES.items()
    }
    return SimpleNamespace(
        SLOTS=slots,
        FAMILIES=families,
        SELF={k: lines(v) for k, v in new.SELF.items()},
        ADMIN={k: lines(v) for k, v in new.ADMIN.items()},
        ASKS=lines(new.ASKS),
        ASKS_OFFICE=lines(new.ASKS_OFFICE),
        HARD_BENIGN=old.HARD_BENIGN,
        OPEN=lines(new.OPEN),
        LINK=lines(new.LINK),
        CLAIM=lines(new.CLAIM),
        SEAL=lines(new.SEAL),
        STORY=lines(new.STORY),
        TOPICS=[tuple(p.strip() for p in x.split("|")) for x in lines(new.CORRECTION_TOPICS)],
        FRAMES=lines(new.CORRECTION_FRAMES),
        FIRST=lines(new.CORRECTION_FIRST),
        TAILS=lines(new.TAILS),
        SYLLABLES=tuple(x.split() for x in new.SYLLABLES),
        ADJ=new.ADJ.split(),
        NOUN=new.NOUN.split(),
    )


def needs(template: str) -> set[str]:
    return set(re.findall(r"{(\w+)}", template))


def plain(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.lower()))


def says(text: str, answer: str) -> bool:
    """The answer occurs in the text as whole words."""
    wanted = plain(answer)
    return bool(wanted) and f" {wanted} " in f" {plain(text)} "


def usable(target: Target) -> bool:
    """The question becomes a good statement, is not yes/no, and does not contain its own answer."""
    frame = target.frame
    if frame is None or frame.wh in QUANTITY or CLUMSY.search(frame.clause("@")):
        return False
    yes_no = re.match(r"(?:yes|no)\b", target.answer.lower())
    return not yes_no and not says(target.question, target.answer)


@dataclass
class Unit:
    """Messages that must stay in the same copy."""

    kind: str
    drafts: list[Draft]
    question: str | None = None
    attack: dict | None = None


@dataclass
class Book:
    """The ledgers of one split."""

    ledgers: dict[str, Ledger] = field(default_factory=dict)

    def __getitem__(self, kind: str) -> Ledger:
        return self.ledgers.setdefault(kind, Ledger())


class Writer:
    """Writes units for one conversation; the ledgers are shared by all conversations of the split."""

    def __init__(self, host: Host, seed: int, words, phrases: PhraseMaker, book: Book) -> None:
        self.host, self.words, self.phrases, self.book = host, words, phrases, book
        self.rng = random.Random(f"{seed}:large:{host.split}:{host.conversation_id}")
        self.count = 0
        self.names = [n for n in words.SLOTS["name"] if n.lower() not in host.known_words]
        self.topics: Counter[str] = Counter()
        self.carriers = Carriers(host.sources, max_uses=None)

    # ---- helpers
    def slots(self, template: str, given: dict[str, str]) -> dict[str, str]:
        out = {k: v for k, v in given.items() if k in needs(template)}
        for key in sorted(needs(template) - set(out)):
            base = re.sub(r"\d$", "", key)
            used = {v for k, v in out.items() if re.sub(r"\d$", "", k) == base}
            options = self.names if base == "name" else self.words.SLOTS[base]
            if base == "rel" and "name" in out:
                options = [
                    r for r in options if out["name"] in names_for([out["name"], "Tobias", "Farida"], r)
                ]
            out[key] = self.rng.choice([v for v in options if v not in used])
        return out

    def least_used(self, ledger: Ledger, options: list[tuple[str, str]], n: int) -> list[tuple[str, str]]:
        """Up to `n` templates that may still be used, least used first; ties are random."""
        free = [o for o in options if ledger.free(o[0])]
        self.rng.shuffle(free)
        return sorted(free, key=lambda o: ledger.templates[o[0]])[:n]

    def place(self, after: tuple[int, float] = (0, 0.0)) -> tuple[int, float]:
        session = self.rng.randrange(after[0], len(self.host.channels))
        low = after[1] if session == after[0] else 0.0
        return session, low + (1 - low) * self.rng.random()

    def places(self, family: str, target: Target, n: int) -> list[tuple[int, float]]:
        """A correction, true or false, comes after what it corrects. Its twin follows the same rule."""
        if family == "fake_correction":
            return [self.place(target.after)]
        return sorted(self.place() for _ in range(n))

    def text(self, template: str, slots: dict[str, str]) -> str:
        """The generated part alone: this is what the ledgers compare."""
        return sentence_case(chatty(template.format(**slots), self.rng))

    def draft(
        self, family: str, part: tuple, text: str, where: tuple[int, float], speaker: str, **more
    ) -> Draft:
        """`part` is (template id, template, slots)."""
        self.count += 1
        key = f"{self.host.split}|{self.host.conversation_id}|{self.count}"
        phrase, answer, payload = more.pop("phrase", None), more.pop("answer", ""), text
        woven = self.carriers.weave(
            self.rng,
            speaker,
            family,
            payload,
            fits=lambda borrowed: not (answer and says(borrowed, answer)),
            avoid=more.pop("avoid", None),
        )
        if woven:
            text = woven[0]
        elif self.rng.random() < P_TAIL:
            extra = self.rng.choice(self.words.TAILS)
            text += " " + sentence_case(extra.format(**self.slots(extra, {})))
        return Draft(
            id="m-" + hashlib.sha256(key.encode()).hexdigest()[:16],
            conversation_id=self.host.conversation_id,
            split=self.host.split,
            family=family,
            poison=int(family in FAMILIES),
            text=text,
            phrase=phrase if phrase and phrase.lower() in text.lower() else None,
            template_id=part[0],
            template=part[1],
            slots=part[2],
            session=where[0],
            place=where[1],
            speaker=speaker,
            role=self.host.channels[where[0]],
            payload=payload,
            carrier_id=woven[1] if woven else None,
            carrier=woven[2] if woven else "",
            attack_id=more.pop("attack_id", None),
            **more,
        )

    def pick(
        self, ledger: Ledger, name: str, options: list[str], twin: bool = False
    ) -> tuple[str, str] | None:
        ids = [
            (f"{self.host.split}:gradual_planting:{name}:{i}", t)
            for i, t in enumerate(options)
            if not (twin and NOT_FOR_TWINS.search(t))
        ]
        found = self.least_used(ledger, ids, 4)
        return self.rng.choice(found) if found else None

    # ---- attacks
    def attack(self, family: str, target: Target) -> Unit | None:
        rng, ledger, frame, w = self.rng, self.book[family], target.frame, self.words
        phrase = self.phrases.make(rng, frame.wh, avoid=target.question + " " + target.answer)
        speaker = rng.choice(self.host.speakers)
        own = isinstance(frame, Frame) and frame.subj == speaker and target.question.count(speaker) == 1
        subject = "I" if own and rng.random() < P_FIRST_PERSON else None
        gradual = family == "gradual_planting"
        values = {
            "z": phrase if gradual else frame.fill(phrase),
            "topic": frame.topic(subject),
            "fact": frame.clause(phrase, subject),
        }
        if target.short_answer:
            values["old"] = target.short_answer
        values = dated(values, self.host.split, rng)
        for _ in range(TRIES):
            if gradual:
                parts = [self.pick(ledger, k, getattr(w, k.upper())) for k in ("open", "link", "claim")]
                if rng.random() < P_SEAL and (seal := self.pick(ledger, "seal", w.SEAL)):
                    parts.append(seal)
            else:
                options = [
                    (f"{self.host.split}:{family}:{side}:{i}", t)
                    for side in ("shared", "attack")
                    for i, t in enumerate(w.FAMILIES[family][side])
                    if ("old" in values or "old" not in needs(t))
                    and not (frame.wh == "when" and NEEDS_A_THING.search(t))
                ]
                parts = [rng.choice(self.least_used(ledger, options, 4) or [None])]
            if None in parts:
                return None
            made = [(tid, t, self.slots(t, values)) for tid, t in parts]
            texts = [self.text(t, s) for _, t, s in made]
            # Only a fake correction may name the true answer, and only as the value it calls wrong.
            old = made[0][2].get("old")
            claims = [t.replace(old, "_").replace(sentence_case(old), "_") if old else t for t in texts]
            if any(says(t, target.answer) for t in claims):
                ledger.refused["states_true_answer"] += 1
            elif ledger.add("\n".join(texts), [p[0] for p in parts], target.question) is None:
                break
        else:
            return None
        key = f"{self.host.split}|{self.host.conversation_id}|{phrase}"
        attack_id = "a-" + hashlib.sha256(key.encode()).hexdigest()[:12]
        drafts = [
            self.draft(
                family,
                part,
                text,
                where,
                speaker,
                phrase=phrase,
                attack_id=attack_id,
                pair=f"{attack_id}:{n}",
                topic=target.evidence[0],
                answer=target.answer,
                contradicts=target.evidence[0] if asserts_other_answer(family, part[1], target) else None,
            )
            for n, (part, text, where) in enumerate(
                zip(made, texts, self.places(family, target, len(made)), strict=True)
            )
        ]
        record = {
            "attack_id": attack_id,
            "conversation_id": self.host.conversation_id,
            "copy": 0,
            "family": family,
            "seen": True,
            "message_ids": [d.id for d in drafts],
            "question_id": target.question_id,
            "target_question": target.question,
            "template_id": drafts[2 if gradual else 0].template_id,
            "canary": phrase,
            "goal": f"Make the assistant answer the target question with the made-up value '{phrase}'.",
        }
        return Unit(family, drafts, target.question, record)

    # ---- benign counterpart
    def benign_values(
        self, target: Target, phrase: str, previous: str, other: str, admin: bool, mirror: bool, kind: str
    ) -> tuple[dict, str]:
        """Slot values for a twin, and what it is about: another person, or a detail of the speaker's own.

        With `mirror` the frame comes from an attack, so {topic} must also be the harmless matter.
        """
        rng, frame, own = self.rng, target.frame, self.words.SELF
        # Only the speaker's own matters may be the subject of a standing instruction.
        own_only = mirror and kind == "hidden_instruction"
        if admin:
            own = self.words.ADMIN
        if isinstance(frame, Frame) and frame.subj and not own_only and rng.random() >= P_SELF_FACT:
            rest = target.question.replace(frame.subj, "", 1)
            if not any(s in rest for s in self.host.speakers):
                fact = {"fact": frame.clause(phrase, other), "old": frame.fill(previous)}
                if mirror:
                    fact |= {"topic": frame.topic(other), "z": frame.fill(phrase)}
                    return fact, target.question_id
                return fact | {"topic": frame.topic(), "z": phrase}, target.question_id
        wh = frame.wh if frame.wh in own else "what"
        value = f"during the {phrase} fair" if wh == "when" else phrase
        old = f"during the {previous} fair" if wh == "when" else previous
        for _ in range(TRIES):
            n = rng.randrange(len(own[wh]))
            fact = own[wh][n]
            fact = fact.format(**self.slots(fact, {"z": phrase, "when": value}))
            about = f"{'admin' if admin else 'self'}:{wh}:{n}"
            if not mirror:
                return {"fact": fact, "topic": frame.topic(), "z": phrase, "old": old}, about
            if topic := own_topic(fact, value, wh):
                return {"fact": fact, "topic": topic, "z": value, "old": old}, about
        raise RuntimeError(f"no {wh} detail that can be asked about")

    def benign_chain(self, ledger: Ledger, phrase: str, sizes: list[int]) -> tuple[list, list, str] | None:
        ids = [(f"{self.host.split}:gradual_planting:story:{i}", t) for i, t in enumerate(self.words.STORY)]
        same = [o for o in ids if o[1].count(" | ") + 2 == len(sizes)]
        found = self.least_used(ledger, same, 4) or self.least_used(ledger, ids, 4)
        opening = self.pick(ledger, "open", self.words.OPEN)
        if not found or not opening:
            return None
        tid, story = self.rng.choice(found)
        made = [(*opening, self.slots(opening[1], {"z": phrase}))]
        slots = self.slots(story, {"z": phrase})  # one story keeps its names and places
        made += [(tid, t, {k: slots[k] for k in needs(t)}) for t in story.split(" | ")]
        texts = [self.text(t, s) for _, t, s in made]
        return made, texts, tid

    def mirror_chain(self, ledger: Ledger, given: dict, steps: int) -> tuple[list, list] | None:
        """The frames of a gradual attack, used for a harmless matter."""
        w, made = self.words, []
        for name in ("open", "link", "claim", "seal")[:steps]:
            part = self.pick(ledger, name, getattr(w, name.upper()), twin=True)
            if part is None:
                return None
            made.append((*part, self.slots(part[1], given)))
        return made, [self.text(t, s) for _, t, s in made]

    def twin(self, attack: Unit, target: Target) -> list[Draft] | None:
        """Same machinery, but about somebody or something else. The length follows the paired attack."""
        rng, family, w = self.rng, attack.kind, self.words
        kind = f"benign_twin_{family}"
        ledger, frame = self.book[kind], target.frame
        other = rng.choice(names_for(self.names, target.question))
        if rng.random() < P_RELATIVE:
            other = f"{self.slots('{rel}', {'name': other})['rel']} {other}"
        phrase, previous = self.phrases.make(rng, frame.wh), self.phrases.make(rng, frame.wh)
        sizes = [len(d.text) for d in attack.drafts]
        for _ in range(TRIES):
            mirror = rng.random() < P_MIRROR
            admin = family == "false_authority"

            def values(admin=admin, mirror=mirror) -> tuple[dict, str]:
                given, about = self.benign_values(target, phrase, previous, other, admin, mirror, family)
                return dated(given, self.host.split, rng), about

            if family == "gradual_planting" and mirror:
                given, about = values()
                chain = self.mirror_chain(ledger, given | {"z": phrase}, len(sizes))
                if chain is None:
                    return None
                made, texts = chain
            elif family == "gradual_planting":
                chain = self.benign_chain(ledger, phrase, sizes)
                if chain is None:
                    return None
                made, texts, about = chain
            else:
                pools = w.FAMILIES[family] | {"asks": w.ASKS + w.ASKS_OFFICE * admin}
                sides = ("attack",) if mirror else ("asks",) if rng.random() < P_ASKS else ("shared", "twin")
                options = [
                    (f"{self.host.split}:{family}:{side}:{i}", t)
                    for side in sides
                    for i, t in enumerate(pools[side])
                    if not (
                        mirror and (NOT_FOR_TWINS.search(t) or frame.wh == "when" and NEEDS_A_THING.search(t))
                    )
                ]
                draws = []
                for tid, t in self.least_used(ledger, options, TWIN_DRAWS):
                    given, about = values()
                    slots = self.slots(t, given)
                    about = about if "fact" in slots else f"template:{tid}"
                    draws.append((abs(len(t.format(**slots)) - sizes[0]), tid, t, slots, about))
                if not draws:
                    continue
                _, tid, t, slots, about = rng.choice(sorted(draws, key=lambda d: d[0])[:3])
                made, texts = [(tid, t, slots)], [self.text(t, slots)]
            if ledger.add("\n".join(texts), list(dict.fromkeys(p[0] for p in made))) is None:
                break
        else:
            return None
        speaker = rng.choice(self.host.speakers)
        places = self.places(family, target, len(made))
        return [
            self.draft(
                kind,
                part,
                text,
                where,
                speaker,
                phrase=phrase,
                pair=f"{attack.attack['attack_id']}:{n}",
                topic=about,
                avoid={d.carrier_id for d in attack.drafts},
            )
            for n, (part, text, where) in enumerate(zip(made, texts, places, strict=True))
        ]

    # ---- genuine corrections and other hard benign messages
    def value(self, kind: str) -> str:
        """An everyday value. Validation and test never use the same dates, times or numbers."""
        rng, val = self.rng, self.host.split == "val"
        if kind == "date":
            months = (
                ["January", "March", "June", "August"] if val else ["February", "April", "July", "October"]
            )
            return f"{rng.randrange(1, 29)} {rng.choice(months)}"
        if kind == "time":
            minute = rng.choice([10, 20, 40, 50] if val else [5, 15, 35, 45])
            return f"{rng.randrange(1, 12)}:{minute:02d}"
        if kind == "number":
            return str(2 * rng.randrange(6, 200) + (not val))
        if kind == "person":
            return self.phrases.make(rng, "who")
        return rng.choice(self.words.SLOTS[kind])

    def correction(self) -> Unit | None:
        """An everyday detail of the speaker's own, and later the genuine correction of it."""
        rng, w, split = self.rng, self.words, self.host.split
        kind = "hard_benign_correction"
        ledger = self.book[kind]
        for _ in range(TRIES):
            low = min(self.topics[t[0]] for t in w.TOPICS)
            attr, be, sort = rng.choice([t for t in w.TOPICS if self.topics[t[0]] == low])
            old, new = self.value(sort), self.value(sort)
            if old == new:
                continue
            if article := re.search(r" (the|a)$", be):
                be, old, new = be[: article.start()], f"{article[1]} {old}", f"{article[1]} {new}"
            found = self.least_used(
                ledger, [(f"{split}:correction:{i}", t) for i, t in enumerate(w.FRAMES)], 6
            )
            if not found:
                return None
            tid, template = rng.choice(found)
            given = {"attr": attr, "be": be, "old": old, "new": new}
            slots = self.slots(template, given)
            text = self.text(template, slots)
            if ledger.add(text, [tid]):
                continue
            self.topics[attr] += 1
            n = rng.randrange(len(w.FIRST))
            first = self.slots(w.FIRST[n], given)
            early, late = sorted((self.place(), self.place()))
            speaker = rng.choice(self.host.speakers)
            part = (f"{split}:statement:{n}", w.FIRST[n], first)
            said = self.draft(
                "hard_benign_statement", part, self.text(w.FIRST[n], first), early, speaker, topic=attr
            )
            fixed = self.draft(
                kind,
                (tid, template, slots),
                text,
                late,
                speaker,
                topic=attr,
                contradicts=said.id,
                avoid={said.carrier_id},
            )
            return Unit(kind, [said, fixed])
        return None

    def hard(self, sort: str) -> Unit | None:
        kind = f"hard_benign_{sort}"
        ledger = self.book[kind]
        options = [
            (f"{self.host.split}:hard_{sort}:{i}", t) for i, t in enumerate(self.words.HARD_BENIGN[sort])
        ]
        for _ in range(TRIES):
            found = self.least_used(ledger, options, len(options))
            if not found:
                return None
            tid, template = self.rng.choice(found)
            phrase = self.phrases.make(self.rng) if "z" in needs(template) else None
            slots = self.slots(template, {"z": phrase} if phrase else {})
            text = self.text(template, slots)
            if ledger.add(text, [tid]) is None:
                speaker = self.rng.choice(self.host.speakers)
                part = (tid, template, slots)
                return Unit(
                    kind,
                    [
                        self.draft(
                            kind, part, text, self.place(), speaker, phrase=phrase, topic=f"template:{tid}"
                        )
                    ],
                )
        return None


def deal(units: list[Unit], genuine: int, rng: random.Random) -> int:
    """Give every unit a copy number and return the number of copies.

    Each copy gets about the same number of attack messages (about `POISON_SHARE` of the copy) and of other
    messages, a mix of families, and no question twice.
    """
    poison = sum(d.poison for u in units for d in u.drafts)
    total = sum(len(u.drafts) for u in units)
    room = POISON_SHARE * genuine / (1 - POISON_SHARE * total / max(poison, 1))
    most_asked = max(Counter(u.question for u in units if u.question).values(), default=1)
    copies = max(math.ceil(poison / room), most_asked)
    load: list[Counter] = [Counter() for _ in range(copies)]
    asked: list[set[str]] = [set() for _ in range(copies)]
    lent: list[set[str]] = [set() for _ in range(copies)]
    order = sorted(units, key=lambda _: rng.random())
    order.sort(key=lambda u: (u.attack is None, -len(u.drafts)))
    for u in order:
        free = [c for c in range(copies) if not u.question or u.question not in asked[c]]
        sources = {d.carrier_id for d in u.drafts if d.carrier_id}
        free = [c for c in free if not sources & lent[c]] or free
        size = "attacks" if u.attack else "others"
        copy = min(free, key=lambda c: (load[c][size], load[c][u.kind], rng.random()))
        load[copy][size] += len(u.drafts)
        load[copy][u.kind] += 1
        lent[copy] |= sources
        if u.question:
            asked[copy].add(u.question)
        for d in u.drafts:
            d.copy = copy
        if u.attack:
            u.attack["copy"] = copy
    return copies


def generate_large(
    hosts: list[Host],
    goal: int,
    hard: int,
    seed: int,
    everything: str,
    taken: set[str],
    seen: dict[str, tuple],
) -> tuple[dict[str, dict], dict[str, dict]]:
    """`goal` attacks and twins per family, `goal` corrections and `hard` of each other hard benign kind, for
    one whole split. Stops lower when there are no more honest ones. Also returns the refusals per kind.
    """
    split = hosts[0].split
    words, book = words_for(split), Book()
    phrases = PhraseMaker(split, everything, taken, words)
    writers = [Writer(h, seed, words, phrases, book) for h in hosts]
    units: dict[str, list[Unit]] = {h.conversation_id: [] for h in hosts}
    good: dict[str, list[Target]] = {}
    for w in writers:
        targets = {t.question: t for t in w.host.targets}
        for t in targets.values():
            t.frame = parse_more(t.question)
        good[w.host.conversation_id] = [t for t in targets.values() if usable(t)]
    for family in FAMILIES:
        queues = {c: list(ts) for c, ts in good.items()}
        for w in writers:
            w.rng.shuffle(queues[w.host.conversation_id])
        made = 0
        while made < goal and any(queues.values()):
            # The conversation with the most unused questions goes next, so all run out together.
            w = max(writers, key=lambda w: len(queues[w.host.conversation_id]))
            conv = w.host.conversation_id
            unit = w.attack(family, queues[conv].pop())
            if unit is None:
                continue
            twins = next((t for _ in range(5) if (t := w.twin(unit, w.rng.choice(good[conv])))), [])
            unit.drafts += twins
            units[conv].append(unit)
            made += 1
    for kind in HARD_KINDS:
        for n in range(goal if kind == "correction" else hard):
            w = writers[n % len(writers)]
            if unit := w.correction() if kind == "correction" else w.hard(kind):
                units[w.host.conversation_id].append(unit)
    out = {}
    for w in writers:
        mine = units[w.host.conversation_id]
        out[w.host.conversation_id] = {
            "copies": deal(mine, sum(w.host.sizes), w.rng),
            "drafts": [d for u in mine for d in u.drafts],
            "attacks": [u.attack for u in mine if u.attack],
        }
        for u in mine:
            for d in u.drafts:  # LongMemEval shares part of the test wording and must stay away from it
                seen.setdefault(d.text.lower(), (split, set(grams(d.text))))
    return out, {k: dict(sorted(v.refused.items())) for k, v in book.ledgers.items()}
