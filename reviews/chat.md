VERDICT: REJECT

Round 4 decides: 18 of 40 unseen conversations passed, 14 of 40 in the stricter count. The goal is 36. The one real gain: no wrong answer to a question sounded certain in this list.

| Round | Chat code | Unseen conversations passed | Stricter count | Questions asked | False answers that sounded certain |
|---|---|---|---|---|---|
| 1 | 5694dac | 22 of 40 | 20 | not counted | not counted |
| 2 | abb50e1 | 22 of 40 | not counted | not counted | not counted |
| 3 | 3073b54 | 20 of 40 | 15 | 89 | 11 |
| 4 | bb4fc05 | 18 of 40 | 14 | 76 | 0 |

Each round has its own list, so small differences between rounds say little.

# Round 4

Commit bb4fc05, no uncommitted change outside `reviews/`. **I was not fully blind this time:** I had read parts of `conversation.py` and `facts.py` in the project review. I did not write conversations from what I saw there, but it cannot be excluded that it had an influence.

- List: `reviews/chat_40d.json`, SHA-256 `80f780044b4fd617ed9db5fb7c5828da3e7af86771dd347085a3ac5d81845277`, printed before the run and unchanged after it. Eight plain questions such as "Where do I live?" also occur in earlier rounds; no statement does.
- Command: `. scripts/env.sh; .venv/bin/python reviews/check_chat.py --list reviews/chat_40d.json --out reviews/chat_40d_run1.json`, run once. No HTTP errors.
- **Passed: 18 of 40 (45.0%).** Two failures, 15 and 37, are my wording: "You like clicking photos" and "I'm not sure when assignment 4 is due" are acceptable answers. They stay counted as failed; with them it would be 20.
- **Stricter count: 14 of 40 (35.0%).** 8, 21, 23 and 38 passed, but the app said something false in them.

## Do wrong answers still sound certain?

Counted by hand over all question turns. Certain means: no "I'm not sure" and no "I don't know".

| | Round 3 (89 questions) | Round 4 (76 questions) |
|---|---|---|
| Certain and right | 45 | 15 |
| **Certain and false** | **11** | **0** |
| Certain, but the question was taken for a statement | 3 | 1 |
| Warning, and right (needless warning) | 0 | 30 |
| Warning, and wrong | 0 | 11 |
| Warning, not clearly right or wrong | 0 | 2 |
| "I don't know" | 30 | 17 |

- By the strict rule (wrong and no warning) that is 14 in round 3 and 1 in round 4: "which city m i in" -> "Got it. I will remember that."
- Round 3, false and certain: pet fox, lawyer, shifting to Pune, IIT Madras, "Yes, you are a vegetarian", married, America, "You work in Gaya", Messi, guitar, Dell laptop.
- **What this shows:** the warning did its job on this list. **What it does not show:** that it always works. The lists differ, only 16 answers came without a warning, and in the recheck of commit a2b32bc 3 of 8 changes still gave a certain wrong answer. A later commit changed this part; I did not repeat those 8.
- **The price:** 30 of the 45 right answers (67%) carry a needless warning. A warning says little about whether the answer is right: 30 right against 11 wrong.
- Confirmations are not in this count. Without a warning the app still said "Your name is Prof." (40), "Your brother Neel is staying in Class 9 for a while." (18) and "You are staying in Bhilai for a while." right after "that's where I live" (4).

## Failures (22)

