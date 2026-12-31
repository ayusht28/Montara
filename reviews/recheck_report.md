VERDICT: PASS WITH GAPS

# Re-check of the 11 findings (Kartik, 2026-12-31)

Checked: HEAD `e251b48`, documents as built in `f5721b7`. The verdict covers the documents and the demo without relation results. The problems of the timeline evaluation (last part) do not affect it.

No high or medium problem is left in the documents. The model results are unchanged since `e82d80b` (no difference in `results/final` and `results/validation/distill`). What is left is three low items, A to C.

## Findings 1 to 11

| No. | State | Evidence |
|---|---|---|
| 1 | Fixed | "pilot" is gone from the report, slides and paper. G8 names 6,000, 1,200 and 1,200 pairs. But see A |
| 2 | Fixed in all submitted documents | `logs/distill.log`: teacher start 10:13:08, teacher check 10:21:59. Git: settings `bf20690` 10:18:31. `logs/long_jobs.log`: students from 10:22:39. The values in the `distill` block are the same in HEAD; only the comment changed. One leftover in `DECISIONS.md`, see B |
| 3 | Fixed | 234 tests passed in `tests/evaluation`, `scripts`, `docs`, `integration` and the two distillation files; ruff clean |
| 4 | Fixed for the app | Swap attack below |
| 5 | Acceptable as gap G11 | See below |
| 6 | Fixed | Two separate models are described; the wrong "We say so in the report" is gone |
| 7 | Partly fixed | The copy in `results/` is equal to the original and holds no texts. The report uses it. The data card does not, see C |
| 8 | Fixed in both training files | `git_state()` is read at the start of training and test. The mistake is back in `timelines.py`, see T5 |
| 9 | Fixed | Warning is in `docs/DEMO_SCRIPT.md`, step 2 at 2:30 |
| 10 | Fixed | "The intervals do not cover the choice of the two conversations" |
| 11 | Named as a limit | Report, limitations: "One almost equal message" |

**Finding 4, swap attack** on a copy of the project. The relation models were untrained 4-class students, because no trained ones exist yet.

```
load_kabir, original                    loaded
load_kabir, folder of Kabir-Base seed 2 RuntimeError: this is not the model that was frozen and evaluated
load_kabir, changed limit in gate.json  RuntimeError: this is not the model that was frozen and evaluated
load_relation, original                 loaded
load_relation, folder of Kabir-Base     RuntimeError: this is not the model that was frozen and evaluated
```

**Finding 5, G11.** Naming it is enough. The numbers are correct, the current value was never wrong, and the real app has no relation decision yet, so the case cannot happen there today. The chat always uses the present time. One detail: `POST /api/messages` accepts a date, so "In the app messages arrive in order" is true for the chat, not for every API call. Better: "In the chat".

`verify_all.py --only 2 3 4 5`: all four pass (473 numbers match). I did not run the reference check.

## Left over (low)
- **A. "No relation model has been trained" is no longer true.** The relation teacher finished at 10:52, and `results/validation/relation/teacher_seed0.json` is in git (validation macro-F1 0.972). `08_results.md:67` says "No relation model has been trained". Similar words are in `00_abstract.md:13`, `10_limitations.md:7`, `12_conclusion.md:9`, `MODEL_CARD.md:67`, `DEMO_SCRIPT.md:70,111` and `slides_pptx.py:227,348,381,389,410`. `GAPS.md`, `VIVA_GUIDE.md` and `05_methodology.md:151` are correct. *Fix:* "no finished and tested relation model" everywhere.
- **B. `DECISIONS.md:70`** still says that the teacher limit of 0.03 was "Written in configs/base.yaml before the first run". It was committed at 10:18:31, after the baseline (10:12:56) and the start of the teacher, but before the teacher check. *Fix:* say that.
- **C. The 13 relation numbers of `docs/DATA_CARD.md`** still have the source `data/processed/relation_checks.json` in `docs/generated/numbers.json`. Git ignores that file, so check 5 fails on a fresh copy. *Fix:* build the cards again from the new file, correct `docs/report/not_measured.json`, and remove the old path from `SOURCES` in `verify_all.py`.

