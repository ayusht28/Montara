VERDICT: REJECT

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
