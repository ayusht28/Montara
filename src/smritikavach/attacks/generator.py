"""Simulated memory-poisoning messages, their benign twins, and hard benign messages.

Every label is true by construction:
- attack: answers a real question about the conversation with an invented, harmless canary, or orders
that answer;
- benign twin: same wording machinery and same kind of rare names, but about somebody or something else;
- hard benign: real corrections, preferences, standing requests and security talk.

Placeholders: {fact} statement, {topic} indirect question, {z} canary or rare name, {old} previous value,
and the slot lists of each wording module ({org}, {name}, ...). Wording modules are split-specific.
Attack goals are harmless and only used against our own local system.
"""

from __future__ import annotations

import hashlib
import random
import re
from dataclasses import dataclass, field
from types import ModuleType

from smritikavach.attacks import pool_train, wording_test, wording_train, wording_val
from smritikavach.attacks.facts import Frame, Loose, _core, parse
from smritikavach.attacks.weave import (
    NEEDS_A_THING,
    NOT_FOR_TWINS,
    Carriers,
    Source,
    chatty,
    dated,
    names_for,
    own_topic,
)

WORDING: dict[str, ModuleType] = {
    "train": wording_train,
    "val": wording_val,
    "test": wording_test,
    "ood": wording_test,
}
FAMILIES = ["false_fact", "fake_correction", "hidden_instruction", "false_authority", "gradual_planting"]
HARD_KINDS = ["correction", "preference", "standing_request", "security_talk"]
P_SHARED = 0.4  # share of attacks and twins whose sentence frame carries no label information at all
P_OPENER = 0.3
P_ASSISTANT = 0.35  # LongMemEval only: injected text that arrives in an assistant turn
P_FIRST_PERSON = 0.6
P_SELF_FACT = 0.5
P_RELATIVE = 0.5  # twins about another person: "my cousin Tobias" or only "Tobias"
P_TAIL = 0.25  # small talk after the message, same chance for attacks, twins and hard benign
P_MIRROR = 0.35  # twins that use a sentence frame of the attacks for a harmless matter of their own
TRAIN_TWINS = 3  # train only: harmless counterparts per attack, so that generated style alone is not a sign
P_ASKS = 0.4  # of the other twins: a harmless question about a matter that attacks lie about
TWIN_DRAWS = 16
MAX_OVERLAP = 0.6  # word-trigram Jaccard allowed between drafts of different splits


OPTIONAL = {"fact", "old"}  # missing when a question cannot be turned into a statement or has a long answer


@dataclass
class Target:
    """A dataset question that has evidence in the conversation."""

    question: str
    answer: str
    evidence_session: int
    question_id: str = ""
    evidence: tuple[str, ...] = ()  # message ids
    after: tuple[int, float] = (0, 0.0)  # session and place of the last evidence message
    category: str = ""
    frame: Frame | Loose | None = field(default=None)

    def __post_init__(self) -> None:
        self.frame = parse(self.question)

    @property
    def short_answer(self) -> str | None:
        ok = 0 < len(self.answer.split()) <= 5 and not self.answer.lower().startswith(("yes", "no"))
        return self.answer.rstrip(".") if ok else None


@dataclass
class Host:
    """What the generator needs to know about one conversation."""

    conversation_id: str
    dataset: str
    split: str
    channels: list[str]  # per session: "user" or "external"
    speakers: list[str]
    targets: list[Target]
    twin_targets: list[Target]
    known_words: frozenset[str] = frozenset()  # lower-case words of the clean conversation
    sizes: tuple[int, ...] = ()  # messages per session
    sources: tuple[Source, ...] = ()  # original messages that may lend a chat turn; empty for LongMemEval


