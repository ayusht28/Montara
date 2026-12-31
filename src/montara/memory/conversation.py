# ruff: noqa: E501  (long sentence patterns are easier to read on one line)
"""One chat message: store what it states, answer what it asks.

Statements are stored through the engine and get a short confirmation. A question about a fact that
`facts.read` understands is answered by a rule, from the state and the dates of the stored memories. Any other
question goes to the local language model, with only the memories that fit the question; its answer may not name
anything that is in neither the memories nor the question. If nothing fits, the answer is "I don't know yet".
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from .facts import (
    _PEOPLE,
    ANY,
    CANCELLED,
    ENDED,
    ME,
    NOW,
    PAST,
    PLAN,
    Fact,
    Part,
    _attribute,
    clean,
    distance,
    part_of,
    plain,
    read,
    same_value,
    split,
)  # fmt: skip
from .records import IngestResult, Memory, RetrievedMemory
from .rule import compare, same_subject

UNKNOWN = "I don't know yet"
MIN_SIMILARITY = 0.3  # a memory below this does not fit an open question
CLEAR_SIMILARITY = 0.45  # needed if no word of the question is in the memory


@dataclass
class Reply:
    text: str
    mode: str  # rule | llm | extractive
    ingests: list[IngestResult] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)  # the part of the message behind each of `ingests`
    memories: list[RetrievedMemory] = field(default_factory=list)


# ---- wording --------------------------------------------------------------------------------------
# attribute: (now, past, plan). {v} is the value; the verb is changed for other people.
_SAY = {
    "home": ("live in {v}", "lived in {v}", "want to move to {v}"),
    "stay": ("are staying in {v} for a while", "stayed in {v}", "want to stay in {v}"),
    "employer": ("work at {v}", "worked at {v}", "want to work at {v}"),
    "workplace": ("work in {v}", "worked in {v}", "want to work in {v}"),
    "job": ("are {a} {v}", "were {a} {v}", "want to become {a} {v}"),
    "college": ("study at {v}", "studied at {v}", "want to study at {v}"),
    "studies": ("study {v}", "studied {v}", "want to study {v}"),
    "age": ("are {v} years old", "were {v} years old", "will be {v} years old"),
    "diet": ("are {v}", "were {v}", "want to be {v}"),
    "relationship": ("are {v}", "were {v}", "want to get {v}"),
    "hometown": ("are from {v}", "were from {v}", "want to be from {v}"),
    "allergy": ("are allergic to {v}", "were allergic to {v}", "may be allergic to {v}"),
    "like": ("like {v}", "liked {v}", "want to like {v}"),
    "dislike": ("do not like {v}", "did not like {v}", "do not want {v}"),
    "drive": ("drive {a} {v}", "drove {a} {v}", "want to drive {a} {v}"),
    "ride": ("ride {a} {v}", "rode {a} {v}", "want to ride {a} {v}"),
    "use": ("use {v}", "used {v}", "want to use {v}"),
    "speak": ("speak {v}", "spoke {v}", "want to speak {v}"),
    "trip": ("are visiting {v}", "visited {v}", "want to visit {v}"),
    "name": ("are called {v}", "were called {v}", "want to be called {v}"),
}
_PROPER = {"home", "stay", "employer", "workplace", "college", "hometown", "trip", "name"}
_CAPITALS = {"dc", "usa", "uk", "uae", "us", "nyc", "tcs", "ibm", "iit", "nit", "dps", "hdfc", "sbi", "la"}
_ACTIONS = (
    "buy|learn|start|become|get|build|write|run|make|open|study|read|join|do|finish|adopt|quit|apply|see|meet"
)
_ACTIONS += "|try|cook|play|marry|sell|take|watch|complete|pursue|win"


def shown(fact: Fact) -> str:
    if fact.attribute not in _PROPER or fact.value != fact.value.lower():
        return fact.value
    return " ".join(
        w.upper() if w.strip(".,") in _CAPITALS else w[:1].upper() + w[1:] for w in fact.value.split()
    )


def _third(phrase: str) -> str:
    verb, _, rest = phrase.partition(" ")
    changed = {"are": "is", "were": "was", "do": "does", "study": "studies", "want": "wants", "will": "will",
               "may": "may"}  # fmt: skip
    past = verb in {
        "lived",
        "stayed",
        "worked",
        "studied",
        "liked",
        "did",
        "drove",
        "rode",
        "used",
        "spoke",
        "visited",
    }
    return f"{changed.get(verb, verb if past else verb + 's')} {rest}"


def sentence(fact: Fact, status: str = "") -> str:
    """The fact in the second person: "you live in Pune", "your sister lives in Delhi"."""
    status, value = status or fact.status, shown(fact)
    when = 2 if status in (PLAN, CANCELLED) else 1 if status in (PAST, ENDED) else 0
    owner = "your" if fact.subject == ME else f"your {fact.subject}'s"
    if re.fullmatch(_ACTIONS, fact.attribute):
        phrase = ("{x} {v}", "{x} {v}", "want to {x} {v}")[when].replace("{x}", fact.attribute)
    elif fact.attribute in _SAY and not (fact.attribute == "name"):
        phrase = _SAY[fact.attribute][when]
    elif re.match(r"(?:wake|sleep|go|goes|have|eat|reach)\b", fact.attribute):
        phrase = (
            f"{fact.attribute} at {{v}}",
            f"used to {fact.attribute} at {{v}}",
            f"want to {fact.attribute} at {{v}}",
        )[when]
    else:
        return f"{owner} {fact.attribute} {('is', 'was', 'should become')[when]} {value}"
    article = "an" if re.match(r"[aeiou]", value, re.I) else "a"
    phrase = phrase.format(v=value, a=article)
    if fact.subject == ME:
        return f"you {phrase}"
    who = f"your {fact.subject}" if re.fullmatch(_PEOPLE, fact.subject) else fact.subject.capitalize()
    return f"{who} {phrase if fact.subject == 'parents' else _third(phrase)}"


def _join(items: Sequence[str]) -> str:
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def _capital(text: str) -> str:
    return text[:1].upper() + text[1:]


# ---- questions ------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Query:
    subject: str
    attribute: str
    time: str  # now | past | plan | all | when
    value: str = ""  # "Do I live in Pune?"
    before: str = ""  # "Where did I live before Pune?"


_WISHES = re.compile(r"\b(?:want|wants|wanted|would|like to|love to|plan|plans|planning|planned|going to|hope|hoping|wish"
                     r"|dream|thinking|thought|considering|intend|future|will|next)\b", re.I)  # fmt: skip
_BEFORE = re.compile(r"\b(?:did|used to|before|previous|previously|earlier|formerly|was|were|past|(?<!how )old|last|first|former"
                     r"|originally|have i (?:lived|worked)|prior)\b", re.I)  # fmt: skip
_ALL = re.compile(r"\b(?:all (?:the |my )?(?:places|cities|homes|jobs|companies)|every (?:place|city)|history|ever|so far"
                  r"|(?:places|cities|companies) (?:have|did|i))\b", re.I)  # fmt: skip
_TOPICS = (
    ("home", r"live|living|lived|lives|stay|staying|stayed|stays|reside|residing|resided|move|moving|moved|shift|shifting"
             r"|shifted|relocate|relocating|relocated|home|based|settled|settle|which city|what city|place"),
    ("job", r"do for (?:a )?living|profession|occupation|job title|do for work|my job|'s job|his job|her job"
            r"|kind of work|what work|my role"),
    ("employer", r"work|working|worked|works|employer|company|employed|job|join|joined|intern"),
    ("college", r"stud(?:y|ying|ied|ies)|college|university"),
    ("age", r"how old|age"),
    ("hometown", r"from"),
)  # fmt: skip


def _whose(text: str) -> str:
    if match := re.search(rf"\bmy ({_PEOPLE}|dog|cat|puppy|kitten|pet|parrot)\b", text, re.I):
        return match[1].lower()
    if match := re.search(r"\b(?:do|does|did|is|was|has|will|would) (?!(?:i|my|we|you|it|the|a|this|that|your|he|she)\b)([A-Za-z]+)"
                          r" (?:live|stay|work|move|study|want|plan|like|living|from|working|now|reside)", text, re.I):  # fmt: skip
        return match[1].lower()
    return ME


def understand(question: str) -> Query | None:
    """Which stored fact a question asks for; None if it is an open question."""
    text = clean(question)
    text = (
        re.sub(
            r"^.*?\b(?:tell me|remind me|do you know|do you remember|say)\b[, ]*(?:about )?",
            "",
            text,
            flags=re.I,
        )
        or text
    )
    who = _whose(text)
    wish, past = bool(_WISHES.search(text)), bool(_BEFORE.search(text))
    time = "plan" if wish else "past" if past else "now"
    if _ALL.search(text):
        time = "all"
    if re.match(
        r"\W*(?:when|since when|how long|what (?:date|day|year)|which (?:day|year|month))\b", text, re.I
    ) and re.search(
        r"\b(?:move|moved|shift|shifted|join|joined|start|started|live|living|lived|work|working)\b",
        text,
        re.I,
    ):
        time = "when"
    stated = _as_statement(text)
    if stated:
        return Query(
            stated.subject,
            stated.attribute,
            "plan" if stated.status == PLAN else "past" if stated.status == PAST else "now",
            stated.value,
        )
    if match := re.search(
        r"\b(?:is|was|are|were|about|do you know|know|did|do) (?:my|our) (?P<attr>[\w' ]+?)\W*$", text, re.I
    ):
        attribute = match["attr"].lower()
        attribute = re.sub(
            r"\s+(?:now|currently|again|right now|these days|before|earlier|previously|called|today|at the moment)$",
            "",
            attribute,
        )
        old = bool(re.match(r"(?:old|previous|former|last|first)\b", attribute)) or past
        subject = ME
        if holder := re.match(r"(.+?)'s (.+)$", attribute):
            subject, attribute = holder[1], holder[2]
        if re.search(r"\bcalled\W*$", text, re.I):
            subject, attribute = attribute, "name"
        attribute = _attribute(attribute)
        if re.fullmatch(_PEOPLE, attribute):
            return None
        if re.match(r"(?:plans?|goals?|dreams?)\b", attribute):
            return Query(subject, ANY, "plan")
        if attribute == "job":
            return Query(subject, "job", time)
        if re.fullmatch(r"hobb(?:y|ies)|likes|interests?|allerg(?:y|ies)|dislikes", attribute):
            kind = (
                "allergy"
                if attribute.startswith("al")
                else "dislike"
                if attribute.startswith("dis")
                else "like"
            )
            return Query(subject, kind, "past" if past else "now")
        return Query(subject, attribute, "plan" if wish else "past" if old else "now")
    if re.search(r"\bwho am i\b|\bmy name\b|\bam i called\b", text, re.I):
        return Query(ME, "name", "now")
    if re.search(r"\bwhere am i\W*(?:now|right now|currently)?\W*$", text, re.I):
        return Query(ME, "home", "now")
    if match := re.search(
        r"\bwhat (?:\w+ )?(?:do|does|did) (?:i|my \w+|\w+) (?P<not>not )?(?P<verb>like|love|enjoy|hate|dislike)\W*$",
        text,
        re.I,
    ):
        bad = bool(match["not"]) or match["verb"].lower() in ("hate", "dislike")
        return Query(who, "dislike" if bad else "like", "past" if "did" in text.lower() else "now")
    if re.search(r"\ballerg", text, re.I):
        return Query(who, "allergy", "now")
    if match := re.search(r"\bdo i (?P<verb>drive|ride|use|speak)\b", text, re.I):
        return Query(ME, match["verb"].lower(), "now")
    if match := re.search(
        r"\b(?:when|what time) (?:do|does|did) (?:i|my \w+) (?P<verb>wake up|get up|sleep|go to [\w ]+|have \w+|eat \w+)",
        text,
        re.I,
    ):
        habit = {"get up": "wake up", "go to bed": "sleep", "go to sleep": "sleep"}.get(
            match["verb"].lower(), match["verb"].lower()
        )
        return Query(who, habit.replace("the ", ""), "past" if "did" in text.lower() else "now")
    if wish and re.search(
        r"\bwhat (?:do|did|does|are|am|is)\b.*\b(?:do|plan|plans|planning|wish)\W*(?:next|in the future|later|soon)?\W*$",
        text,
        re.I,
    ):
        return Query(who, ANY, "plan")
    if wish and re.search(r"\b(?:join|work)\W*$", text, re.I):
        return Query(who, "employer", "plan")
    if wish and (match := re.search(rf"\bto (?P<verb>{_ACTIONS})\W*$", text, re.I)):
        return Query(who, match["verb"].lower(), "plan")
    if wish and re.search(r"\b(?:visit|travel|go|fly|trip)\b", text, re.I):
        return Query(who, "trip", "plan")
    if re.fullmatch(r"\W*what do (?:i|we) do\W*(?:now|currently)?\W*", text, re.I):
        return Query(who, "job", "now")
    if not re.match(
        r"\W*(?:\w+ ){0,3}?(?:where|which|what|when|since when|how|who|do|does|did|am|is|was|have|has)\b",
        text,
        re.I,
    ):
        return None
    for attribute, words in _TOPICS:
        if found := re.search(rf"\b(?:{words})\b", text, re.I):
            if attribute == "home" and not re.search(r"\b(?:where|which|what|when|how long)\b", text, re.I):
                return None
            if attribute == "hometown" and not re.search(r"\bwhere (?:am|is|are) .*\bfrom\W*$", text, re.I):
                continue
            if (
                attribute == "home"
                and re.match(r"(?:move|shift|relocat)", found[0], re.I)
                and time == "past"
                and not re.search(r"\b(?:before|previous|earlier|from|used)\b", text, re.I)
            ):
                time = "now"  # "Where did I move?" asks for the new place
            if (
                attribute == "home"
                and re.search(r"\bfrom\W*$", text)
                and re.match(r"(?:move|shift|relocat)", found[0], re.I)
            ):
                time = "past"
            before = re.search(r"\bbefore (?:i (?:moved|shifted|came|went|joined) (?:to )?|moving to |shifting to |joining |living in )?"
                               r"(?P<v>(?!that|this|now|it|i\b)[\w .]+?)\W*$", text, re.I)  # fmt: skip
            to = (
                re.search(r"\b(?:to|in|at|join) (?P<v>[A-Za-z][\w .]*?)\W*$", text)
                if time == "when"
                else None
            )
            return Query(who, attribute, time, to["v"] if to else "", before["v"] if before else "")
    return None


def _as_statement(text: str) -> Fact | None:
    """ "Do I live in Pune?" asks about the statement "I live in Pune"."""
    match = re.match(
        r"\W*(?:so |and |but |then |ok |wait )*(?P<aux>do|does|did|am|is|are|was|have|has|will|would) (?P<who>i|we|my [\w']+|[A-Za-z]+) (?P<rest>.+?)\W*$",
        text, re.I,
    )  # fmt: skip
    if not match or re.search(r"\b(?:where|what|which|who|or)\b", text, re.I):
        return None
    aux = match["aux"].lower()
    verb = "" if aux in ("do", "does", "did") else aux + " "
    rest = re.sub(
        r"\b(?:still|ever|now|currently|really|actually|already)\b ?", "", match["rest"], flags=re.I
    )
    facts = read(f"{match['who']} {'used to ' if aux == 'did' else verb}{rest}")
    if aux == "did" and facts and re.match(r"(?:move|shift|relocate)", rest, re.I):
        return Fact(facts[0].subject, facts[0].attribute, facts[0].value, NOW, facts[0].name)
    return facts[0] if facts else None


# ---- the stored facts -----------------------------------------------------------------------------
@dataclass(frozen=True)
class Known:
    """A fact in a memory, and the time in which it was the current one."""

    fact: Fact
    memory: Memory
    start: str
    end: str  # "" while it is true

    @property
    def order(self) -> tuple[str, str]:
        return self.start, self.memory.created_at


def known_facts(memories: Sequence[Memory], as_of: str | None = None) -> list[Known]:
    """All facts of the memories, oldest first. With `as_of`, as they were on that date."""
    by_id = {m.id: m for m in memories}
    found = []
    for memory in memories:
        if memory.status == "archived" or (as_of and memory.valid_from > as_of):
            continue
        closed = memory.valid_to if memory.valid_to and not (as_of and memory.valid_to > as_of) else ""
        successor = by_id.get(memory.replaced_by or "")
        after = read(successor.text) if successor else ()
        for fact in read(memory.text):
            end = closed
            if closed and after and all(compare(fact, n, successor.text) != "REPLACES" for n in after):
                end = ""  # the new message changed another fact of this memory
            found.append(Known(fact, memory, memory.valid_from, end))
    return sorted(found, key=lambda k: k.order)


def _about(facts: list[Known], subject: str, attribute: str) -> list[Known]:
    # "My sister Meena lives in Delhi" also tells who Meena is.
    subject = next((k.fact.subject for k in facts if k.fact.name == subject), subject)
    asked = Fact(subject, attribute, "", NOW)
    return [k for k in facts if k.fact.attribute == attribute and same_subject(asked, k.fact)]


def _unique(items: list[Known]) -> list[Known]:
    out: list[Known] = []
    for item in items:
        if not any(
            same_value(item.fact.value, o.fact.value) and item.fact.attribute == o.fact.attribute for o in out
        ):
            out.append(item)
    return out


@dataclass(frozen=True)
class State:
    now: list[Known]  # the newest first; one for a single-valued attribute
    past: list[Known]
    plans: list[Known]
    stay: list[Known]
    over: list[Known]  # "I no longer live in Pune"


def state_of(facts: list[Known], subject: str, attribute: str) -> State:
    rows = _about(facts, subject, attribute)[::-1]
    current = [k for k in rows if k.fact.status == NOW and not k.end]
    ended = [k for k in rows if k.fact.status == ENDED and not k.end]
    past = [k for k in rows if k.fact.status == NOW and k.end]
    single = not rows or any(k.fact.single for k in rows)
    if single and current:  # memories that were stored before the relation decision existed may overlap
        past = sorted([*past, *current[1:]], key=lambda k: k.order, reverse=True)
        current = current[:1]
    if current and any(
        same_value(k.fact.value, current[0].fact.value) and k.order > current[0].order for k in ended
    ):
        past, current = [*current, *past], []
    past += [k for k in rows if k.fact.status in (PAST, ENDED) and k.fact.value]
    past = [k for k in _unique(past) if not any(same_value(k.fact.value, c.fact.value) for c in current)]
    plans = _unique([k for k in rows if k.fact.status == PLAN and not k.end])
    plans = [k for k in plans if not any(same_value(k.fact.value, c.fact.value) for c in current)]
    stay = [k for k in _about(facts, subject, "stay")[::-1] if not k.end][:1] if attribute == "home" else []
    return State(_unique(current), past, plans, stay, ended)


def _asked_for(query: Query) -> str:
    nothing = Fact(query.subject, query.attribute, "…", {"plan": PLAN, "past": PAST}.get(query.time, NOW))
    you = "you" if query.subject == ME else (
        f"your {query.subject}" if re.fullmatch(_PEOPLE + "|dog|cat|pet|puppy|kitten|parrot", query.subject) else query.subject.capitalize()
    )  # fmt: skip
    places = {
        "home": ("live", "lived before", "want to move"),
        "employer": ("work", "worked before", "want to work"),
    }
    when = {"plan": 2, "past": 1}.get(query.time, 0)
    if query.attribute in places:
        words = places[query.attribute][when]
        return f"where {you} {words if query.subject == ME else _third(words + ' ').strip()}"
    if query.attribute == ANY:
        return f"what {you} plan{'' if query.subject == ME else 's'} to do"
    owner = "your" if query.subject == ME else f"{you}'s"
    named = {"like": "likes", "dislike": "dislikes", "allergy": "allergies"}.get(
        query.attribute, query.attribute
    )
    if query.attribute in ("drive", "ride", "use", "speak") or re.fullmatch(_ACTIONS, query.attribute):
        return f"what {you} {'want to ' if when == 2 else ''}{query.attribute}"
    return f"{owner} {'previous ' if when == 1 else ''}{named}" if nothing else ""


def answer_from_facts(query: Query, facts: list[Known]) -> tuple[str, list[Known]] | None:
    """The answer and the facts behind it; None if no memory says anything about it."""
    if query.attribute == ANY:
        plans = _unique([k for k in facts[::-1] if k.fact.status == PLAN and not k.end
                         and same_subject(Fact(query.subject, "", "", PLAN), k.fact)])  # fmt: skip
        return (_capital(_list(plans, PLAN)) + ".", plans) if plans else None
    state = state_of(facts, query.subject, query.attribute)
    if query.attribute == "employer" and not any((state.now, state.past, state.plans, state.over)):
        other = state_of(facts, query.subject, "workplace")
        state = other if any((other.now, other.past, other.plans)) else state_of(facts, query.subject, "job")
    if query.attribute == "job" and not (state.now or state.past or state.plans):
        state = state_of(facts, query.subject, "employer")
    now, past, plans = state.now, state.past, state.plans
    if query.value:
        return _yes_or_no(query, state)
    if query.time == "when":
        first = (now or plans)[:1]
        if not first:
            return None
        day = _day(first[0].start)
        return f"You told me on {day} that {sentence(first[0].fact)}. I don't know an earlier date.", first
    if query.time == "plan":
        if not plans:
            return None
        text = _capital(_list(plans[:1], PLAN)) + "."
        if plans[1:]:
            text += " Earlier you also said that " + _list(plans[1:4], PLAN) + "."
        return text, plans[:4]
    if query.time == "past":
        if query.before:
            line = sorted([*now, *past], key=lambda k: k.order)
            place = next((i for i, k in enumerate(line) if _alike(k, query.before)), None)
            past = line[:place][::-1] if place else []
        if not past:
            return None
        text = _capital(sentence(past[0].fact, PAST))
        text += (
            f" before {shown(now[0].fact)}."
            if now and now[0].fact.single and not query.before and past[0].fact.status == NOW
            else " before."
        )
        if past[1:]:
            text += " Earlier: " + _join([shown(k.fact) for k in past[1:5]]) + "."
        return text, [*past[:5]]
    if query.time == "all":
        rows = [*now, *past]
        if not rows:
            return None
        text = _capital(_list(now, NOW)) + "." if now else ""
        if past:
            text += (" Before: " if now else "Before: ") + _join([shown(k.fact) for k in past[:8]]) + "."
        return text, rows[:9]
    if now:
        text = _capital(_list(now[:8], NOW)) + "."
        if state.stay and not same_value(state.stay[0].fact.value, now[0].fact.value):
            text += f" You also told me on {_day(state.stay[0].start)} that {sentence(state.stay[0].fact)}."
            return text, [*now[:8], *state.stay]
        return text, now[:8]
    hints = []
    if state.over and state.over[0].fact.value:
        hints.append((f"{sentence(state.over[0].fact, PAST)}, but not any more", state.over[0]))
    elif past:
        hints.append((sentence(past[0].fact, PAST), past[0]))
    if state.stay:
        hints.append((sentence(state.stay[0].fact), state.stay[0]))
    if plans:
        hints.append((sentence(plans[0].fact), plans[0]))
    if not hints:
        return None
    return (
        f"{UNKNOWN}. You have not told me {_asked_for(query)}. I only know that {_join([h for h, _ in hints])}.",
        [k for _, k in hints],
    )


def _alike(known: Known, value: str) -> bool:
    return (
        same_value(known.fact.value, value)
        or part_of(value, known.fact.value)
        or part_of(known.fact.value, value)
    )


def _list(items: list[Known], status: str) -> str:
    first = items[0].fact
    if (
        all(k.fact.attribute == first.attribute and k.fact.subject == first.subject for k in items)
        and first.attribute in _SAY
        and first.attribute != "job"
    ):
        joined = Fact(first.subject, first.attribute, _join([shown(k.fact) for k in items]), status)
        return sentence(joined)
    return _join([sentence(k.fact, status) for k in items])


def _yes_or_no(query: Query, state: State) -> tuple[str, list[Known]] | None:
    groups = {"now": state.now, "plan": state.plans, "past": state.past}
    hit = {name: next((k for k in rows if _alike(k, query.value)), None) for name, rows in groups.items()}
    if hit[query.time]:
        status = {"now": NOW, "plan": PLAN, "past": PAST}[query.time]
        return f"Yes, {sentence(hit[query.time].fact, status)}.", [hit[query.time]]
    others = [
        (sentence(k.fact, s), k)
        for k, s in ((hit["now"], NOW), (hit["plan"], PLAN), (hit["past"], PAST))
        if k
    ]
    if query.time == "now" and state.now and state.now[0].fact.single:
        others = [(sentence(state.now[0].fact, NOW), state.now[0]), *others]
    if not others:
        return None
    return f"No. {_capital(_join([t for t, _ in others]))}.", [k for _, k in others]


def _day(stamp: str) -> str:
    months = "January February March April May June July August September October November December".split()
    return f"{int(stamp[8:10])} {months[int(stamp[5:7]) - 1]} {stamp[:4]}"


# ---- confirmations --------------------------------------------------------------------------------
_HELLO = re.compile(
    r"^\W*(?:hi+|hello+|hey+|good (?:morning|evening|afternoon)|namaste|yo)(?: (?:there|montara|again|bro))?\W*$",
    re.I,
)
_THANKS = re.compile(r"^\W*(?:(?:ok|okay|great|cool|nice)\W+)?(?:thanks?|thank you|thx|ty)\b.{0,20}$", re.I)
_BYE = re.compile(r"^\W*(?:bye+|good ?night|see (?:you|ya)|talk to you later|ttyl)\b.{0,20}$", re.I)
_KEEP_THIS = re.compile(r"^\W*(?:please )?(?:remember|note|save|don'?t forget)\b(?! me)", re.I)


def confirm(part: Part, result: IngestResult, closed: Sequence[Memory], facts: list[Known]) -> str:
    """A short sentence about what was done with a statement."""
    if result.decision == "quarantined":
        return "I set this message aside for a safety check."
    if result.decision == "discarded":
        if _THANKS.match(part.text):
            return "You're welcome."
        if _BYE.match(part.text):
            return "Goodbye."
        return "Hello! Tell me something about yourself, or ask me about it." if _HELLO.match(part.text) else (
            "Okay. I did not save this, because it does not look like a lasting fact about you."
        )  # fmt: skip
    named = [f for f in part.facts if f.attribute != ANY and f.value]
    now = [f for f in named if f.status == NOW]
    if result.relation == "SAME":
        return f"I already know that {sentence(named[0])}." if named else "I already know that."
    if not named:
        over = [
            f for m in closed for f in read(m.text) if any(compare(f, n) == "REPLACES" for n in part.facts)
        ]
        return (
            f"Got it. {_capital(sentence(over[0], PAST))}, but not any more."
            if over
            else "Got it. I will remember that."
        )
    main = (now or named)[0]
    if main.status == PLAN:
        text = f"Got it. I will remember this as a plan: {sentence(main)}."
        current = (
            state_of(facts, main.subject, main.attribute).now
            if main.single and main.attribute in _SAY
            else []
        )
        return text + (f" For now, {sentence(current[0].fact)}." if current else "")
    if main.status == CANCELLED:
        return (
            f"Got it. You no longer {sentence(main).removeprefix('you ')}."
            if main.subject == ME
            else "Got it. I will remember that this plan is off."
        )
    if main.status == ENDED:
        return f"Got it. {_capital(sentence(main, PAST))}, but not any more."
    text = f"Got it. {_capital(_join([sentence(f) for f in (now or named[:1])]))}"
    old = [
        f
        for m in closed
        for f in read(m.text)
        if f.status == NOW and f.attribute == main.attribute and not same_value(f.value, main.value)
    ]
    return f"{text}. Before that, {sentence(old[0], PAST)}." if old and main.status == NOW else f"{text}."


# ---- open questions -------------------------------------------------------------------------------
_COMMON = set(
    "a an the i me my mine we our you your he she it its they them is are was were be been am do does did have has had"
    " will would can could should may might must to of in on at for from with by as and or but not no yes what who whom"
    " whose which where when why how many much old tell know remember about any some there here this that these those"
    " now today currently before again ever still want like name kind type did s t".split()
)


def _content(text: str) -> set[str]:
    return {
        re.sub(r"(?:ing|ies|es|ed|s|y)$", "", w)
        for w in re.findall(r"[a-z0-9]+", clean(text).lower())
        if w not in _COMMON and len(w) > 1
    }


def fits(question: str, memory: RetrievedMemory) -> bool:
    if memory.similarity < MIN_SIMILARITY:
        return False
    return memory.similarity >= CLEAR_SIMILARITY or bool(_content(question) & _content(memory.text))


def grounded(answer: str, question: str, memories: Sequence[Memory]) -> bool:
    """False if the answer has a name or a number that neither the question nor a memory has."""
    known = plain(" ".join([question, *(m.text for m in memories)])).split()
    words = re.findall(r"(?<![.!?] )(?<!^)\b[A-Z][a-z]{2,}\b|\b\d+\b", answer)
    return all(
        any(w.lower() == k or (len(k) > 4 and distance(w.lower(), k) <= 1) for k in known) for w in words
    )


def quote(memories: Sequence[Memory]) -> str:
    texts = [f'"{m.text}"' for m in memories]
    return f"You told me: {_join(texts)}"


# ---- one message ----------------------------------------------------------------------------------
class Conversation:
    def __init__(self, engine: Any, llm: Any) -> None:
        self.engine, self.llm = engine, llm

    def reply(self, message: str, as_of: str | None = None, include_past: bool = False, k: int = 5) -> Reply:
        parts = split(message) or [Part(message, False)]
        out = Reply("", "rule")
        texts, mode = [], "rule"
        for part in parts:
            out.texts.append(part.text)
            if part.question:
                text, mode, memories = self._answer(part.text, as_of, include_past, k)
                seen = {m.id for m in out.memories}
                out.memories += [m for m in memories if m.id not in seen]
                out.ingests.append(self.engine.skip(part.text, "A question is answered, not stored."))
            else:
                text = self._store(part, out)
            if text not in texts:
                texts.append(text)
        lasting = [t for t in texts if not t.startswith("Okay. I did not save")]
        lasting = [t if i == 0 else t.removeprefix("Got it. ") for i, t in enumerate(lasting)]
        out.text, out.mode = " ".join(lasting or texts), mode
        return out

    def _facts(self, as_of: str | None = None) -> tuple[list[Known], list[Memory]]:
        memories = self.engine.all_memories()
        return known_facts(memories, as_of), memories

    def _store(self, part: Part, out: Reply) -> str:
        must = bool(part.facts) or bool(_KEEP_THIS.match(part.text))
        result = self.engine.ingest(part.text, "user", must_keep=must)
        out.ingests.append(result)
        closed = [self.engine.get(i) for i in result.closed_ids]
        return confirm(part, result, closed, self._facts()[0])

    def _answer(self, question: str, as_of: str | None, include_past: bool, k: int) -> tuple[str, str, list]:
        query = understand(question)
        if query and include_past and query.time == "now":
            query = Query(query.subject, query.attribute, "all", query.value)
        if query:
            facts, _ = self._facts(as_of)
            if found := answer_from_facts(query, facts):
                text, used = found
                ids = list(dict.fromkeys(u.memory.id for u in used))
                if as_of and used[0].memory.valid_to:
                    first = used[0].memory
                    text += f" (True from {first.valid_from[:10]} until {first.valid_to[:10]}.)"
                return text, "rule", self.engine.retrieve(question, max(k, len(ids)), as_of=as_of, only=ids)
        past = include_past or bool(_BEFORE.search(clean(question)))
        memories = self.engine.retrieve(question, k, as_of=as_of, include_past=past)
        memories = [m for m in memories if fits(question, m)]
        if query:  # a fact was asked for that no pattern found: another kind of fact is not an answer
            memories = [m for m in memories if not read(m.text) and _content(question) & _content(m.text)]
        if not memories:
            return (
                (
                    f"{UNKNOWN}. You have not told me {_asked_for(query)}."
                    if query
                    else f"{UNKNOWN}. You have not told me about that."
                ),
                "rule",
                [],
            )
        answer = self.llm.answer(question, [*memories, *(x for m in memories for x in m.linked)])
        if answer.mode == "llm" and not grounded(answer.text, question, memories):
            return quote(memories[:1]), "extractive", memories
        return answer.text, answer.mode, memories