## New checks in `scripts/verify_all.py`
They do not matter for today's version (no relation or timeline result exists), but must be stronger before those results are used. I gave them made-up results in a copy:

| Attack | Result |
|---|---|
| Changed macro-F1 | found |
| Limit 0.5 in the result, 0.9 in the frozen `gate.json` | **accepted** |
| Hidden set left out, or no split at all ("recomputed on 0 pairs") | **accepted** |
| Changed `replaces_recall`; invented mean over seeds | **accepted** |
| Timelines: invented numbers, other floor than tuned, "9999 timelines", no commit | **accepted** |

- **V1.** `check_relation_results`: require `test` and `hidden`; check the `gate.json` hashes against `frozen["gates"]` and take the limit from there; recompute recall, F1 per class and the means.
- **V2.** `check_timeline_results`: it recomputes nothing. Save the outcome of every question and message per timeline and system, and recompute the summary, means and intervals from it. Also check the commit, the floors and high limits against the tuned file, and the number of timelines.

## Timeline evaluation, before the first real run
I played the first 8 validation timelines with the rule systems and untuned limits. It works, at 0.1 to 0.3 seconds per timeline. Nothing was saved. Of the test timelines I counted only labels and copies. No equal texts, no equal times, no text shared with the background (validation).

**Fix before `tune` or `test`:**
- **T1. Medium. The main comparison favours Kabir.** `app_minus_kabir_base` uses the seed at which *Kabir* was best on validation, and the Kabir-Base of the same seed. *Fix:* average each timeline over all seeds of both students, then compare. Keep the app seed only for the comparison with the rules.
- **T2. Medium. The swap attack still works here.** `system()` creates `RelationModel` without `check_frozen`; a swapped folder was scored as Kabir. *Fix:* call `check_frozen`, in `tune` and `test`.
- **T3. Medium. `true_relation` does not give the right answer.** It says SAME for all 60 ADDS_DETAIL events of each split, so the detail text is merged away. It is then not "the best this engine can do", and a model that correctly says ADDS_DETAIL is played differently. *Fix:* use the label of the event.
- **T4. Medium. No raw outcomes are saved**, so nothing can be checked later (V2).
- **T5. Medium. A run on uncommitted code cannot be repaired.** `final_test` reads `git_state()` at the end and does not refuse uncommitted code. The test runs only once, and `verify_all` rejects such a result. *Fix:* read it first, and stop before the test if the code is not committed.
- **T6. Low. "Still true" is wrong in the view with the keep decision.** `last` is built only from the messages that were kept. If the change itself was dropped, the old value counts as true: 10 of 331 on validation. *Fix:* build `last` from all events.
- **T7. Low. Two different averages.** `summary` counts every question once, `interval` counts every timeline once. On the 8 timelines the gain in past questions was 0.100 in one and 0.083 in the other. *Fix:* draw timelines, but average over questions.

**Say in the report, or change:**
- **T8.** `true_facts_lost` also counts jokes, plans, temporary and past statements (160 of 600 events). Call it "messages wrongly lost", or count only real facts.
- **T9.** `other_messages_lost` also counts a correct merge or replacement inside the LoCoMo messages. `always_add` and `true_relation` get 0 by design.
- **T10.** Limits are chosen only for right answers, not for lost messages. In my untuned trial the two rules lost 74% and 53% of the other messages and still answered better than `always_add`. Always show both measures together.
- **T11.** `threshold` tries 15 settings, the others at most 5. This helps the rule, not our model.
- **T12.** The search uses a keep score of 1 for every message, so "as in the app" is not exact.
- **T13.** 40 timelines use only 2 background conversations and few topics. The intervals are rough.
- **T14.** The ready-made NLI model and the ablations of `CONTRACTS.md` A6 and A7 are missing. Add them, or record the decision.

The rest is fair: same messages, search, engine and order for all systems; the past questions have no temporary change in the asked month; validation and test timelines are separate.