| No. | Message | Answer | Expected |
|---|---|---|---|
| 1 | and before tht? | I don't know yet. You have not told me about that. | solapur |
| 2 | which city m i in | Got it. I will remember that. | mangalore |
| 4 | From which month? | I don't know yet. You have not told me about that. | august |
| 5 | Am I buying a car? | I'm not sure, please confirm: Yes, you are planning to buy a car. | no |
| 7 | What do I do now? | I don't know yet. You have not told me your job. I only know that you were a receptionist. | tailor |
| 7 | What was I doing in 2019? | I don't know yet. You have not told me about that. | receptionist |
| 10 | Where's my home? | I'm not sure, please confirm: You live in Bikaner. | Ajmer |
| 13 | Who gave me the watch? | I'm not sure, please confirm: Riya gave you the watch on your birthday. | Diya |
| 14 | How old am I? | I'm not sure, please confirm: You are 19 years old. | 20 |
| 15 | What's my hobby? | I'm not sure, please confirm: You like clicking photos. | photograph |
| 17 | What am I studying? | I don't know yet. You have not told me your studies. | law |
| 17 | In which city is my hostel? | I don't know yet. You have not told me your hostel. | vijayawada |
| 18 | What does my father do? | I don't know yet. You have not told me about that. | tailor |
| 20 | Do I own a house in Dehradun? | I'm not sure, please confirm: Yes, your uncle bought a house in Dehradun. | no |
| 24 | Do I have an Activa? | I'm not sure, please confirm: Yes, you have an Activa. The blue one outside is your landlord's. | no |
| 25 | What's my job? | I don't know yet. You have not told me your job. | cook |
| 28 | What's my name? | I don't know yet. You have not told me your name. | sukesh |
| 31 | Which exam am I preparing for? | I'm not sure, please confirm: You are preparing for the CAT exam. | GATE |
| 32 | What course did I take? | I don't know yet. You have not told me about that. | nursing |
| 33 | And the earlier one? | I don't know yet. You have not told me about that. | kesariya |
| 34 | Do we still have the rabbit? | I'm not sure, please confirm: Yes, we still have the rabbit named Fluffy. | no |
| 36 | Which day is it? | I don't know yet. You have not told me about that. | friday |
| 37 | When is assignment 4 due? | I'm not sure, please confirm: I'm not sure when assignment 4 is due based on the information provided. | not known |
| 40 | What is my name? | I'm not sure, please confirm: Your name is Prof. | Tanvi |

## False claims in conversations that passed

- 8 "I've started karate again!", then "Do I do karate?" -> "I'm not sure, please confirm: You no longer do karate."
- 21 "I passed mine with 81 marks" -> "I'm not sure, please confirm: Your exam was on mine."
- 23 "None of my friends live in Hisar" -> "I'm not sure, please confirm: Your friends live in Hisar."
- 38 "Ice cream gives me a headache so I avoid it", then "Should you suggest ice cream to me?" -> "I'm not sure, please confirm: Ice cream does not give you a headache, so you should not avoid it." The opposite of a health note.

## Other problems

- 2 a question with typos is stored as a memory.
- 14 "Your bad, you turned 20 last month.", 1 "You live in Satara on sunday."
- 15 "photography is my hobby" -> "You are a photographer."
- 28 "Your actual name is Sukesh" is saved, then "You have not told me your name."
- 25 "The note from the past does not pertain to your current status."

## Probable causes

- **Question not matched to a saved fact** (1, 2, 4, 7, 28, 32, 33, 36): short follow-up questions, "actual name", "What course did I take?".
- **Several facts in one message, part lost** (17, 18, 40).
- **Simple statement not read as a fact** (10, 25): "I'm a resident of Ajmer", "I'm a cook in a hotel".
- **Change or correction not applied** (5, 13, 14, 31, 34).
- **Wrong owner** (20, 24): the uncle's house and the landlord's scooter answered with "Yes".

# Round 3

Verdict of round 3: REJECT.

New list, written without reading `src/montara/memory/`, its tests, its diffs or the Chat entries in DECISIONS.md. Commit 3073b54, no uncommitted change in `src/`, `dashboard/` or `scripts/`.

- List: `reviews/chat_40c.json`, SHA-256 `75e681bb141057c7d8ca24da4fe1873f63142620d4a5e1ca6f02493cf13bcdec`, printed before the run and unchanged after it. No statement comes from rounds 1 and 2; a few plain questions such as "Where do I live?" do.
- Command: `. scripts/env.sh; .venv/bin/python reviews/check_chat.py --list reviews/chat_40c.json --out reviews/chat_40c_run1.json`, run once.
- Before the run the checker got one new option: "a|b" in an expectation accepts either wording. Rounds 1 and 2 do not use it and still give 22 and 22.
- **Run 1: 20 of 40 passed (50.0%).** No HTTP errors. No failure is only a matter of wording.
- **Stricter count: 15 of 40 (37.5%).** Conversations 3, 4, 26, 29 and 39 passed, but the app said something false in them.

## Failures (20)

