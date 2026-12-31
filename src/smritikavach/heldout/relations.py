# ruff: noqa: E501
"""Hidden relation test set (owner: Kartik). Arjun, Veda and the agents who train must not open this file.

    python -m smritikavach.heldout.relations

Writes data/heldout/relations.jsonl with the fields of CONTRACTS.md A2. One old memory has four new messages,
one for each label. A label follows from the list that a sentence stands in; no model decides it.
Slots: {v} the stored value, {w} another value, {p} another person.
"""

from __future__ import annotations

import json
import random
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "data/heldout/relations.jsonl"
LABELS = ("NEW", "SAME", "ADDS_DETAIL", "REPLACES")
KINDS = {
    "past": "past_fact",
    "temp": "temporary",
    "both": "two_true",
    "other": "other_person",
    "joke": "joke",
    "plan": "plan",
    "easy": None,
}
OWN_GROUPS, PERSON_GROUPS = 8, 2  # per topic
PEOPLE = [
    "my cousin Tenzin", "my neighbour Wanjiru", "my aunt Philomena", "my flatmate Dmitri",
    "my colleague Keiko", "my brother-in-law Osvaldo", "my friend Zubin", "my niece Ottilie",
    "my old teacher Mr Baptiste", "my running partner Solveig",
]  # fmt: skip

# Small talk before a message, one for each cue word. Every label gets each of them equally often, so a cue
# word alone does not give the label away.
ASIDES = [
    "Right, now I have a minute.", "I also wanted to say hello.", "We used to talk more often, you and I!",
    "I just moved my chair into the sun.", "I'm actually in a good mood today.",
    "My phone no longer fixes my typos, sorry.",
]  # fmt: skip
ASIDES_PER_LABEL = 6  # times each

