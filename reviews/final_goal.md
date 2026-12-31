VERDICT: PASS WITH GAPS

HEAD 54d040a. The one reason for the last REJECT is repaired. The other parts were not checked again.

## Recheck of quotes after a change

Typed into the real app:

| | Count |
|---|---|
| The 6 failing answers of the last review | 6 of 6 now have the warning and show the newer message |
| 4 new changes (cycle place, thesis guide, yoga, returned tripod) | 4 of 4 show or use the newer message; no outdated fact alone |
| 3 conversations without a change | 0 needless warnings |

- One of the 4 has no warning by design: You told me: "Mr Bose checks my thesis" and "Bose sir retired, Ms Lobo took over". Both messages are there, so it does not mislead.
- The other: "Do I wake up at 5 for yoga?" -> "No. You used to wake up at 5 for yoga." Right.
- This is a small probe with my own wording, not a rate. The answer still leaves the conclusion to the user.
- Small faults in confirmations: "Your notes is stored.", "Your lunch is ordered."

## The other points

- **G12 and `10_limitations.md`:** the sentence about newer messages is true now, and the strict count 14 is there. The figure "11 of 15 new changes" was measured by the team on its own examples, and I found no stored result file for it in the repository. The project rule wants every number to come from `results/`: store the examples and the result, or remove the number.
- **The new test** fails on the old code (no warning, no newer message), so it protects the repair. It could be stronger: the step with Gopi only checks the name, and no step checks that the old message is still quoted, although the test name says "both".
- **verify_all.py:** the coordinator's run ended at 17:46:59, after the commit (17:45:00): 11 of 11 passed, 970 tests. I did not repeat it.

## Gaps

1. The Chat target was missed in all four rounds: 22, 22, 20 and 18 of 40; the goal was 36. Stricter counts of rounds 3 and 4: 15 and 14. The change to quotes has not been measured with a new list.
2. Wrong answers that sound certain are rarer, but not proven gone.
3. Version 2 of the keep model is not finished. Version 1 stays.
4. The relation model and the whole memory were tested only on generated data, with templates written with Claude's help. Disclosed; the model is not used in the app.
5. No LongMemEval result.

# Third verdict (history): REJECT, HEAD 0f8be15

HEAD 0f8be15. One reason: quotes are given without the warning, also when the fact in them is out of date. The Chat now breaks the user's most important rule more often than the version of round 4. With that repaired I expect PASS WITH GAPS again.

## What must be repaired

Eight short conversations of my own in the real app, 14 questions, 11 answered with a quote, none of them with a warning:

| Kind of quote | Count | Example |
|---|---|---|
| Right and current | 3 | passport, plants; spare keys (old and new message together) |
| **Only the old fact, after a change or correction** | **6** | see below |
| Somebody else's fact, for a question about the user | 2 | "Am I scared of dogs?" -> You told me: "My cousin Ila is scared of dogs" |

| Said after the first fact | Asked | Answer |
|---|---|---|
| the teacher moved me next to Gopal | Who do I sit next to? | You told me: "I sit next to Farah in class" |
| no more guitar lessons since May | Do I take guitar lessons? | You told me: "I take guitar lessons from Mr Paul" |
| (same) | Who gives me guitar lessons? | You told me: "I take guitar lessons from Mr Paul" |
| no it was Akash, not Nikhil | Who lent me 500 rupees? | You told me: "Nikhil lent me 500 rupees" |
| Annapurna mess shut down, now we get lunch from Sagar tiffins | Where do we order lunch from? | You told me: "We order lunch from Annapurna mess" |
| had to leave the shelter work because of exams | Do I volunteer anywhere? | You told me: "I volunteer at the animal shelter" |

- 5 of the 6 conversations with a change end in an outdated quote. This is a probe, not a rate.
- The words are the user's own, so nothing is invented. But as the answer to "Who lent me 500 rupees?" the quote gives the wrong person, although the user had corrected it.
- Cause: `Conversation.reply` skips both `unsure` and `_doubted` when the text starts with "You told me". Before 7216aff every answer that the rule did not find had the warning.
- Repair: keep quotes without a warning only if `_doubted` finds nothing newer; otherwise warn, or show the newer message too, as in the spare keys answer. Add a test with a quote after a change.
- The two quotes about other people are clear enough to a reader, but they do not answer the question.

## The other points