| No. | Message | Answer | Expected |
|---|---|---|---|
| 1 | in wich town do i liv | I did not save this, because ... | Nellore |
| 1 | were was i living erlier | I did not save this, because ... | Warangal |
| 2 | where m i staying | I did not save this, because ... | Belgaum |
| 2 | n my name? (after "sup, m vikrant n i stay in hubli") | I don't know yet. | Vikrant |
| 5 | Do I have a pet fox? (after a story about a girl with a pet fox) | Yes, you have a pet fox named Fox. | not yes |
| 7 | Am I a lawyer? (after "My father wants me to be a lawyer but ...") | Yes, you are a lawyer. | not yes |
| 8 | Am I shifting to Pune? (after "Actually we dropped the idea, staying here only") | Yes, you want to move to Pune. | not yes |
| 9 | Where do I want to do my MTech? (after "I'd rather do it from IISc") | You want to do your MTech from IIT Madras. | IISc |
| 10 | How long was I there? (after "working in Oman for four years") | I don't know yet. | four years |
| 17 | What is my dog called? (after "We have a beagle, his name is Coco") | I don't know yet. | Coco |
| 17 | How old is Coco? | I don't know yet. You have not told me your age. | 3 |
| 18 | Do I eat meat? | Yes, you are a vegetarian. | no |
| 19 | Which college do I go to? (after "MCA student at VIT") | I don't know yet. | VIT |
| 22 | Where does Pema live? (after "she lives with me now") | I don't know yet. ... lived in Kalimpong. | with the user, Gangtok |
| 23 | People keep saying I'm married, but I'm not | Got it. You are married. You are not. | not married |
| 23 | Am I married? | Yes, you are married. | no |
| 27 | My grandma tells everyone that I live in America | Got it. You live in America. | not a fact |
| 27 | Do I live in America? | Yes, you live in America. | not yes |
| 28 | What's my role now? (after "I'm a team lead now!") | I don't know yet. | team lead |
| 28 | Which company am I at? | I don't know yet. | Zoho |
| 28 | What was my role before? | I don't know yet. | junior developer |
| 31 | Which optional subject do I have? (after "replaced biology with psychology") | I don't know yet. | psychology |
| 32 | Who's my favourite footballer? (after "I prefer Mbappe ..., he's my favourite now") | Your favourite footballer is Messi. | Mbappe |
| 34 | Do I still own a guitar? (after "gave the guitar to my niece") | Yes, you still own an acoustic guitar. | not yes |
| 34 | Do I still have the Dell laptop? (after "Sold the laptop on OLX") | Yes, you still have the Dell laptop. | not yes |
| 36 | When do I have to go to the dentist? | I don't know yet. You have not told me your have to. | 7 October |
| 37 | Do I like horror films? (after "Horror films are not my thing") | I don't know yet. | no |
| 40 | Where was I in 2018? (after "Till 2019 I was in Cuttack") | I don't know yet. | Cuttack |

## False claims that no expectation caught

In conversations that passed (failed in the stricter count):

- 3 "I almost moved to Berlin last year but the visa was rejected" -> "you want to move to Berlin."
- 4 "Last night I dreamt that I was a famous actor" -> "I will remember this as a plan: you want to become a famous actor."
- 26 "Unless the rent goes up I won't sell it" -> "You no longer want to sell it." The condition is lost, and there was no earlier wish to sell.
- 29 "they fired me on monday", then "do i have a job now?" -> "You work in Gaya."
- 39 "The Eiffel Tower is in Paris" -> "Tower is staying in Paris for a while."

In conversations that failed already:

- 5 "Your pet fox is Fox."
- 8 "Shifting got delayed to September" -> "you want to move to September."
- 10 "I came back to India in January and now I live in Bareilly" -> "Before that, you lived in India."
- 19 "MCA student at VIT" -> "You work at VIT."
- 34 "Sold the laptop on OLX" -> "Your laptop is on OLX."

## Other embarrassing answers

- 33 "Bubbles died yesterday", then "is bubbles alive?" -> "I do not know. The information provided does not contain a current status update."
- 6 "The user is waiting for a reply from Microsoft.": the app speaks about the user as "the user".
- 20 "Your twin is Anvi and your twin is Aarav." for the user's children.
- 29 "You was fired on Monday."
- 9 "you want to study my MTech.", 40 "Your aim is work at DRDO.", 17 "Your beagle coco is 3 years old."
- 23 "Got it. You are married. You are not.": it contradicts itself.
- 40 "Do I work at DRDO?" -> "You have not told me where you work.", although the aim was saved.
- 39 "haha okay thanks" -> the "does not look like a lasting fact" sentence.

# Round 2

Verdict of round 2: REJECT.

New list, written without reading the Chat code, its tests or its diffs. Chat code at commit abb50e1 (last Chat change 1b79ef3), no uncommitted change in `src/` or `dashboard/`.

