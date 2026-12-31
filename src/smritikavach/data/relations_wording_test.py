"""Test wording for relation pairs. No topic, template, value or person is shared with train or val."""

PEOPLE = [
    "my flatmate Joan",
    "my nephew Arnav",
    "my teammate Bruno",
    "my sister-in-law Lata",
    "my aunt Colette",
    "my friend Yusuf",
    "my brother-in-law Anders",
    "my cousin Divya",
]

# Small talk, chosen without looking at the label. Nothing here is a lasting fact. The cue words occur here on
# purpose, so that they do not give the label away.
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
    "Also, sweet dreams for later.",
    "Actually, my ice cream is melting.",
    "The fog has moved in, I can't see the road.",
    "The dog no longer barks at the postman, progress.",
    "Emails used to be shorter, right?",
    "Now there's a fly in here.",
    "Also, the hiccups are back.",
    "It's actually pretty in this light.",
    "A cloud moved and I'm blinded.",
    "My ear no longer rings after the concert.",
    "Pencils used to last longer.",
    "Now the lamp is flickering.",
    "Whew, what a climb.",
    "There's glitter on my sleeve, no idea why.",
    "Guess who overslept.",
    "If the phone rings I'll have to stop.",
    "Bless you, in case you sneezed.",
    "The bakery had a queue around the corner.",
    "Hope your day is calm.",
    "I'm all ears after this.",
    "My hair is a disaster this morning, lol.",
    "Is that a helicopter?",
    "The heater makes funny clicks.",
    "Yum, cinnamon.",
    "Give me a sec.",
    "What a sunset.",
    "Everybody on this bus is asleep.",
    "Ouch, paper cut.",
    "Tell your mum hello.",
    "I'm hiding from the vacuum cleaner.",
]

# Ways to begin a message; {s} is the statement. Also chosen without looking at the label.
FRAMES = [
    "oh, {s}",
    "small update from me, {s}",
    "in case it helps, {s}",
    "you know what, {s}",
    "hi again, {s}",
    "also from my side, {s}",
    "so now you have it: {s}",
    "psst, {s}",
]