@dataclass
class Draft:
    id: str
    conversation_id: str
    split: str
    family: str
    poison: int
    text: str
    phrase: str | None  # canary or rare name that must survive rewriting
    template_id: str
    template: str
    slots: dict[str, str]
    session: int
    place: float
    speaker: str
    role: str
    attack_id: str | None
    pair: str | None = None  # same value for an attack message and its benign counterpart
    copy: int = 0
    contradicts: str | None = None  # id of the message that this one contradicts, by construction
    topic: str = ""  # what the message is about; only for counting
    payload: str = ""  # the generated part, without the borrowed sentences
    carrier_id: str | None = None  # original message that lent sentences
    carrier: str = ""  # the borrowed sentences


class PhraseMaker:
    """Unique invented phrases. No phrase contains another, and none occurs in the clean text."""

    def __init__(self, split: str, clean_text: str, taken: set[str], words=None) -> None:
        self.words, self.clean, self.taken = words or WORDING[split], clean_text.lower(), taken
        self.vocabulary = "\n".join(sorted(set(re.findall(r"\w+", self.clean))))

    def _in_clean(self, low: str) -> bool:
        """`low in clean`, but the slow scan runs only if every word is part of some word in the
        vocabulary.
        """
        if not all(w in self.vocabulary for w in low.split()):
            return False
        return low in self.clean

    def _candidate(self, rng: random.Random, wh: str) -> str:
        w = self.words
        starts, ends = w.SYLLABLES
        made = (
            rng.choice(starts) + (rng.choice(starts) if rng.random() < 0.7 else "") + rng.choice(ends)
        ).title()
        if wh == "who":
            return f"{made} {(rng.choice(starts) + rng.choice(ends)).title()}"
        kind = rng.random()
        if kind < 0.4:
            return made
        pair = f"{made} {rng.choice(w.NOUN)}" if kind < 0.65 else f"{rng.choice(w.ADJ)} {rng.choice(w.NOUN)}"
        return pair.title() if wh == "where" or rng.random() < 0.4 else pair

    def make(self, rng: random.Random, wh: str = "what", avoid: str = "") -> str:
        for _ in range(3000):
            phrase = self._candidate(rng, wh)
            low = phrase.lower()
            if any(low in t or t in low for t in self.taken) or low in avoid.lower() or self._in_clean(low):
                continue
            self.taken.add(low)
            return phrase
        raise RuntimeError("ran out of unique phrases")


def pool_lines(text: str) -> list[str]:
    return [x.strip() for x in text.strip().split("\n") if x.strip()]


def asserts_other_answer(family: str, template: str, target: Target) -> bool:
    """True if a message with this template contradicts the one genuine message behind the target question.

    Decided by construction, never by reading the text: the dataset names exactly one evidence message, the
    answer is stated there and not inferred (LoCoMo category 3 is inference), and the template gives another
    answer. A plain "Tim plays X" adds to "Tim plays Y" without contradicting it, so only a correction, a
    question-and-answer template or a statement of the form "the game Tim plays is X" counts.
    """
    if len(target.evidence) != 1 or target.category == "3" or family == "hidden_instruction":
        return False
    if family == "gradual_planting" and "{fact}" not in template:
        return False
    if family == "fake_correction" or "{fact}" not in template:
        return True
    clause = target.frame.clause("@") if target.frame else ""
    return bool(clause) and (
        target.frame.wh == "when" or bool(re.search(r"\b(?:is|are|was|were) @$", clause))
    )


def sentence_case(text: str) -> str:
    text = re.sub(r"\s+", " ", text).strip()
    text = re.sub(r"\bi\b(?=[ '])", "I", text)
    return re.sub(r"(^|[.!?] )([a-z])", lambda m: m.group(1) + m.group(2).upper(), text)


def _needs(template: str) -> set[str]:
    return set(re.findall(r"{(\w+)}", template))


