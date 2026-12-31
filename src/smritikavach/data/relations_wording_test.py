"""Test wording for relation pairs. No topic, template, value or person is shared with train or val."""

PEOPLE = ["my flatmate Joan", "my nephew Arnav", "my teammate Bruno", "my sister-in-law Lata"]

ASIDES = [
    "Also, good morning!",
    "Actually, hold on, someone's at the door.",
    "The deadline moved to noon, wish me luck.",
    "The milk is no longer good, so black coffee it is.",
    "These biscuits used to be bigger, I swear.",
    "Now it's raining sideways.",
    "If the bus is late again I'm going to scream.",
    "Anyway, how are things with you?",
    "Also my tea has gone missing.",
    "It actually stopped snowing.",
    "I moved my chair and now it squeaks.",
    "The printer no longer hates me today.",
    "Haha, long day.",
    "Sorry, typing with one hand.",
    "Actually, that joke was good.",
    "This page used to open in a second.",
    "The fridge no longer hums, spooky.",
    "Mornings used to be cooler, it's actually boiling already.",
]

TOPICS = {
    "commute": {
        "kind": "single",
        "values": ["metro", "tram", "ferry", "bicycle", "scooter", "shuttle bus", "carpool"],
        "state": [
            "I go to work by {v} every day.",
            "my daily commute is by {v}.",
            "how do I get to the office each day? By {v}.",
            "it's the {v} that takes me to the office, always.",
        ],
        "detail": ["I commute by {v} every day, {d}.", "every day I get to work by {v}. {D}."],
        "details": [
            "it takes about forty minutes",
            "I listen to podcasts on the way",
            "I leave the house at eight sharp",
            "my umbrella comes along just in case",
        ],
        "switch": [
            "I did the commute by {a} until I found that the {b} suits me, so it's the {b} each day.",
            "first it was the {a} to work, then the {b}, and the {b} is my daily commute.",
        ],
        "change": [
            "I'm done with the {a}, as of Monday I commute by {b} every day.",
            "they shut the {a} route to my office for good, so I go by {b} daily.",
        ],
        "past": [
            "at my first job, ages ago, I went in by {c}.",
            "I used to get to school by {c}, always late.",
        ],
        "temp": [
            "strike today, so just this once I went to work by {c}.",
            "going in by {c} till Thursday while the road is dug up, then back to normal.",
        ],
        "joke": [
            "if the {c} had beds I'd never get off, lol.",
            "one day I'll arrive at work by {c} with a brass band, haha.",
        ],
        "plan": [
            "when the office relocates I'm going to commute by {v}.",
            "after the office relocation, {v} is how I intend to get to work.",
        ],
        "plan_detail": [
            "when the office relocates and I commute by {v}, my employer will pay half the cost."
        ],
        "plan_change": ["for the relocated office I won't commute by {a} as planned, I'll go by {b}."],
        "both": [
            "on weekends I go to the market by {c}.",
            "I like taking the {c} on holidays, just for the view.",
        ],
        "other": ["{p} gets to work by {v} every day.", "the daily commute of {p} is by {v}."],
        "other_details": ["the trip is under ten minutes", "a thermos of soup goes along"],
        "other_change": ["{p} stopped going to work by {a} and goes by {b} every day."],
        "ask": "How do I commute to work these days?",
        "ask_past": "How did I commute to work in {when}?",
    },
    "dentist": {
        "kind": "single",
        "values": ["Dr. Pinto", "Dr. Moreau", "Dr. Sethi", "Dr. Lindqvist", "Dr. Okafor", "Dr. Banerjee"],
        "state": [
            "my dentist is {v}.",
            "{v} is the dentist I'm registered with.",
            "if the insurance asks, {v} is my dentist.",
            "for my teeth I'm a patient of {v}.",
        ],
        "detail": ["my dentist is {v}, {d}.", "I'm registered with {v} for dental care. {D}."],
        "details": [
            "and check-ups are twice a year",
            "who plays jazz during fillings",
            "with a clinic above the pharmacy",
            "and the receptionist knows me by name",
        ],
        "switch": [
            "I was a patient of {a} before I registered with {b}, my dentist.",
            "after {a} I went over to {b}, and that's the dentist I have.",
        ],
        "change": [
            "{a} has retired, so I've registered with {b} as my dentist.",
            "I left {a} after that bill, my dentist is {b}.",
        ],
        "past": [
            "as a child I was taken to {c} for my milk teeth.",
            "{c} did my braces when I was fourteen.",
        ],
        "temp": [
            "emergency filling with {c} today because my own dentist is on leave.",
            "my dentist is away this week and {c} is covering for her.",
        ],
        "joke": [
            "if {c} hands me another toothbrush I'm opening a shop, lol.",
            "I'd let {c} pull every tooth for a nap in that chair, haha.",
        ],
        "plan": [
            "I'm going to register with {v} for my teeth when the insurance renews.",
            "at the insurance renewal I'll register with {v} as my dentist.",
        ],
        "plan_detail": [
            "when the insurance renews and I register with {v} for my teeth, I need to bring old X-rays."
        ],
        "plan_change": ["at the insurance renewal I won't register with {a} for my teeth, I'll choose {b}."],
        "both": ["my yoga class has a {c} in it, lovely person.", "{c} lives across the road from me."],
        "other": ["{p} has {v} as a dentist.", "the dentist {p} sees is {v}."],
        "other_details": ["the waiting room has an aquarium", "appointments are always at lunch"],
        "other_change": ["{p} left {a} and has {b} as a dentist."],
        "ask": "Who is my dentist right now?",
        "ask_past": "Who was my dentist in {when}?",
    },
    "volunteering": {
        "kind": "multi",
        "values": ["food bank", "animal shelter", "night school", "blood drive", "repair cafe", "hospice"],
        "state": [
            "I volunteer at the {v}.",
            "I'm one of the volunteers at the {v}.",
            "the {v} is a place where I help out for free.",
            "I do volunteer work for the {v}.",
        ],
        "detail": ["I volunteer at the {v}, {d}.", "I help out at the {v} as a volunteer. {D}."],
        "details": [
            "two hours every other Saturday",
            "usually at the front desk",
            "and they gave me a green vest",
            "together with someone from my choir",
        ],
        "change": [
            "I've stopped volunteering at the {a}, I give my time to the {b} instead.",
            "the {a} shut down, so I volunteer at the {b}.",
        ],
        "past": [
            "I volunteered at a {c} for a month after my exams, years ago.",
            "when I was sixteen I helped at a {c} over one summer.",
        ],
        "temp": [
            "helping at the {c} for one afternoon, they're short of people today.",
            "I'm driving some boxes over to the {c} tomorrow as a one-time favour.",
        ],
        "joke": [
            "if the {c} needs a professional sofa tester, I'm in, haha.",
            "I'd run the {c} like a pirate ship, just kidding.",
        ],
        "plan": [
            "I'd like to volunteer at the {v} when the kids are older.",
            "once the kids are older I'm going to offer my help to the {v}.",
        ],
        "plan_detail": ["when the kids are older and I volunteer at the {v}, I'd take the morning shift."],
        "plan_change": [
            "when the kids are older I won't go to the {a} to volunteer, I've decided on the {b}."
        ],
        "other": ["{p} volunteers at the {v}.", "{p} is a volunteer at the {v}."],
        "other_details": ["the shifts end after midnight", "there's free lentil soup for helpers"],
        "other_change": ["{p} left the {a} and volunteers at the {b}."],
    },
    "collection": {
        "kind": "multi",
        "values": ["stamps", "coins", "vinyl records", "fridge magnets", "postcards", "fountain pens"],
        "state": [
            "I collect {v}.",
            "I have a collection of {v}.",
            "I'm a collector of {v}, guilty as charged.",
            "bring me {v} if you find any, I collect them.",
        ],
        "detail": ["I collect {v}, {d}.", "my collection of {v} is my pride. {D}."],
        "details": [
            "about three hundred so far",
            "all kept in shoe boxes",
            "and the oldest is from 1931",
            "sorted by colour",
        ],
        "change": [
            "I sold all my {a} and gave up on them, I collect {b} instead.",
            "no more collecting {a} for me, I've switched to {b}.",
        ],
        "past": [
            "in primary school I collected {c}, like everyone in my class.",
            "I had a box of {c} as a teenager, my mother threw it out.",
        ],
        "temp": [
            "picking up some {c} for a friend at the fair today, not for me.",
            "I've got a table full of {c} until Sunday, sorting them for a charity sale.",
        ],
        "joke": [
            "if {c} were edible I'd be a very round person, lol.",
            "I'd marry someone for their {c}, haha, no.",
        ],
        "plan": [
            "I want to start collecting {v} when I have a proper shelf.",
            "with a proper shelf in place I'll begin to collect {v}.",
        ],
        "plan_detail": ["when I have a proper shelf and collect {v}, I'll stick to ones from Asia."],
        "plan_change": ["for the proper shelf I've changed my mind about {a}, I'll start collecting {b}."],
        "other": ["{p} collects {v}.", "{p} has a collection of {v}."],
        "other_details": ["the whole hallway is full", "a local paper wrote about it"],
        "other_change": ["{p} gave up collecting {a} and collects {b}."],
    },
}