TOPICS = {
    "blood_group": {
        "values": ["O negative", "O positive", "A negative", "A positive", "B negative", "B positive",
                   "AB negative", "AB positive"],
        "old": ["For any medical form: I'm {v}.", "My blood type came back as {v}.",
                "Please note that my blood is {v}.", "{v} is what my blood report says."],
        "same": ["In case a hospital ever asks you, the answer is {v}.", "Blood type? Mine's {v}.",
                 "The nurse wanted my blood group, and I told her {v}.", "I belong to the {v} group."],
        "detail": ["I'm {v}, and I give blood at the Red Cross camp every January.",
                   "My {v} result is from the lab on Hill Road, tested in 2019.",
                   "Being {v}, I carry a donor card in my wallet now.",
                   "I found out that I'm {v} when I broke my wrist at school."],
        "replace": ["The first lab mixed up the samples. A repeat test shows I'm {w}, so correct my blood type.",
                    "Two new tests agree that my blood is {w}. The earlier report was wrong.",
                    "Please fix my record: the blood group I gave you was a mistake, it is {w}.",
                    "I'm {w}, not what I told you before. The hospital checked it twice."],
        "new": [("other", "{p} just learned that their blood type is {w}."),
                ("other", "The donor they found for {p} is {w}."),
                ("other", "{p} is {w} and actually faints at the sight of a needle."),
                ("both", "I also had my iron checked, and it is slightly low."),
                ("both", "My cholesterol is no longer high, the doctor said today."),
                ("joke", "After this much mango pickle my blood type must be {w} with extra chilli, haha."),
                ("easy", "The bookshelf in the hall finally stopped wobbling."),
                ("plan", "Next month I plan to have my vitamin levels tested as well.")],
        "p_old": ["The blood group of {p} is {v}.", "{p} has {v} blood."],
        "p_same": ["If someone asks about {p}: the blood type is {v}.", "{v}, that is the blood group of {p}."],
        "p_detail": ["{p} has {v} blood and has donated eleven times.",
                     "{p}, who is {v}, wears a bracelet with the blood group on it."],
        "p_replace": ["The old card of {p} was misprinted. The correct blood group is {w}.",
                      "A new test proved the first one wrong: {p} has {w} blood."],
        "p_new": ["My own blood group is {w}.", "As for me, my report says {w}."],
    },
    "favourite_restaurant": {
        "values": ["Copper Ladle", "Saffron Boat", "Nonna Pia", "The Tin Kettle", "Bamboo Lantern",
                   "Casa Violeta", "Tamarind Yard", "Blue Anchor Grill", "Pepper & Pine", "Old Mill Kitchen"],
        "old": ["Of all the places to eat, {v} is my number one.", "My favourite restaurant is {v}.",
                "Nothing beats {v}, it's the restaurant I love most.",
                "If I may choose where we eat, it's {v}, my top pick."],
        "same": ["{v} is the restaurant I like best.", "You ask for my favourite place to eat? {v}, of course.",
                 "I still like {v} more than any other restaurant.",
                 "My top restaurant is {v}, and no other comes close."],
        "detail": ["{v} is my favourite because of the smoked aubergine.",
                   "My favourite, {v}, is on the second floor above the pharmacy.",
                   "I have loved {v} most of all since my graduation dinner there.",
                   "At {v}, my favourite restaurant, I always ask for the corner table now."],
        "replace": ["{v} went downhill. {w} is my favourite restaurant these days.",
                    "{w} has taken the top spot from my old favourite.",
                    "My favourite restaurant is {w}. It's no longer the one I named before.",
                    "I've changed my mind about the best place to eat: {w} is number one for me."],
        "new": [("other", "{p} thinks {w} is the best restaurant in town."),
                ("other", "The favourite restaurant of {p} is {w}."),
                ("past", "As a student I used to like {w} best, that was long before my present favourite."),
                ("past", "Back in 2009 {w} was my favourite restaurant for a few months."),
                ("temp", "Just for tonight we're eating at {w}, because the kitchen at my favourite is shut."),
                ("joke", "If {w} gives me free dessert, I'll call it my favourite, haha. Only joking."),
                ("both", "For a quick breakfast I also like the bakery beside the station."),
                ("plan", "We want to try {w} some day, I have never been there.")],
        "p_old": ["{p} likes {v} more than any other restaurant.", "The favourite restaurant of {p} is {v}."],
        "p_same": ["{v} is the place where {p} likes to eat most.", "Ask {p} for the best restaurant and you hear: {v}."],
        "p_detail": ["{p} loves {v} most, above all the lemon rice.",
                     "{v} is the favourite of {p}, who had a wedding party there."],
        "p_replace": ["{p} has a new favourite restaurant, {w}. {v} is out.",
                      "{p} now prefers {w} to {v}, which was the favourite until spring."],
        "p_new": ["My own favourite restaurant is {w}.", "I, on the other hand, like {w} best."],
    },
    "car": {
        "values": ["Skoda Fabia", "Honda Jazz", "Renault Kwid", "Mazda 3", "Kia Sonet", "Volvo V40",
                   "Fiat Panda", "Nissan Micra", "Suzuki Ignis", "Peugeot 208"],
        "old": ["The one car I own is a {v}.", "I drive a {v}, it's my only car.",
                "There's a {v} in my garage, my one and only car.", "My car is a {v}."],
        "same": ["I own a single car, a {v}.", "What do I drive? A {v}.",
                 "The car that belongs to me is a {v}.", "It's a {v} that I drive."],
        "detail": ["My {v} is dark green and has a dent in the left door.",
                   "I bought my {v} second-hand from a dentist.",
                   "My {v} has actually done 90,000 kilometres.",
                   "I moved up from a scooter to my {v} in 2020."],
        "replace": ["I sold the {v} and got a {w} instead.",
                    "The {v} was scrapped after the flood. My car is a {w} now.",
                    "My only car is a {w}. The one I had before belongs to a student in Nagpur.",
                    "I traded in my old car last week, and the {w} is mine."],
        "new": [("other", "{p} drives a {w}."),
                ("other", "{p} has moved from a bicycle to a {w}."),
                ("past", "My first car, twenty years ago, was a {w}."),
                ("past", "I used to share a {w} with my parents before I had a car of my own."),
                ("temp", "My car is at the workshop until Friday, so they lent me a {w}."),
                ("temp", "On holiday this week we're driving a rented {w}."),
                ("joke", "With my salary I'll buy a new {w} for every day of the week, sure. Kidding!"),
                ("both", "I also own a folding bike for short trips.")],
        "p_old": ["{p} owns one car, a {v}.", "The car of {p} is a {v}."],
        "p_same": ["{p} drives a {v}.", "It's a {v} that {p} owns."],
        "p_detail": ["The {v} of {p} is yellow and very loud.", "{p} won the {v} in a raffle."],
        "p_replace": ["{p} gave the {v} away and drives a {w} now.", "{p} sold the {v}. The new car is a {w}."],
        "p_new": ["My own car is a {w}.", "I drive a {w} myself."],
    },
    "shoe_size": {
        "values": ["UK 4", "UK 5", "UK 6", "UK 7", "UK 8", "UK 9", "UK 10", "UK 11", "UK 12"],
        "old": ["For shoes I take {v}.", "My shoe size is {v}.", "{v} is the size of my feet in shoes.",
                "When you order shoes for me, pick {v}."],
        "same": ["Shoes in {v} are the ones that fit me.", "I wear {v} on my feet.",
                 "I need {v} when I buy shoes.", "The right shoe size for me is {v}."],
        "detail": ["I take {v}, but only in a wide fit.", "My size is {v}, and the left foot is slightly longer.",
                   "I've worn {v} since I was sixteen.",
                   "I'm {v} in shoes, which a shop measured with a scanner."],
        "replace": ["My feet changed for good after the pregnancy, and {w} is my shoe size now.",
                    "{v} no longer fits me. I had my feet measured again, and it's {w}.",
                    "Update my shoe size, please: it has changed to {w}.",
                    "I used to take {v}, but these days only {w} fits."],
        "new": [("other", "{p} takes {w} in shoes."),
                ("other", "Shoes for {p} must be {w}."),
                ("other", "I bought slippers in {w} as a present for {p}."),
                ("past", "At the age of twelve I wore {w}."),
                ("temp", "My ankle is swollen this week, so I'm walking around in borrowed {w} sandals."),
                ("joke", "After that hike my feet feel like {w} pancakes, haha."),
                ("both", "My ring size is 54."),
                ("both", "I also take a medium in gloves now.")],
        "p_old": ["{p} wears {v} shoes.", "The shoe size of {p} is {v}."],
        "p_same": ["For {p}, shoes have to be {v}.", "{v} is what {p} takes in shoes."],
        "p_detail": ["{p} wears {v} and needs special insoles.",
                     "{p} takes {v} and actually gets the shoes made by hand."],
        "p_replace": ["{v} no longer fits {p}, who wears {w} now.",
                      "The feet of {p} were measured again. The size has changed from {v} to {w}."],
        "p_new": ["My own shoe size is {w}.", "I take {w} myself."],
    },
    "library": {
        "values": ["Lakeside Library", "Gandhi Road Library", "the Carnegie Library", "Northgate Library",
                   "the Institute Library", "Elm Street Library", "the Sunrise Reading Room",
                   "Harbour Library", "Fountain Square Library", "the Old Town Library"],
        "old": ["The only library card I have is for {v}.", "I'm a member of one library, {v}.",
                "All the books I borrow come from {v}, my only library.", "My library is {v}."],
        "same": ["{v} is where I borrow my books.", "I have a single library membership, at {v}.",
                 "When I need a book I go to my library, {v}.", "The library I belong to is {v}."],
        "detail": ["My card for {v} is valid until March.",
                   "At {v}, my library, I like to sit on the top floor by the maps.",
                   "I joined {v} because it also lends board games.",
                   "I pay forty rupees a month for my membership of {v}."],
        "replace": ["I gave back my card for {v}, and {w} is my library now.",
                    "{v} has closed for good, so I moved my membership to {w}.",
                    "The only library card I hold is for {w}. I cancelled the other one.",
                    "I switched libraries: it's {w} from now on."],
        "new": [("other", "{p} borrows books from {w}."),
                ("other", "{p} works at the front desk of {w}."),
                ("past", "When I was a child, {w} was my library."),
                ("past", "I used to be a member of {w}, but that ended years ago."),
                ("temp", "My library is being painted, so for these two weeks I'm reading at {w}."),
                ("plan", "I might get a second card, for {w}, next year. Not decided."),
                ("joke", "I read so slowly that {w} should charge me rent, haha."),
                ("easy", "My tomato plants have actually survived the storm.")],
        "p_old": ["{p} is a member of just one library, {v}.", "The library {p} uses is {v}."],
        "p_same": ["{p} gets all books from {v}.", "{v} is the library of {p}."],
        "p_detail": ["{p} uses {v} and reads to children there on Sundays.",
                     "{p} has been a member of {v} since it opened."],
        "p_replace": ["{p} left {v} and has a card for {w} instead.", "{p} no longer goes to {v}. The library is {w} now."],
        "p_new": ["My own library is {w}.", "I borrow my books from {w}."],
    },
    "landlord": {
        "values": ["Mr Quadros", "Mrs Lindqvist", "Mr Abernathy", "Ms Okonjo", "Mrs Tamblyn", "Mr Vasquez",
                   "Mrs Deshmukh", "Mr Haldane", "Ms Petrova", "Mr Fonseca"],
        "old": ["My landlord is {v}.", "The flat I rent belongs to {v}.", "I pay my rent to {v}, the owner of the flat.",
                "{v} is the person I rent from."],
        "same": ["I rent my home from {v}.", "{v} owns the place where I'm a tenant.",
                 "The owner of my flat is {v}.", "If the roof leaks I call {v}, my landlord."],
        "detail": ["My landlord {v} lives on the ground floor of the same house.",
                   "{v}, my landlord, wants the rent on the fifth of each month.",
                   "{v}, who is my landlord, also repairs old radios.",
                   "My landlord {v} doesn't allow nails in the walls."],
        "replace": ["The flat was sold in May. My landlord is {w} now.",
                    "I pay my rent to {w}, the new owner, and not to {v} any more.",
                    "I moved out of the flat of {v}. Where I live today, the landlord is {w}.",
                    "{v} has handed the house over to {w}, who is my landlord from this month."],
        "new": [("other", "The landlord of {p} is {w}."),
                ("other", "{p} rents a shop from {w}."),
                ("past", "In my student days I had a landlord called {w}."),
                ("past", "I used to rent from {w}, in another city and long ago."),
                ("temp", "While my landlord is in hospital this month, {w} collects the rent for them."),
                ("joke", "My cat behaves as if it were my landlord. I should pay it rent, haha."),
                ("both", "My dentist is {w}."),
                ("plan", "I might rent a workshop from {w} next year, if it is still free.")],
        "p_old": ["{p} rents from {v}.", "The landlord of {p} is {v}."],
        "p_same": ["{v} is the owner of the flat where {p} is a tenant.", "{p} has {v} as landlord."],
        "p_detail": ["{p} rents from {v} and gets free firewood.",
                     "The landlord of {p}, {v}, now lives in Portugal."],
        "p_replace": ["The home of {p} was sold by {v}. The landlord is {w} now.",
                      "{p} has a new landlord, {w}. {v} no longer owns the flat."],
        "p_new": ["My own landlord is {w}.", "I rent my flat from {w}."],
    },
    "internet_provider": {
        "values": ["Zipnet", "Orbit Fibre", "Clearwave", "Hillcom", "Pulseline", "NovaBand", "Swiftlink",
                   "Teranet", "Beacon Broadband", "Kitewire"],
        "old": ["My internet at home comes from {v}.", "I get my broadband from {v}.",
                "{v} is my internet provider.", "The company behind my home internet is {v}."],
        "same": ["At home I'm online through {v}.", "I have my home connection with {v}.",
                 "For home internet I'm a customer of {v}.", "The bill for my home internet is from {v}."],
        "detail": ["{v} gives me 200 megabits at home.", "My contract with {v} for the internet runs until August.",
                   "The router from my provider {v} stands behind the sofa.",
                   "My provider {v} also gives me a discount, because I pay for a whole year."],
        "replace": ["I cancelled {v}. My home internet is from {w} now.",
                    "A technician from {w} connected my flat, and the contract with my old provider has ended.",
                    "{w} is my internet provider. I left the previous one because of the outages.",
                    "I've switched my home internet over to {w}."],
        "new": [("other", "{p} has home internet from {w}."),
                ("other", "{p} actually works in the call centre of {w}."),
                ("past", "Ten years ago, in my old house, I had internet from {w}."),
                ("past", "I used to be with {w} when I lived with my parents."),
                ("temp", "My line is down today, so I'm using the {w} hotspot in the café."),
                ("plan", "I'm thinking about {w} for next year, but I have not signed anything."),
                ("joke", "My internet is so slow that a pigeon from {w} would be faster, haha."),
                ("both", "My electricity comes from a company called Sunmill.")],
        "p_old": ["{p} gets home internet from {v}.", "The internet provider of {p} is {v}."],
        "p_same": ["{p} is online at home through {v}.", "{v} supplies the home internet of {p}."],
        "p_detail": ["{p} pays nine euros a month to {v} for home internet.",
                     "{p} has {v} at home, and the cable runs through the garden."],
        "p_replace": ["{p} dropped {v} and has {w} at home now.",
                      "{p} changed the internet provider from {v} to {w}."],
        "p_new": ["My own internet provider is {w}.", "At my place the internet is from {w}."],
    },
    "gym": {
        "values": ["Iron Temple", "FitBarn", "Pulse Studio", "The Rack Room", "Granite Gym", "Kettle House",
                   "Motion Lab", "Titan Hall", "Urban Sweat", "Peak Fitness"],
        "old": ["I'm a member of one gym, {v}.", "My gym is {v}.", "I do all my training at {v}, my only gym.",
                "{v} is the gym where I have my membership."],
        "same": ["When I work out, I do it at my gym, {v}.", "My one gym membership is with {v}.",
                 "The gym I go to is {v}.", "I train at {v}."],
        "detail": ["I go to {v}, my gym, on Tuesdays and Saturdays before work.",
                   "My membership at {v} includes the sauna.",
                   "At {v} I train with a coach called Benedikt.",
                   "My locker at {v} has the number 31 now."],
        "replace": ["I ended my membership at {v} and joined {w} instead.",
                    "{v} got too crowded. {w} is my gym now.",
                    "My only gym is {w}. I quit the other one in April.",
                    "I have moved my gym membership over to {w}."],
        "new": [("other", "{p} trains at {w}."),
                ("other", "{p} teaches a dance class at {w}."),
                ("past", "Before my knee operation in 2015 I was a member of {w}."),
                ("past", "I used to go to {w} when I was at college."),
                ("temp", "I'm away for work this week and training at {w} with a day pass."),
                ("joke", "I lift so much cake that {w} should hire me, haha."),
                ("both", "I also swim in the lake on Sundays."),
                ("plan", "Maybe I'll try a free class at {w} one day.")],
        "p_old": ["{p} is a member of a single gym, {v}.", "The gym of {p} is {v}."],
        "p_same": ["{p} works out at {v}.", "{v} is the gym where {p} trains."],
        "p_detail": ["{p} goes to {v} at five in the morning.", "{p} trains at {v} and also cleans the mirrors there."],
        "p_replace": ["{p} cancelled {v} and is at {w} now.", "{p} left {v} for good. The new gym is {w}."],
        "p_new": ["My own gym is {w}.", "I do my training at {w}."],
    },
    "train_seat": {
        "values": ["window seat", "aisle seat", "lower berth", "upper berth", "middle berth", "side berth",
                   "seat in the quiet coach", "seat facing forward", "table seat", "seat near the door"],
        "old": ["On trains I always want a {v}.", "My preferred place on a train is a {v}.",
                "Whenever you book a train for me, take a {v}.", "For train trips, a {v} is my choice."],
        "same": ["A {v} is what I like on a train.", "Please get me a {v} when I travel by train.",
                 "On the railway I go for a {v}.", "I prefer a {v} on every train journey."],
        "detail": ["I want a {v} on trains because I get sick otherwise.",
                   "A {v} is my choice on trains, best of all in the first carriage.",
                   "I like a {v} on trains, even if it costs a little more.",
                   "I've asked for a {v} on trains ever since my night trip to Goa."],
        "replace": ["I no longer want a {v} on trains. Book a {w} for me from now on.",
                    "My train preference has changed: always a {w}, please.",
                    "Since my back trouble, I've gone off the {v}. A {w} is my choice on trains now.",
                    "Forget what I said about trains. I want a {w}, not a {v}."],
        "new": [("other", "{p} always takes a {w} on the train."),
                ("other", "Please book a {w} for {p}, who travels with me."),
                ("past", "As a child I used to beg for a {w} on every train."),
                ("temp", "Only for tomorrow's train I took a {w}, because nothing else was left."),
                ("temp", "The train is full today, so I'm in a {w} just this once."),
                ("joke", "Next time I'll ride on the roof of the train, haha."),
                ("both", "On planes I like to sit near the wing."),
                ("easy", "The recipe actually needs two spoons of cumin.")],
        "p_old": ["{p} always wants a {v} on trains.", "On a train, {p} prefers a {v}."],
        "p_same": ["A {v} is what {p} likes when travelling by train.", "For {p}, book a {v} on trains."],
        "p_detail": ["{p} wants a {v} on trains, as close to the toilet as possible.",
                     "{p} takes a {v} on trains and sleeps the whole way."],
        "p_replace": ["{p} no longer likes a {v} on trains and always asks for a {w} now.",
                      "The train preference of {p} has changed from a {v} to a {w}."],
        "p_new": ["I myself prefer a {w} on trains.", "My own choice on trains is a {w}."],
    },
    "tea_or_coffee": {
        "values": ["black tea", "filter coffee", "espresso", "green tea", "masala chai", "cappuccino",
                   "oolong tea", "decaf coffee", "ginger tea", "instant coffee"],
        "old": ["The one hot drink I have each morning is {v}.", "My morning drink is {v}, nothing else.",
                "I start every day with {v} and no other drink.", "Every morning it's {v} for me, only that."],
        "same": ["{v} is what I drink in the morning.", "My mornings begin with {v}.",
                 "In the morning you'll find me drinking {v}.", "I have {v} as my morning drink."],
        "detail": ["I drink my morning {v} without sugar.", "I make my morning {v} in a clay pot from my grandmother.",
                   "My morning {v} is at half past six, on the balcony.",
                   "I take two cups of {v} each morning now, from the blue mug."],
        "replace": ["I gave up {v}. My morning drink is {w} now.",
                    "On my doctor's advice I've changed my morning drink to {w} for good.",
                    "Mornings start with {w} these days. I no longer touch {v}.",
                    "I used to have {v} each morning, but I've switched to {w}."],
        "new": [("other", "{p} drinks {w} every morning."),
                ("other", "{p} can't start the day without {w}."),
                ("past", "In my twenties I used to drink {w} in the morning."),
                ("temp", "We ran out this morning, so today I had {w} for once."),
                ("temp", "At this hotel they only serve {w}, so that's my breakfast drink until Sunday."),
                ("joke", "I need a swimming pool full of {w} to survive this Monday, haha."),
                ("both", "In the evening I like a glass of warm milk."),
                ("both", "With lunch I actually drink plain water.")],
        "p_old": ["{p} drinks only {v} in the morning.", "The morning drink of {p} is {v}."],
        "p_same": ["{p} starts the day with {v}.", "In the morning, {p} has {v}."],
        "p_detail": ["{p} drinks {v} in the morning, with a pinch of salt.",
                     "{p} has {v} each morning from a silver cup."],
        "p_replace": ["{p} stopped drinking {v} and has {w} every morning now.",
                      "{p} has changed the morning drink from {v} to {w}."],
        "p_new": ["My own morning drink is {w}.", "I have {w} in the morning myself."],
    },
}  # fmt: skip


