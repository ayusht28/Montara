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
from datetime import UTC, datetime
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
    SAID,
    Fact,
    Part,
    _attribute,
    clean,
    distance,
    part_of,
    plain,
    read,
    same_attribute,
    same_value,
    split,
    unreal,
)  # fmt: skip
from .reader import may_change, rewrite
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


_DATE = re.compile(
    r"(?:\d{1,2}(?:st|nd|rd|th)? )?(?:mon|tues|wednes|thurs|fri|satur|sun)day\b|(?:\d{1,2}(?:st|nd|rd|th)? )?(?:january|february"
    r"|march|april|may|june|july|august|september|october|november|december)\b",
    re.I,
)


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
    person = (
        f"{fact.subject} {fact.name.capitalize()}"
        if fact.name and fact.name != fact.subject
        else fact.subject
    )
    owner = "your" if fact.subject == ME else f"your {person}'s"
    if fact.was == "denied":
        denied = _SAY.get(fact.attribute, ("", "", ""))[0].format(v=value, a="a")
        if denied:
            verb, _, rest = denied.partition(" ")
            you = "you" if fact.subject == ME else f"your {person}"
            if verb == "are":
                return f"{you} {'are' if fact.subject == ME else 'is'} not {rest}"
            return f"{you} {'do' if fact.subject == ME else 'does'} not {denied}"
    if re.fullmatch(_ACTIONS, fact.attribute) and not fact.label:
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
        if _DATE.match(value):
            value = "on " + re.sub(r"[a-z]{3,}", lambda m: m[0].capitalize(), value)
        return f"{owner} {fact.label or fact.attribute} {('is', 'was', 'should become')[when]} {value}"
    article = "an" if re.match(r"[aeiou]", value, re.I) else "a"
    phrase = phrase.format(v=value, a=article)
    if fact.subject == ME:
        return f"you {phrase}"
    who = f"your {person}" if re.fullmatch(_PEOPLE, fact.subject) else fact.subject.capitalize()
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
    wish: bool = False  # "When am I planning to move?"
    here: bool = False  # "Where am I right now?"


_WISHES = re.compile(r"\b(?:want|wants|wanted|would|like to|love to|plan|plans|planning|planned|going to|hope|hoping|wish"
                     r"|dream|thinking|thought|considering|intend|future|will|next)\b", re.I)  # fmt: skip
_BEFORE = re.compile(r"\b(?:did|used to|before|previous|previously|earlier|formerly|was|were|past|(?<!how )old|last|first|former"
                     r"|originally|have i (?:lived|worked)|prior)\b", re.I)  # fmt: skip
_ALL = re.compile(r"\b(?:all (?:the |my )?(?:places|cities|homes|jobs|companies)|every (?:place|city)|history|ever|so far"
                  r"|(?:places|cities|companies) (?:have|did|i))\b", re.I)  # fmt: skip