- **Round 4 in the documents: done.** README, G12, `08_results.md`, `10_limitations.md` and `report.docx` give 22, 22, 20 and 18. "About half" in the abstract, viva guide and slide notes is right (82 of 160).
- **One sentence is now wrong**, in `GAPS.md:15` and `docs/report/10_limitations.md:11`: "It also says this when something newer about the same thing was not understood." Not for quotes. "In the fourth none" was measured before this change; the text says that no new list has measured it, which is right.
- G12 gives the strict count of round 3 (15) but not of round 4 (14). Add it.
- **The two changed tests are fair.** `test_api_failures.py` still makes the language model fail and checks that nothing private leaks. `test_conversation.py` still checks the warning on a written answer and adds a check for the quote. No test covers a quote after a change.
- **verify_all.py:** the coordinator's run ended at 17:40:20, after the last commit (17:38:19): 11 of 11 passed, 969 tests. I did not repeat it.

# Second verdict (history): PASS WITH GAPS, HEAD a2b32bc and bb4fc05

Recheck of HEAD a2b32bc. Only the rejected points were checked again; the rest is in the first verdict below.

**After round 4 of the Chat (commit bb4fc05): the verdict stays PASS WITH GAPS.** The Chat alone is rejected, but the project does not claim that it works well. Condition: gap G12 and the documents must also name round 4 (18 of 40). "Passed 22, 22 and 20" is now incomplete.

## Recheck

- **Sentences:** all listed ones are corrected in the sources and in the rebuilt `report.docx`, `paper.tex` and `slides.pptx`. The slides now say that AI helped with the relation pairs.
- **One small error is left**, in `docs/report/11_ethics.md:38`: "The relation models are **therefore** not used in the application." The real reason is that Kabir failed the review on short chat messages, not where the templates came from. Remove "therefore" or give the real reason.
- **verify_all.py:** I ran it myself on HEAD: exit code 0, 11 of 11 passed, 968 tests.

**"I'm not sure, please confirm" is better, but not reliable.** I tried 8 changes of my own in the real app. After 5 the later answer carried the warning; after 3 the outdated fact was stated with certainty:

| Said | Then asked | Answer without a warning |
|---|---|---|
| history bores me these days, it's all about geography now | What is my favourite subject? | Your favourite subject is history. |
| packed my bags, Mumbai is my new address | Where do I live? | You live in Nagpur. |
| got sacked yesterday | What is my job? | You are a waiter. |

- With the warning: a stolen scooter, leaving a band, a moved flight, a break-up, an allergy that is gone. Only the flight and the break-up answers also gave the new state. The other three still said "Yes" to the old fact.
- False alarm: "I live in Kochi", then "My cousin got a new bike" and "It was a long day at college" -> the right answer "You live in Kochi" with the warning.
- "I have a scooter" -> "Your scooter is a scooter."
- Eight changes are a probe, not a rate. The limit is described correctly in G12.

## Gaps

1. The Chat target was missed in all four rounds: 22, 22, 20 and 18 of 40; the goal was 36. The stricter counts of rounds 3 and 4 are 15 and 14. Round 4 ran on commit bb4fc05 (`reviews/chat.md`).
2. Wrong answers that sound certain are much rarer: 11 of 89 questions in round 3, 0 of 76 in round 4, on different lists. It is not proven that they are gone (table above). The price is that 30 of 45 right answers in round 4 carry a needless warning.
3. Version 2 of the keep model is not finished. Version 1 stays.
4. The relation model and the whole memory were tested only on generated data. The training templates were written with Claude's help, against the project rule. This is disclosed, and the model is not used in the app.
5. No LongMemEval result.

# First verdict (history): REJECT, HEAD 9b0d679

HEAD 9b0d679. The numbers, the checks and the choice to keep the rule are sound. The reason is the text: two documents say that Claude gave no training data to the models, which is not true for the relation models, and three places describe the app wrongly. These are text fixes. When they are made and `verify_all.py` passes again, I expect PASS WITH GAPS, with the gaps below.

## Must be fixed