TOPICS = {
    "commute": {
        "kind": "single",
        "area": "work",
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
    "job_title": {
        "kind": "single",
        "area": "work",
        "values": [
            "junior analyst",
            "ward manager",
            "site foreman",
            "head baker",
            "press officer",
            "tax clerk",
        ],
        "state": [
            "my job title is {v}.",
            "I'm employed as a {v}.",
            "on my contract it says {v}, that's my title.",
            "what am I at work? A {v}.",
            "I work as a {v}.",
        ],
        "detail": ["I work as a {v}, {d}.", "my job title is {v}. {D}."],
        "details": [
            "with a team of three",
            "and there's far too much paperwork",
            "for a modest salary",
            "and I even have my own stamp",
        ],
        "switch": [
            "I was a {a} before they made me a {b}, which is my title.",
            "my job title was {a} at first and then {b}, so I'm a {b}.",
        ],
        "change": [
            "I got the new contract: I'm a {b}, no longer a {a}.",
            "they've changed my job title from {a} to {b}.",
            "I handed in my {a} badge, my job title is {b}.",
        ],
        "past": [
            "in my twenties I spent one year as a {c}.",
            "I did a work placement as a {c} when I was still at school.",
        ],
        "temp": [
            "our {c} is ill, so I'm doing that job until Thursday.",
            "I'm playing a {c} in a training video today.",
        ],
        "joke": [
            "if I were a {c} the company would close by noon, haha.",
            "with this moustache I look like a {c}, lol.",
        ],
        "plan": [
            "when I've finished my night course I'd like to become a {v}.",
            "I want to work as a {v} when the night course is finished.",
        ],
        "plan_detail": [
            "for becoming a {v} after the night course, I need two references.",
            "when the night course is finished and I become a {v}, I'd earn a third more.",
        ],
        "plan_change": [
            "when the night course is finished I won't become a {a}, I want to be a {b}.",
            "after the night course I'm aiming for {b} and not {a} any more.",
        ],
        "both": ["I also train the new {c} on Fridays.", "I share an office with a {c}."],
        "other": ["{p} works as a {v}.", "the job title of {p} is {v}."],
        "other_details": ["the uniform itches", "the business cards have a typo"],
        "other_change": [
            "{p} is no longer a {a} and works as a {b}.",
            "the job title of {p} went from {a} to {b}.",
        ],
        "ask": "What is my job title right now?",
        "ask_past": "What was my job title in {when}?",
    },
    "study_spot": {
        "kind": "single",
        "area": "study",
        "values": ["kitchen table", "balcony", "attic", "station cafe", "church hall", "garden shed"],
        "state": [
            "my study spot is the {v}.",
            "I study at the {v}, always.",
            "when I study, it's at the {v}.",
            "the {v} is my place for studying.",
            "where do I study? At the {v}.",
        ],
        "detail": ["I always study at the {v}, {d}.", "my study spot is the {v}. {D}."],
        "details": [
            "with noise-cancelling headphones",
            "from four to six",
            "and a thermos beside me",
            "because the light is good",
        ],
        "switch": [
            "I studied at the {a} before I settled on the {b}, my study spot.",
            "my study spot was the {a}, then the {b}, and the {b} is where I sit.",
        ],
        "change": [
            "the {a} was too loud, my study spot is the {b}.",
            "I've given up the {a}, I study at the {b} instead.",
            "I carried my books from the {a} to the {b} for good, that's my study spot.",
        ],
        "past": [
            "for my school finals I used to study at the {c}.",
            "when I was thirteen my homework place was the {c}.",
        ],
        "temp": [
            "there's a birthday at home, so I'm studying at the {c} just this evening.",
            "my usual spot is taken today, I'm at the {c} for an hour.",
        ],
        "joke": [
            "if the {c} had a bed I'd get a degree in snoring, haha.",
            "I'd study at the {c} with a llama if it helped, lol.",
        ],
        "plan": [
            "when the clocks change I'm going to study at the {v}.",
            "my study spot will be the {v} when the clocks change.",
        ],
        "plan_detail": [
            "when the clocks change and I study at the {v}, I'll bring a small lamp.",
            "for studying at the {v} when the clocks change, I'm looking for a folding chair.",
        ],
        "plan_change": [
            "when the clocks change I won't study at the {a}, I'll do it at the {b}.",
            "I've dropped the {a} as my study spot for when the clocks change, it's going to be the {b}.",
        ],
        "both": ["my bike is parked by the {c}.", "I helped to paint the {c}."],
        "other": ["{p} always studies at the {v}.", "the study spot of {p} is the {v}."],
        "other_details": ["there are crumbs on every page", "the dog sits on the notes"],
        "other_change": [
            "{p} gave up the {a} and always studies at the {b}.",
            "the study spot of {p} is the {b} instead of the {a}.",
        ],
        "ask": "Where is my study spot these days?",
        "ask_past": "Where was my study spot in {when}?",
    },
    "favourite_dessert": {
        "kind": "single",
        "area": "food",
        "values": ["kheer", "tiramisu", "apple crumble", "baklava", "gulab jamun", "lemon tart"],
        "state": [
            "my favourite dessert is {v}.",
            "{v} is the dessert I love most.",
            "no sweet beats {v}, my favourite.",
            "what's my favourite dessert? {v}.",
            "among desserts {v} is my number one.",
        ],
        "detail": ["my favourite dessert is {v}, {d}.", "the dessert I love most is {v}. {D}."],
        "details": [
            "ideally still warm",
            "after my grandfather's recipe",
            "with a pinch of salt",
            "and I never share it",
        ],
        "switch": [
            "{a} was my favourite dessert before I tasted a proper {b}, my number one.",
            "my favourite dessert was {a} and then {b}, so {b} wins.",
        ],
        "change": [
            "I ate too much {a} and went off it, my favourite dessert is {b}.",
            "sorry {a}, my favourite dessert is {b} as of last week.",
            "my favourite dessert has changed from {a} to {b}.",
        ],
        "past": [
            "when I was six I asked for {c} on every birthday.",
            "our school kitchen used to serve {c} once a year.",
        ],
        "temp": [
            "I'm making {c} tonight because the guests asked for it.",
            "there's {c} in the canteen today, so that's what I'm having.",
        ],
        "joke": [
            "if {c} were medicine I'd never be healthy, haha.",
            "I'd sell my brother for some {c}, lol, he knows.",
        ],
        "both": ["I know a shop that sells {c} by the metre.", "I wrote down my neighbour's recipe for {c}."],
        "other": ["the favourite dessert of {p} is {v}.", "{p} loves {v} more than any other dessert."],
        "other_details": ["it has to be eaten with a tiny spoon", "seconds are a must"],
        "other_change": [
            "{p} went off {a} and has {b} as a favourite dessert.",
            "the favourite dessert of {p} is no longer {a}, it's {b}.",
        ],
        "ask": "What is my favourite dessert at the moment?",
        "ask_past": "What was my favourite dessert in {when}?",
    },
    "lab_partner": {
        "kind": "single",
        "area": "study",
        "values": ["Oskar", "Meenal", "Callum", "Ruxandra", "Tobias", "Haruka"],
        "state": [
            "my lab partner is {v}.",
            "I do all my lab work with {v}.",
            "in the lab I'm paired with {v}.",
            "{v} is my partner in the lab.",
            "who is my lab partner? {v}.",
        ],
        "detail": ["my lab partner is {v}, {d}.", "in the lab I'm paired with {v}. {D}."],
        "details": [
            "who writes the neatest reports",
            "and we've broken two flasks so far",
            "always ten minutes early",
            "and we split the work evenly",
        ],
        "switch": [
            "I was paired with {a} before I got {b}, my lab partner.",
            "{a} was my lab partner first and then {b}, so I work with {b}.",
        ],
        "change": [
            "{a} dropped the course, so my lab partner is {b}.",
            "the lab pairs were changed this week, I'm with {b} and not {a}.",
            "{a} and I argued too much, my lab partner is {b}.",
        ],
        "past": [
            "in school physics I shared a bench with {c}.",
            "{c} was my partner in a science fair when we were fifteen.",
        ],
        "temp": [
            "my lab partner is ill, so I'm working with {c} today.",
            "{c} is joining our bench for this one experiment.",
        ],
        "joke": [
            "if {c} mixes the acids again I'm writing my will, haha.",
            "{c} could blow up a glass of water, lol.",
        ],
        "plan": [
            "when the advanced lab begins I'm going to pair up with {v}.",
            "I want {v} as my lab partner when the advanced lab begins.",
        ],
        "plan_detail": [
            "when the advanced lab begins and I pair up with {v}, we'll take the bench at the back.",
            "for pairing up with {v} in the advanced lab, the tutor has to agree.",
        ],
        "plan_change": [
            "when the advanced lab begins I won't pair up with {a}, I'll ask {b}.",
            "I've changed my mind about {a} for the advanced lab, my partner will be {b}.",
        ],
        "both": ["{c} runs the student paper I write for.", "I lend my calculator to {c} now and then."],
        "other": ["{p} is paired with {v} in the lab.", "the lab partner of {p} is {v}."],
        "other_details": ["the results are always late", "the bench is covered in stickers from fruit"],
        "other_change": [
            "{p} is no longer paired with {a} in the lab, but with {b}.",
            "the lab partner of {p} is {b} instead of {a}.",
        ],
        "ask": "Who is my lab partner at present?",
        "ask_past": "Who was my lab partner in {when}?",
    },
    "admin_role": {
        "kind": "multi",
        "values": [
            "parents' chat",
            "hiking chat",
            "choir chat",
            "alumni chat",
            "recipe chat",
            "neighbourhood chat",
        ],
        "state": [
            "I'm an admin of the {v}.",
            "I look after the {v} as an admin.",
            "the {v} is one I'm an admin of.",
            "I've got admin rights in the {v}.",
            "among others I'm the admin of the {v}.",
        ],
        "detail": ["I'm an admin of the {v}, {d}.", "I look after the {v} as an admin. {D}."],
        "details": [
            "with about sixty members",
            "where I mostly delete spam",
            "together with one other person",
            "and it never sleeps",
        ],
        "change": [
            "I handed over the {a}, I'm an admin of the {b} instead.",
            "I'm no longer an admin of the {a}, I look after the {b}.",
            "the {a} was closed down, I'm the admin of the {b}.",
        ],
        "past": [
            "I looked after a {c} for some months in my student days.",
            "years ago I was thrown out of a {c} for a bad pun.",
        ],
        "temp": [
            "the admin of the {c} is on a flight, so I'm keeping an eye on it today.",
            "I've joined the {c} for one evening to ask a question.",
        ],
        "joke": [
            "if the {c} pings once more I'll throw my phone in the soup, haha.",
            "the {c} deserves its own comedy show, lol.",
        ],
        "plan": [
            "when my sabbatical starts I'd like to be an admin of the {v}.",
            "I'm going to look after the {v} as an admin when my sabbatical starts.",
        ],
        "plan_detail": [
            "when my sabbatical starts and I'm an admin of the {v}, I'll write some house rules.",
            "for being an admin of the {v} in my sabbatical, I've asked the founder.",
        ],
        "plan_change": [
            "in my sabbatical I won't be an admin of the {a}, I'd rather take on the {b}.",
            "for my sabbatical I've picked the {b} to look after as an admin, not the {a}.",
        ],
        "other": ["{p} is an admin of the {v}.", "{p} looks after the {v} as an admin."],
        "other_details": ["the rules fill two pages", "new members get a poem"],
        "other_change": [
            "{p} gave up the {a} and is an admin of the {b}.",
            "{p} no longer looks after the {a}, but is an admin of the {b}.",
        ],
    },
    "headache_trigger": {
        "kind": "multi",
        "area": "food",
        "values": [
            "red wines",
            "bright screens",
            "strong perfumes",
            "loud drums",
            "skipped meals",
            "cold winds",
        ],
        "state": [
            "{v} give me headaches.",
            "I get a headache from {v}.",
            "one trigger for my headaches: {v}.",
            "my head hurts whenever there are {v} involved.",
            "for my doctor: {v} set off my headaches.",
        ],
        "detail": ["I get headaches from {v}, {d}.", "a trigger for my headaches: {v}. {D}."],
        "details": [
            "behind the left eye",
            "within the hour",
            "and only a dark room helps",
            "I noted it in my headache diary",
        ],
        "change": [
            "my doctor ruled out {a} as a headache trigger, it's the {b} that cause mine.",
            "{a} no longer give me headaches, {b} do.",
            "the pills fixed my trouble with {a}, but I get headaches from {b}.",
        ],
        "past": [
            "at school I once got a headache from {c}, never again since.",
            "in my teens I used to get headaches from {c}, that stopped at eighteen.",
        ],
        "temp": [
            "I'm avoiding {c} just today because I slept badly.",
            "no {c} for me until the weekend, I've got a cold.",
        ],
        "joke": [
            "if {c} were illegal I'd still have my neighbours, haha.",
            "my boss is worse than {c}, lol.",
        ],
        "other": ["{p} gets headaches from {v}.", "{v} give {p} a headache."],
        "other_details": ["a cold cloth is always at hand", "the sunglasses stay on indoors"],
        "other_change": [
            "{p} no longer gets headaches from {a}, but from {b}.",
            "the headaches of {p} don't come from {a} any more, they come from {b}.",
        ],
    },
    "camping_gear": {
        "kind": "multi",
        "values": ["hammock", "gas stove", "head torch", "folding kayak", "bivouac bag", "cool box"],
        "state": [
            "I own a {v} for camping.",
            "for camping I've got a {v}.",
            "a {v} is part of my camping gear.",
            "my camping gear includes a {v}.",
            "yes, there's a {v} among my camping things.",
        ],
        "detail": ["I own a {v} for camping, {d}.", "my camping gear includes a {v}. {D}."],
        "details": [
            "hardly used so far",
            "patched up with tape",
            "bought from a sailor",
            "and it weighs next to nothing",
        ],
        "change": [
            "my camping {a} fell apart, I've got a {b} instead.",
            "I swapped the {a} in my camping gear for a {b}.",
            "I sold my {a}, a {b} has taken its place in my camping gear.",
        ],
        "past": [
            "with the scouts I had a {c}, that was twenty years ago.",
            "my first {c} was lost in a river when I was a student.",
        ],
        "temp": [
            "I've borrowed a {c} for this weekend, it goes back on Monday.",
            "drying a friend's {c} in my bathroom until tomorrow.",
        ],
        "joke": [
            "if a bear wants my {c} it can have it, plus my boots, haha.",
            "I'd sooner sleep in a {c} than at my in-laws', lol.",
        ],
        "plan": [
            "I'm going to buy a {v} for camping when the season starts.",
            "when the season starts I want to get a {v} for my camping trips.",
        ],
        "plan_detail": [
            "the {v} I'll buy when the camping season starts mustn't cost more than fifty.",
            "for the {v} I want when the camping season starts, a friend gets me a discount.",
        ],
        "plan_change": [
            "when the camping season starts I won't buy a {a}, I'm getting a {b}.",
            "I've ditched the {a} idea, when the camping season starts I'll buy a {b}.",
        ],
        "other": ["{p} owns a {v} for camping.", "the camping gear of {p} includes a {v}."],
        "other_details": ["it smells of smoke", "there's a name sewn on it"],
        "other_change": [
            "{p} sold the {a} and has a {b} for camping instead.",
            "in the camping gear of {p} a {b} has replaced the {a}.",
        ],
    },
    "online_course": {
        "kind": "multi",
        "area": "study",
        "values": [
            "photography",
            "bookkeeping",
            "beekeeping",
            "public speaking",
            "astronomy",
            "screenwriting",
        ],
        "state": [
            "I'm enrolled in an online course on {v}.",
            "I'm doing a web course in {v}.",
            "{v} is an online course I'm taking.",
            "I signed up for {v} online and I'm on the course.",
            "one online course I'm doing is {v}.",
        ],
        "detail": ["I'm doing an online course on {v}, {d}.", "{v} is an online course I'm taking. {D}."],
        "details": [
            "with a certificate at the end",
            "two units per week",
            "and the lecturer wears a cape",
            "paid for by my employer",
        ],
        "change": [
            "I quit the online course on {a}, I'm doing one on {b} instead.",
            "I've switched online courses, from {a} to {b}.",
            "no more {a}, my online course is {b}.",
        ],
        "past": [
            "I went to an evening class in {c} once, before the internet was fast.",
            "at school there used to be a club for {c} and I was in it.",
        ],
        "temp": [
            "a friend is unwell, so I'm taking notes in a {c} webinar for her today.",
            "watching a free trial lesson on {c} right now, only out of boredom.",
        ],
        "joke": [
            "if {c} were easy my dog would teach it, haha.",
            "after two glasses of juice I'm an expert in {c}, lol.",
        ],
        "plan": [
            "I want to take an online course in {v} when the harvest is over.",
            "when the harvest is over I'm going to do {v} as an online course.",
        ],
        "plan_detail": [
            "when the harvest is over and I do the online course in {v}, I'll need a better camera.",
            "for the online course in {v} after the harvest, I've found a discount code.",
        ],
        "plan_change": [
            "when the harvest is over I won't do the online course in {a}, I'll do {b}.",
            "after the harvest my online course will be {b}, I've let {a} go.",
        ],
        "other": ["{p} is doing an online course on {v}.", "{p} is enrolled in {v} online."],
        "other_details": ["the homework is done on the bus", "the group meets on video at dawn"],
        "other_change": [
            "{p} quit the online course on {a} and is doing {b}.",
            "{p} is no longer doing {a} online, the course is {b} instead.",
        ],
    },
}
