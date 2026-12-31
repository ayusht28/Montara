"""Training wording for relation pairs. The keys are explained in relations.py."""

PEOPLE = ["my cousin Rhea", "my brother Kabir", "my friend Dev", "my aunt Sunita", "my old classmate Hugo"]

# Small talk put before or after a statement, chosen without looking at the label. Nothing here is a lasting
# fact. The cue words occur here on purpose, so that they do not give the label away.
ASIDES = [
    "Also, sorry for the late reply.",
    "Actually, wait, let me type this properly.",
    "The rain has moved off at last.",
    "The lift no longer makes that horrible noise, thank god.",
    "This channel used to load faster, what happened?",
    "Now my tea is cold.",
    "Haha, okay, focus.",
    "If this heat goes on I will melt.",
    "They moved our meeting again, typical.",
    "Actually the soup turned out fine.",
    "It used to be so quiet on this street, now there is drilling.",
    "How was your weekend, by the way?",
    "Also, did you see the match?",
    "My screen is no longer frozen, good.",
    "This week has been a lot.",
    "Right, the kettle is on, so I have two minutes.",
    "Imagine having free time, lol.",
    "Okay, now where were we?",
    "I actually burnt the toast, also the pan.",
    "The shop is no longer out of eggs, hurray.",
    "Someone moved the biscuits, it used to be a safe shelf.",
]