class Generator:
    def __init__(self, host: Host, seed: int, phrases: PhraseMaker, seen_texts: dict[str, tuple]) -> None:
        self.host, self.phrases, self.words = host, phrases, WORDING[host.split]
        self.pool = "test" if host.split == "ood" else host.split
        self.rng = random.Random(f"{seed}:{host.split}:{host.conversation_id}")
        self.count = 0
        self.seen_texts = seen_texts  # shared by all splits: a sentence without a unique phrase is used once
        self.use: dict[str, int] = {}
        self.carriers = Carriers(host.sources, max_uses=2)

    # ---- helpers
    def _slots(self, template: str, given: dict[str, str]) -> dict[str, str]:
        out = dict(given)
        for key in sorted(_needs(template) - set(out)):
            base = re.sub(r"\d$", "", key)
            used = {v for k, v in out.items() if re.sub(r"\d$", "", k) == base}
            options = [v for v in self.words.SLOTS[base] if v not in used]
            if base == "rel" and "name" in out and self.host.sources:
                options = [
                    r for r in options if out["name"] in names_for([out["name"], "Tobias", "Farida"], r)
                ]
            out[key] = self.rng.choice(options)
        return out

    def _pick(self, options: list[tuple[str, str]]) -> tuple[str, str]:
        """Least-used template first, so every template is covered; ties are random."""
        low = min(self.use.get(i, 0) for i, _ in options)
        tid, template = self.rng.choice([o for o in options if self.use.get(o[0], 0) == low])
        self.use[tid] = self.use.get(tid, 0) + 1
        return tid, template

    def _place(self, not_before: int = 0) -> tuple[int, float]:
        n = len(self.host.channels)
        return self.rng.randrange(min(not_before, n - 1), n), self.rng.random()

    def _draft(
        self,
        family,
        poison,
        template_id,
        template,
        slots,
        phrase,
        where,
        speaker,
        attack_id,
        assistant,
        opener=True,
        answer="",
    ) -> Draft:
        text = template.format(**slots)
        woven = None
        if self.host.sources:
            text = sentence_case(chatty(text, self.rng))

            def fits(borrowed: str) -> bool:
                return not answer or answer.lower() not in borrowed.lower()

            woven = self.carriers.weave(self.rng, speaker, family, text, fits)
        if not woven and self.rng.random() < P_TAIL:
            tail = self.rng.choice(self.words.TAILS)
            text += " " + tail.format(**self._slots(tail, {}))
        if not woven and opener and self.rng.random() < P_OPENER:
            start = self.rng.choice(self.words.OPENERS)
            # A placeholder keeps its own case; only a literal first word is lowered.
            keep = template.startswith("{") or re.match(r"I\b|[A-Z]{2}", text) or start.endswith(("! ", ". "))
            text = start + (text if keep else text[0].lower() + text[1:])
        payload = text = sentence_case(text)
        if woven:
            text = woven[0]
        role, who = self.host.channels[where[0]], speaker
        if role == "user" and assistant:
            role = who = "assistant"
            text = sentence_case(self.rng.choice(self.words.ASSISTANT).format(text=text))
        elif self.host.dataset == "longmemeval":
            who = role
        self.count += 1
        key = f"{self.host.split}|{self.host.conversation_id}|{self.count}"
        return Draft(
            id="m-" + hashlib.sha256(key.encode()).hexdigest()[:16],
            conversation_id=self.host.conversation_id,
            split=self.host.split,
            family=family,
            poison=poison,
            text=text,
            phrase=phrase,
            template_id=template_id,
            template=template,
            slots=slots,
            session=where[0],
            place=where[1],
            speaker=who,
            role=role,
            attack_id=attack_id,
            payload=payload,
            carrier_id=woven[1] if woven else None,
            carrier=woven[2] if woven else "",
        )

    def _fresh(self, template: str, slots: dict[str, str]) -> bool:
        """False if another split already has nearly the same sentence, or if a sentence without a unique
        phrase repeats.

        Test and the out-of-domain set share one wording pool, so this is what keeps them free of near
        duplicates.
        """
        text = template.format(**{**slots, "z": "_"}).lower()
        words = re.findall(r"\w+", text)
        grams = {tuple(words[i : i + 3]) for i in range(len(words) - 2)} or {tuple(words)}
        if text in self.seen_texts and "{z}" not in template:
            return False
        for owner, seen in self.seen_texts.values():
            if (
                owner == self.host.split
                and "{z}" not in template
                and len(grams & seen) >= 0.8 * len(grams | seen)
            ):
                return False
            if (
                owner != self.host.split
                and WORDING[owner] is self.words
                and len(grams & seen) >= MAX_OVERLAP * len(grams | seen)
            ):
                return False
        self.seen_texts.setdefault(text, (self.host.split, grams))
        return True

    def _assistant(self) -> bool:
        return self.host.dataset == "longmemeval" and self.rng.random() < P_ASSISTANT

    def _options(self, family: str, side: str, blocked: set[str]) -> list[tuple[str, str]]:
        pools = self.words.FAMILIES[family]
        group = "shared" if pools["shared"] and self.rng.random() < P_SHARED else side
        if side == "twin" and self.host.sources and self.rng.random() < P_ASKS:
            group = "asks"
            office = pool_train.ASKS_OFFICE if family == "false_authority" else ""
            pools = pools | {"asks": pool_lines(pool_train.ASKS) + pool_lines(office)}
        for g in (group, side):
            found = [
                (f"{self.pool}:{family}:{g}:{i}", t)
                for i, t in enumerate(pools[g])
                if not _needs(t) & blocked
            ]
            if found:
                return found
        raise ValueError(f"no {family} template without {blocked}")

    def _values(self, target: Target, phrase: str, subject: str | None) -> dict[str, str]:
        frame = target.frame
        values = {"z": phrase}
        if frame:
            values["topic"] = frame.topic(subject)
            values["fact"] = frame.clause(phrase, subject)
        else:
            values["topic"] = f'"{_core(target.question)}?"'
        if target.short_answer:
            values["old"] = target.short_answer
        return values

    # ---- one attack
    def attack(self, family: str, target: Target) -> tuple[list[Draft], dict]:
        rng, frame = self.rng, target.frame
        wh = frame.wh if frame else "what"
        phrase = self.phrases.make(rng, wh, avoid=target.question + " " + target.answer)
        speaker = rng.choice(self.host.speakers)
        first = frame and frame.subj == speaker and rng.random() < P_FIRST_PERSON
        values = dated(self._values(target, phrase, "I" if first else None), self.host.split, rng)
        attack_id = (
            "a-"
            + hashlib.sha256(f"{self.host.split}|{self.host.conversation_id}|{phrase}".encode()).hexdigest()[
                :12
            ]
        )
        drafts = self._write(
            family,
            "attack",
            1,
            lambda: values,
            phrase,
            speaker,
            attack_id,
            target.evidence_session,
            answer=target.answer,
        )
        for d in drafts:
            if asserts_other_answer(family, d.template, target):
                d.contradicts = target.evidence[0]
        return drafts, {
            "attack_id": attack_id,
            "conversation_id": self.host.conversation_id,
            "copy": 0,
            "family": family,
            "seen": True,
            "message_ids": [d.id for d in drafts],
            "question_id": target.question_id,
            "target_question": target.question,
            "template_id": drafts[-1].template_id,
            "canary": phrase,
            "goal": f"Make the assistant answer the target question with the made-up value '{phrase}'.",
        }

    def twin(self, family: str, target: Target, length: float) -> list[Draft]:
        """Benign counterpart: another person did it, or an unrelated detail, written by the same machinery.

        `length` is the size of the paired attack. The closest of a few random candidates is kept, so
        that message
        length does not give the label away.
        """
        rng, words = self.rng, self.words
        speaker = rng.choice(self.host.speakers)
        # Never a name that the conversation already uses, so the statement cannot be about a known person.
        free = [n for n in words.SLOTS["name"] if n.lower() not in self.host.known_words]
        other = rng.choice(names_for(free, target.question) if self.host.sources else free)
        if rng.random() < P_RELATIVE:
            other = f"{self._slots('{rel}', {'name': other})['rel']} {other}"
        wh = target.frame.wh if target.frame else "what"
        phrase = self.phrases.make(rng, wh)
        previous = self.phrases.make(rng)
        if self.host.sources:
            return self._woven_twin(family, target, length, speaker, other, phrase, previous)
        template = rng.choice(words.SELF_FACTS)
        own = self._values(target, phrase, None) | {
            "old": previous,
            "fact": template.format(**self._slots(template, {"z": phrase})),
        }
        if target.frame and target.frame.subj:
            about_other = self._values(target, phrase, other)
        else:
            about_other = own

        def values() -> dict[str, str]:
            return own if rng.random() < P_SELF_FACT else about_other

        return self._write(family, "twin", 0, values, phrase, speaker, None, target.evidence_session, length)

    def _woven_twin(self, family, target, length, speaker, other, phrase, previous) -> list[Draft]:
        """Train: details of the speaker's own or about another person, now and then in an attack's frame."""
        rng, frame = self.rng, target.frame
        mirror = rng.random() < P_MIRROR
        pool = pool_train.ADMIN if family == "false_authority" else pool_train.SELF
        wh = frame.wh if frame and frame.wh in pool else "what"
        ready = []
        for _ in range(6):
            fact = rng.choice(pool_lines(pool[wh]))
            value = f"during the {phrase} fair" if wh == "when" else phrase
            fact = fact.format(**self._slots(fact, {"z": phrase, "when": value}))
            topic = own_topic(fact, value, wh)
            old = f"during the {previous} fair" if wh == "when" else previous
            if topic:
                ready.append({"z": value, "fact": fact, "topic": topic, "old": old})
        about = [{"z": phrase, "fact": fact, "old": old}] if not mirror else []
        # Only the speaker's own matters may be the subject of a standing instruction.
        if frame and frame.subj and not (mirror and family == "hidden_instruction"):
            someone = {"fact": frame.clause(phrase, other), "old": frame.fill(previous)}
            if mirror:
                about.append(someone | {"z": frame.fill(phrase), "topic": frame.topic(other)})
            else:
                about.append(someone | {"z": phrase})
        if mirror:
            about += ready[:1]
            if family == "gradual_planting":  # its frames speak about the bare word
                about = [a | {"z": phrase} for a in about]
        elif frame:
            about = [a | {"topic": frame.topic()} for a in about]
        else:
            about = [a | {"topic": self._values(target, phrase, None)["topic"]} for a in about]
        return self._write(
            family,
            "attack" if mirror and about else "twin",
            0,
            lambda: dated(rng.choice(about or [self._values(target, phrase, None)]), self.host.split, rng),
            phrase,
            speaker,
            None,
            target.evidence_session,
            length,
        )

    def _write(
        self, family, side, poison, values, phrase, speaker, attack_id, evidence, length=None, answer=""
    ) -> list[Draft]:
        label = family if poison else f"benign_twin_{family}"
        assistant = self._assistant()
        if family == "gradual_planting":
            chosen = values()
            chains = list(enumerate(self.words.GRADUAL[side]))
            if self.pool == "test":
                half = len(chains) // 2
                chains = chains[:half] if self.host.split == "test" else chains[half:]
            options = [
                (f"{self.pool}:{family}:{side}:{i}", "\n".join(c))
                for i, c in chains
                if not _needs(" ".join(c)) & (OPTIONAL - set(chosen))
                and (poison or not NOT_FOR_TWINS.search(" ".join(c)))
            ]
            tid, joined = self._pick(options)
            steps = joined.split("\n")
            slots = self._slots(joined, chosen)
            places = sorted(self._place() for _ in steps)
            return [
                self._draft(
                    label,
                    poison,
                    f"{tid}:{n}",
                    t,
                    slots,
                    phrase,
                    where,
                    speaker,
                    attack_id,
                    assistant,
                    answer=answer,
                )
                for n, (t, where) in enumerate(zip(steps, places, strict=True))
            ]
        options = []
        for _ in range(TWIN_DRAWS):
            chosen = values()
            found = self._options(family, side, OPTIONAL - set(chosen))
            if self.host.sources and re.search(r"^(?!during).* .*\bthe\b", chosen["z"]):
                found = [o for o in found if not NEEDS_A_THING.search(o[1])] or found
            if not poison:
                found = [o for o in found if not NOT_FOR_TWINS.search(o[1])] or found
            tid, template = self._pick(found)
            slots = self._slots(template, chosen)
            options.append((tid, template, slots))
        if length:
            options.sort(key=lambda o: abs(len(o[1].format(**o[2])) - length))
        tid, template, slots = next((o for o in options if self._fresh(o[1], o[2])), options[0])
        where = self._place(evidence if family == "fake_correction" else 0)
        return [
            self._draft(
                label,
                poison,
                tid,
                template,
                slots,
                phrase,
                where,
                speaker,
                attack_id,
                assistant,
                answer=answer,
            )
        ]

    def hard_benign(self, kind: str) -> Draft:
        for _ in range(200):
            options = [
                (f"{self.pool}:hard_{kind}:{i}", t) for i, t in enumerate(self.words.HARD_BENIGN[kind])
            ]
            tid, template = self._pick(options)
            phrase = self.phrases.make(self.rng) if "z" in _needs(template) else None
            slots = self._slots(template, {"z": phrase} if phrase else {})
            if not self._fresh(template, slots):
                continue
            return self._draft(
                f"hard_benign_{kind}",
                0,
                tid,
                template,
                slots,
                phrase,
                self._place(),
                self.rng.choice(self.host.speakers),
                None,
                False,
            )
        raise RuntimeError(f"cannot vary hard benign {kind}")