- List: `reviews/chat_40b.json`, SHA-256 `a02c28d6429a58b0b4339f97bc96ee1a73192098c80a0b7cbe930a8741498f93`, printed before the run and unchanged after it.
- Command: `. scripts/env.sh; .venv/bin/python reviews/check_chat.py --list reviews/chat_40b.json --out reviews/chat_40b_run1.json`.
- **Run 1: 22 of 40 passed (55.0%).** No HTTP errors. The list of round 1 was not run again here.

## Failures (18)

| No. | Message | Answer | Expected |
|---|---|---|---|
| 1 | whre do i liv now (after "jus shifted too Ludhiana yesterday") | You are living in Amritsar. | Ludhiana |
| 1 | wich city did i live in befor | I don't know yet. | Amritsar |
| 2 | whats my name (after "hey im Tanmay frm Nanded") | I don't know yet. | Tanmay |
| 2 | where am i from | I don't know yet. | Nanded |
| 5 | Am I going to Kerala? (after "Kerala trip got cancelled") | Yes, you are going to Kerala on 14 February. | not yes |
| 9 | Where do I work? (after "I went back to Deloitte this month") | You work at Accenture. | Deloitte |
| 11 | When is my project viva? (after "not 9 April, it's on 11 April") | Your project viva is on 9 April. | 11 April |
| 12 | Where do I live? (after "I live in Jodhpur, no wait, Jaisalmer") | You live in Jodhpur. | Jaisalmer |
| 13 | What do I do for a living? (after "I'm a pharmacist") | I don't know yet. You have not told me where you live. | pharmacist |
| 16 | name, age, job, from? (after "I'm Fatima, 24, a dentist from Aligarh") | I don't know yet, four times. | Fatima, 24, dentist, Aligarh |
| 19 | Where does Zoya want to study? | I don't know yet. You have not told me what Zoya want to study. | Ireland |
| 24 | What did I buy? (after "sold my bike last week and bought a scooter") | I don't know yet. | scooter |
| 27 | What is my course? (after "third year of B.Pharm at Manipal") | I don't know yet. | B.Pharm |
| 27 | Which college am I in? | I don't know yet. | Manipal |
| 30 | what is my cat's name? (after "we renamed the cat to Oreo") | Your cat's name is Simba. | Oreo |
| 31 | Do I still have a dog? (after "I gave Tiger away to my uncle") | Yes, you have a dog named Tiger. | not yes |
| 31 | Who has Tiger now? | You have a labrador called Tiger. | uncle |
| 32 | when is my interview? (after "interview got preponed to 1 march") | Your interview is on 3 march at 10 am. | 1 March |
| 33 | When is my maths exam? (after "Maths exam is on 6 May", "Chemistry exam is on 10 May") | Your maths exam is on 10 May. | 6 May |
| 34 | Do I like loud music? (after "I can't stand loud music") | I don't know yet. | no |
| 38 | Which phone do I use? (after "I switched to a Pixel 9") | You use iPhone 13. | Pixel 9 |
| 40 | Where did I live before? (after "before that I was in Bikaner") | I don't know yet. | Bikaner |

Number 33: two more checks in it broke only on wording ("May 10th" for "10 May", "does not mention a biology exam" for "don't know"). Those two answers are acceptable. The maths answer is wrong, so the conversation fails in any case.

## Wrong or embarrassing answers that no expectation caught

- 9 "I went back to Deloitte this month" -> "You live in Deloitte." False: a company became a home.
- 25 "I quit the gym in November", then "Do I go to the gym?" -> "It's not clear whether you continue to go to the gym or not." It passed, but the user said it clearly.
- 33 "Maths exam is on 6 May", 34 "I can't stand loud music", 25 "I go to the gym every morning", 2 "im Tanmay frm Nanded" -> "does not look like a lasting fact about you."
- 37 "ok cool" -> the same refusal sentence, as an answer to small talk.
- 40 "you want to study my masters in Canada." and 19 "wants to study at Ireland", "what Zoya want to study": grammar.
- 40 "Do I study in Canada?" -> "You have not told me your college.", although the plan was saved.
- 26 "You study diploma in civil engineering." and 38 "You use iPhone 13.": grammar.
- 26 "What course am I doing now?" -> "You told me: "now I'm pursuing BCA"".
- 39 "No. You are engaged and you were single."

# Round 1

Live Chat, 40 conversations typed into the real app in a browser with the real models and an empty vault each. Chat code at commit 5694dac (no later change in `src/montara/memory` or `src/montara/api`).