_TOPICS = (
    ("home", r"live|living|lived|lives|stay|staying|stayed|stays|reside|residing|resided|move|moving|moved|shift|shifting"
             r"|shifted|relocate|relocating|relocated|home|based|settled|settle"
             r"|(?:which|what) (?:city|place|town) (?:am i|do i|did i|is my|was i)"),
    ("job", r"do for (?:a )?living|profession|occupation|job title|do for work|my job|'s job|his job|her job"
            r"|kind of work|what work|my role"),
    ("employer", r"work|working|worked|works|employer|employed|job|join|joined|intern"),
    ("college", r"college|university"),
    ("studies", r"stud(?:y|ying|ied|ies)|doing (?:my|a) degree"),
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
    question = re.sub(r"\bdo(?:es)? for (?:a )?(?:living|work)\b", "do as a job", question, flags=re.I)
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
    if re.search(r"\bwho am i\W*$|\bmy name\b|\bam i called\b", text, re.I):
        return Query(ME, "name", "now")
    if re.search(r"\b(?:people|everyone|friends|they|family) call me\b", text, re.I):
        return Query(ME, "nickname", "now")
    if wish and re.search(
        r"\bto (?:become|be)\W*(?:in the future|later|one day|when i grow up)?\W*$", text, re.I
    ):
        return Query(who, "job", "plan")
    if re.search(
        r"\b(?:which|what) (?:city|place|town) did i (?:leave|move from)\b|\bwhere did i (?:leave|move from|come from)\b",
        text,
        re.I,
    ):
        return Query(ME, "home", "past")
    if re.search(r"\bwhere am i\W*(?:now|right now|currently)?\W*$", text, re.I):
        return Query(ME, "home", "now", here=True)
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
        if found := re.search(rf"\b(?:{words})\b" if not words.endswith("$)") else words, text, re.I):
            if attribute == "studies" and re.search(
                r"\bwhere\b|\bwhich (?:college|university|school)\b", text, re.I
            ):
                attribute = "college"
            if attribute == "home" and not re.search(r"\b(?:where|which|what|when|how long)\b", text, re.I):
                return None
            if (
                attribute == "home"
                and re.match(r"which|what", found[0], re.I)
                and re.search(r"\b(?:like|love|visit|go|hate|born|travel|win|trip)\b", text, re.I)
            ):
                return None
            if attribute != "age" and re.search(r"\b(?:who|why|how(?! (?:long|old)))\b", text, re.I):
                return None
            if attribute == "hometown" and not re.search(r"\bwhere (?:am|is|are) .*\bfrom\W*$", text, re.I):
                continue
            moving = attribute == "home" and re.match(r"move|moving|shift|relocat", found[0], re.I)
            if (
                moving
                and time == "past"
                and not re.search(r"\b(?:before|previous|earlier|from|used)\b", text, re.I)
            ):
                time = "now"  # "Where did I move?" asks for the new place
            if moving and re.search(r"\bfrom\W*$", text):
                time = "past"
            before = re.search(r"\bbefore (?:i (?:moved|shifted|came|went|joined) (?:to )?|moving to |shifting to |joining |living in )?"
                               r"(?P<v>(?!that|this|now|it|i\b)[\w .]+?)\W*$", text, re.I)  # fmt: skip
            to = (
                re.search(
                    r"\b(?:to|in|at|join) (?P<v>(?!(?:move|shift|relocate|live|stay|work|join|start|go|be)\b)[A-Za-z][\w .]*?)\W*$",
                    text,
                )
                if time == "when"
                else None
            )
            return Query(
                who,
                attribute,
                time,
                to["v"] if to else "",
                before["v"] if before else "",
                wish,
                bool(
                    re.search(
                        r"\b(?:right now|currently|at the moment|these days|today|staying)\b", text, re.I
                    )
                ),
            )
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
    known = next(
        (
            k.fact.subject
            for k in facts
            if k.fact.name == subject and subject != ME and k.fact.subject != subject
        ),
        "",
    )
    asked = Fact(known, attribute, "", NOW, subject) if known else Fact(subject, attribute, "", NOW)
    return [k for k in facts if same_attribute(k.fact.attribute, attribute) and same_subject(asked, k.fact)]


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
    past += [k for k in rows if k.fact.status in (PAST, ENDED) and k.fact.value and k.fact.was != "denied"]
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
    if query.attribute == "name" and query.subject != ME and not (state.now or state.past):
        state = state_of(facts, ME, query.subject)  # "What is my shop called?"
    if query.attribute == "employer" and not any((state.now, state.past, state.plans, state.over)):
        other = state_of(facts, query.subject, "workplace")
        state = other if any((other.now, other.past, other.plans)) else state_of(facts, query.subject, "job")
    if query.attribute == "job" and not state.now and query.time != "plan":
        other = state_of(facts, query.subject, "employer")
        state = other if other.now or not (state.past or state.over) else state
    now, past, plans = state.now, state.past, state.plans
    if query.time == "when":
        rows = plans if query.wish else [*now, *past]
        first = [k for k in rows if not query.value or _alike(k, query.value)][:1]
        if not first:
            return None
        return f'You told me on {_day(first[0].start)}: "{first[0].memory.text}"', first
    if query.value:
        if query.attribute in ("like", "dislike"):
            other = state_of(facts, query.subject, "dislike" if query.attribute == "like" else "like").now
            if not any(_alike(k, query.value) for k in now) and (
                hit := [k for k in other if _alike(k, query.value)]
            ):
                return f"No. {_capital(sentence(hit[0].fact, NOW))}.", hit[:1]
        return _yes_or_no(query, state)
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
        text = _capital(sentence(past[0].fact, PAST)) + " before."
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
        if query.here and state.stay and not same_value(state.stay[0].fact.value, now[0].fact.value):
            text += f" You also told me on {_day(state.stay[0].start)} that {sentence(state.stay[0].fact)}."
            return text, [*now[:8], *state.stay]
        return text, now[:8]
    hints = []
    if state.over and state.over[0].fact.value:
        over = state.over[0]
        hints.append(
            (sentence(over.fact, PAST) + ("" if over.fact.was == "denied" else ", but not any more"), over)
        )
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


_ABOUT_APP = re.compile(
    r"^\W*(?:(?:hey|hi|hello)\W+)?(?:how are you|how is it going|what is up|sup|who are you|what are you|what can you do|what do you do|what is your name)\b.{0,12}$",
    re.I,
)
NOT_SURE = "I'm not sure, please confirm"
ABOUT_APP = (
    "I am Montara, an assistant with a memory. Tell me facts about yourself, and ask me about them later."
)
_CORRECTION = re.compile(
    r"^\W*(?:(?:oh|no|nope|sorry|oops|wait|actually|my bad|correction|i made a mistake|typo)\b[,:. ]*)*"
    r"(?:(?:i (?:meant|mean)|it is|it was|make that|that should be|should be)(?: to (?:say|write|type))?|(?<=[,:. ])(?=[A-Za-z0-9]+,? not\b))"
    r" ?(?:in |at |to )?(?P<new>[\w .'-]+?)(?:,? (?:and )?not (?:in |at |to )?(?P<old>[\w .'-]+?)|,? instead of (?P<other>[\w .'-]+?))?\W*$",
    re.I,
)
_CONCRETE = re.compile(r"(?<=[a-z,] )[A-Z][a-z]+|\d")


_ACK = re.compile(
    r"^\W*(?:(?:ok|okay|k|cool|nice|great|good|fine|sure|alright|right|got it|hm+|haha+|lol|yes|no|yep|yeah|nope|wow|perfect"
    r"|awesome|no wait|wait|exactly|true|interesting|i see)\b\W*)+$",
    re.I,
)
# more was said than one fact: a second clause behind a comma, or a slip of the tongue
_MISTAKE = re.compile(r"\b(?:no wait|wait no|scratch that|i mean|i meant|oops|sorry|no no|or rather)\b", re.I)
_MORE_SAID = re.compile(
    rf"(?:[,;]|\s-\s|\band\b|\bbut\b|\bthen\b)\s*(?:\S+\s+){{2,}}\S+|{_MISTAKE.pattern}", re.I
)


def concrete(text: str) -> bool:
    """A statement of the speaker that names somebody, something or a number."""
    return bool(re.search(r"\b(?:I|i|my|My|we|We|our|Our)\b", text)) and bool(
        _CONCRETE.search(clean(text).replace(" I ", " i "))
    )


def _yours(line: str) -> str:
    """ "I no longer have my dog." becomes "You no longer have your dog."."""
    swap = {"i": "you", "my": "your", "am": "are", "me": "you", "mine": "yours", "myself": "yourself"}
    return _capital(re.sub(r"\b(?:I|my|am|me|mine|myself)\b", lambda m: swap[m[0].lower()], line, flags=re.I))


def confirm(part: Part, result: IngestResult, closed: Sequence[Memory], facts: list[Known]) -> str:
    """A short sentence about what was done with a statement."""
    if result.decision == "quarantined":
        return "I set this message aside for a safety check."
    if result.decision == "discarded":
        if _THANKS.match(part.text):
            return "You're welcome."
        if _BYE.match(part.text):
            return "Goodbye."
        if _ACK.match(part.text):
            return "Okay."
        return "Hello! Tell me something about yourself, or ask me about it." if _HELLO.match(part.text) else (
            "Okay. I did not save this, because it does not look like a lasting fact about you."
        )  # fmt: skip
    named = [f for f in part.facts if f.attribute != ANY and f.value]
    now = [f for f in named if f.status == NOW]
    if result.relation == "SAME":
        return f"I already know that {sentence(named[0])}." if named else "I already know that."
    if not named:
        if SAID.search(part.text) and re.match(r"(?:I|My) ", part.text):
            return f"Got it. {_yours(SAID.sub('', part.text))}"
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
        return (
            f"Got it. {_capital(sentence(main, PAST))}{'' if main.was == 'denied' else ', but not any more'}."
        )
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


_FORMS = {"bought": "buy", "sold": "sell", "gave": "give", "given": "give", "went": "go", "ate": "eat", "met": "meet",
          "taught": "teach", "wrote": "write", "won": "win", "lost": "lose", "broke": "break", "made": "make",
          "began": "begin", "chose": "choose", "found": "find", "paid": "pay", "took": "take", "ran": "run"}  # fmt: skip


def _content(text: str) -> set[str]:
    text = text.replace("[said: ", " ").replace("]", " ")  # the user's own words count too
    return {
        re.sub(r"(?:ing|ies|es|ed|s|y)$", "", _FORMS.get(w, w))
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


def _plain_dates(text: str) -> str:
    """ "December 20th" as "20 December", like everywhere else in the app."""
    months = "January|February|March|April|May|June|July|August|September|October|November|December"
    return re.sub(rf"\b({months}) (\d{{1,2}})(?:st|nd|rd|th)?\b(?!\d)", r"\2 \1", text)


def _when(stamp: str) -> datetime:
    return datetime.fromisoformat(stamp.replace("Z", "+00:00"))


def _known_kind(text: str) -> bool:
    return any(f.attribute != ANY or f.status != NOW for f in read(text))


def unsure(text: str) -> str:
    """For everything that the rule did not find itself: a wrong answer must never sound certain."""
    if (
        not text
        or text.startswith((UNKNOWN, NOT_SURE))
        or re.match(r"I (?:do not|don't) (?:know|have)\b", text)
    ):
        return text
    return f"{NOT_SURE}: {text}"


_DIRECT = re.compile(  # "Do I play chess?", not "Tell me about my hobbies"
    r"^\W*(?:(?:and|so|but|ok|hey|btw|also|then|well)\W+)*(?:who|whose|what|which|where|when|how|do|does|did|am|is|are|was"
    r"|were|have|has|had|will|can|could|should|would)\b",
    re.I,
)


def _closest(question: str, memories: Sequence[RetrievedMemory]) -> list[RetrievedMemory]:
    """The memories that fit a question best, at most two, the older one first."""
    asked = _content(question)
    active = [m for m in memories if m.status == "active"] or list(memories)
    best = sorted(active, key=lambda m: -(len(asked & _content(m.text)) + m.similarity))[:2]
    top = len(asked & _content(best[0].text))
    return sorted((m for m in best if len(asked & _content(m.text)) == top), key=lambda m: m.timestamp)


def _own_words(text: str) -> str:
    said = SAID.search(text)
    return said[0].strip()[len("[said: ") : -1] if said else text


def quote(memories: Sequence[Memory]) -> str:
    """What the user said, in the user's own words."""
    texts = [f'"{t}"' for t in dict.fromkeys(_own_words(m.text) for m in memories)]
    return f"You told me: {_join(texts)}"


# ---- one message ----------------------------------------------------------------------------------
class Conversation:
    def __init__(self, engine: Any, llm: Any) -> None:
        self.engine, self.llm = engine, llm
        self._asked: dict[tuple[str, str], bool] = {}  # so that the model is asked only once for each pair
        self._refused: list[tuple[datetime, str]] = []  # statements that were neither understood nor saved
        self._last: list[str] = []  # the memories of the answer before, for "who am I going with?"

    def reply(self, message: str, as_of: str | None = None, include_past: bool = False, k: int = 5) -> Reply:
        parts = [p for part in split(message) or [Part(message, False)] for p in self._understood(part)]
        out = Reply("", "rule")
        texts, mode = [], "rule"
        for part in parts:
            out.texts.append(part.text)
            if part.question:
                text, mode, memories = self._answer(part.text, as_of, include_past, k)
                quoted = text.startswith("You told me")
                read_by_model = mode != "rule" or any(SAID.search(m.text) for m in memories)
                newer = self._doubted(memories, part.text, quoted)
                if quoted and newer:  # the quoted words may be out of date: show both
                    text = unsure(f'{text}. Later you said: "{newer}"')
                elif not quoted and (read_by_model or newer):
                    text = unsure(text)
                self._last = [m.id for m in memories]
                seen = {m.id for m in out.memories}
                out.memories += [m for m in memories if m.id not in seen]
                out.ingests.append(self.engine.skip(part.text, "A question is answered, not stored."))
            else:
                text = self._store(part, out)
                small_talk = any(p.match(part.text) for p in (_THANKS, _BYE, _HELLO, _ACK))
                if not small_talk and text.startswith("Okay. I did not save"):
                    self._refused.append((datetime.now(UTC), part.text))
                if SAID.search(part.text):  # the language model read this message, not the rule
                    text = unsure(text.removeprefix("Got it. "))
            if text not in texts:
                texts.append(text)
        lasting = [t for t in texts if not t.startswith("Okay. I did not save")]
        lasting = [t if i == 0 else t.removeprefix("Got it. ") for i, t in enumerate(lasting)]
        said, hedge = lasting or texts, f"{NOT_SURE}: "
        if any(t.startswith(hedge) for t in said):  # said once, with the sure parts first
            said = [t for t in said if not t.startswith(hedge)] + [
                t if i == 0 else t.removeprefix(hedge)
                for i, t in enumerate(t for t in said if t.startswith(hedge))
            ]
        out.text, out.mode = " ".join(said), mode
        return out

    def _doubted(self, used: list, question: str, quoted: bool = False) -> str:
        """Something newer about the same thing that no pattern could read, or "". The old fact may then be
        out of date, for example after "the interview got shifted by a week". The rule compares only facts
        that it can read, so for a quote every newer message counts."""
        ids = {m.id for m in used}
        rows = [m for m in self.engine.all_memories() if m.status == "active"]
        times = [_when(m.created_at) for m in rows if m.id in ids]
        if not times:
            return ""
        old = max(times)
        clear = [_when(m.created_at) for m in rows if m.id not in ids and _known_kind(m.text)]
        unclear = [
            (_when(m.created_at), m.text)
            for m in rows
            if m.id not in ids and (quoted or not _known_kind(m.text))
        ]
        about = _content(question).union(*(_content(m.text) for m in used))
        later = sorted((w, t) for w, t in [*unclear, *self._refused] if w > old and not unreal(t))
        for when, text in reversed(later):
            next_one = not any(old < c < when for c in clear)  # "it" can only mean what was said just before
            if _content(text) & about or (next_one and re.search(r"\b(?:it|that|them|those)\b", text, re.I)):
                return _own_words(text)
        facts = [_yours(SAID.sub("", m.text)) for m in rows if m.id in ids][:2]
        changes = (t for _, t in reversed(later[-6:]) if any(self._may_change(f, t) for f in facts))
        return _own_words(next(changes, ""))

    def _may_change(self, fact: str, text: str) -> bool:
        if (fact, text) not in self._asked:
            self._asked[fact, text] = may_change(self.llm, fact, text)
        return self._asked[fact, text]

    def _facts(self, as_of: str | None = None) -> tuple[list[Known], list[Memory]]:
        memories = self.engine.all_memories()
        return known_facts(memories, as_of), memories

    def _understood(self, part: Part) -> list[Part]:
        """The part itself, or what the language model reads in it where the patterns read nothing or not all."""
        text = clean(part.text)
        if part.question or unreal(text) or any(p.match(part.text) for p in (_THANKS, _BYE, _HELLO, _ACK)):
            return [part]
        back = re.search(r"\b(?:returned|back) to\b", text, re.I) and [
            f for f in part.facts if f.attribute == "home"
        ]
        rest = _MORE_SAID.search(text)
        vague = bool(part.facts) and all(f.attribute == ANY and f.status == NOW for f in part.facts)
        if part.facts and not rest and not back and not vague:
            return [part]
        if _CORRECTION.match(text) and self._corrects(text):
            return [part]
        known = self._nearby(part.text)
        if back:  # "I went back to Aldi": work or home, whatever it was before
            for fact in (f for k in known for f in read(k)):
                if (
                    fact.subject == ME
                    and fact.attribute in ("employer", "college")
                    and same_value(fact.value, back[0].value)
                ):
                    verb = "work" if fact.attribute == "employer" else "study"
                    line = f"I {verb} at {back[0].value}."
                    return [Part(f"{line} [said: {part.text}]", False, read(line))]
            if not rest:
                return [part]
        found = [
            Part(f"{x} [said: {part.text}]", False, read(x)) for x in rewrite(self.llm, part.text, known)
        ]
        if not part.facts or vague:
            return found or [part]
        if _MISTAKE.search(text) and any(p.facts for p in found):
            return found
        have = {(f.subject, f.attribute, f.status) for f in part.facts}
        return [
            part,
            *(
                p
                for p in found
                if p.facts and not any((f.subject, f.attribute, f.status) in have for f in p.facts)
            ),
        ]

    def _nearby(self, text: str) -> list[str]:
        """Known facts that a message may change: the ones most like it, and the newest two."""
        rows = [m for m in self.engine.all_memories() if m.status in ("active", "closed")]
        newest = sorted(rows, key=lambda m: (m.timestamp, m.created_at), reverse=True)
        like = self.engine.retrieve(text, 3, include_past=True) if rows else []
        return list(
            dict.fromkeys([*(m.text for m in like), *(m.text for m in newest if m.status == "active")][:5])
        )

    def _corrects(self, text: str) -> bool:
        match = _CORRECTION.match(text)
        wrong = match and (match["old"] or match["other"])
        rows = [f for m in self.engine.all_memories() if m.status == "active" for f in read(m.text)]
        return any(f.value and (not wrong or same_value(f.value, wrong)) for f in rows)

    def _store(self, part: Part, out: Reply) -> str:
        if fixed := self._correct(part, out):
            return fixed
        must = (
            bool(part.facts)
            or bool(SAID.search(part.text))
            or bool(_KEEP_THIS.match(part.text))
            or concrete(part.text)
        )
        result = self.engine.ingest(part.text, "user", must_keep=must)
        out.ingests.append(result)
        closed = [self.engine.get(i) for i in result.closed_ids]
        return confirm(part, result, closed, self._facts()[0])

    def _correct(self, part: Part, out: Reply) -> str:
        """ "Sorry, I meant Oslo, not Lima": the newest memory with the wrong value is written again with the
        right one. The wrong one was never true, so it goes to the archive, not into the past."""
        match = _CORRECTION.match(clean(part.text))
        if not match or part.facts:
            return ""
        wrong, right = match["old"] or match["other"] or "", match["new"].strip()
        for memory in sorted(
            self.engine.all_memories(), key=lambda m: (m.timestamp, m.created_at), reverse=True
        ):
            facts = [f for f in read(memory.text) if f.value and (not wrong or same_value(f.value, wrong))]
            if memory.status == "active" and facts:
                text = re.sub(re.escape(facts[0].value), lambda _: right, memory.text, count=1, flags=re.I)
                if text == memory.text or not read(text):
                    return ""
                self.engine.archive(memory.id)
                result = self.engine.ingest(text, "user", must_keep=True)
                out.ingests.append(result)
                return "Got it, I corrected that. " + _capital(sentence(read(text)[0])) + "."
            if (
                not wrong
                and memory.status == "active"
                and _DATE.match(right)
                and (day := _DATE.search(memory.text))
            ):
                text = f"{memory.text[: day.start()]}{right}{memory.text[day.end() :]}"
                self.engine.archive(memory.id)
                out.ingests.append(self.engine.ingest(text, "user", must_keep=True))
                return "Got it, I corrected that. " + _yours(SAID.sub("", text).rstrip(".")) + "."
            if not wrong:
                return ""  # only the very last message can be meant
        return ""

    def _answer(self, question: str, as_of: str | None, include_past: bool, k: int) -> tuple[str, str, list]:
        if _ABOUT_APP.match(clean(question)):
            return ABOUT_APP, "rule", []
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
            memories = [
                m
                for m in memories
                if _content(question) & _content(m.text)
                and all(
                    query.subject in (f.subject, f.name.lower())
                    and (f.attribute == ANY or (f.status == PLAN and query.time == "plan"))
                    for f in read(m.text)
                )
            ]
        if not memories and not query and self._last:
            again = self.engine.retrieve(question, k, as_of=as_of, only=self._last)
            memories = [m for m in again if m.status == "active" and _content(question) & _content(m.text)]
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
        about = _whose(clean(question))
        if about != ME:  # what I play says nothing about what my brother plays
            memories = [m for m in memories if re.search(rf"\b{re.escape(about)}", clean(m.text), re.I)]
            if not memories:
                return f"{UNKNOWN}. You have not told me about that.", "rule", []
        if memories and unreal(
            memories[0].text
        ):  # a wish of others, a joke, a story: only what was said, no yes or no
            return quote(memories[:1]), "extractive", memories
        if _DIRECT.match(clean(question)):  # the user's own words are never invented; a written answer can be
            memories = _closest(question, memories)
            return quote(memories), "extractive", memories
        memories = self._with_news(question, memories, k, as_of, past)
        answer = self.llm.answer(question, [*memories, *(x for m in memories for x in m.linked)])
        if answer.mode == "llm" and not grounded(answer.text, question, memories):
            return quote(memories[:1]), "extractive", memories
        text = re.sub(r"^Yes(?=, [^.]*\b(?:never|not|no longer)\b)", "No", answer.text)
        if any(text.strip(" .") == SAID.sub("", m.text).strip(" .") for m in memories):
            text = _yours(text)  # the model only repeated the note
        return _capital(_plain_dates(text)), answer.mode, memories

    def _with_news(self, question: str, memories: list, k: int, as_of: str | None, past: bool) -> list:
        """Also the newer memories that name the same thing: "Bruno ran away" matters for "Do I have a dog?"."""
        names = {w for m in memories for w in re.findall(r"\b[A-Z][a-z]{2,}\b", SAID.sub("", m.text)[2:])}
        seen = {m.id for m in memories}
        news = [
            m.id
            for m in self.engine.all_memories()
            if m.status == "active"
            and m.id not in seen
            and names & set(re.findall(r"\b[A-Z][a-z]{2,}\b", m.text))
        ]
        more = self.engine.retrieve(question, 3, as_of=as_of, include_past=past, only=news) if news else []
        return sorted([*memories, *more], key=lambda m: m.timestamp) if more else memories
