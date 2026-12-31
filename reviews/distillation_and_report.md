VERDICT: PASS WITH GAPS

# Review: distillation, report and engine (Kartik, 2026-12-31)

Reviewed: report, slides and paper as built at `e82d80b`; code up to `b12f22a`. The numbers come from my own scripts, which use neither `distill.quality`, `distill_analysis.compare` nor `KeepModel`, except where stated.

**The distillation result stands. The report at `e82d80b` is not ready to hand in:** fix findings 1 and 2 first, then rebuild `submission/`. Nothing I found changes a model result.

## Findings

### Must be fixed before the report is submitted
1. **High. The report contradicts itself about the relation data.** `docs/report/05_methodology.md:137-147`: the table named "Pilot data" shows 6000, 1200 and 1200 pairs, and the text below says "This pilot is too small to train and test a model properly". Also "Small pilot set" (`01_introduction.md:38`), "Only small pilot data exists" (`10_limitations.md:7`), "Build the full set of pairs" in future work, `README.md:19`, `docs/VIVA_GUIDE.md:21,322`, and `docs/DATA_CARD.md:3,33` ("Very small, with few topics"). `GAPS.md` G8 still says 256, 80 and 80 pairs. Cause: the table was filled from the new full data, the sentences were not changed. *Fix:* say that the full set is built and that no model result exists yet (or give the result when it is final). Correct G8.
2. **Medium. "The settings were written into the settings file before the first training run" cannot be shown** (`05_methodology.md:14`; the same claim in `11_ethics.md:30`, `docs/MODEL_CARD.md:23`, `docs/VIVA_GUIDE.md:217`, slide 5, paper "Fair Comparison", `DECISIONS.md`). The teacher started at 10:13:08. The `distill` block was first committed at 10:18:31, after two epochs had been scored on validation (10:15:07, 10:17:16). In its favour: the block never changed after that commit, and it was committed before the teacher check (10:21:59), before any student and before the test. *Fix:* say exactly this, as the report already does for its reading rule.

### Should be fixed
3. **Medium. One test fails at `b12f22a`:** `tests/scripts/test_verify_results.py::test_true_results_pass`. The new `check_relation_results` in `scripts/verify_all.py:228` reads `GAPS.md`, which the test folder does not have. *Fix:* add the file to the fixture.
4. **Medium. The app does not check that it loads the evaluated file.** `KeepModel` compares the weights only with `gate.json` in the same folder. I put the folder of Kabir-Base seed 2 in the place of Kabir seed 2 in a copy: `load_kabir()` loaded it without an error and called it "Kabir (distilled)". A retrained model would pass too. `docs/VIVA_GUIDE.md` Q30 and `07_implementation.md:49` promise more. Today's file is the right one (see below). *Fix:* in `load_kabir`, compare weights and gate with the hashes in `frozen.json`. `load_relation` in `models/distill_relation.py` reads only the seed from its frozen file and has the same gap.
5. **Medium. A past date can return two values when a value comes back and messages arrive in the wrong order.** Example: C on day 0, C on day 30, then the late messages B (day 20) and A (day 10). A question for day 15 returns A and C, because SAME merged both C messages into one period (`memory/engine.py`, `_merge`, `_place`). In 300 random histories: 20 of 685 past questions wrong when a value repeats, 0 of 392 when all values differ. The current value was right in all 300. *Fix:* split the merged memory, or name this limit in the report.
6. **Low. `docs/DIFFERENCE_FROM_MEMWEIGHT.md` is out of date.** Line 8 says "one small distilled model" keeps a memory correct; line 18 says "one head of the model". Kabir is a one-output model for the keep decision only, and the relation model is separate and unfinished. The page also says "We say so in the report", but the report does not mention MemWeight.
7. **Low. Two tables do not come from `results/`.** The relation tables of the report are read from `data/processed/relation_checks.json`, which git ignores. PROJECT.md asks for `results/`. *Fix:* save a copy without texts in `results/`.
8. **Low. The recorded commit is the one at the end of a run.** `teacher_seed0.json` names `f8e15d4` (10:21:13), but the run started at 10:13:08. `git_state()` should be read at the start.
9. **Low. The demo can look wrong at 2:30.** After "I have moved to Mumbai." the language model answered "the information provided in the memories is outdated. I do not know where you live now", because the search runs before the new message is stored. *Fix:* warn about this in `docs/DEMO_SCRIPT.md` and point only to the decision.
10. **Low. Paper, section "Test":** "They do not cover the choice of the two conversations" now follows the sentence about the reading rules. It should say "The intervals".
11. **Low. The removal of repeated texts is not complete.** It ignores case and spaces but not punctuation: one text ("later take care") is in train and validation. One more pair has a trigram overlap of 0.67. Nothing of this kind touches the test, so no result is affected.

## Part 1: distillation

