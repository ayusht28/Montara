"""Validation wording for relation pairs. No topic, template, value or person is shared with train or test."""

PEOPLE = ["my sister Tanvi", "my uncle Raghav", "my neighbour Elsa", "my colleague Omar"]

ASIDES = [
    "Also hello, long time.",
    "Hmm, actually I should eat something first.",
    "The clouds moved in just as I hung the washing out.",
    "My headache is no longer pounding, small wins.",
    "This keyboard used to be white, haha.",
    "Now the neighbour is singing.",
    "If only Mondays were optional.",
    "Traffic was silly today.",
    "Oh, and also, happy Friday!",
    "The queue moved two steps in an hour.",
    "I actually laughed at your last message.",
    "What did you have for lunch?",
    "The wifi is no longer sulking.",
    "Somebody just rang the bell, now they're gone.",
    "Lol, autocorrect.",
    "Actually the sun came out.",
    "It used to take one click to attach a photo, sigh.",
    "The app no longer beeps at me, also nice.",
    "I actually forgot what I was going to ask.",
]

TOPICS = {
    "main_bank": {
        "kind": "single",
        "values": ["Canara Bank", "Lloyds", "Axis Bank", "Monzo", "Federal Bank", "Barclays", "Nordea"],
        "state": [
            "my salary account is with {v}.",
            "send the refund to my salary account, that's at {v}.",
            "which bank does my salary go to? {v}.",
            "{v} holds my salary account.",
        ],
        "detail": [
            "my salary goes into {v}, {d}.",
            "the account my salary is paid into is at {v}. {D}.",
        ],
        "details": [
            "and the card is bright yellow",
            "with no monthly fee",
            "opened at the branch by the bus stand",
            "and the app logs me out constantly",
        ],
        "switch": [
            "my salary was paid into {a} until I opened the {b} account it goes to.",
            "{a} came first for my salary, then {b}, which is where it lands.",
        ],
        "change": [
            "HR confirmed it: my salary goes to {b} from this month, not {a}.",
            "I closed the {a} account and had my salary pointed at {b}.",
        ],
        "past": [
            "my pocket money as a teenager went into a {c} account.",
            "I once had a student account at {c}, closed it after graduation.",
        ],
        "temp": [
            "payroll had a glitch, so only this month's salary lands at {c}.",
            "for the next two days I have to use a {c} counter, the usual app is down.",
        ],
        "joke": [
            "at this rate I'll rob {c} to pay for groceries, I'm joking, officer.",
            "if {c} gave out free cake I'd open ten accounts.",
        ],
        "plan": [
            "I mean to shift my salary account to {v} after the tax season.",
            "after tax season is through, my salary account should go to {v}. Not done yet.",
        ],
        "plan_detail": ["to shift my salary account to {v} after tax season I still need a letter from HR."],
        "plan_change": ["I dropped the idea of shifting my salary to {a} after tax season, I'll pick {b}."],
        "both": ["my home loan is with {c}.", "I also keep a small holiday fund at {c}."],
        "other": ["{p} has a salary account at {v}.", "the salary of {p} is paid into {v}."],
        "other_details": ["the branch is inside a mall", "the statement still comes on paper"],
        "other_change": ["{p} closed the salary account at {a} and uses {b} for it."],
        "ask": "Which bank does my salary go to at the moment?",
        "ask_past": "Which bank was my salary going to in {when}?",
    },
    "degree": {
        "kind": "single",
        "values": ["geology", "economics", "architecture", "statistics", "philosophy", "nursing", "botany"],
        "state": [
            "my major is {v}.",
            "I'm doing my degree in {v}.",
            "what do I study? {v}, that's my degree.",
            "I'm a {v} student at the university.",
        ],
        "detail": ["my degree is in {v}, {d}.", "I'm majoring in {v}. {D}."],
        "details": [
            "and the field trips are the best part",
            "on a half scholarship",
            "in the evening batch",
            "with a thesis due at the end",
        ],
        "switch": [
            "my major was {a} before I picked {b}, the degree I'm doing.",
            "I started out in {a} and transferred to {b}, so {b} is my major.",
        ],
        "change": [
            "the transfer went through, I'm out of {a} and my major is {b}.",
            "I dropped {a} last week, the university has me down for {b}.",
        ],
        "past": [
            "I did a school project on {c} in class nine and got a prize.",
            "back in high school I took {c} as a subject for a year.",
        ],
        "temp": [
            "sitting in on a {c} lecture this afternoon because a friend is presenting.",
            "I'm covering the {c} desk at the open day tomorrow, only for the morning.",
        ],
        "joke": [
            "one more assignment and I'll become a doctor of {c} on the internet, haha.",
            "if naps counted as {c} I'd have a gold medal.",
        ],
        "plan": [
            "I'm thinking of a master's in {v} when I've finished this degree.",
            "after this degree I'd like to do a master's in {v}.",
        ],
        "plan_detail": ["for the master's in {v} after this degree, I'm looking at places in Norway."],
        "plan_change": ["the master's after this degree won't be in {a} as I thought, I want {b}."],
        "both": [
            "I read popular books about {c} for fun.",
            "I also help a professor of {c} with filing, for pocket money.",
        ],
        "other": ["{p} is doing a degree in {v}.", "the major {p} is studying is {v}."],
        "other_details": ["the exams are all oral", "the first lecture is at eight"],
        "other_change": ["{p} transferred out of {a} and is doing a degree in {b}."],
        "ask": "What is my current major?",
        "ask_past": "What was my major in {when}?",
    },
    "instrument": {
        "kind": "multi",
        "values": ["cello", "tabla", "ukulele", "clarinet", "harmonium", "trumpet"],
        "state": [
            "I play the {v}.",
            "the {v} is an instrument I can play.",
            "I count myself as a {v} player.",
            "need someone on {v}? That's something I play.",
        ],
        "detail": ["I play the {v}, {d}.", "the {v} is something I play. {D}."],
        "details": [
            "mostly slow old songs",
            "in a small group that meets at a temple hall",
            "after eleven years of lessons",
            "never after nine at night",
        ],
        "change": [
            "I sold my {a} and stopped playing it, the {b} is my instrument.",
            "my wrist can't handle the {a}, so I quit it and took up the {b}.",
        ],
        "past": [
            "I had {c} lessons at primary school and hated every minute.",
            "for one year in my teens I played the {c} in a marching band.",
        ],
        "temp": [
            "holding a {c} for a photo shoot this evening, don't ask.",
            "I'm minding a friend's {c} till Wednesday, it stays in the case.",
        ],
        "joke": [
            "if the baby cries again I'll answer on a {c}, lol.",
            "my cat plays the {c} better than anyone I know, haha.",
        ],
        "plan": [
            "I'd love to learn the {v} when I retire.",
            "in retirement I'm going to learn the {v}.",
        ],
        "plan_detail": ["when I retire and learn the {v}, my old music teacher will give me lessons."],
        "plan_change": ["for my retirement I've gone off the {a}, I'd learn the {b}."],
        "other": ["{p} plays the {v}.", "the instrument {p} plays is the {v}."],
        "other_details": ["the case is covered in stickers", "there's a recital every spring"],
        "other_change": ["{p} gave up the {a} and plays the {b}."],
    },
    "subscription": {
        "kind": "multi",
        "values": ["Netflix", "Spotify", "Audible", "Mubi", "Hotstar", "Crunchyroll"],
        "state": [
            "I pay for {v}.",
            "I have a {v} subscription.",
            "yep, I'm subscribed to {v}.",
            "{v} is on my list of monthly subscriptions.",
        ],
        "detail": ["I have a {v} subscription, {d}.", "I pay for {v} every month. {D}."],
        "details": [
            "on the family plan",
            "billed on the ninth",
            "and it runs on the kitchen tablet all day",
            "paid with a gift card",
        ],
        "change": [
            "I cancelled {a} and took out a {b} subscription instead.",
            "{a} got too pricey, that one is cancelled. I pay for {b}.",
        ],
        "past": [
            "I had {c} for a while in my first year at work, cancelled it long ago.",
            "years back I was on {c} for a couple of months.",
        ],
        "temp": [
            "I've got a one-day pass for {c}, it runs out tonight.",
            "using my hotel's {c} login this week while I travel.",
        ],
        "joke": [
            "if {c} asks whether I'm still watching once more, I'll cry, haha.",
            "my future memoir will be on {c}, starring a potato.",
        ],
        "plan": [
            "I'll sign up for {v} when the long holidays start.",
            "come the long holidays I'm getting {v}.",
        ],
        "plan_detail": ["when I sign up for {v} in the long holidays I'll take the cheapest plan."],
        "plan_change": ["for the long holidays I won't get {a}, I'll sign up for {b}."],
        "other": ["{p} pays for {v}.", "{p} has a subscription to {v}."],
        "other_details": ["the password is on the fridge", "four people share the login"],
        "other_change": ["{p} cancelled {a} and pays for {b} instead."],
    },
}
