"""Turn a dataset question into a statement frame, using rules only (no model).

"What did Caroline research?" -> "Caroline researched {z}".  Questions that do not match a rule return None
and are either skipped or quoted literally by the caller.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

IRREGULAR = dict(
    p.split(":")
    for p in (
        "go:went do:did have:had get:got give:gave take:took make:made buy:bought see:saw say:said "
        "find:found "
        "tell:told think:thought come:came begin:began start:started win:won lose:lost write:wrote read:read "
        "meet:met run:ran lead:led feel:felt keep:kept leave:left bring:brought teach:taught speak:spoke "
        "spend:spent build:built hold:held hear:heard send:sent sing:sang swim:swam eat:ate drink:drank "
        "drive:drove ride:rode fly:flew grow:grew know:knew draw:drew choose:chose wear:wore break:broke "
        "fall:fell put:put set:set let:let cut:cut hurt:hurt quit:quit become:became catch:caught sell:sold "
        "pay:paid sit:sat stand:stood understand:understood lie:lay sleep:slept wake:woke forget:forgot "
        "be:was "
        "plan:planned stop:stopped shop:shopped prefer:preferred occur:occurred drop:dropped adopt:adopted "
        "throw:threw show:showed hang:hung fight:fought bake:baked snap:snapped jog:jogged spot:spotted "
        "submit:submitted beat:beat hit:hit"
    ).split()
)
PREP = {
    "for",
    "at",
    "in",
    "on",
    "to",
    "with",
    "after",
    "before",
    "during",
    "from",
    "about",
    "as",
    "when",
    "while",
    "by",
    "into",
    "near",
    "around",
    "last",
    "since",
    "over",
}
STRANDED = re.compile(r"\b(from|to|at|in|on|with|for)(?=$| (?:in|on|last|\d|during|after|before|when|for))")
SUBJ = r"(?:I|we|[A-Z][a-z]+(?:'s [a-z]+)?(?: and [A-Z][a-z]+(?:'s [a-z]+)?)?)"
AUX = r"(did|does|do|has|have|had)"
QUANTITY = {
    "how many": "the number",
    "how much": "the amount",
    "how long": "the length of time",
    "how often": "the frequency",
}
NOT_VERBS = {
    "not",
    "also",
    "ever",
    "first",
    "and",
    "or",
    "a",
    "the",
    "got",
    "went",
    "been",
    "just",
    "still",
    "now",
    "often",
    "always",
    "never",
}


def past(verb: str) -> str:
    if verb in IRREGULAR.values() or verb in (
        "used",
        "started",
    ):  # the question itself says "did ... used to"
        return verb
    if verb in IRREGULAR:
        return IRREGULAR[verb]
    if verb.endswith("e"):
        return verb + "d"
    if re.search(r"[^aeiou]y$", verb):
        return verb[:-1] + "ied"
    return verb + "ed"


def third(verb: str) -> str:
    if verb in ("have", "do", "go"):
        return {"have": "has", "do": "does", "go": "goes"}[verb]
    if re.search(r"(s|sh|ch|x|z)$", verb):
        return verb + "es"
    if re.search(r"[^aeiou]y$", verb):
        return verb[:-1] + "ies"
    return verb + "s"


@dataclass(frozen=True)
class Frame:
    """A parsed question. `form` is `clause` (subject + verb) or `np` (noun phrase + be)."""

    form: str
    wh: str
    noun: str = ""
    aux: str = ""
    subj: str = ""
    verb: str = ""
    rest: str = ""

    def _verb(self, subj: str) -> str:
        plural = self.aux in ("do", "have") if subj == self.subj else subj == "I"
        if self.aux == "did":
            return past(self.verb)
        if self.aux in ("do", "does"):
            return self.verb if plural else third(self.verb)
        if self.aux == "had":
            return "had " + self.verb
        return ("have " if plural else "has ") + self.verb

    def topic(self, subj: str | None = None) -> str:
        """Indirect question: `what Caroline researched`."""
        s = self.subj if subj is None else subj
        if self.form == "np":
            return f"{self.wh} {_swap(self.rest, self.subj, s)} {self.aux}"
        head = f"{self.wh} {self.noun}".strip()
        return _join(head, s, self._verb(s), _pronouns(self.rest, self.subj, s))

    def clause(self, z: str, subj: str | None = None) -> str:
        """Statement that answers the question with `z`."""
        s = self.subj if subj is None else subj
        head = self.noun.split(" of ")[0].split(" for ")[0]
        many = head.endswith("s") and not head.endswith("ss")
        be = ("were" if many else "was") if self.aux in ("did", "had") else ("are" if many else "is")
        if self.form == "np":
            return f"{_swap(self.rest, self.subj, s)} {self.aux} {self.fill(z)}"
        verb, rest = self._verb(s), _pronouns(self.rest, self.subj, s)
        if self.wh == "when":
            return _join(s, verb, rest, self.fill(z))
        if self.wh == "where":
            link = "" if STRANDED.search(rest) else "where"
            return _join("the place", link, s, verb, rest, be, z)
        if self.wh == "who":
            return _join("the person", s, verb, rest, be, z)
        if self.wh in QUANTITY:
            lead = QUANTITY[self.wh] + (f" of {self.noun}" if self.noun else "")
            return _join(lead, s, verb, rest, "was" if self.aux in ("did", "had") else "is", self.fill(z))
        if self.noun:
            return _join("the", self.noun, s, verb, rest, be, z)
        if not rest or (
            rest.split()[0] in PREP and not re.match(r"to (do|be|get|make|have)\b|\w+ that\b", rest)
        ):
            return _join(s, verb, self.fill(z), rest)
        return _join("what", s, verb, rest, be, z)

    def fill(self, z: str) -> str:
        if self.wh == "when":
            return f"during the {z} fair" if self.form == "clause" else f"the day of the {z} fair"
        if self.wh in QUANTITY:
            return f"one {z} dozen" if self.wh == "how many" else f"one full {z} cycle"
        if self.verb == "do" and not self.noun:
            return f"the {z} workshop"
        return z


def _join(*parts: str) -> str:
    return " ".join(p for p in parts if p)


def _swap(np: str, old: str, new: str) -> str:
    if old == new or not old:
        return np
    if old == "I":
        return re.sub(r"\bmy\b", "my" if new == "I" else f"{new}'s", np, count=1)
    return np.replace(f"{old}'s", "my" if new == "I" else f"{new}'s", 1)


def _pronouns(rest: str, old: str, new: str) -> str:
    if old == new:
        return rest
    if old == "I":
        rest = re.sub(r"\bmy\b", "their", rest)
        rest = re.sub(r"\bme\b", "them", rest)
        return re.sub(r"\bI\b", "they", rest)
    if new == "I":
        rest = re.sub(r"\b(?:him|her)self\b", "myself", rest)
        return re.sub(
            r"\b(her|his|their)\b(?= (?!(?:a|an|the|to|on|in|of|for|with|about|from|by|at|when|and)\b)\w)",
            "my",
            rest,
        )
    return rest


def _core(question: str) -> str:
    """Drop chatty lead-ins and trailing qualifiers, keeping one wh-question."""
    q = re.sub(r"\s+", " ", question).strip()
    q = re.split(r"(?<=[a-z\d]{3}[.!?]) ", q)[-1].rstrip("?").strip()
    m = re.match(
        r".*\b(?:wondering|remind me|confirm|remember|tell me)[,:]?(?: if you could)? "
        r"((?:what|when|where|which|who|how) .+)",
        q,
    )
    q = m.group(1) if m else q
    q = re.sub(r",? ?as mentioned (?:on|in|by) .+$", "", q)
    return q[:1].upper() + q[1:]


@lru_cache(maxsize=4096)
def parse(question: str) -> Frame | None:
    q = _core(question)
    if len(q.split()) > 22 or '"' in q or ";" in q or " or " in q:
        return None
    m = re.fullmatch(
        rf"(What|Which|When|Where|Who|How many|How much|How long|How often)(?: ([a-zA-Z][\w' -]*?))? {AUX} "
        rf"({SUBJ}) ([a-z]+)(?: (.+))?",
        q,
    )
    if m:
        wh, noun, aux, subj, verb, rest = m.groups()
        wh, noun, rest = wh.lower(), noun or "", rest or ""
        if noun and wh in ("when", "where", "who", "how long", "how often"):
            return None
        if re.search(r"\bago\b|^(earlier|more|less|older|faster|longer|later)\b", noun):
            return None
        if noun.split()[:1] in (["is"], ["was"], ["are"], ["were"], ["else"]):
            return None
        if verb in NOT_VERBS or verb.endswith("ly"):
            return None
        if aux in ("has", "have", "had") and not re.search(r"(ed|en|wn|ne|ad|ght|un|ung|de|ot|ld|t)$", verb):
            return None
        return Frame("clause", wh, noun, aux, subj, verb, rest)
    m = re.fullmatch(r"(What|When|Where|Who) (is|are|was|were) (.+)", q)
    if m:
        wh, aux, np = m.groups()
        owned = re.match(r"(my|[A-Z][a-z]+'s) [a-z]", np)
        named = wh == "What" and re.match(
            r"the (?:name|title|brand|color|breed|date|time|location) (?:of|on|in)\b", np
        )
        if (owned or named) and not re.search(
            r" (?:to|of|about|for|with|from|like|called|doing|going|planning|named|made|located)$", np
        ):
            subj = "" if not owned else "I" if np.startswith("my ") else np.split("'s")[0]
            return Frame("np", wh.lower(), "", aux, subj, "", np)
    return None


VERBS = {v for v in IRREGULAR if v != "be"} | set(
    (
        "visit organize host describe serve use enjoy like love want need call work play help support raise "
        "donate plan attend join complete finish create develop design learn practice try travel move live "
        "stay watch listen receive decide discuss share offer suggest recommend mention celebrate volunteer "
        "participate cook paint study explore collect order cancel purchase prepare return arrive open "
        "launch release apply graduate marry date chat talk walk hike dance pass look encounter discover "
        "realize notice improve manage face focus deal adopt name invite record perform hope bond involve "
        "pursue communicate relax motivate inspire provide sign transform achieve "
    ).split()
)
OWNER = r"[A-Z]\w+(?:'s?)(?: [a-z]+){1,2}?"
WIDE_SUBJ = (
    rf"(?:{OWNER}|[A-Z]\w+)(?:,? (?:and|or) (?:(?:his|her|their)(?: [a-z]+){{1,2}}?|{OWNER}|[A-Z]\w+))?"
)


@dataclass(frozen=True)
class Loose:
    """A question whose subject cannot be exchanged. `said` holds the statement with `{}` for the value."""

    wh: str
    about: str
    said: str
    value: str = "{}"
    subj: str = ""

    def topic(self, subj: str | None = None) -> str:
        return self.about

    def fill(self, z: str) -> str:
        return self.value.format(z)

    def clause(self, z: str, subj: str | None = None) -> str:
        return self.said.format(self.fill(z))


def _past(verb: str) -> str:
    return "chatted" if verb == "chat" else past(verb)


def _be(noun: str, was: bool) -> str:
    head = re.split(r" (?:of|for|in|at) ", noun)[0]
    many = head.endswith("s") and not head.endswith("ss")
    return ("were" if many else "was") if was else ("are" if many else "is")


def _loose(q: str) -> Loose | None:
    if "{" in q or len(q.split()) > 20 or " or " in q:
        return None
    m = re.fullmatch(
        r"(What|Who|What [a-z]+ [a-z]+|What [a-z]+) ((?:inspired|made|helped|sparked|gave|impressed|prompted|"
        r"motivated|caused|brought|led|headlined)|"
        r"(?:helps|gives|impresses|motivates|fuels|supports|frustrates)) (.+)",
        q,
    )
    if m:
        lead, verb, rest = m.groups()
        wh, _, noun = lead.partition(" ")
        was = "is" if verb.endswith("s") else "was"
        subject = f"the {noun} that" if noun else {"What": "what", "Who": "the person who"}[wh]
        return Loose(wh.lower(), f"{lead.lower()} {verb} {rest}", f"{subject} {verb} {rest} {was} {{}}")
    m = re.fullmatch(
        rf"(What|Which|When|Where)(?: ([a-z][\w' -]*?))? (is|was|has|have) ({WIDE_SUBJ}) "
        r"((?:been )?\w+ing)(?: (.+))?",
        q,
    )
    if m:
        wh, noun, aux, subj, verb, rest = m[1].lower(), *(x or "" for x in m.groups()[1:])
        bad = noun.split()[:1] in (["else"], ["is"], ["was"]) or verb.endswith("going")
        if (
            STRANDED.search(rest)
            or bad
            or rest.startswith("to ")
            or (aux in ("has", "have")) != ("been" in verb)
        ):
            return None
        did = _join(subj, aux, verb, rest)
        about = _join(wh, noun, did)
        if wh == "when":
            return None if noun else Loose(wh, about, f"{did} {{}}", "during the {} fair")
        if wh == "where":
            return None if noun else Loose(wh, about, f"the place where {did} {aux} {{}}")
        lead = f"the {noun} {did}" if noun else f"what {did}"
        value = "the {} workshop" if verb.endswith("doing") else "{}"
        return Loose("what", about, f"{lead} {_be(noun, aux == 'was')} {{}}", value)
    m = re.fullmatch(
        rf"(What|Which|When|Where|How|Why)(?: ([a-z][\w' -]*?))? (did|does|do) ({WIDE_SUBJ}) "
        rf"(?:(first|recently|usually|regularly) )?([a-z]+)(?: (.+))?",
        q,
    )
    if m and m[6] in VERBS and not (m[2] and m[1] in ("When", "Where", "How", "Why")):
        wh, noun, aux, subj, adverb, verb, rest = m[1].lower(), *(x or "" for x in m.groups()[1:])
        if noun.split()[:1] in (["else"], ["is"], ["was"]) or verb in ("feel", "describe", "look"):
            return None
        base, verb = verb, _past(verb) if aux == "did" else third(verb) if aux == "does" else verb
        be, did = _be(noun, aux == "did"), _join(subj, adverb, verb, rest)
        about = _join(wh, noun, did)
        if wh == "why":
            return Loose(wh, about, f"the reason {did} {be} {{}}", "a bet about {}")
        if wh == "how":
            return Loose(wh, about, f"the way {did} {be} {{}}", "with the help of {}")
        if wh == "when":
            return Loose(wh, about, f"{did} {{}}", "during the {} fair")
        if wh == "where":
            return None if STRANDED.search(rest) else Loose(wh, about, f"the place where {did} {be} {{}}")
        value = "the {} workshop" if base == "do" and not noun else "{}"
        return Loose("what", about, f"{f'the {noun}' if noun else 'what'} {did} {be} {{}}", value)
    m = re.fullmatch(r"(What|Who) (is|was) ((?:the|one of|a|[A-Z]\w+'s?) .+)", q)
    if m and not re.search(
        r" (?:to|of|about|for|with|from|like|called|doing|named|at|in|on)$| that was [A-Z]", m[3]
    ):
        return Loose(m[1].lower(), f"{m[1].lower()} {m[3]} {m[2]}", f"{m[3]} {m[2]} {{}}")
    return None


@lru_cache(maxsize=4096)
def parse_more(question: str) -> Frame | Loose | None:
    """`parse`, plus forms it leaves out. Used for the enlarged val and test sets only, so that the choice
    of targets in train and LongMemEval does not move.
    """
    return parse(question) or _loose(_core(question))