TOPICS = {
    "home_city": {
        "kind": "single",
        "values": ["Nagpur", "Surat", "Kochi", "Leeds", "Halifax", "Mysuru", "Porto"],
        "state": [
            "I live in {v}.",
            "you asked where I'm based: home is {v}.",
            "for the form, please put {v} as the city I live in.",
            "{v} is where I live, yes.",
        ],
        "detail": ["I live in {v}, {d}.", "so home is {v}. {D}."],
        "details": [
            "the flat is on the fifth floor",
            "the station is ten minutes away on foot",
            "I share the place with two flatmates",
            "my window looks out on a school playground",
        ],
        "switch": [
            "I lived in {a} before I came to {b}, and {b} is home.",
            "it was {a} first and {b} after that, so {b} is where I live.",
        ],
        "change": [
            "I've packed up and left {a}, I live in {b} these days.",
            "new city! Goodbye {a}, my home is {b} as of this month.",
        ],
        "past": [
            "I used to live in {c} when I was at school.",
            "as a kid I spent a few years living in {c}, great food there.",
        ],
        "temp": [
            "I'm in {c} this week for a wedding, back home on Sunday.",
            "stuck in {c} for three days because of work, then I fly home.",
        ],
        "joke": [
            "if I win the lottery I'm going to live in {c} with twelve goats, haha.",
            "one more power cut and I'm running away to {c}, kidding.",
        ],
        "plan": [
            "I want to move to {v} once my course is over, nothing is signed yet.",
            "after the course ends I intend to move to {v}. Only a plan so far.",
        ],
        "plan_detail": ["for the {v} move after my course, my aunt has agreed to look for a flat there."],
        "plan_change": ["after the course I'm not going to move to {a} any more, the plan is {b}."],
        "both": ["fun fact, I was born in {c}.", "I own a tiny plot of land in {c} that I never visit."],
        "other": ["{p} lives in {v}.", "{v} is where {p} lives."],
        "other_details": ["the flat is above a bakery", "the house has a blue door"],
        "other_change": ["{p} has left {a} and lives in {b}."],
    },
    "employer": {
        "kind": "single",
        "values": ["Tarang Foods", "Bluefin Logistics", "Orchid Textiles", "Kestrel Labs", "Nimbus Motors"],
        "state": [
            "I work at {v}.",
            "my one and only job is with {v}.",
            "the company I work for is called {v}.",
            "work badge says {v}, so yes, that's my employer.",
        ],
        "detail": ["I work at {v}, {d}.", "my job is at {v}. {D}."],
        "details": [
            "in the payroll team",
            "with a desk right next to the canteen",
            "on a permanent contract",
            "under a manager who loves spreadsheets",
        ],
        "switch": [
            "{a} was my employer before {b}, where I work.",
            "I came to {b} from {a}, and {b} is the company that pays my salary.",
        ],
        "change": [
            "I resigned from {a} and joined {b} last week.",
            "first month at {b} done! I don't miss {a} at all.",
        ],
        "past": [
            "years ago I had a summer job at {c}.",
            "right after school I worked at {c} for a bit, terrible coffee.",
        ],
        "temp": [
            "I'm sitting in the {c} office today for a client meeting.",
            "my company has lent me to {c} for two days to help with a stock count.",
        ],
        "joke": [
            "if the printer jams again I'm applying to {c}, lol.",
            "in another life I'd run {c} and nap at noon every day.",
        ],
        "plan": [
            "I'd like to apply to {v} when my bond period ends.",
            "once the bond is over I mean to send {v} an application.",
        ],
        "plan_detail": ["for the {v} application after my bond ends, an old senior will refer me."],
        "plan_change": ["when the bond ends I won't apply to {a} after all, it will be {b}."],
        "both": ["I also own a few shares in {c}.", "I buy all my office supplies from {c}."],
        "other": ["{p} works at {v}.", "{p} has a job with {v}."],
        "other_details": ["the shift starts at noon", "the office is next to a cinema"],
        "other_change": ["{p} quit {a} and works at {b} instead."],
    },
    "phone": {
        "kind": "single",
        "values": ["Pixel 7", "Galaxy A54", "Moto G84", "Redmi Note 12", "Nokia G42"],
        "state": [
            "my phone is a {v}.",
            "I'm typing this on my phone, a {v}.",
            "my own phone is a {v}.",
            "for the warranty form: the phone I use is a {v}.",
        ],
        "detail": ["my phone is a {v}, {d}.", "the phone I use every day is a {v}. {D}."],
        "details": [
            "in dark green",
            "with a crack across one corner",
            "with 128 GB of storage",
            "in a leather case",
        ],
        "switch": [
            "the {a} was my phone before I got the {b} I use every day.",
            "I went from a {a} to a {b}, and the {b} is my own phone.",
        ],
        "change": [
            "sold my {a} on Tuesday, my phone is a {b} from here on.",
            "the {a} died for good, so I replaced it with a {b}.",
        ],
        "past": [
            "my very first phone was a {c}, I dropped it in a lake.",
            "I had a {c} back in college, the camera was awful.",
        ],
        "temp": [
            "borrowing a {c} from the shop until mine is repaired on Friday.",
            "for today I'm on a loaner {c}, my own phone is getting a new battery.",
        ],
        "joke": [
            "if someone gifts me a {c} I'll sing at their wedding, haha.",
            "I'd trade my left shoe for a {c}, just joking.",
        ],
        "plan": [
            "I'm saving up for a {v}, I'll buy it when my bonus comes.",
            "when the bonus arrives, a {v} is what I'll buy.",
        ],
        "plan_detail": ["the {v} I'll buy with my bonus should be the grey one."],
        "plan_change": ["I won't spend the bonus on a {a}, a {b} is what I'll get."],
        "both": ["my office gave me a {c} for testing apps, it never leaves the lab."],
        "other": ["{p} uses a {v} as a phone.", "the phone {p} has is a {v}."],
        "other_details": ["the ringtone is painfully loud", "it has a cartoon sticker on the back"],
        "other_change": ["{p} got rid of the {a} and has a {b} as a phone."],
    },
    "wake_time": {
        "kind": "single",
        "values": ["5:30", "6:15", "7:00", "6:45", "8:10"],
        "state": [
            "I get up at {v} on weekdays.",
            "my weekday alarm is set for {v}.",
            "on working days I'm out of bed at {v}.",
            "{v}, that's when I wake up on weekdays.",
        ],
        "detail": ["on weekdays I get up at {v}, {d}.", "my alarm rings at {v} on working days. {D}."],
        "details": [
            "because the water supply stops early",
            "and I stretch for ten minutes first",
            "with the radio as the alarm sound",
            "so that I can walk the long way to work",
        ],
        "switch": [
            "my weekday alarm was {a} before I settled on {b}.",
            "I went from getting up at {a} to getting up at {b} on weekdays.",
        ],
        "change": [
            "{a} was killing me, so my weekday alarm is {b} from this week.",
            "I've changed my weekday wake-up from {a} to {b}.",
        ],
        "past": [
            "at boarding school they made us get up at {c}.",
            "back when I had a paper round I got up at {c}.",
        ],
        "temp": [
            "early flight, so just tomorrow I'm getting up at {c}.",
            "only this Friday the alarm is {c}, there's a plumber coming.",
        ],
        "joke": [
            "if I were a cat I'd wake up at {c} and demand fish, lol.",
            "sure, I'll get up at {c} on the day pigs fly.",
        ],
        "plan": [
            "when the baby starts nursery I'll get up at {v} on weekdays.",
            "once nursery starts, {v} will be my weekday wake-up time.",
        ],
        "plan_detail": [
            "when nursery starts I'll get up at {v} on weekdays, and my partner does the drop-off."
        ],
        "plan_change": ["for the nursery days I won't get up at {a} as I had planned, I'll make it {b}."],
        "both": ["on Sundays I get up at {c}.", "my gym opens at {c}, I checked."],
        "other": ["{p} gets up at {v} on weekdays.", "on weekdays {p} is awake at {v}."],
        "other_details": ["a rooster next door does the job", "a cold shower comes right after"],
        "other_change": ["{p} no longer gets up at {a} on weekdays, it's {b} instead."],
    },
    "sport": {
        "kind": "multi",
        "values": ["badminton", "squash", "table tennis", "kabaddi", "netball", "ultimate frisbee"],
        "state": [
            "I play {v}.",
            "{v} is one of the sports I play.",
            "yes, I'm a {v} player.",
            "you can put me down as someone who plays {v}.",
        ],
        "detail": ["I play {v}, {d}.", "one sport I play is {v}. {D}."],
        "details": [
            "every Thursday evening",
            "with a group from my old office",
            "at the hall behind the library",
            "mostly doubles or small teams",
        ],
        "change": [
            "I've given up {a} for good, I play {b} instead.",
            "my knee says no more {a}, so I switched to {b}.",
        ],
        "past": [
            "in school I used to play {c}, badly.",
            "I was on the {c} team at college for one season.",
        ],
        "temp": [
            "filling in for someone at {c} this Saturday, just the one game.",
            "it's sports day at work, so today only I'm playing {c}.",
        ],
        "joke": [
            "if they ever hand out medals for losing at {c}, call me haha.",
            "I'd play {c} professionally if it could be done lying down.",
        ],
        "plan": [
            "I want to take up {v} when my shifts get lighter.",
            "as soon as the shifts ease up I'm going to start {v}.",
        ],
        "plan_detail": ["when the shifts get lighter and I start {v}, I'll go to the beginners' class."],
        "plan_change": ["when my shifts ease up I won't start {a} after all, I've settled on {b}."],
        "other": ["{p} plays {v}.", "{v} is what {p} plays."],
        "other_details": ["the coach is very strict", "the team shirt is orange"],
        "other_change": ["{p} has dropped {a} completely and plays {b}."],
    },
    "allergy": {
        "kind": "multi",
        "values": ["peanuts", "shellfish", "sesame", "kiwi", "mustard", "soy"],
        "state": [
            "I'm allergic to {v}.",
            "please keep {v} away from my plate, I have an allergy to it.",
            "one thing for the cook: {v} is on my allergy list.",
            "I can't eat {v} because of an allergy.",
        ],
        "detail": ["I'm allergic to {v}, {d}.", "I have an allergy to {v}. {D}."],
        "details": [
            "my lips swell within minutes",
            "it was found by a skin test",
            "even a trace is enough",
            "so I carry an injector in my bag",
        ],
        "change": [
            "the clinic tested me again: the {a} allergy is gone, but I'm allergic to {b}.",
            "turns out the {a} allergy was a wrong diagnosis, the thing I'm allergic to is {b}.",
        ],
        "past": [
            "when I was a toddler I had an allergy to {c}, it went away by age five.",
            "I used to be allergic to {c} as a small child, not since then.",
        ],
        "temp": [
            "no {c} for me until Monday, I'm on antibiotics.",
            "skipping {c} just this week, my stomach is upset.",
        ],
        "joke": [
            "my wallet is allergic to {c}, have you seen the price, lol.",
            "if I have to peel {c} once more I'll invent an allergy, haha.",
        ],
        "other": ["{p} is allergic to {v}.", "{p} has an allergy to {v}."],
        "other_details": ["it causes a rash on both arms", "the school kitchen knows about it"],
        "other_change": ["{p} is no longer allergic to {a}, the new tests say {b}."],
    },
    "pet": {
        "kind": "multi",
        "values": ["cat", "tortoise", "parrot", "rabbit", "goldfish", "beagle"],
        "state": [
            "I have a {v} at home.",
            "there's a {v} living with me, yes.",
            "I'm the owner of a {v}.",
            "I keep a {v} as a pet.",
        ],
        "detail": ["I have a {v} at home, {d}.", "I keep a {v}. {D}."],
        "details": [
            "a very greedy one",
            "nine years old",
            "from the rescue centre",
            "and the vet says the weight is fine",
        ],
        "change": [
            "my {a} has gone to live with my grandparents for good, I keep a {b} instead.",
            "I found my {a} a new owner and took in a {b}.",
        ],
        "past": [
            "we had a {c} when I was little.",
            "my childhood pet was a {c}, I cried for a month after it died.",
        ],
        "temp": [
            "looking after a neighbour's {c} until Saturday.",
            "there's a {c} on my sofa tonight, it goes back to its owner tomorrow.",
        ],
        "joke": [
            "if I were rich I'd have a {c} with its own butler, lol.",
            "I'd swap my boss for a {c} any day, haha.",
        ],
        "plan": [
            "I want to get a {v} when I have a bigger flat.",
            "once there's a bigger flat, I plan to bring home a {v}.",
        ],
        "plan_detail": ["the {v} I want to get for the bigger flat should come from a shelter."],
        "plan_change": ["for the bigger flat I've dropped the idea of a {a}, it will be a {b}."],
        "other": ["{p} has a {v}.", "{p} keeps a {v} as a pet."],
        "other_details": ["it sleeps on the washing machine", "it is scared of umbrellas"],
        "other_change": ["{p} gave the {a} away for good and has a {b} instead."],
    },
    "language": {
        "kind": "multi",
        "values": ["Tamil", "Italian", "Korean", "Swahili", "Bengali", "Dutch"],
        "state": [
            "I'm learning {v}.",
            "I take {v} lessons.",
            "{v} is a language I'm studying.",
            "I'm a student of {v}, as you know.",
        ],
        "detail": ["I'm learning {v}, {d}.", "I take lessons in {v}. {D}."],
        "details": [
            "with a tutor on video calls",
            "twenty minutes a day",
            "and the grammar book is falling apart",
            "mostly so I can read the newspaper",
        ],
        "change": [
            "I've stopped the {a} lessons, I'm learning {b} instead.",
            "I gave up on {a} and signed up for {b}.",
        ],
        "past": [
            "I had two terms of {c} at school and passed, just about.",
            "long ago I took a {c} course for one summer.",
        ],
        "temp": [
            "sitting in on a friend's {c} class today, only as a guest.",
            "I need three phrases in {c} for a speech tomorrow, that's all.",
        ],
        "joke": [
            "if my dog spoke {c} I'd learn it too, haha.",
            "I dreamt I was fluent in {c}, woke up and couldn't say hello, lol.",
        ],
        "plan": [
            "I'd like to start {v} after my exams.",
            "when the exams are done I'm going to begin learning {v}.",
        ],
        "plan_detail": ["when I start {v} after the exams I'll use the course from the city library."],
        "plan_change": ["after my exams I won't start {a} as I said, I'll begin with {b}."],
        "other": ["{p} is learning {v}.", "{p} takes {v} lessons."],
        "other_details": ["the teacher lives two doors down", "there is a test at the end of every month"],
        "other_change": ["{p} quit the {a} lessons and is learning {b}."],
    },
}
