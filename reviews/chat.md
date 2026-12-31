VERDICT: REJECT

Round 2 decides: 22 of 40 unseen conversations passed, the goal is 36.

# Round 2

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
