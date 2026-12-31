# ruff: noqa: E501  (long sentence patterns are easier to read on one line)
"""Reads simple facts out of a message: who, which attribute, which value, and whether it is true now.

"I would like to move to Boston" is (me, home, Boston, plan). A plan, a past fact or a short stay is never read
as a present fact. This is a set of general sentence patterns, not a trained model: what does not fit any
pattern gives no fact, and the caller must then say so or use another method.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field, replace
from functools import cache, lru_cache

from .embedder import local_snapshot
from .settings import base_config

NOW, PAST, PLAN, STAY, ENDED, CANCELLED = "now", "past", "plan", "stay", "ended", "cancelled"
ME = "i"
ANY = "*"  # an attribute that the message does not name: "I left Infosys"


@dataclass(frozen=True)
class Fact:
    subject: str  # "i", "sister", "meena"
    attribute: str  # "home", "employer", "favourite colour", ...
    value: str  # as it was written
    status: str
    name: str = ""  # "my sister Meena": subject "sister", name "meena"
    single: bool = True  # only one value can be true at a time
    was: str = ""  # "over": "used to" says that this value is over; "denied": "I don't live in Pune"
    label: str = field(default="", compare=False)  # the attribute as it was written: "DBMS exam"

    @property
    def key(self) -> tuple[str, str]:
        return self.subject, self.attribute


@dataclass(frozen=True)
class Part:
    """One statement or question of a message."""

    text: str
    question: bool
    facts: tuple[Fact, ...] = ()


# ---- words ----------------------------------------------------------------------------------------
_SHORT = {
    r"jus|juz": "just", r"re-?joined": "joined", r"re-?joining": "joining",
    r"liv|livin": "live", r"frm|fm": "from",
    r"i ?['’]?m|iam": "I am", r"i['’]ve|ive": "I have", r"i['’]d": "I would", r"i['’]ll": "I will",
    r"we['’]re": "we are", r"we['’]ve": "we have", r"we['’]ll": "we will",
    r"don['’]?t": "do not",
    r"doesn['’]?t": "does not", r"didn['’]?t": "did not", r"isn['’]?t": "is not", r"wasn['’]?t": "was not",
    r"haven['’]?t": "have not", r"hasn['’]?t": "has not", r"won['’]?t": "will not", r"can['’]?t": "can not",
    r"wouldn['’]?t": "would not", r"aren['’]?t": "are not",
    r"wanna": "want to", r"gonna": "going to", r"gotta": "have to", r"what['’]?s": "what is",
    r"where['’]?s": "where is", r"who['’]?s": "who is", r"when['’]?s": "when is", r"u": "you", r"ur": "your",
    r"fav|favorite|favourit": "favourite", r"colou?r": "colour", r"rn": "right now", r"nd|n|&": "and",
    r"bday": "birthday", r"sis": "sister", r"bro": "brother", r"mom|mum|mummy": "mother", r"dad|papa": "father",
    r"cuz|coz|bcoz": "because", r"b4": "before", r"hav|hv": "have", r"wher|whr": "where", r"wat|wht": "what", r"abt": "about", r"bfr": "before",
    r"jst": "just", r"yrs": "years", r"yr": "year", r"thats": "that is", r"any ?more|any ?longer": "anymore",
}  # fmt: skip
_SHORT = {re.compile(rf"(?<![\w'’])(?:{k})(?![\w'’])", re.I): v for k, v in _SHORT.items()}

# Words of the patterns below. A misspelt word is corrected only to one of these, never inside a value that
# is a real word. The order decides when two are equally close.
_LEXICON = """live living lived lives moved moving move shifted shifting shift relocated relocating relocate
staying stayed work working worked works joined job want would like love planning plan plans going thinking hope
hoping might used before now currently where what when which favourite colour name sister brother mother father
friend birthday longer anymore changed switched started company city previously earlier study studying college
married engineer teacher doctor student remember actually visiting number phone address birthday next month year
week really should never settled planned dream wish""".split()


@cache
def _known_words() -> frozenset[str]:
    """Correctly written words, from the word list of the embedder. Empty (no correction) if it is missing."""
    try:
        model = base_config()["models"]["embedder"]
        text = (local_snapshot(model["repo"], model["revision"]) / "vocab.txt").read_text(encoding="utf-8")
    except OSError:
        return frozenset()
    return frozenset(w for w in text.split("\n") if w.isalpha() and len(w) > 2)


def distance(a: str, b: str, limit: int = 2) -> int:
    """Edits between two words; two neighbouring letters in the wrong order count as one."""
    if abs(len(a) - len(b)) > limit:
        return limit + 1
    before, row = [], list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        older, before, row = before, row, [i]
        for j, y in enumerate(b, 1):
            cost = min(before[j] + 1, row[j - 1] + 1, before[j - 1] + (x != y))
            if i > 1 and j > 1 and x == b[j - 2] and a[i - 2] == y:
                cost = min(cost, older[j - 2] + 1)
            row.append(cost)
    return row[-1]


def _spell(match: re.Match) -> str:
    word = match[0]
    low = word.lower()
    known = _known_words()
    if len(low) < 4 or low in known or not known or low in _LEXICON:
        return word
    if word[0].isupper() and match.start() > 0:  # a name
        return word
    allowed = 2 if len(low) >= 7 else 1
    best = min(_LEXICON, key=lambda w: distance(low, w))
    return best if distance(low, best) <= allowed and best[0] == low[0] else word


SAID = re.compile(r"\s*\[said: .*\]\s*$", re.S)  # the user's own words behind a rewritten fact


def unreal(text: str) -> bool:
    """A joke, a condition, or what somebody else thinks."""
    return bool(_UNREAL.search(clean(text)) or _HEARSAY.search(clean(text)))


@lru_cache(maxsize=4096)
def clean(text: str) -> str:
    text = SAID.sub("", text)
    text = re.sub(r"\b(mov(?:e|ed|ing)|shift(?:ed|ing)?) too (?=[A-Za-z])", r"\1 to ", text, flags=re.I)
    text = " ".join(text.replace("’", "'").split())
    for pattern, full in _SHORT.items():
        text = pattern.sub(full, text)
    return re.sub(r"[A-Za-z]+", _spell, text)


# ---- values ---------------------------------------------------------------------------------------
_TIME = (
    r"now|nowadays|currently|recently|lately|today|yesterday|tomorrow|tonight|soon|finally|already|still|again"
    r"|instead|some ?day|one day|permanently|temporarily|anymore|right now|these days|at the moment|for good|for now|forever"
    r"|(?:last|next|this|past|every|early|late|end of) (?:\w+ )?(?:week|weekend|month|year|summer|winter|spring"
    r"|autumn|monsoon|january|february|march|april|may|june|july|august|september|october|november|december"
    r"|monday|tuesday|wednesday|thursday|friday|saturday|sunday)"
    r"|(?:in|since|from|until|till|around|by|back in) (?:\d{4}|january|february|march|april|may|june|july|august"
    r"|september|october|november|december|a|the|my|last|next|childhood|\d+ \w+|two \w+|three \w+)\b"
    r"|(?:a|an|one|two|three|four|five|six|few|some|\d+)(?: \w+)? (?:days?|weeks?|months?|years?) (?:ago|back)"
    r"|for (?:a|an|the|my|work|studies|college|this|two|three|four|five|six|few|some|\d+|almost|about|over|now)\b"
)
_STOP = re.compile(
    rf"\s*(?:[,;:!?()\n]|\.(?=\s|$)|\s-+\s|\s(?=(?:{_TIME})(?:\W|$))"
    r"|\s(?:and|but|because|since|so|with|when|where|which|who|while|though|although|if|or|as|after|before|then"
    r"|yet|too|also|please|bro|yaar|lol|haha|not|near|from|to|that|is|was|are|by|just|actually|btw|though|a lot|so much|very much|the most|more than)\b).*$",
    re.I | re.S,
)
_ALIAS = {"bombay": "mumbai", "bengaluru": "bangalore", "calcutta": "kolkata", "madras": "chennai",
          "poona": "pune", "gurugram": "gurgaon", "washington d c": "washington dc", "nyc": "new york",
          "united states": "usa", "us": "usa", "united kingdom": "uk", "america": "usa"}  # fmt: skip


def _value(raw: str, small: bool = False) -> str:
    """The value at the start of `raw`, without what follows it. With `small`, articles are removed."""
    value = _STOP.sub("", " " + raw.strip() + " ").strip(" .'\"")
    value = re.sub(rf"\s+(?:{_TIME})$", "", value, flags=re.I)
    return re.sub(r"^(?:a|an|the|some)\s+", "", value, flags=re.I) if small else value


def _place(raw: str) -> str:
    value = _value(raw)
    if area := re.match(
        r"\s*([\w']+(?: [\w']+)?), ([A-Z]\w+(?: [A-Z]\w+)?)(?=\W*$| (?:now|since|last|with)\b)", raw
    ):
        if plain(area[1]) == plain(value):
            value = f"{area[1]}, {area[2]}"  # "Kothrud, Pune"
    if re.match(r"(?:the (?:usa?|uk|uae|netherlands|philippines|united \w+|states))\b", value, re.I):
        return value
    if re.match(r"(?:a|an|the|my|our|his|her|their|this|that|it|here|there|some|new (?:flat|house|home|place"
                r"|city|apartment)|different|another|bigger|smaller|same)\b", value, re.I):  # fmt: skip
        inside = re.search(
            r"\b(?:in|at) (?!a\b|the\b|my\b)(.+)", re.split(r"\s(?:and|but|then)\s", raw)[0], re.I
        )
        return _place(inside[1]) if inside else ""
    return value if value and len(value.split()) <= 5 and not value.isdigit() else ""


def plain(value: str) -> str:
    value = " ".join(re.findall(r"\w+", value.lower().replace(".", " ")))
    value = re.sub(r"\bwashington d c\b", "washington dc", value)
    value = re.sub(r"^(?:(?:on|at|in) )?(?:the |a |an )?", "", value)
    return " ".join(_ALIAS.get(value, value).split())


def same_attribute(a: str, b: str) -> bool:
    """ "DBMS exam" and "exam" are the same event, unless both are named more closely."""
    if a.rstrip("s") == b.rstrip("s"):
        return True
    return a == b or (
        bool(_EVENT.search(a) and _EVENT.search(b)) and (a.endswith(" " + b) or b.endswith(" " + a))
    )


def same_value(a: str, b: str) -> bool:
    a, b = plain(a), plain(b)
    return a == b or (min(len(a), len(b)) >= 6 and a.isalpha() and b.isalpha() and distance(a, b) <= 1)


def part_of(a: str, b: str) -> bool:
    """ "Pune" is part of "Kothrud, Pune"."""
    a, b = set(plain(a).split()), set(plain(b).split())
    return bool(a) and a < b


# ---- the state of a statement ---------------------------------------------------------------------
_UNREAL = re.compile(
    r"^\s*(?:\w+ )?(?:if|suppose|imagine|assume|pretend)\b|\b(?:kidding|joking|just a joke|jk|in my dreams?|dreamt"
    r"|as if|in a (?:movie|game|story)|hypothetically|unless|almost (?!always|every|all|\d)\w+(?:ed|t|k)|nearly \w+(?:ed|t|k)"
    r"|(?:story|novel|film|movie|book|poem|script|play|game|comic) (?:about|where|in which|based on)|(?:i|we) (?:had a )?dream(?:t|ed)? (?:that|last night|i))\b",
    re.I,
)
_SAYS = (
    r"(?:think|say|said|believe|suggest|ask|want|tell|told|insist|expect|claim|assume|guess|joke|hope|wish|pretend"
    r"|imagine|spread|swear|swore|thought|heard)(?:s|ed|ing)?"
)
_HEARSAY = re.compile(  # what somebody else thinks or says about the speaker is not the speaker's own fact
    rf"^(?!\W*(?:(?:and|so|but|well|hey|ok|yes|no|btw)\W+)*(?:i|we)\b).*?\b{_SAYS}\b(?: (?!and\b|but\b)[\w']+){{0,3}}? (?:i|me to|that my|my)\b"
    r"|\bthere (?:is|was) a (?:rumou?r|joke)\b|\baccording to\b",
    re.I,
)
_WISH = re.compile(
    r"\b(?:would|will|want|wants|wanted|wish|wishes|plan|plans|planned|planning|going to|hope|hopes|hoping"
    r"|think|thinking|thought of|might|may|maybe|could|should|consider|considering|dream|dreaming|intend"
    r"|intending|decided|need|needs|aim|aiming|looking|trying|try|about to|supposed to|love to|like to|due to"
    r"|excited to|prefer to|dreams|plans|ready to|have to|has to|shall)\b",
    re.I,
)
_FUTURE = re.compile(
    r"\b(?:next (?:\w+ )?(?:week|month|year|summer|winter|spring|monday|tuesday|wednesday|thursday|friday"
    r"|saturday|sunday|january|february|march|april|may|june|july|august|september|october|november|december)"
    r"|tomorrow|soon|some ?day|one day|in the future"
    r"|in (?:a|an|one|two|three|four|five|six|few|\d+)(?: \w+)? (?:days?|weeks?|months?|years?)|later this)\b",
    re.I,
)
_SHORT_STAY = re.compile(
    r"\b(?:this week(?:end)?|for (?:a|an|the|this|one|two|three|four|five|\d+|some|few|just)(?: \w+){0,2} "
    r"(?:days?|nights?|weeks?|weekend|holidays?|vacation|trip|conference|wedding|meeting|event|festival|months?)"
    r"|temporarily|for now|on (?:a )?(?:vacation|holiday|trip|leave|tour)|until|till|visiting|only for)\b",
    re.I,
)
_NOT = re.compile(r"\b(?:not|no longer|stopped|never)\b", re.I)


# ---- subjects -------------------------------------------------------------------------------------
_PEOPLE = (
    "sister|brother|mother|father|parents|friend|best friend|wife|husband|son|daughter|cousin|uncle|aunt"
    "|grandmother|grandfather|grandma|grandpa|grandparents|roommate|flatmate|boss|manager|colleague|neighbour"
    "|neighbor|girlfriend|boyfriend|partner|fiance|fiancee|teacher|nephew|niece|family|elder brother|elder sister"
    "|younger brother|younger sister|older brother|older sister|little brother|little sister|big brother"
    "|big sister|twin|ex"
)
_NO_NAME = (
    "i|we|you|he|she|it|they|this|that|who|there|here|people|everyone|someone|nobody|and|but|so|also|now|then"
    "|yes|no|well|ok|okay|hey|hi|hello|just|my|our|your|his|her|their|the|a|an|to|of|in|at|where|what|when|which"
    "|do|does|did|am|is|are|was|were|have|has|had|not|really|actually|currently|recently|finally|still|never"
    "|always|already|only|been|be|will|would|want|used|like|love|going|again|both|all|today|yesterday|job|office"
    "|company|life|exam|meeting|because|since|once|if|as|for|from|with|or|that|than|about|before|after|please"
    "|got|left|joined|thinking|planning|moved|shifted|shifting|moving|living|working|started|switched|bought|quit"
    "|lived|worked|staying|hoping|looking|trying|studying|relocated|feeling|having|being|getting|city|house|address"
)
_VERBS = (
    "wants|wanted|plans|planned|hopes|wishes|thinks|might|may|could|should|will|would|lives|stays|works|moves|shifts"
    "|resides|studies|likes|loves|hates|enjoys|uses|drives|joins|became|becomes|recently|just|also|is|was|has|had"
    "|home|place|flat|month|week|year|day|time|yo|bro|dude|lol|today|going|used|said|says|told|and|got|gets|quits"
)
_WHO = (
    rf"(?P<who>(?:my|our) (?P<rel>{_PEOPLE})(?P<name>,? (?!(?:{_NO_NAME}|{_VERBS})\b)[A-Za-z]+(?=,? )(?!'))?"
    rf"|i|we|(?!(?:{_NO_NAME}|{_VERBS})\b)(?P<only>[A-Za-z]+))"
)
_MORE = (
    r"(?P<aux>(?:,? (?:am|is|are|was|were|be|been|being|have|has|had|having|do|does|did|not|never|no longer|now"
    r"|currently|still|just|recently|finally|already|really|actually|also|would|will|like|love|want|wants|wanted"
    r"|to|plan|plans|planned|planning|going|hope|hopes|hoping|wish|wishes|think|thinking|of|about|might|may|maybe"
    r"|could|should|consider|considering|dream|dreams|dreaming|intend|intending|decided|need|needs|soon|used|get"
    r"|getting|trying|try|looking|forward|always|only|permanently|temporarily|probably|definitely|even|both|all"
    r"|today|someday|one day|that|i|we|stopped|once|originally|previously|formerly|earlier|recently|then|ready"
    r"|excited|supposed|due|cancelled|canceled|dropped|my|idea|aiming|aim|prefer|shall|too|so|at|the|moment|these|days|right|a|bit|lot|bought|flat"
    r"|and|yesterday|last|week|month|year|back|have|completely|officially|very|much|seriously|eventually))*?)"
)


def _subject(match: re.Match) -> tuple[str, str]:
    if match["rel"]:
        relation = {"neighbor": "neighbour", "grandma": "grandmother", "grandpa": "grandfather"}
        rel = match["rel"].lower()
        return relation.get(rel, rel), (match["name"] or "").strip(", ").lower()
    if match["only"]:
        return match["only"].lower(), match["only"].lower()
    return ME, ""


def _pattern(verbs: str, rest: str = r"(?P<rest>.*)") -> re.Pattern:
    return re.compile(rf"(?<![\w']){_WHO}{_MORE} (?P<verb>{verbs})\b{rest}$", re.I | re.S)


_MOVE = _pattern(
    r"returned|came back|went back|coming back|going back|return|go back|move|moves|moving|moved|shift|shifts|shifting|shifted|relocate|relocates|relocating|relocated|migrate"
    r"|migrated|migrating|settle|settled|settling"
)
_LIVE = _pattern(
    r"live|lives|living|lived|stay|stays|staying|stayed|reside|resides|residing|resided|based|settled"
)
_WORK = _pattern(r"work|works|working|worked|intern|interning|interned|employed")
_JOIN = _pattern(
    r"join|joins|joining|joined|(?:got|get|getting|start|started|starting|took|take|have|has|found|landed|accepted)"
    r"(?: a| an| my| the)?(?: \w+)? (?:job|position|role|internship|offer|working|work)"
)
_LEAVE = _pattern(r"left|leaving|leave|quit|quitting|resigned|resign|resigning|moved out|moving out|move out")
_STUDY = _pattern(r"study|studies|studying|studied")
_DEGREE = _pattern(
    r"do|does|doing|did|pursue|pursuing|completed|complete|finished|finishing|graduated",
    r"(?P<rest>(?= (?:\w+ ){0,3}(?:mba|b\.?sc|m\.?sc|b\.?tech|m\.?tech|b\.?e|b\.?a|m\.?a|b\.?com|m\.?com|bca|mca|bba|ph\.?d|degree"
    r"|masters?|bachelors?|diploma|engineering|law|medicine|mbbs)\b).*)",
)
_BE = _pattern(r"am|is|are|was|were|became|become|becoming|be|turned|turning|got|get|getting|been")
_LIKE = _pattern(r"like|likes|love|loves|enjoy|enjoys|hate|hates|dislike|dislikes|adore|liked|loved")
_USE = _pattern(r"drive|drives|driving|drove|ride|rides|riding|rode|use|uses|using|speak|speaks")
_SWITCH = _pattern(r"switched|switch|switching|changed|change|changing|replaced|traded")
_HABIT = _pattern(
    r"wake up|wakes up|woke up|get up|gets up|sleep|sleeps|go to (?:bed|sleep|the gym|gym|office|work)"
    r"|goes to (?:bed|sleep|the gym|gym|office|work)|reach office|have (?:breakfast|lunch|dinner)"
    r"|eat (?:breakfast|lunch|dinner)"
)
_VISIT = _pattern(
    r"visit|visiting|visited|travel|travelling|traveling|travelled|traveled|went|go|going|fly|flying|trip"
)
_DO = _pattern(r"buy|learn|start|become|get|build|write|run|make|open|study|read|join|do|finish|adopt|quit|apply|see|meet"
               r"|try|cook|play|marry|sell|take|watch|complete|pursue|win")  # fmt: skip

_TITLES = re.compile(
    r"\b(?:\w+(?:eer|ist|yst|tician|chef|smith|man|woman)|(?:\w+ )*(?:student|teacher|doctor|nurse|lawyer|driver"
    r"|manager|designer|developer|programmer|professor|lecturer|accountant|architect|writer|author|actor|actress"
    r"|singer|musician|painter|photographer|pilot|farmer|chef|baker|banker|broker|clerk|director|producer|editor"
    r"|translator|consultant|contractor|trainer|coach|researcher|officer|intern|assistant|technician|electrician"
    r"|plumber|mechanic|tailor|barber|cashier|waiter|waitress|freelancer|founder|ceo|cto|analyst|tester|librarian"
    r"|physician|surgeon|vet|tutor|principal|politician|soldier|sailor|dancer|entrepreneur|businessman|judge"
    r"|trader|receptionist|secretary|supervisor|teaching assistant|homemaker|housewife))$",
    re.I,
)
_NOT_TITLE = re.compile(r"\b(?:person|fan|girl|boy|man|woman|human|christmas|optimist|pessimist)$", re.I)
_DIET = re.compile(
    r"^(?:a |an )?(?:pure )?(vegetarian|vegan|non ?-?vegetarian|eggetarian|pescatarian)\b", re.I
)
_BOND = re.compile(r"^(?:now )?(single|married|engaged|divorced|separated|widowed|unmarried)\b", re.I)
_SINGLE = re.compile(
    r"(?:^|\s)(?:favou?rite [\w ]+|(?:\w+ )?(?:name|nickname|number|email|email id|address|birthday|age|city"
    r"|hometown|home|height|weight|size|car|bike|phone|laptop|college|school|university|company|office|job|major"
    r"|course|branch|semester|salary|rent|goal|exam|meeting|appointment|interview|flight|train|deadline|wedding"
    r"|class|roll number|blood group|password|pin|wifi password|gym|bank|budget|team|boss|manager|roommate|flatmate"
    r"|guide|girlfriend|boyfriend|wife|husband|cgpa|gpa|subject|dream job|shift|exam date))$",
    re.I,
)
_HOLDER = re.compile(rf"^(?P<who>{_PEOPLE}|\w+)'s (?P<attr>.+)$", re.I)
_MY = re.compile(
    r"(?<![\w'])(?:my|our|the(?= (?:\w+ ){0,2}(?:exam|meeting|appointment|interview|flight|train|deadline|wedding|class"
    r"|trip|viva)\b)) (?P<attr>(?!name is not)[a-z][\w']*(?: (?!is\b|are\b|was\b|were\b|has\b|have\b|will\b"
    r"|got\b|changed\b|moved\b|shifted\b|and\b|in\b|to\b|at\b|used\b)[\w']+){0,3})"
    r"(?P<aux>(?: (?:has|have|had|been|is|are|was|were|will|be|got|now|just|recently|also|still|not|no longer"
    r"|might|may|used|to|would|currently))*?) "
    r"(?P<verb>is|are|was|were|be|called|named|changed|moved|shifted|rescheduled|postponed|preponed|updated)\b"
    r"(?P<rest>.*)$",
    re.I | re.S,
)
_IS_MY = re.compile(
    r"^(?:\W|and |so |well |actually |now )*(?P<value>[\w' ]{2,40}?) (?:is|are|was) (?P<now>now |still )?(?:my|our) "
    r"(?P<attr>(?:new |current |old )?favou?rite [\w ]+?|hometown|home ?town|new (?:city|home|job|phone number|car))"
    r"(?P<rest>(?:\W|\s(?:now|anymore|these|right|since|but|from)\b).*)?$",
    re.I | re.S,
)
_NAMED = re.compile(
    r"\b(?:i|we) (?:\w+ ){0,3}?(?:have|has|got|adopted|own|bought)(?: \w+){0,2}? (?:a |an |one )?(?:\w+ )?"
    r"(?P<what>dog|cat|puppy|kitten|pet|parrot|fish|rabbit|hamster|son|daughter|sister|brother|friend|bird|horse|cow)"
    r"(?:,)? (?:named|called|whose name is|and (?:his|her|its) name is) (?P<value>.+)$",
    re.I | re.S,
)


def _status(aux: str, verb: str, rest: str) -> str:
    """The state that the words around a verb give to it. "" if nothing should be learnt from it."""
    words, verb = f" {aux.lower()} ", verb.lower()
    if re.search(r"\bused to\b", words):
        return ENDED if re.search(r"\bnot\b", words) and "did" not in words else PAST
    wish = _WISH.search(words)
    if wish and re.search(r"\b(?:was|were|had|almost|nearly)\b", words):
        return ""  # "I was going to move": it did not happen, and it says nothing about now
    denied = (
        _NOT.search(words)
        or re.search(r"\b(?:cancell?ed|dropped)\b", words)
        or re.search(r"\banymore\b", rest, re.I)
    )
    if wish:
        return CANCELLED if denied else PLAN
    if denied:
        if "never" in words or re.search(r"\byet\b", rest, re.I) or re.search(r"\bdid\b", words):
            return ""
        return ENDED
    if re.search(r"\b(?:previously|formerly|once|originally|earlier)\b", words) and "have" not in words:
        return PAST
    if re.search(r"\b(?:was|were|had)\b", words):
        return PAST
    return NOW


def _was(aux: str, rest: str, status: str) -> str:
    if status == ENDED:
        return "" if re.search(r"\b(?:anymore|no longer|stopped|now)\b", f"{aux} {rest}", re.I) else "denied"
    return "over" if re.search(r"\bused to\b", aux, re.I) else ""


def _find(pattern: re.Pattern, text: str) -> re.Match | None:
    """The first match whose subject can be a person. A single unknown word counts as a name only if it is
    written with a capital letter or stands directly before a verb such as "lives" or "moved"."""
    match = pattern.search(text)
    while match:
        name, verb = match["only"], match["verb"].lower()
        if name and re.search(r"\b(?:the|a|an|this|that) (?:\w+ )?$", text[: match.start()], re.I):
            match = pattern.search(
                text, match.start() + 1
            )  # "The Eiffel Tower is in Paris" is not about a person
            continue
        first = not re.search(r"\w", text[: match.start()])
        if not name or name[0].isupper() or (first and not match["aux"] and re.search(r"(?:s|ed)$", verb)):
            return match
        match = pattern.search(text, match.start() + 1)
    return None


def _home(text: str) -> list[Fact]:
    match = _find(_MOVE, text)
    if match:
        rest, verb = match["rest"], match["verb"].lower()
        status = _status(match["aux"], verb, rest)
        subject, name = _subject(match)
        target = re.search(
            r"^(?: (?!to\b|into\b|from\b)[\w']+){0,4}?(?: from (?P<old>.+?))?,? (?:to|into)(?: live in)? (?P<new>.+)$",
            rest,
            re.I | re.S,
        ) or re.search(
            r"^(?: (?:back|down|here|permanently|happily))? in(?P<old>)? (?P<new>.+)$", rest, re.I | re.S
        )
        if status and target and (place := _place(target["new"])):
            if status == ENDED:  # "I am not moving to Oslo": a plan that is off, not a home that was left
                status = CANCELLED if verb.endswith("ing") else ""
            if not status:
                return []
            if status == NOW and (verb.endswith("ing") or (not verb.endswith("ed") and _FUTURE.search(rest))):
                status = PLAN  # "I am moving", "I move next week"
            if status == NOW and _SHORT_STAY.search(rest) and not re.search(r"\bpermanent", rest, re.I):
                status = STAY
            found = [Fact(subject, "home" if status != STAY else "stay", place, status, name)]
            old = _place(target["old"] or "")
            if old and status == NOW:
                found.append(Fact(subject, "home", old, PAST, name, was="over"))
            return found
        away = re.search(r"^(?: out| away)*(?: of| from) (?P<old>.+)$", rest, re.I | re.S)
        if status == NOW and verb.endswith("ed") and away and (place := _place(away["old"])):
            return [Fact(subject, "home", place, ENDED, name)]
    match = _find(_LIVE, text)
    if match:
        rest, verb = match["rest"], match["verb"].lower()
        status = _status(match["aux"], verb, rest)
        where = re.search(r"^(?: (?!in\b|at\b)[\w']+){0,6}? (?:in|at) (?P<new>.+)$", rest, re.I | re.S)
        if status and where and (place := _place(where["new"])):
            subject, name = _subject(match)
            had = re.search(r"\b(?:have|has)\b", match["aux"], re.I)
            if verb in ("lived", "stayed", "resided") and status == NOW:
                status = NOW if had and re.search(r"\b(?:for|since)\b", rest, re.I) else PAST
            if status == NOW and _SHORT_STAY.search(rest) and not had:
                return [Fact(subject, "stay", place, STAY, name)]
            return [Fact(subject, "home", place, status, name, was=_was(match["aux"], rest, status))]
    return []


def _job(text: str) -> list[Fact]:
    found = []
    match = _find(_WORK, text) or _find(_JOIN, text)
    if match:
        rest, verb = match["rest"], match["verb"].lower()
        status = _status(match["aux"], verb, rest)
        subject, name = _subject(match)
        if status == NOW and verb in ("worked", "interned"):
            had = re.search(r"\b(?:have|has)\b", match["aux"], re.I)
            status = NOW if had and re.search(r"\b(?:for|since)\b", rest, re.I) else PAST
        if status == NOW and (
            verb in ("joining",) or verb.startswith(("starting", "start", "join ")) or verb == "join"
        ):
            status = NOW if verb.startswith("started") else PLAN
        if status:
            over = "over" if re.search(r"\bused to\b", match["aux"], re.I) else ""
            if verb.startswith("join"):
                at = re.search(r"^ (?P<v>.+)$", rest, re.S)
            else:
                at = re.search(
                    r"^(?: (?!at\b|for\b|as\b|in\b|with\b)[\w']+){0,4}? (?:at|for|with) (?P<v>.+)$",
                    rest,
                    re.I | re.S,
                )
                role = re.search(r"\bas (?:a |an |the )?(?P<v>.+)$", rest, re.I | re.S)
                if role and (title := _value(re.split(r"\b(?:at|in|for)\b", role["v"], flags=re.I)[0], True)):
                    found.append(Fact(subject, "job", title, status, name, was=over))
                    at = at or re.search(r"\b(?:at|for) (?P<v>.+)$", rest, re.I | re.S)
                city = re.search(r"^ in (?P<v>.+)$", rest, re.I | re.S)
                if city and not at and (place := _place(city["v"])):
                    found.append(Fact(subject, "workplace", place, status, name, was=over))
            if at and (company := _company(at["v"])):
                found.append(Fact(subject, "employer", company, status, name, was=over))
    return found


def _company(raw: str) -> str:
    value = re.split(r"\s+(?:in|as|on)\s+", _value(raw))[0]
    return value if _is_name(value) else ""


def _is_name(value: str) -> bool:
    return len(value.split()) <= 5 and not re.match(
        r"(?:a|an|the|my|our|his|her|this|that|it|them|him|you|myself|home|night|\d+|me|us)\b(?! (?:hospital|university))",
        value,
        re.I,
    )


def _being(text: str) -> list[Fact]:
    match = _find(_BE, text)
    if not match:
        return []
    status = _status(match["aux"], match["verb"], match["rest"])
    verb = match["verb"].lower()
    if status == NOW and verb in ("was", "were"):
        status = PAST
    if status == NOW and verb in ("becoming", "getting", "turning"):
        status = PLAN
    subject, name = _subject(match)
    rest = match["rest"].strip()
    denied = re.match(r"(?:not|no longer)\b", rest, re.I)
    if denied:
        rest, status = rest[denied.end() :].strip(), ENDED if status in (NOW, ENDED) else ""
    rest = re.sub(
        r"^(?:now|currently|still|also|just|finally|actually|already|really|a proud)\s+", "", rest, flags=re.I
    )
    if not status:
        return []
    if age := re.match(
        r"(\d{1,3})(?: years? old| yrs?(?: old)?|\s*$|[.,!]| now| today| years? of age)", rest, re.I
    ):
        return [Fact(subject, "age", age[1], status, name)]
    if (
        subject == ME
        and status == NOW
        and (found := re.match(r"((?-i:[A-Z][a-z]+)(?: (?-i:[A-Z][a-z]+))?)\W*$", rest))
    ):
        if (
            not re.search(r"(?:an|ish|ese|day|ry|li|u|ed)$", found[1])
            or found[1].lower() not in _known_words()
        ):
            return [Fact(subject, "name", found[1], NOW)]
    if found := _DIET.match(rest):
        return [Fact(subject, "diet", found[1].lower(), status, name)]
    if (found := _BOND.match(rest)) and verb not in ("getting",):
        return [Fact(subject, "relationship", found[1].lower(), status, name)]
    if found := re.match(r"(?:a|an|the) (?P<v>.+)$", rest, re.I | re.S):
        words = re.split(r"\b(?:at|in|for|with|from)\b", found["v"], flags=re.I)
        title = _value(words[0])
        if title and _TITLES.search(title) and not _NOT_TITLE.search(title):
            out = [Fact(subject, "job", title, status, name)]
            at = re.search(r"\b(?:at|for) (?P<v>.+)$", found["v"], re.I | re.S)
            if at and (company := _company(at["v"])):
                out.append(Fact(subject, "employer", company, status, name))
            return out
    if found := re.match(r"from (?P<v>.+)$", rest, re.I | re.S):
        place = _place(found["v"])
        return [Fact(subject, "hometown", place, status, name)] if place else []
    if found := re.match(r"allergic to (?P<v>.+)$", rest, re.I | re.S):
        return [Fact(subject, "allergy", _value(found["v"]), status, name, single=False)]
    if (
        status == NOW
        and (found := re.match(r"in (?P<v>.+)$", rest, re.I | re.S))
        and (place := _place(found["v"]))
    ):
        return [Fact(subject, "stay", place, STAY, name)]
    return []


def _mine(text: str) -> list[Fact]:
    """ "My favourite colour is blue", "My dog's name is Bruno", "My exam was moved to Friday"."""
    if match := _NAMED.search(text):
        value = _value(match["value"])
        return [Fact(match["what"].lower(), "name", value, NOW)] if value else []
    if match := _IS_MY.search(text):
        attribute = _attribute(match["attr"])
        value = _value(match["value"], True)
        ended = bool(
            re.search(r"\banymore\b", match["rest"] or "", re.I)
            or re.search(r" (?:not|no longer)$", match["value"])
        )
        if value and not re.match(r"(?:this|that|it|he|she|what|which|who)\b", value, re.I):
            return [
                Fact(
                    ME,
                    attribute,
                    re.sub(r" (?:not|no longer)$", "", value),
                    ENDED if ended else NOW,
                    single=_one_only(attribute),
                )
            ]
    match = _MY.search(text)
    if not match:
        return []
    attribute, verb, rest = match["attr"].lower(), match["verb"].lower(), match["rest"].strip()
    status = _status(match["aux"], verb, rest)
    if denied := re.match(r"(?:not|no longer)\b", rest, re.I):
        rest, status = rest[denied.end() :].strip(), ENDED
    if not status:
        return []
    old = bool(re.match(r"(?:old|previous|former|last|first|ex)\b", attribute))
    if old or (
        status == NOW
        and verb in ("was", "were")
        and not re.match(r"(?:changed|moved|shifted|re|post|pre)", rest)
    ):
        status = PAST
    if "will" in match["aux"].lower() and status == PLAN and _EVENT.search(attribute):
        status = NOW  # "My exam will be on Friday" is what is known about the exam
    subject = ME
    if holder := _HOLDER.match(attribute):
        subject, attribute = holder["who"].lower(), holder["attr"]
    attribute = _attribute(attribute)
    if verb in ("called", "named"):
        subject, attribute = attribute, "name"
    elif re.fullmatch(_PEOPLE, attribute) and not re.match(r"[A-Z][a-z]+$", _value(rest)):
        return []  # "My sister is a doctor" is read as a fact about the sister
    elif re.fullmatch(r"dog|cat|puppy|kitten|pet|parrot", attribute):
        called = re.match(r"(?:called|named) (?P<v>.+)$", rest, re.I)
        if not called:
            return []
        subject, attribute, rest = attribute, "name", called["v"]
    rest = re.sub(r"^(?:now|currently|actually|still|also)\s+", "", rest, flags=re.I)
    changed = re.match(r"(?:(?:been )?(?:changed|moved|shifted|rescheduled|postponed|preponed|updated) )?"
                       r"(?:from (?P<old>.+?) )?to (?P<new>.+)$", rest, re.I | re.S)  # fmt: skip
    if changed:
        rest = changed["new"]
    elif verb not in ("is", "are", "was", "were", "be", "called", "named"):
        return []
    rest = re.sub(r"^(?:called|named)\s+", "", rest, flags=re.I)
    if attribute == "home":
        place = _place(re.sub(r"^(?:in|at) ", "", rest, flags=re.I))
        return [Fact(subject, "home", place, status)] if place else []
    value = _date_value(rest) if _EVENT.search(attribute) else _value(rest)
    if not value or len(value.split()) > 10:
        return []
    label = next((m[0] for m in [re.search(re.escape(attribute), text, re.I)] if m), "")
    return [Fact(subject, attribute, value, status, single=_one_only(attribute), label=label)]


_EVENT = re.compile(
    r"\b(?:exam|meeting|appointment|interview|flight|train|deadline|wedding|class|birthday|trip|date|shift|viva)$"
)


def _date_value(raw: str) -> str:
    """For events the time is the value, so it is not cut off."""
    return re.split(r"[.!?;]|,? \b(?:and|but|so|because|not|instead|now|from)\b", raw.strip(), flags=re.I)[
        0
    ].strip(" ,'\"")


_MANY = re.compile(
    r"(?:s|friend|hobby|language|skill|subject|colleague|classmate|teacher|child|children|people|goal|dream|plan|habit)$",
    re.I,
)


def _one_only(attribute: str) -> bool:
    """ "My phone" and "my viva" have one value at a time, "my friends" and "my hobby" can have several."""
    return bool(_SINGLE.search(attribute) or _EVENT.search(attribute)) or not _MANY.search(attribute)


def _attribute(name: str) -> str:
    name = re.sub(r"\bfavorite\b", "favourite", " ".join(name.lower().split()))
    name = re.sub(
        r"^(?:new|current|present|old|previous|former|last|first|real|own|latest|all time|next|final)\s+",
        "",
        name,
    )
    return {"home town": "hometown", "mobile number": "phone number", "contact number": "phone number",
            "phone no": "phone number", "number": "phone number", "email id": "email", "job title": "job",
            "profession": "job", "occupation": "job", "company": "employer", "employer": "employer",
            "home address": "address", "city": "home", "birth date": "birthday", "date of birth": "birthday",
            "dob": "birthday", "full name": "name", "mobile": "phone", "course": "studies", "major": "studies", "branch": "studies", "stream": "studies",
            "degree": "studies",
            }.get(name, name)  # fmt: skip


def _called(text: str) -> list[Fact]:
    known = re.search(
        r"\b(?:everyone|everybody|people|friends|family|they|all|mother|father|sister|brother) (?:just )?calls? me (?P<v>[A-Za-z]+)",
        text,
        re.I,
    )
    if known:
        return [Fact(ME, "nickname", known["v"], NOW)]
    match = re.search(r"\b(?:call me|i am called|this is) (?P<v>[A-Za-z]+)(?: here)?\W*$", text, re.I)
    if not match or re.match(
        r"(?:a|the|when|later|back|great|good|nice|fun|it|bad|crazy)$", match["v"], re.I
    ):
        return []
    return [Fact(ME, "name", match["v"], NOW)]


def _other(text: str) -> list[Fact]:
    """Leaving, studying, likes, things in use, habits and plans of any kind."""
    if match := _find(_LEAVE, text):
        verb, rest = (
            match["verb"].lower(),
            re.sub(r"^ (?:of|from|out of)\b", "", match["rest"], flags=re.I).strip(),
        )
        status = _status(match["aux"], verb, rest)
        subject, name = _subject(match)
        if (
            status == NOW
            and not verb.startswith(("leav", "mov", "quitting", "resigning"))
            or verb == "moved out"
        ):
            if re.match(r"(?:my |the )?(?:old |previous )?(?:job|work|company)?\W*$", rest, re.I) or re.match(
                r"(?:my|the) (?:\w+ )?job\b", rest, re.I
            ):
                return [Fact(subject, "employer", "", ENDED, name)] if verb != "moved out" else []
            value = _value(rest)
            return [Fact(subject, ANY, value, ENDED, name)] if value and _is_name(value) else []
    if match := _find(_SWITCH, text):
        rest = match["rest"]
        status = _status(match["aux"], match["verb"], rest)
        both = re.search(
            r"^(?: (?P<a>(?!from\b|to\b)[\w ]+?))?(?: from (?P<old>.+?))? to (?P<new>.+)$", rest, re.I | re.S
        )
        subject, name = _subject(match)
        if both and status in (NOW, PLAN) and (value := _value(both["new"], True)):
            thing = re.sub(r"^(?:my|our) ", "", (both["a"] or "").strip().lower())
            if thing in ("job", "jobs", "company", "companies"):
                return [Fact(subject, "employer", value, status, name)]
            if thing in ("home", "house", "city", "cities"):
                return [Fact(subject, "home", value, status, name)]
            if thing in ("branch", "major", "course", "stream", "subject") or (
                not thing and re.search(r"\b(?:semester|branch|major|course|stream|degree)\b", text, re.I)
            ):
                return [Fact(subject, "studies", value, status, name)]
            if thing and _SINGLE.search(thing):
                return [Fact(subject, _attribute(thing), value, status, name)]
            found = [Fact(subject, ANY, value, status, name)]
            if both["old"] and status == NOW:
                found.append(Fact(subject, ANY, _value(both["old"], True), ENDED, name))
            return found
    if match := _find(_DEGREE, text):
        status = _status(match["aux"], match["verb"], match["rest"])
        if status == NOW and re.match(r"(?:did|completed|finished|graduated)", match["verb"], re.I):
            status = PAST
        subject, name = _subject(match)
        if status:
            course = re.split(r"\s+(?:at|from|in \d)\b", match["rest"].strip(), flags=re.I)[0]
            return [Fact(subject, "studies", _value(course, True), status, name)]
    if match := _find(_STUDY, text):
        status = _status(match["aux"], match["verb"], match["rest"])
        if status == NOW and match["verb"].lower() == "studied":
            status = PAST
        subject, name = _subject(match)
        found = []
        at = re.search(r"\b(?:at|in) (?P<v>.+)$", match["rest"], re.I | re.S)
        if status and at and _is_name(value := _value(at["v"])) and value:
            found.append(Fact(subject, "college", value, status, name))
        course = re.split(r"\s*\b(?:at|in)\b", match["rest"], flags=re.I)[0]
        if (
            status
            and (value := _value(course, True))
            and not re.match(r"(?:hard|a lot|alone|late|well|for)\b", value, re.I)
        ):
            found.append(Fact(subject, "studies", value, status, name))
        if found:
            return found
    if match := _find(_HABIT, text):
        status = _status(match["aux"], match["verb"], match["rest"])
        at = re.match(r"^ (?:at|by|around) (?P<v>[\w:. ]+)", match["rest"], re.I)
        if status and at:
            habit = re.sub(
                r"^(?:wakes|woke|gets?) up", "wake up", match["verb"].lower().replace("get up", "wake up")
            )
            habit = {"go to sleep": "sleep", "go to bed": "sleep"}.get(
                habit.replace("goes", "go").replace("the ", ""), habit
            )
            subject, name = _subject(match)
            return [Fact(subject, habit, _value(at["v"]), status, name)]
    if match := _find(_USE, text):
        verb = match["verb"].lower()
        status = _status(match["aux"], verb, match["rest"])
        if status == NOW and verb in ("drove", "rode"):
            status = PAST
        value = _value(match["rest"], True)
        several = re.match(r" (?P<v>[A-Za-z]+(?:(?:, | and |, and )[A-Z][a-z]+)+)", match["rest"])
        if status and verb[0] == "s" and several:
            subject, name = _subject(match)
            tongues = re.split(r",? and |, ", several["v"])
            return [Fact(subject, "speak", t, status, name, single=False) for t in tongues]
        root = {"d": "drive", "r": "ride", "u": "use", "s": "speak"}[verb[0]]
        if (
            status
            and value
            and len(value.split()) <= 5
            and not re.match(r"(?:to|my|it|this|that)\b", value, re.I)
        ):
            subject, name = _subject(match)
            return [Fact(subject, root, value, status, name, single=root in ("drive", "ride"))]
    if match := _find(_LIKE, text):
        verb = match["verb"].lower()
        aux = match["aux"].lower()
        value = _value(match["rest"], True)
        to_do = re.match(r"\s*to\b", match["rest"])
        if value and not to_do and not re.search(r"\bwould\b", aux) and len(value.split()) <= 6:
            subject, name = _subject(match)
            denied = bool(_NOT.search(aux)) or bool(re.search(r"\banymore\b", match["rest"], re.I))
            bad = verb.startswith(("hate", "dislike"))
            past = verb in ("liked", "loved") or "used to" in aux
            attribute = "dislike" if bad != denied else "like"
            status, over = (PAST, "over" if "used to" in aux else "") if past else (NOW, "")
            things = re.match(
                r" (?P<v>[\w' ]+?(?:(?:, | and |, and )(?!(?:i|my|we|he|she|they|now|but|and|so)\b)[\w' ]+?)*)(?=[.!?;,]|$| and | but )",
                match["rest"],
            )
            several = re.split(r", (?:and )?| and ", things["v"]) if things else [value]
            values = [v for t in several if (v := _value(t, True)) and len(v.split()) <= 3] or [value]
            return [Fact(subject, attribute, v, status, name, single=False, was=over) for v in values]
    for pattern, attribute in ((_VISIT, "trip"), (_DO, "")):
        if match := _find(pattern, text):
            status = _status(match["aux"], match["verb"], match["rest"])
            if status in (PLAN, CANCELLED):
                rest = re.sub(r"^ (?:to|in)\b", "", match["rest"], flags=re.I)
                verb = match["verb"].lower()
                if attribute and not re.match(r"[\w' ]+$", _value(rest, True) or "-"):
                    continue
                value = _value(rest, True)
                if value and len(value.split()) <= 8:
                    subject, name = _subject(match)
                    return [Fact(subject, attribute or verb, value, status, name, single=False)]
    return []


# "Moved to Pune yesterday", "thinking of shifting to Delhi": the subject is left out, so it is the speaker.
_BARE = re.compile(
    r"^(?=(?:just |recently |finally |now |currently |still |also )*(?:moved|shifted|relocated|joined|left|quit"
    r"|living|staying|working|thinking|planning|moving|shifting|hoping|started|switched|studying|got a|want to"
    r"|would like|used to|resigned|bought|adopted)\b)",
    re.I,
)


@lru_cache(maxsize=20000)
def read(text: str) -> tuple[Fact, ...]:
    """The facts of one statement. Empty if it fits no pattern, or if it is a joke or a condition."""
    text = clean(text)
    if _UNREAL.search(text) or _HEARSAY.search(text):
        return ()
    text = re.sub(r"^(?:(?:hey|hi|hello|ok|okay|yes|yeah|no|nope|well|so|oh|btw|by the way|fyi|also|and|but|then|now"
                  r"|actually|sorry|listen|guess what|please|kindly|note that|remember(?: that)?|just so you know"
                  r"|(?:can|could|will|would) you (?:please )?(?:remember|note|save|keep in mind) that|for your information|i mean|i think|i forgot to say|did you know(?: that)?|update|good news|currently"
                  r"|from now on|as of now|to be clear|correction|save(?: that)?|let me tell you(?: that)?"
                  r"|i (?:just )?(?:want|wanted) (?:you )?to (?:tell you|know|say)(?: that)?|i told you(?: that)?"
                  r"|nowadays|these days|today|recently|finally)[,:!. ]+)+", "", text, flags=re.I)  # fmt: skip
    text = re.sub(
        r"^(?P<v>[\w ,.']+?) is (?:the (?:city|place|town) )?where i (?P<verb>live|stay|work)\b",
        r"I \g<verb> in \g<v>",
        text,
        flags=re.I,
    )
    text = re.sub(
        r"^the (?:city|place|town) (?:where )?i (?P<verb>live|stay|work)(?: in)?(?: now)? is (?P<v>.+)$",
        r"I \g<verb> in \g<v>",
        text,
        flags=re.I,
    )
    text = re.sub(
        r"\b(?:can ?not|could not|can't) (?:really )?(?:stand|bear|tolerate)\b", "hate", text, flags=re.I
    )
    text = _BARE.sub(lambda m: "I " + m[0], text)
    facts: list[Fact] = []
    facts += _home(text)
    facts += _job(text)
    if not facts and (
        many := re.match(
            r"\W*my (?P<what>\w+s) are (?P<v>[A-Z]\w+(?:(?:, | and |, and )[A-Z]\w+)+)\W*$", text, re.I
        )
    ):
        return tuple(Fact(ME, many["what"].lower()[:-1], v, NOW, single=False, label=many["what"][:-1])
                     for v in re.split(r",? and |, ", many["v"]))  # fmt: skip
    if (
        not facts
        and re.match(r"\W*my \w+ (?:is|was) ", text, re.I)
        and not re.match(rf"\W*my (?:{_PEOPLE})\b", text, re.I)
    ):
        facts += _mine(text)
    if not facts:
        facts += _being(text)
        if (
            facts
            and facts[0].attribute == "hometown"
            and re.search(r"\b(?:live|living|stay|staying) (?:there|here)\b", text, re.I)
        ):
            facts.append(replace(facts[0], attribute="home"))
    if not facts:
        facts += _mine(text)
    if not facts:
        facts += _called(text)
    if not facts:
        facts += _other(text)
    return tuple(dict.fromkeys(replace(f, value=f.value.strip()) for f in facts))


# ---- parts of a message ---------------------------------------------------------------------------
_ASKS = re.compile(
    r"^(?:(?:and|so|but|ok|okay|hey|hi|hello|btw|also|now|then|well|please|montara|bro|yaar|actually|just)[, ]+)*"
    r"(?:(?:can|could|will|would) you (?:please )?(?:tell|remind|say)|tell me|remind me|do you (?:know|remember)"
    r"|(?:where|what|who|which|when|how|why|whose)(?: \w+){0,3}? (?:do|does|did|am|is|are|was|were|have|has|had"
    r"|will|would|can|could|should|old|many|much)\b"
    r"|(?:do|does|did|am|is|are|was|were|have|has|had|will|would|can|could|should) (?:i|we|my|you|it|he|she|they"
    r"|there)\b|(?:do|does|did|is|are|was|has) [a-z]+\b"
    r"|(?:where|what|which|who) (?:i|we|my)\b|which \w+ (?:i|we)\b|any idea\b)",
    re.I,
)


def is_question(text: str) -> bool:
    text = clean(text)
    if re.match(
        r"\W*(?:(?:can|could|will|would) you )?(?:please )?(?:remember|note|save|keep in mind) that\b",
        text,
        re.I,
    ):
        return False
    if re.search(r"\b(?:did you know|do you know what)\b(?!.*\?)", text, re.I):
        return False
    if text.rstrip(" )\"'").endswith("?"):
        return not re.search(r"\b(?:right|ok|okay|you know|cool)\?$", text, re.I)
    return bool(_ASKS.match(text))


_SENTENCE = re.compile(r"(?<=[!?\n])\s+|(?<=[a-z0-9)]\.)\s+(?=\S)|(?<=\bDC\.)\s+|(?<=\.\.)\s+|\n+")
_JOINT = re.compile(
    r"(\s*(?:[,;]\s*(?:and|but|so|then|while|now|also)?|\s(?:and|but|then|while|though|so)|\s-+)\s+)", re.I
)
_OWN_SUBJECT = re.compile(
    rf"^(?:(?:now|also|then|that|currently|before that|earlier|previously|today|later) )*{_WHO}\b ", re.I
)


def split(message: str) -> list[Part]:
    """Statements and questions, each on its own. A sentence is only divided where each side has its own
    fact, so "I live in Pune and work at Infosys" becomes two facts, and "I like tea and coffee" stays one."""
    parts: list[Part] = []
    for sentence in (s.strip() for s in _SENTENCE.split(message.strip()) if s and s.strip()):
        pieces = _JOINT.split(sentence)
        group: list[str] = [pieces[0]]
        for joint, piece in zip(pieces[1::2], pieces[2::2], strict=True):
            left = clean(group[-1])
            if is_question(piece) and (is_question(left) or read(left) or not left.strip()):
                group.append(piece)
            elif (
                not is_question(left)
                and not _UNREAL.search(clean(sentence))
                and re.match(r"(?:(?:now|so|then|also) )*(?:i|my|we)\b \w+ ?\w", clean(piece), re.I)
                and len(left.split()) > 1
                and (read(left) or read(piece))
            ):
                group.append(piece)
            elif not is_question(left) and not _UNREAL.search(left) and (own := _standing_alone(piece, left)):
                if (
                    own.startswith("I am ")
                    and (who := re.search(r"\bi am ([A-Za-z]+)$", left, re.I))
                    and not read(left)
                ):
                    group[-1] = f"My name is {who[1]}"  # "I am Asha, 20 years old"
                group.append(own)
            else:
                group[-1] += joint + piece
        asked = sentence.rstrip().endswith("?")
        for i, piece in enumerate(group):
            piece = piece.strip(" ,;-")
            if not re.search(r"\w", piece):
                continue
            question = is_question(piece) or (asked and i == len(group) - 1 and is_question(piece + "?"))
            parts.append(Part(piece, question, () if question else read(piece)))
    return parts


def _standing_alone(piece: str, left: str) -> str:
    """The second half as its own sentence with the subject (and the wish) of the first, or ""."""
    if _OWN_SUBJECT.match(clean(piece)) and read(piece):
        return piece
    if re.match(r"(?:\d{1,3} (?:years? old|yrs?)|from [A-Z])", piece) and re.match(
        r"(?:\W|hey|hi|hello|so|myself)*i am ", left, re.I
    ):
        return f"I am {piece}"
    if not read(left):  # "I sold my flat and now live in Oslo"
        whole = f"I {piece}"
        return (
            whole if re.match(r"(?:i|we) \w+", left, re.I) and not _WISH.search(left) and read(whole) else ""
        )
    match = next(
        (
            m
            for p in (
                _MOVE,
                _LIVE,
                _WORK,
                _JOIN,
                _LEAVE,
                _STUDY,
                _BE,
                _LIKE,
                _SWITCH,
                _HABIT,
                _USE,
                _VISIT,
                _DO,
            )
            if (m := p.search(left))
        ),
        None,
    )
    if not match:
        return ""
    status = read(left)[0].status
    start = match["who"] + {PLAN: " want to", PAST: " used to"}.get(status, "")
    whole = f"{start} {piece}"
    return whole if read(whole) else ""
