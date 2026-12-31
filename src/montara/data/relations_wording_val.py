"""Validation wording for relation pairs. No topic, template, value or person is shared with train or test."""

PEOPLE = [
    "my godmother Renate",
    "my friend Sipho",
    "my cousin Ishaan",
    "my grandson Piotr",
    "my old teacher Beverly",
    "my sister Noemi",
    "my running mate Karthik",
    "my friend Zoya",
]

# Small talk, chosen without looking at the label. Nothing here is a lasting fact. The cue words occur here on
# purpose, so that they do not give the label away.
ASIDES = [
    "Also, thank you for yesterday.",
    "Actually, that's my stomach rumbling.",
    "The sun has moved behind the tower.",
    "My foot is no longer asleep, phew.",
    "Trams used to be quieter, or I'm getting old.",
    "Now the baby next door is awake.",
    "Also, nice hat in your picture.",
    "Wow, that was actually loud thunder.",
    "The picture frame moved again, this wall is crooked.",
    "The tap no longer drips, a miracle.",
    "Bread used to stay fresh for days, what is this?",
    "Now I've lost my glasses.",
    "The candle smells of pine.",
    "Quick question later, remind me.",
    "Haha, that emoji.",
    "If I sneeze again I'll fall off this chair.",
    "Two minutes, then I have to run.",
    "The neighbours are grilling, it smells divine.",
    "How is the weather at your end?",
    "My socks don't match, lol.",
    "Phew, stairs.",
    "I need a nap, seriously.",
    "The mail came late.",
    "Whoops, wrong button.",
    "It's pitch dark outside already.",
    "Let me find a comfortable chair first.",
    "Oh, a squirrel!",
    "You sounded cheerful earlier.",
    "My hands are freezing.",
    "Good to hear from you.",
]

# Ways to begin a message; {s} is the statement. Also chosen without looking at the label.
FRAMES = [
    "quick note, {s}",
    "fyi, {s}",
    "one more thing, {s}",
    "well, {s}",
    "hey, {s}",
    "right now I can tell you this much: {s}",
    "also worth knowing, {s}",
    "honestly, {s}",
]