| File and line | Sentence | Problem |
|---|---|---|
| `docs/paper/main.tex:109` (also `docs/paper.tex`) | Claude Code "gave no labels and no training data to the models in this paper" | False. Line 97 of the same paper reports the relation model, whose training pairs come from templates written with Claude's help. True only for the keep models |
| `docs/report/11_ethics.md:38` | "Claude gave no labels and no training data to the teacher, Kabir or Kabir-Base" | False for the relation versions of these models; `08_results.md:64` says the opposite |
| `docs/paper/main.tex:97` | "The real application therefore stores each kept message as its own memory. Only a marked demo mode ... shows replacing and merging." | Outdated. The app closes the old fact with the rule (Surat -> Pune, below) |
| `docs/report/01_introduction.md:42`, `README.md:24` | Repeated or outdated facts "therefore stay side by side for now"; replacing "can be seen only in a demo mode" | Outdated, same reason |
| `docs/report/06_system_design.md:29` | Merging, linking and replacing "can be seen only in demo mode" | Contradicts its own first sentence |
| `docs/report/08_results.md:81` | "The rule never does." | Wrong: the rule closed 1 of 7168 unrelated messages |
| `docs/VIVA_GUIDE.md:286` | The rule "never closed an unrelated message in the test" | Wrong, same number |

The built `docs/report.docx` holds the wrong sentences of 06 and 08 too, so it must be built again.

## 1. Timeline results: confirmed

Own code on `results/final/predictions/timelines.json`: every share matches `timelines.json` exactly. Every fact stored, 40 timelines, mean +- sample standard deviation over 3 seeds:

| Method | Current right | Past right | Outdated first | Other messages lost |
|---|---|---|---|---|
| Store everything | 0.338 | 0.773 | 0.538 | 0.000 |
| Newest wins | 0.488 | 0.807 | 0.313 | 0.422 |
| Rule | 0.338 | 0.765 | 0.513 | 0.0001 |
| Teacher (one seed) | 0.500 | 0.798 | 0.263 | 0.419 |
| Kabir | 0.483 +- 0.014 | 0.770 +- 0.010 | 0.296 +- 0.019 | 0.184 +- 0.046 |
| Kabir-Base | 0.492 +- 0.019 | 0.768 +- 0.013 | 0.288 +- 0.022 | 0.189 +- 0.039 |
| Kabir seed 0, no versions | 0.475 | 0.118 | 0.313 | 0.212 |

- Limits were chosen on validation (87b1d18), the test ran on clean commit 8b5878b, and the result was committed in a44de45. Both stored hashes match. The code refuses a second run; I found no sign of one.
- Kabir seed 0 against newest wins, outdated first: difference 0.000, 95% interval -0.087 to 0.088. "Not better" is right.
- The rule gives the right current value as often as storing everything (0.338). On these generated texts it changes almost nothing.

## 2. Disclosures

Stated in the report, README, viva guide, GAPS and dashboard: generated relation pairs, no gain from distillation, not better than newest wins, the app uses the rule. The slides say that we generated the data, but not that the templates were written with AI help. The Chat result 22, 22 and 20 is in the report and README; slides and paper say "about half", which is fair.

## 3. "I'm not sure, please confirm"

Honest, and it hides nothing: the answer stays visible, "I don't know yet" is untouched, and no pass rate was changed because of it. But it marks who wrote the answer, not whether it is right. In a short try in the real app:

- "My interview is on 8 June", "the interview got shifted by a week" -> "Your interview is on 8 June.", without the warning. The change itself was refused as "not a lasting fact".
- "I use a OnePlus phone", "traded it in for a Samsung" -> "You use OnePlus phone.", without the warning.
- "I play the flute at school", "Do I play the flute?" -> the right answer, with the warning.

So the user's rule that a wrong answer must never sound certain is not met. GAPS G12 says "A few wrong answers can still sound certain"; both changed facts that I asked about without a pattern did, so "a few" is too weak.

The user's own example works in the real app: Surat, Pune, then Washington DC as a plan -> lives in Pune, lived in Surat before, wants to move to Washington DC.

## 4. Checks and submission

- `submission/` is not in git. All its checksums are correct and no file is newer than 31 December 11:25.
- `scripts/verify_all.py` and tests since 3073b54: nothing weakened or removed. The API check is stricter. `test_usage.py` changed only because the user moved the stop to 100%.
- 276 tests in the four related groups pass. I did not repeat the full `verify_all.py`; its pass on HEAD is reported by the coordinator.

## Gaps that stay after the fixes

1. The Chat target was missed: 22, 22 and 20 of 40; the goal was 36. The strict count of round 3 is 15. No new list was run after the last changes.
2. Version 2 of the keep model is not finished. Version 1 stays.
3. Outdated facts can be stated with certainty when a change is not understood.
4. The relation model and the whole memory were tested only on generated data. Its training templates were written with Claude's help, although the project rule says not to use Claude's outputs as training data. This must stay disclosed.
5. No LongMemEval result.