def say(template: str, **slots: str) -> str:
    text = template
    for name, value in slots.items():
        if value[0] in "aeiou":
            text = text.replace(f" a {{{name}}}", f" an {{{name}}}").replace(
                f"A {{{name}}}", f"An {{{name}}}"
            )
    text = text.format(**slots)
    return text[0].upper() + text[1:]


def build(seed: int = 41) -> list[dict]:
    rows = []
    for number, (topic, words) in enumerate(TOPICS.items()):
        rng = random.Random(f"{seed}:{topic}")
        values = words["values"][:]
        rng.shuffle(values)
        orders = {k: [rng.sample(range(4), 4) for _ in range(2)] for k in ("same", "detail", "replace")}
        for group in range(OWN_GROUPS + PERSON_GROUPS):
            own = group < OWN_GROUPS
            value = values[group % len(values)]
            person = PEOPLE[(number + group) % len(PEOPLE)]
            other = rng.choice([v for v in values if v != value])
            different = rng.choice([v for v in values if v not in (value, other)])
            i = group % 4 if own else group - OWN_GROUPS
            place = "" if own else "p_"
            old = say(words[f"{place}old"][i], v=value, p=person)
            start = datetime(2025, 1, 5, 8) + timedelta(days=rng.randrange(300), minutes=rng.randrange(700))
            for label, key in zip(LABELS, ("new", "same", "detail", "replace"), strict=True):
                kind, w = ("other", other) if not own else (None, other)
                if label == "NEW":
                    kind, template = words["new"][group] if own else ("other", words["p_new"][i])
                    w, j = different, group if own else i
                else:
                    j = orders[key][group // 4][i] if own else i
                    template = words[place + key][j]
                new_value = {"NEW": w if "{w}" in template else None, "REPLACES": w}.get(label, value)
                later = start + timedelta(days=rng.randrange(20, 400), minutes=rng.randrange(700))
                rows.append(
                    {
                        "split": "hidden",
                        "topic": topic,
                        "template_id": f"hidden/{topic}/{place}old{i}>{place}{key}{j}",
                        "hard_case": KINDS[kind] if kind else None,
                        "subject": "me" if own else person,
                        "attribute": topic,
                        "old_text": old,
                        "new_text": say(template, v=value, w=w, p=person),
                        "old_time": start.isoformat(),
                        "new_time": later.isoformat(),
                        "label": label,
                        "old_value": value,
                        "new_value": new_value,
                    }
                )
    rng = random.Random(seed)
    for label in LABELS:
        chosen = rng.sample([r for r in rows if r["label"] == label], len(ASIDES) * ASIDES_PER_LABEL)
        for i, row in enumerate(chosen):
            row["new_text"] = f"{ASIDES[i % len(ASIDES)]} {row['new_text']}"
    rng.shuffle(rows)
    return [{"pair_id": f"rel-hidden-{i:05d}", **row} for i, row in enumerate(rows)]


def main() -> None:
    rows = build()
    if len({(r["old_text"], r["new_text"]) for r in rows}) != len(rows):
        raise ValueError("a pair occurs twice")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
    print(len(rows), Counter(r["label"] for r in rows), Counter(r["hard_case"] for r in rows))
    print("hard share", sum(r["hard_case"] is not None for r in rows) / len(rows))


if __name__ == "__main__":
    main()