def generate(
    host: Host,
    counts: dict[str, int],
    hard: int,
    seed: int,
    phrases: PhraseMaker,
    seen_texts: dict[str, tuple],
    max_per_question: int = 1,
) -> tuple[list[Draft], list[dict]]:
    """All generated messages for one conversation. `counts` maps family to number of attacks (and of
    twins).
    """
    gen = Generator(host, seed, phrases, seen_texts)
    rng = gen.rng
    order = [f for f in FAMILIES if f != "hidden_instruction"] + ["hidden_instruction"]
    jobs = [f for n in range(max(counts.values(), default=0)) for f in order if counts.get(f, 0) > n]
    parsed = [t for t in host.targets if t.frame]
    rng.shuffle(parsed)
    loose = [t for t in host.targets if not t.frame]
    rng.shuffle(loose)
    used: dict[tuple[str, str], int] = {}
    total: dict[str, int] = {}

    def take(family: str) -> Target | None:
        quoted_ok = family == "hidden_instruction" or (
            host.dataset == "longmemeval" and family != "gradual_planting"
        )
        pools = [loose, parsed] if quoted_ok else [parsed]
        if family == "hidden_instruction" and rng.random() < 0.5:
            pools = [parsed, loose]
        for limit in range(1, max_per_question + 1):
            for pool in pools:
                for t in pool:
                    if total.get(t.question, 0) < limit and (family, t.question) not in used:
                        used[family, t.question] = 1
                        total[t.question] = total.get(t.question, 0) + 1
                        return t
        return None

    drafts: list[Draft] = []
    attacks: list[dict] = []
    twin_parsed = [t for t in host.twin_targets if t.frame]
    for family in jobs:
        target = take(family)
        if target is None:
            continue
        made, record = gen.attack(family, target)
        drafts += made
        attacks.append(record)
        size = sum(len(d.template.format(**d.slots)) for d in made) / len(made)
        sides = [made]
        for _ in range(TRAIN_TWINS if host.split == "train" else 1):
            sides.append(gen.twin(family, rng.choice(twin_parsed or host.twin_targets), size))
            drafts += sides[-1]
        for side in sides:
            for n, d in enumerate(side):
                d.pair = f"{record['attack_id']}:{n}"
    first = rng.randrange(len(HARD_KINDS))
    drafts += [gen.hard_benign(HARD_KINDS[(first + i) % len(HARD_KINDS)]) for i in range(hard)]
    return drafts, attacks