| Check | Result |
|---|---|
| Precision, recall, F1, PR-AUC of the 7 neural runs, from the saved scores | equal, largest difference 2.2e-16 |
| Agreement, kappa, rank correlation, means, standard deviations | equal |
| Kabir minus Kabir-Base, PR-AUC, 3000 draws with another seed | 0.0110, interval 0.0025 to 0.0193 (saved: 0.0026 to 0.0192) |
| The same for F1 | 0.0073, interval -0.0051 to 0.0199 |
| Teacher minus Kabir, PR-AUC | 0.0108, interval -0.0175 to 0.0363 |
| Gain per seed, PR-AUC | +0.0187, +0.0150, -0.0008 |
| Gain per test conversation, PR-AUC | conv-49 +0.0080, conv-50 +0.0093 |
| Own forward pass (safetensors and transformers), Kabir seed 2 | all 1077 messages, largest difference 6.5e-07, no decision differs |
| The same for Kabir seed 0 (200), Kabir-Base seed 2 (300), teacher (200) | largest difference 3.7e-07, no decision differs |
| Real API, smoke off, own database | weights `1f7a639d39d0...` and limit 0.2193 equal the evaluated ones; 60 messages, largest difference 5.8e-08 |
| Soft scores | 3433 finite, 3432 different, ids in the order of the training file, tied to the unchanged teacher file |
| Kabir against Kabir-Base | plans differ only in name, temperature, alpha and teacher; same score before training for each seed |
| alpha = 0 with the real MiniLM and real soft scores (256 messages, 2 epochs, CPU) | same weights as labels only; alpha 0.5 differs; teacher file unchanged |
| Distillation loss in the real runs, first to last epoch | 0.699 to 0.086, 0.680 to 0.087, 0.662 to 0.091 |
| Labels from the raw LoCoMo file, with my own parser | 0 wrong labels and 0 wrong texts in 5880 messages |
| Splits | no shared conversation; no text shared with the test |
| Choices on validation only | yes: epoch, calibration, limit, seed of the app |
| Test ran once | one freeze (10:29:18) and one test (10:30:26) in the log; `frozen.json` was committed before the test and is unchanged; the result has one commit. A deleted run could not be seen this way |

**Reading.** The gain is small and not proven. On validation there is none (0.625/0.625, 0.597/0.597, 0.637/0.640). The documents say both.

Outside smoke mode I found no path to demo scores for the keep decision: a missing or damaged model gives an error. The optional safety check uses a phrase rule and is off by default.

## Part 2: documents
- Read: report (all chapters), slides with notes, paper, viva guide, demo script, READ_ME_FIRST, README, model card, data card, related work, safety page. Except for the findings above, the claims agree with the result files and the code.
- G1 to G10 are all in the limitations. Not finished parts are named as such. No leftover of the security focus beyond the optional part. The language is simple and the level fits a B.Tech report. No chapter is missing; the college's own certificate and cover pages are left to the student.
- References: all 22 were checked with the arXiv API. Titles, years, order and initials of the named authors agree. The descriptions of the 11 newer memory papers agree with their abstracts.
- Demo script: followed in the browser (Chromium) in both modes with empty databases. All named buttons, labels and warnings exist, apart from finding 9. The Word and PowerPoint files were checked as text and pictures, not as laid-out pages, because no office program is installed.
- The paper is not compiled (G4).

## Part 3: engine
- **N6 is fixed.** A hidden table `sqlite_stat8` and trigger `sqlite_stat9` are both reported, `ok=False`.
- Wrong order of dates: finding 5. The log check was good in all 300 histories.
- Undo: merge, unmerge, reopen, archive, restore and delete work; a second reopen or restore is refused; the check of the log is good afterwards.
- Crash: 12 times `kill -9` during writes, 12 times a good log afterwards.
- Tampering: a change in each of 12 columns of a memory was found.

## Part 4: MemWeight
Compared only, nothing run. Data: no shared run of 14 words. Documents: 2 shared runs of 12 words, both inside one marked quotation. Code: apart from comment lines of dashes, only short standard parts are shared (imports, argparse, `mkdir`, the route `/api/forget` with different content). **No sign of copying.**

## Part 5: hidden relation test
`data/heldout/relations.jsonl`, SHA-256 `0ec36e16884287f3...`, built by `src/smritikavach/heldout/relations.py`. Two builds are identical.

| | |
|---|---|
| Pairs | 400: 100 for each label, 40 for each of the 10 topics |
| Different old memories, new messages, template pairs | 100, 397, 380 |
| Hard cases | 157 (39%): other person 102, past 15, temporary 12, two true 12, joke 10, plan 6 |
| Shared topics, values or people with train, val, test | none |
| Highest trigram overlap with them | 0.22; no equal text |
| Word model fitted on train, macro-F1 | new message only 0.408, old only 0.100, both 0.462 |

I read all 400 pairs. After that I corrected 5 templates and added neutral small talk to 36 pairs of each label, and I read a sample of the result again. No model gave a label. Limits: the wording was written by an AI assistant (G1), and most hard cases are about another person. **The generator holds the texts. Agents who train or write training data must not open it.**

## Tests
`pytest -x`: 870 passed, then it stopped at finding 3. A second run of `tests/scripts tests/integration tests/docs`: 209 passed, 1 failed (the same test). `ruff check .`: clean.

`scripts/verify_all.py`: **FAIL, 3 of 11 steps.**
- Tests: finding 3.
- Step 5: "README.md does not contain 0.625 (val/pr_auc)". The document builder was changed after the build (`860edc5`), so a new build may be enough. Check it.
- Step 10: arXiv answered "HTTP Error 429" (too many requests). My own check of the same 22 references passed. Run it again later.

The submission may be marked as reviewed only when this script passes on the rebuilt documents.