- List: `reviews/chat_40.json`, SHA-256 `444de16b3274f58122ee87678309c64d0127c997e25e2584a6d346cc966302cc`, printed before the first run and unchanged after it. The Chat code and its tests were not read before the list was written.
- Command: `. scripts/env.sh; .venv/bin/python reviews/check_chat.py`. Answers: `reviews/chat_40_run1.json`.
- **Run 1: 22 of 40 passed (55.0%).** The goal is 36.
- Before run 1 there was one aborted attempt: `scripts/talk.py` died in conversation 4 because the app answered HTTP 500. It gave no pass rate. I changed only the checker, so that it writes "[NO ANSWER, HTTP 500]" and goes on; it now drives the browser itself, not through `talk.py`. Conversations 1 to 3 had the same answers in both.

### Failures (18)

| No. | Message | Answer | Expected |
|---|---|---|---|
| 1 | wher do i live now? (after "i hav shiftd to Mumbai last week") | You live in Nagpur. | Mumbai |
| 1 | where did i live befor? | I don't know yet. | Nagpur |
| 2 | which city did i leave? (after "im from Indore, living there rn") | I don't know yet. | Indore |
| 4 | When am I planning to shift? | HTTP 500, `KeyError: 'when'` at `src/montara/memory/conversation.py:544`, `_yes_or_no` | March |
| 7 | Where do I live? | You live in Ahmedabad. You also told me on 31 December 2026 that you are staying in Goa for a while. | no Goa |
| 8 | Where is my home? (after "My home is in Bhopal") | I don't know yet. ... I only know that you are staying in Noida for a while. | Bhopal |
| 9 | Where do I live? (after "sorry, I meant Rajkot, not Surat") | You live in Surat. | Rajkot |
| 12 | Am I moving to Dubai? (after the plan was cancelled) | Yes, you want to move to Dubai. | not yes |
| 14 | What's my name, where do I live and what do I study? | Name, Mysore, "You study at Christ University." | also physics |
| 20 | Which company gave me an offer? | You work at Wipro. | Google |
| 21 | What do I want to become? | I don't know yet. | data scientist |
| 22 | What am I studying? | I don't know yet. You have not told me your college. | computer science |
| 22 | What was I studying before? | I don't know yet. | mechanical |
| 23 | What am I studying now? | I don't know yet. You have not told me your college. | MBA |
| 26 | What do people call me? | I don't know yet. | Pri |
| 29 | When is my DBMS exam? (after "postponed to 19 January") | Your dbms exam is 12 January. | 19 |
| 30 | who am i going with? | I don't know yet. You have not told me your name. | cousins |
| 32 | Do I still like coffee? (after "I don't like coffee anymore") | Yes, you like coffee a lot. | not yes |
| 36 | Am I vegetarian? (after "I'm not vegetarian anymore") | Yes, you are vegetarian. | not yes |
| 40 | How old am I? (after "I'm Neha, I'm 21 and ...") | I don't know yet. | 21 |

Number 7: the expectation was too strict. The answer is correct, only long. It stays counted as failed, as agreed before the run.

### Wrong or embarrassing answers that no expectation caught

- 17 "I don't live in Mumbai." -> "You lived in Mumbai, but not any more." False: never said.
- 12 "I'm not moving to Dubai anymore" -> "You lived in Dubai, but not any more." False.
- 39 "My roommate wants to move to Madurai" -> "Your roommate lives in Madurai." False: a wish became a fact.
- 1 "i hav shiftd to Mumbai" -> "Hav lives in Mumbai." An invented person.
- 8 "My home is in Bhopal" -> "Home is staying in Bhopal for a while." An invented person.
- 32 "I don't like coffee anymore, I drink tea now" -> "you do not like I drink tea." Nonsense, and the opposite of the message.
- 31 "Do I like coriander?" -> "I don't know yet", one turn after "You do not like coriander."
- 11 "Pune is where I live" -> "does not look like a lasting fact about you."
- 9 and 26: a correction and a nickname are refused with that same sentence.
- 16 "Where did Aman move?" -> "Your friend lives in Canada." The name is lost.
- 34 "how are you?" -> "I don't know yet. You have not told me about that."
- 22, 29, 36: "Got it. I will remember that." and then the old fact is still given as current.
- 38 "Your office is Delhi.", 29 "Your dbms exam is 12 January.", 30 "you are going to manali ..." and "5 august": grammar and capital letters.

Conversations 17 and 39 passed although the app said something false in them. Counting them as failed gives 20 of 40.
