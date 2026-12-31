VERDICT: REJECT

Live Chat, 40 conversations typed into the real app in a browser with the real models and an empty vault each. Chat code at commit 5694dac (no later change in `src/montara/memory` or `src/montara/api`).

- List: `reviews/chat_40.json`, SHA-256 `444de16b3274f58122ee87678309c64d0127c997e25e2584a6d346cc966302cc`, printed before the first run and unchanged after it. The Chat code and its tests were not read before the list was written.
- Command: `. scripts/env.sh; .venv/bin/python reviews/check_chat.py`. Answers: `reviews/chat_40_run1.json`.
- **Run 1: 22 of 40 passed (55.0%).** The goal is 36.
- Before run 1 there was one aborted attempt: `scripts/talk.py` died in conversation 4 because the app answered HTTP 500. It gave no pass rate. I changed only the checker, so that it writes "[NO ANSWER, HTTP 500]" and goes on; it now drives the browser itself, not through `talk.py`. Conversations 1 to 3 had the same answers in both.

## Failures (18)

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

## Wrong or embarrassing answers that no expectation caught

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