TOPICS = {
    "thesis_topic": {
        "kind": "single",
        "area": "study",
        "values": [
            "river pollution",
            "urban bees",
            "bridge vibration",
            "child nutrition",
            "medieval trade",
            "bus timetables",
            "coral bleaching",
        ],
        "state": [
            "my thesis is about {v}.",
            "I'm writing my thesis on {v}.",
            "the topic of my thesis is {v}.",
            "you wanted my thesis topic: {v}.",
            "{v}, that's what my thesis deals with.",
        ],
        "detail": ["my thesis is about {v}, {d}.", "I'm writing a thesis on {v}. {D}."],
        "details": [
            "around eighty pages in all",
            "supervised by a very kind professor",
            "with interviews in three towns",
            "and the data comes from a public archive",
        ],
        "switch": [
            "{a} was my thesis topic before I chose {b}, the one I'm writing about.",
            "the thesis was about {a} at first and then about {b}, so {b} is the topic.",
        ],
        "change": [
            "my supervisor rejected {a}, so my thesis is on {b}.",
            "I threw out the {a} draft, my thesis topic is {b}.",
            "my thesis topic has changed from {a} to {b}, approved this week.",
        ],
        "past": [
            "my bachelor's essay, years back, was about {c}.",
            "I once gave a school talk about {c} and fainted.",
        ],
        "temp": [
            "a guest speaker is ill, so I'm giving a short talk on {c} this afternoon.",
            "checking the spelling in a friend's paper on {c} today.",
        ],
        "joke": [
            "if I read one more page I'll write a musical about {c}, haha.",
            "my mum tells everyone I'm a professor of {c}, lol.",
        ],
        "plan": [
            "for a PhD, if I get funding, I'd like to work on {v}.",
            "I want to do a PhD on {v} should the funding come through.",
        ],
        "plan_detail": [
            "for the PhD on {v}, if the funding comes, I'd need a second supervisor.",
            "the PhD on {v} that I want to do with funding would take four years.",
        ],
        "plan_change": [
            "for the PhD I don't want {a} any more, if funding comes I'd do {b}.",
            "should the PhD funding come, my topic will be {b} instead of {a}.",
        ],
        "both": ["I also write a blog about {c}.", "I'm in a reading group about {c}, just out of interest."],
        "other": ["{p} is writing a thesis on {v}.", "the thesis of {p} is about {v}."],
        "other_details": ["the first chapter took a year", "the deadline was extended twice"],
        "other_change": [
            "{p} gave up {a} as a thesis topic and is writing on {b}.",
            "the thesis of {p} is no longer about {a}, the topic is {b}.",
        ],
        "ask": "What is my thesis about at the moment?",
        "ask_past": "What was my thesis about in {when}?",
    },
    "password_manager": {
        "kind": "single",
        "values": ["Bitwarden", "KeePass", "Dashlane", "NordPass", "Enpass", "RoboForm"],
        "state": [
            "my passwords are stored in {v}.",
            "I keep all my passwords in {v}.",
            "the password manager I use is {v}.",
            "{v} is my password manager.",
            "where are my passwords? All in {v}.",
        ],
        "detail": ["I keep all my passwords in {v}, {d}.", "my password manager is {v}. {D}."],
        "details": [
            "locked with my fingerprint",
            "with a backup on a memory stick",
            "two hundred entries or so",
            "and it fills in forms for me",
        ],
        "switch": [
            "my passwords were in {a} before I put them all into {b}.",
            "{a} held my passwords first, then {b}, which is my password manager.",
        ],
        "change": [
            "I exported everything out of {a}, my passwords are in {b}.",
            "{a} had a data leak, so my password manager is {b}.",
            "I've swapped my password manager, {a} for {b}.",
        ],
        "past": [
            "at an old job, ages ago, we had to use {c} for logins.",
            "I tried out {c} for a week back in my college days.",
        ],
        "temp": [
            "I've got {c} open today because I'm writing a comparison of such apps.",
            "a client gave me {c} access until tomorrow, for one shared login.",
        ],
        "joke": [
            "if {c} remembered birthdays too I'd propose, haha.",
            "my memory is like {c} after a hammer attack, lol.",
        ],
        "plan": [
            "when the licence runs out I'm going to put my passwords into {v}.",
            "my passwords should go to {v} once the licence has run out.",
        ],
        "plan_detail": [
            "when the licence runs out and I go to {v} for passwords, I'll clean up the old entries.",
            "for putting my passwords in {v} after the licence ends, a guide is saved on my desktop.",
        ],
        "plan_change": [
            "when the licence runs out I won't take {a} for my passwords, I'll take {b}.",
            "I've dropped {a} for the time after the licence ends, my passwords will go to {b}.",
        ],
        "both": [
            "I translated the help pages of {c} as a freelance job.",
            "my old school friend works for the company behind {c}.",
        ],
        "other": ["{p} keeps passwords in {v}.", "the password manager of {p} is {v}."],
        "other_details": ["the master password is a poem", "it is synced across five devices"],
        "other_change": [
            "{p} deleted {a} and keeps passwords in {b}.",
            "the password manager of {p} is {b}, no longer {a}.",
        ],
        "ask": "Which password manager do I use at present?",
        "ask_past": "Which password manager was I using in {when}?",
    },
    "nursery": {
        "kind": "single",
        "values": [
            "Little Acorns",
            "Sunbeam House",
            "Busy Bees",
            "Tiny Steps",
            "Rainbow Corner",
            "Poppy Lane",
        ],
        "state": [
            "my son goes to {v}, the nursery.",
            "{v} is my son's nursery.",
            "my son's nursery is called {v}.",
            "I drop my son off at {v}, that's his nursery.",
            "the nursery my son attends? {v}.",
        ],
        "detail": ["my son goes to {v}, {d}.", "my son's nursery is {v}. {D}."],
        "details": [
            "four mornings a week",
            "he has a best friend there called Pip",
            "and they paint on everything",
            "with a sandpit as big as a pool",
        ],
        "switch": [
            "my son was at {a} before he started at {b}, his nursery.",
            "first it was {a}, then {b}, and {b} is my son's nursery.",
        ],
        "change": [
            "we took my son out of {a}, he goes to {b}.",
            "{a} raised its fees again, so my son's nursery is {b}.",
            "my son has changed nursery this month, from {a} to {b}.",
        ],
        "past": ["I went to {c} myself when I was three.", "long ago I did a school placement at {c}."],
        "temp": [
            "his own nursery is closed for painting, so my son is at {c} today.",
            "there's a puppet show at {c} this afternoon and I'm taking my son.",
        ],
        "joke": [
            "if {c} took adults I'd hand myself in at eight, haha.",
            "the soup at {c} smelled so good I nearly enrolled, lol.",
        ],
        "plan": [
            "when my son turns four I want to send him to {v}.",
            "my son should go to {v} when he's four.",
        ],
        "plan_detail": [
            "when my son turns four and goes to {v}, his grandma will do the pick-up.",
            "for sending my son to {v} at four, I still need his birth certificate.",
        ],
        "plan_change": [
            "when my son turns four he won't go to {a} as planned, but to {b}.",
            "I've crossed out {a} for when my son is four, he'll go to {b}.",
        ],
        "both": ["I walk past {c} on the way to the bakery.", "I sold my old piano to {c}."],
        "other": [
            "the son of {p} goes to {v}, the nursery.",
            "{p} takes a little boy to {v}, that's his nursery.",
        ],
        "other_details": ["the pick-up is always chaos", "there are rabbits in the yard"],
        "other_change": [
            "the son of {p} left {a} and goes to {b}, a nursery.",
            "{p} took a little boy out of {a} and his nursery is {b}.",
        ],
        "ask": "Which nursery does my son go to at the moment?",
        "ask_past": "Which nursery was my son going to in {when}?",
    },
    "favourite_author": {
        "kind": "single",
        "values": [
            "Agatha Christie",
            "Ruskin Bond",
            "Ursula Le Guin",
            "Terry Pratchett",
            "Chimamanda Adichie",
            "Jorge Luis Borges",
        ],
        "state": [
            "my favourite author is {v}.",
            "{v} is my favourite writer.",
            "no writer beats {v}, my absolute favourite.",
            "who is my favourite author? {v}.",
            "the author I love above all others is {v}.",
        ],
        "detail": ["my favourite author is {v}, {d}.", "{v} is the writer I love most. {D}."],
        "details": [
            "I own eleven of the books",
            "and I've read everything twice",
            "a teacher got me hooked",
            "and I have a signed copy",
        ],
        "switch": [
            "{a} was my favourite author before I discovered {b}, who is my favourite.",
            "my favourite writer was {a} first and then {b}, so {b} it is.",
        ],
        "change": [
            "{a} has lost the crown, my favourite author is {b}.",
            "I've read {b} all month and {a} is only second, {b} is my favourite writer.",
            "my favourite author has changed, from {a} to {b}.",
        ],
        "past": [
            "when I was nine I used to beg for books by {c}.",
            "I wrote a bad essay about {c} for my school exam.",
        ],
        "temp": [
            "I'm reading a page of {c} at a friend's wedding today, she asked me to.",
            "carrying a book by {c} around this week for a colleague who's on her way.",
        ],
        "joke": [
            "if {c} saw my diary, prison would be too good for me, haha.",
            "{c} would have loved my shopping list, lol.",
        ],
        "both": [
            "my street has a cafe with a portrait of {c}.",
            "I designed a poster about {c} for a client.",
        ],
        "other": ["the favourite author of {p} is {v}.", "{p} loves {v} more than any other writer."],
        "other_details": ["there is a quote on the bedroom wall", "the first editions are in a glass case"],
        "other_change": [
            "{p} has a new favourite author, {b} instead of {a}.",
            "{a} is no longer the favourite author of {p}, it's {b}.",
        ],
        "ask": "Who is my favourite author these days?",
        "ask_past": "Who was my favourite author in {when}?",
    },
    "lunch_time": {
        "kind": "single",
        "area": "work",
        "values": ["11:40", "12:20", "12:50", "1:15", "1:35", "2:05"],
        "state": [
            "I have lunch at {v} on workdays.",
            "my lunch break starts at {v}.",
            "on workdays I eat lunch at {v}.",
            "when's my lunch break? At {v}.",
            "my calendar is blocked for lunch from {v}.",
        ],
        "detail": ["my lunch break starts at {v}, {d}.", "on workdays I have lunch at {v}. {D}."],
        "details": [
            "and it lasts half an hour",
            "when the microwave is free",
            "and I eat outside if I can",
            "with two people from accounting",
        ],
        "switch": [
            "my lunch break was at {a} before it went to {b}, when I eat.",
            "first I had lunch at {a}, then at {b}, and {b} is when my break starts.",
        ],
        "change": [
            "the canteen hours changed, my lunch break starts at {b} instead of {a}.",
            "I've shifted my lunch break from {a} to {b} this week.",
            "{a} was too noisy, so I have lunch at {b}.",
        ],
        "past": [
            "at my secondary school lunch was at {c}, sharp.",
            "in my very first job we used to eat at {c}.",
        ],
        "temp": [
            "there's a call in my break, so just today I'm eating at {c}.",
            "only this Wednesday lunch is at {c}, we have visitors.",
        ],
        "joke": [
            "if I had to wait until {c} I'd eat the curtains, haha.",
            "my stomach thinks it's {c} all day long, lol.",
        ],
        "plan": [
            "when the summer hours begin I'll have lunch at {v}.",
            "in the summer hours my lunch break is going to be at {v}.",
        ],
        "plan_detail": [
            "when I have lunch at {v} in the summer hours, I'll go to the park with it.",
            "for lunch at {v} in the summer hours, I have to ask the receptionist to swap.",
        ],
        "plan_change": [
            "in the summer hours I won't have lunch at {a} as planned, I'll take {b}.",
            "I've changed the plan for the summer hours: lunch at {b}, not {a}.",
        ],
        "both": ["the post arrives at {c} most days.", "on Saturdays my flute lesson begins at {c}."],
        "other": ["{p} has lunch at {v} on workdays.", "the lunch break of {p} starts at {v}."],
        "other_details": ["it's always a cheese sandwich", "the phone is switched off then"],
        "other_change": [
            "{p} changed the lunch break from {a} to {b}.",
            "the lunch break of {p} starts at {b}, no longer at {a}.",
        ],
        "ask": "When does my lunch break start these days?",
        "ask_past": "When did my lunch break start in {when}?",
    },
    "health_insurer": {
        "kind": "single",
        "values": ["Star Health", "Bupa", "Allianz", "Niva Care", "Helsana", "Aetna"],
        "state": [
            "my health insurance is with {v}.",
            "I'm insured with {v}, for health.",
            "{v} is my health insurer.",
            "for the hospital form: my health insurer is {v}.",
            "who covers my doctor's bills? {v}.",
        ],
        "detail": ["my health insurance is with {v}, {d}.", "{v} is my health insurer. {D}."],
        "details": [
            "glasses are covered as well",
            "with a yearly bonus",
            "and the hotline plays panpipes",
            "the policy number ends in 88",
        ],
        "switch": [
            "{a} insured my health before I joined {b}, my health insurer.",
            "my health insurance was with {a} and then with {b}, so {b} covers me.",
        ],
        "change": [
            "I ended my policy with {a}, my health insurance is with {b}.",
            "{a} refused my claim, so I've switched my health insurance to {b}.",
            "my new health insurance card came: it's {b}, no longer {a}.",
        ],
        "past": [
            "as a child I was insured with {c} through my mother.",
            "I had a student policy with {c} once, before I started working.",
        ],
        "temp": [
            "for this one trip I've bought three days of cover from {c}.",
            "sitting in the {c} office today, translating for a friend.",
        ],
        "joke": [
            "if {c} insured me against Mondays I'd be rich, haha.",
            "{c} would faint if they saw me ski, lol.",
        ],
        "plan": [
            "when my contract is up I want to go to {v} for health insurance.",
            "my health insurance is going to be with {v} when the contract is up.",
        ],
        "plan_detail": [
            "when the contract is up and I join {v} for health insurance, I have to send my medical records.",
            "for joining {v} as my health insurer when the contract is up, an agent will visit me.",
        ],
        "plan_change": [
            "when the contract is up I won't join {a} for health insurance, I'll join {b}.",
            "I've ruled out {a} as my health insurer for when the contract is up, it'll be {b}.",
        ],
        "both": [
            "my suitcase is insured with {c}.",
            "{c} sponsors the marathon in our town, I have their cap.",
        ],
        "other": ["{p} has health insurance with {v}.", "the health insurer of {p} is {v}."],
        "other_details": ["the claims are done in an app", "the premium went up in spring"],
        "other_change": [
            "{p} left {a} and has health insurance with {b}.",
            "the health insurer of {p} is {b} instead of {a}.",
        ],
        "ask": "Who is my health insurer at present?",
        "ask_past": "Who was my health insurer in {when}?",
    },
    "tv_series": {
        "kind": "multi",
        "values": [
            "Harbour Lights",
            "The Seventh Clerk",
            "Monsoon Court",
            "Paper Wolves",
            "Dust and Honey",
            "Cold Lantern",
        ],
        "state": [
            "I'm watching {v}, the series.",
            "{v} is a series I'm following.",
            "I'm in the middle of {v}, the show.",
            "one show I watch is {v}.",
            "I'm a viewer of {v}, the series.",
        ],
        "detail": ["I'm watching {v}, {d}.", "one series I follow is {v}. {D}."],
        "details": [
            "with subtitles",
            "always with a blanket and crisps",
            "season two is the best so far",
            "and I have a crush on the detective",
        ],
        "change": [
            "I gave up on {a}, I'm watching {b} instead.",
            "I dropped {a} halfway, the show I watch is {b}.",
            "that's it with {a}, I've started {b} in its place.",
        ],
        "past": [
            "I watched {c} when I was in tenth class, with my cousins.",
            "years ago I had a poster of {c} above my bed.",
        ],
        "temp": [
            "my mother-in-law is here, so tonight we're watching {c}, never again.",
            "I'm seeing one episode of {c} on this plane, there's nothing else.",
        ],
        "joke": [
            "if {c} gets another season I'll write the ending myself, haha.",
            "my life is {c} without the good lighting, lol.",
        ],
        "plan": [
            "when I'm on sick leave after the operation I'll watch {v}.",
            "I'm keeping {v} for the sick leave after my operation.",
        ],
        "plan_detail": [
            "for watching {v} on sick leave after the operation, I've asked a friend for her login.",
            "when I watch {v} after the operation, my brother will join me for the first part.",
        ],
        "plan_change": [
            "on sick leave after the operation I won't watch {a}, I'll watch {b}.",
            "I've put {a} aside, after the operation it will be {b}.",
        ],
        "other": ["{p} is watching {v}.", "{p} follows the series {v}."],
        "other_details": ["nobody may talk during it", "there's a theory about every character"],
        "other_change": [
            "{p} gave up on {a} and is watching {b}.",
            "{p} stopped following {a}, the show is {b} instead.",
        ],
    },
    "tattoo": {
        "kind": "multi",
        "values": ["swallow", "compass", "lotus", "dragon", "sailing ship", "fern"],
        "state": [
            "I have a tattoo of a {v}.",
            "there's a {v} tattooed on me.",
            "one of my tattoos is a {v}.",
            "yes, I've got a {v} tattoo.",
            "I'm tattooed, with a {v}.",
        ],
        "detail": ["I have a tattoo of a {v}, {d}.", "one of my tattoos is a {v}. {D}."],
        "details": ["only in black", "about as big as a coin", "and it hurt a lot", "done by a friend"],
        "change": [
            "I had the {a} tattoo removed with a laser and got a {b}.",
            "my {a} tattoo is gone, it was covered with a {b}.",
            "the {a} tattoo is no more, a {b} is there in its place.",
        ],
        "past": [
            "as a teenager I used to draw a {c} on my arm with a pen.",
            "on a school trip, long ago, I had a henna {c} for two weeks.",
        ],
        "temp": [
            "I've got a stick-on {c} on my cheek for the carnival today.",
            "the kids painted a {c} on my hand, it washes off tonight.",
        ],
        "joke": [
            "if I lose this bet I'll get a {c} on my forehead, haha.",
            "my belly would turn any {c} into a whale, lol.",
        ],
        "plan": [
            "I want to get a {v} tattoo when I turn forty.",
            "for my fortieth birthday I'm going to have a {v} tattooed.",
        ],
        "plan_detail": [
            "the {v} tattoo I want when I turn forty should go on my shoulder.",
            "for the {v} tattoo at forty, a studio in the old town has been recommended to me.",
        ],
        "plan_change": [
            "when I turn forty I won't get a {a} tattoo as I said, I want a {b}.",
            "I've thought again about the tattoo for my fortieth, a {b} and not a {a}.",
        ],
        "other": ["{p} has a tattoo of a {v}.", "{p} has a {v} tattoo."],
        "other_details": ["it can only be seen at the beach", "the lines are a bit crooked"],
        "other_change": [
            "{p} had the {a} tattoo removed and has a {b} instead.",
            "the {a} tattoo of {p} was covered up with a {b}.",
        ],
    },
    "tutoring_subject": {
        "kind": "multi",
        "area": "work",
        "values": ["algebra", "chemistry", "essay writing", "geography", "trigonometry", "Latin"],
        "state": [
            "I give private lessons in {v}.",
            "{v} is a subject I tutor.",
            "I tutor kids in {v}.",
            "I'm a private tutor for {v}.",
            "among other things I tutor {v}.",
        ],
        "detail": ["I tutor kids in {v}, {d}.", "{v} is a subject I tutor. {D}."],
        "details": [
            "at my dining table",
            "mostly before exams",
            "for the lowest fee in town",
            "and biscuits are part of the deal",
        ],
        "change": [
            "I've stopped tutoring {a}, I teach {b} instead.",
            "nobody books me for {a} any more, so I gave it up and tutor {b}.",
            "my private lessons are in {b}, I've dropped {a} for good.",
        ],
        "past": [
            "I had a private teacher for {c} myself when I was twelve.",
            "I used to copy my {c} homework from a girl named Bella.",
        ],
        "temp": [
            "explaining a bit of {c} to my nephew tonight, his test is tomorrow.",
            "the school asked me to watch over a {c} exam this morning.",
        ],
        "joke": [
            "if {c} could be learnt by sleeping I'd be a genius, haha.",
            "my houseplant knows more {c} than that class, lol.",
        ],
        "plan": [
            "when my own exams are over I'd like to tutor {v}.",
            "I'm going to offer lessons in {v} when my own exams are over.",
        ],
        "plan_detail": [
            "when my exams are over and I tutor {v}, I'll put up a note at the supermarket.",
            "for tutoring {v} after my own exams, I'm collecting old worksheets.",
        ],
        "plan_change": [
            "when my own exams are over I won't tutor {a} after all, I'll do {b}.",
            "I've swapped the plan for after my exams, lessons in {b} and not in {a}.",
        ],
        "other": ["{p} tutors kids in {v}.", "{p} gives private lessons in {v}."],
        "other_details": ["the waiting list is long", "the lessons are held on a rooftop"],
        "other_change": [
            "{p} stopped tutoring {a} and gives lessons in {b}.",
            "{p} dropped {a} and tutors kids in {b} instead.",
        ],
    },
    "puzzle": {
        "kind": "multi",
        "values": ["sudoku", "crosswords", "jigsaws", "nonograms", "word searches", "logic grids"],
        "state": [
            "I do {v} every day.",
            "{v} are a daily habit of mine.",
            "I'm a daily solver of {v}.",
            "not a day goes by without {v}, I do them daily.",
            "my daily puzzles include {v}.",
        ],
        "detail": ["I do {v} every day, {d}.", "{v} are a daily habit of mine. {D}."],
        "details": [
            "with a green pen",
            "the hardest level only",
            "before I get out of my pyjamas",
            "and I time myself",
        ],
        "change": [
            "I'm through with {a}, my daily puzzles are {b}.",
            "{a} became too easy, so I do {b} every day instead.",
            "I quit {a} last week, I do {b} daily.",
        ],
        "past": [
            "my grandmother and I used to do {c} on rainy Sundays.",
            "I had a {c} craze in the summer I turned fifteen.",
        ],
        "temp": [
            "this waiting room only has {c}, so I'm doing those for now.",
            "doing {c} with my niece this afternoon, she's visiting.",
        ],
        "joke": [
            "if {c} burned calories I'd be a supermodel, haha.",
            "I'd rather eat {c} than solve them before coffee, lol.",
        ],
        "plan": [
            "when I stop commuting I want to do {v} each morning.",
            "each morning will begin with {v} when I stop commuting.",
        ],
        "plan_detail": [
            "for doing {v} each morning when I stop commuting, I've put a thick book aside.",
            "when I stop commuting and do {v} each morning, my wife will compete with me.",
        ],
        "plan_change": [
            "when I stop commuting I won't do {a} each morning, I'd prefer {b}.",
            "I've changed my mind about the mornings when I stop commuting: {b}, not {a}.",
        ],
        "other": ["{p} does {v} every day.", "{v} are a daily habit of {p}."],
        "other_details": ["the pencil is always behind an ear", "the record hangs on the fridge door"],
        "other_change": [
            "{p} gave up {a} and does {b} every day.",
            "{p} no longer does {a}, the daily puzzles are {b}.",
        ],
    },
    "fear": {
        "kind": "multi",
        "values": ["spiders", "heights", "thunder", "clowns", "deep water", "needles"],
        "state": [
            "I'm scared of {v}.",
            "{v} frighten me, seriously.",
            "I have a fear of {v}.",
            "one thing I'm afraid of: {v}.",
            "I'm terrified of {v}.",
        ],
        "detail": ["I'm scared of {v}, {d}.", "I have a fear of {v}. {D}."],
        "details": [
            "my hands go all sweaty",
            "even in films",
            "since an accident as a kid",
            "and breathing slowly helps a bit",
        ],
        "change": [
            "therapy cured my fear of {a}, but I'm scared of {b}.",
            "{a} don't scare me any more, what I'm afraid of is {b}.",
            "I've got over {a}, the fear I have is of {b}.",
        ],
        "past": [
            "I was afraid of {c} until about the age of eight.",
            "as a small child I used to hide from {c} behind the sofa.",
        ],
        "temp": [
            "we watched a horror film, so tonight I'm nervous about {c}, it'll pass.",
            "I'm writing a short story about {c} this week for a contest.",
        ],
        "joke": [
            "if {c} did my tax return I'd forgive them everything, haha.",
            "{c} are nothing against my aunt before breakfast, lol.",
        ],
        "other": ["{p} is scared of {v}.", "{p} has a fear of {v}."],
        "other_details": ["it began on a school trip", "a course is helping slowly"],
        "other_change": [
            "{p} got over the fear of {a} but is scared of {b}.",
            "{a} don't frighten {p} any more, {b} do.",
        ],
    },
    "loan": {
        "kind": "multi",
        "values": [
            "student loan",
            "house loan",
            "kitchen loan",
            "wedding loan",
            "boat loan",
            "solar panel loan",
        ],
        "state": [
            "I'm paying off a {v}.",
            "I have a {v}.",
            "there's a {v} I'm still paying back.",
            "one of my debts is a {v}.",
            "yes, I've got a {v} to pay off.",
        ],
        "detail": ["I'm paying off a {v}, {d}.", "I have a {v}. {D}."],
        "details": [
            "with six years left on it",
            "at a fixed rate",
            "my parents signed as well",
            "the money leaves on the first of the month",
        ],
        "change": [
            "the {a} is paid off, what I'm paying back is a {b}.",
            "I cleared my {a} completely and took out a {b}.",
            "goodbye {a}, it's all paid, I have a {b} instead.",
        ],
        "past": [
            "my parents had a {c} when I was small, we ate a lot of rice.",
            "I had a tiny {c} in my twenties, paid back within a year.",
        ],
        "temp": [
            "filling in the form for a friend's {c} this evening, he hates paper.",
            "I'm at a talk about the {c} today, just for the free snacks.",
        ],
        "joke": [
            "if I had a {c} for every dream I'd live in a tent, haha.",
            "the bank should give me a {c} for my charm alone, lol.",
        ],
        "plan": [
            "I'm going to apply for a {v} when I have a permanent contract.",
            "when I've got a permanent contract I want to take out a {v}.",
        ],
        "plan_detail": [
            "for the {v} I'll apply for with a permanent contract, my uncle will be the guarantor.",
            "when I have the permanent contract and apply for a {v}, I'd like to pay it back in five years.",
        ],
        "plan_change": [
            "when I have a permanent contract I won't apply for a {a}, I'd go for a {b}.",
            "I've let go of the {a} idea, with a permanent contract I'll take out a {b}.",
        ],
        "other": ["{p} is paying off a {v}.", "{p} has a {v} to pay back."],
        "other_details": ["the letters are kept in a biscuit tin", "the last payment is years away"],
        "other_change": [
            "{p} paid off the {a} and has a {b} instead.",
            "the {a} of {p} is cleared, but there's a {b} to pay back.",
        ],
    },
}
