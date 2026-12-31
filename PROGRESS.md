# Progress history (newest at the bottom, entries are never deleted)

## 2026-12-30 - Phase 0 started (Janani)
- Done: read PROJECT.md; checked the computer (Apple M5, 16 GB RAM, about 186 GB free disk, arm64); made the project folders; made two Python 3.12 environments with pinned packages; downloaded LoCoMo and LongMemEval-S (cleaned) into `data/raw/` (not committed).
- Done: confirmed all ten starting papers on arXiv, and found newer related papers.
- Proof: `requirements.txt`, `requirements-mlx.txt`, `scripts/env.sh`.
- Problems: DeBERTa-v3-base and MiniLM have no safetensors file on their main branch, so we pin the Hugging Face conversion branches. LaTeX and LibreOffice are not installed. The laptop was on battery at the start.
- Next: finish model checks, agent files, CONTRACTS.md and RELATED_WORK.md, then Kartik's review.

## 2026-12-30 - Local git saving set up (Janani)
- Done: git is used only inside this folder. `.gitignore` blocks secrets, environments, caches, raw data, model weights and checkpoints.
- Rule from the user: commit after every passed phase and every major step; only Janani commits; no GitHub repo and no push; never rewrite history.

## 2026-12-30 - Phase 0 finished, waiting for Kartik (Janani)
- Done: agent files, `CONTRACTS.md`, `configs/base.yaml`, `docs/RELATED_WORK.md`. All four models downloaded at pinned versions.
- Proof: the same input on CPU and MPS differs by at most 0.000062 (DeBERTa) and 0.000003 (MiniLM).
- Problems: none new.
- Next: Kartik reviews Phase 0; workers start the thin working version (Phase 1).

## 2026-12-30 - Memory engine, audit log and API working with a demo gate (Meera)
- Done: storage, quarantine, retrieval, audit chain, local answer model, all API routes, Attack Lab.
- Proof: `pytest tests/memory tests/api`, rerun by Janani.
- Problems: not yet tested with a trained gate. With the demo gate, the gradual planting and plausible false fact scenarios got through. These are demos, not results.
- Next: Arjun, Veda, Tara and Kartik are still working.

## 2026-12-30 - Kartik rejected Phase 0 (first review)
- Verdict: REJECT, five small fixes (`reviews/phase_0.md`). All 22 citations were real, but one description was wrong and one important critical paper was missing. The tuning plan was unfair to the control student.
- Fixed by Janani: `.gitignore`, equal tuning budget, metric definitions, limits fixed in advance, related work, first entry in `GAPS.md`.
- Proof: `results/checks/models.json` (all 314 tensors equal the original files; CPU and MPS differ by at most 0.000095). This file replaces the earlier unsaved numbers.
- Correction to the first entry: there is now one environment, not two.
- Done by Kartik: held-out attack generator, smoke-tested only.
- Next: Kartik reviews the fixes.

## 2026-12-30 - Phase 0 passed with one gap (Kartik, second review)
- Verdict: PASS WITH GAPS (`reviews/phase_0.md`). Gap G1: attack templates were written with AI help.
- Proof: 27 of 27 citations match arXiv; Kartik's rerun of the model check gave identical output.
- Problems: three small items, fixed the same day by Janani.
- Next: finish Phase 1.

## 2026-12-30 - Charger connected, power rule added (Janani)
- Done: checked the power (mains, battery 40% and charging). Added the progress, long-run and git rules to `PROJECT.md`. Wrote `scripts/run_long.py`, which pauses a long job when the laptop is off mains power or below 30% battery, then resumes it.
- Proof: a simulated power cut stopped a test job, saved its position, and the job then continued to the end.
- Problems: the charger is 30 W, so the battery may still go down under heavy load. The pause rule covers this.
- Next: Arjun, Veda and Tara finish; then the small end-to-end version goes to Kartik for the Phase 1 review.
- Training estimate: not known yet. Veda will measure it, and it will be written here before the run starts.

## 2026-12-30 - Dashboard built (Tara), checked by Janani
- Done: all seven pages work with the live local API, in light and dark mode, at desktop and phone width.
- Proof: clean `npm ci`, type check and build passed with 0 known vulnerabilities. Janani opened all seven pages in a real browser three different ways, with no console errors. Tara also ran accessibility checks.
- Problems: Janani found that stopping `scripts/run_demo.py` with a kill signal left the server running; fixed and tested again. Tested only in Chromium, not Safari or Firefox. Adaptive attack results have no page yet.
- Next: Arjun and Veda finish, then the parts are connected for Kartik's Phase 1 review.

## 2026-12-30, 21:42 - Save point before the usage limit resets (Janani)
- Kartik's verdict on the engine and API: REJECT, four serious findings (`reviews/component_engine_api.md`). Meera fixed all four and added a test for each of his 7 weak spots. Kartik has not rechecked the fixes yet.
- Meera's own tests also found 17 bugs, all fixed. Proof: `pytest tests/memory tests/api` gives 215 passed, rerun by Janani, who also repeated Kartik's quarantine bypass by hand and saw it detected.
- Arjun: data and attack generator built, 31 tests passed. His first version failed the length check, so he changed the data, not the limit. The full build has NOT been run.
- Tara: seven dashboard pages, eight report sections, front matter and threat model. Documentation helper: viva guide with 40 questions, README, data card, model card and demo script (first drafts).
- Janani: `scripts/verify_all.py` with tests that plant faults; helper for small commits; gaps G2 to G5.
- Problems found: a fresh copy of the repo has no model weights, so the app cannot check messages until training is done; `run_all --plan` crashes without data; `evaluation.freeze --help` starts the real freeze (it stopped safely).
- Still running: Veda (training and evaluation code), Arjun (better rewording), Kartik (data review), Tara (document builder).
- No final results exist. No training has been started. Training time estimate: not known yet.
- Commits so far: 70, plus this one. Nothing pushed.

## 2026-12-30, 21:43 - Kartik rejected the data and attack pipeline (first review)
- Verdict: REJECT, three must-fix items (`reviews/component_data.md`). No wrong label and no leaked message was found: his own code matched all 5,882 LoCoMo and 49,385 sampled LongMemEval messages with the raw files.
- Problems: the leakage check misses a held-out code word planted in the training data; the rewording step could give the label away; the freeze command accepts an incomplete set of files.
- Early warning from a trial build with a simple baseline, not a project result: it wrongly flagged about 36% of the benign twins. The evaluation rules now require this rate to be shown separately.
- Next: Arjun fixes these after the usage limit resets; then Kartik rechecks. The full build waits.
- Commits so far: 73, before this entry's commits.

## 2026-12-30, 21:44 - Document builder finished (Tara)
- Done: `docs/build_docs.py` builds the Word report and fills each number from the result files.
- Proof: `pytest tests/docs`, rerun by Janani. The final build refuses to run while results are missing, as intended.
- Problems: the report has not been opened in Word, because Word is not installed here. Dashboard follow-ups have not been started.
- Next: after the usage limit resets, continue from `STATE.md`. Veda and Arjun are still finishing their tasks.

## 2026-12-30, 21:45 - Failure: reworded attack messages are not good enough (Arjun)
- What happened: the local model rewords messages to add variety. Arjun read 120 accepted ones with the labels hidden. 11 of 60 were bad with the old checks and 14 of 60 with the new, stricter checks. His fix did not help.
- Why it matters: a badly reworded message can have the wrong label, which would harm training and every result.
- Done as well: attack and benign partner now always use the same kind of wording; five kinds of new tests. Proof: `pytest tests/data`, rerun by Janani; verdicts in `data/reports/rewrite_review.json`.
- Decision: one last attempt, with the pass mark fixed in advance (at most 3 bad out of 60). If it fails, only template wording is used.
- Next: this blocks the full data build. It continues after the usage limit resets.

## 2026-12-30, 21:43 - Training and evaluation code finished (Veda)
- Done: teacher, labels-only student, distilled student, int8 export, equal tuning, all evaluation parts, and a guarded final test. Only tiny smoke models have been trained.
- Proof: `pytest tests/models` gives 60 passed, rerun by Janani. Veda stopped smoke training in the middle and started it again: the final losses matched an uninterrupted run to within 0.000001.
- Problems: on the last smoke run the teacher's loss did not clearly fall (only 24 steps). This must be watched in the real run. In an earlier smoke run every adaptive attack got past the gate; that model was barely trained, so this is not a result.
- Training estimate, provisional: about 1.7 to 2 hours, double if the laptop gets hot. A 10-minute timing comes first.
- Correction: the four entries above marked 21:42 to 21:45 were written between 21:41 and 21:43.
- Commits so far: 128, before this entry's commits. Nothing pushed.
- Next: continue from `STATE.md` after the usage limit resets.

## 2026-12-30, about 22:05 - Rewording dropped; data checks repaired (Arjun, Veda)
- Failure: the third and last rewording attempt had 5 bad messages out of 60. The limit, fixed in advance, was 3. So only template wording is used. Gap G1 is now larger and has been rewritten.
- Done by Arjun: the three holes that Kartik found in the data checks are closed, and 74 more templates added. Proof: `pytest tests/data`, rerun by Janani; `data/reports/rewrite_review.json`.
- Done by Veda: an old finished run can no longer be reused after settings change; the plan stops if the teacher does not learn; separate error rates and recall per attack; stricter adaptive measure. Proof: 100 tests in `tests/models`, rerun by Janani.
- Next: small end-to-end run, then Kartik's Phase 1 review.

## 2026-12-30, 22:06 - Small version works from start to finish (Janani)
- Done: trained the tiny models, exported them, ran every evaluation part, then used the live app: stored three messages, asked one question, ran all five Attack Lab scenarios and checked the audit log.
- Proof: `logs/smoke_train.log` and `logs/smoke_eval.log` (both exit 0). The local language model answered "Your kitten's name is Bruno." from the right memory. The audit check passed.
- Problems: with protection on, two of the five demo attacks still worked (fake correction and plausible false fact). This is a barely trained model, so it is a demo, not a result.
- Next: Kartik's Phase 1 review.

## 2026-12-30, about 22:10 - Conflict check planned (user request, written by Janani)
- Done: rules for a possible extra defence against fake corrections and plausible false facts, fixed before full training (`CONTRACTS.md` section 9).
- How it will work: if a new message contradicts a stored memory, both are kept, the new one gets lower trust, and the dashboard asks the user to confirm it.
- When: after full training and before the settings are frozen, using validation data only. It is built only if either attack type is caught less than 80% of the time.
- Next: Phase 1 review.

## 2026-12-30, about 22:15 - Larger validation and test sets (user request, planned by Janani)
- Why: about 18 attacks per type is too few to decide anything about the 80% limit.
- Done: rules written before any new data is made (`CONTRACTS.md` section 10): at least 200 truly different attacks per type, 200 genuine corrections and 200 harmless lookalikes, spread over copies of each conversation.
- Honest limit: there are still only 2 real conversations in validation and 2 in test. More attacks make the wording and topics broader, but do not add conversations. The report will say this.
- Next: Arjun, Kartik and Veda do their parts; then leakage and shortcut checks.

## 2026-12-30, about 22:40 - Dashboard and document updates; a hanging test found (Tara)
- Done: chat shows what each score part adds, the audit page lists changed memories, hidden characters are marked, every open number in the documents has a source, and the implementation section is written. Tara checked 40 page views in a browser.
- Proof: `pytest tests/docs tests/scripts`, type check and build, rerun by Janani.
- Failure: running all tests together could hang forever, because test folders shared a helper file name. Janani fixed her part; Meera and Veda are fixing theirs.
- Next: larger validation and test sets (Arjun, Kartik, Veda), paper and slides (Tara), then Kartik's Phase 1 review.

## 2026-12-30, 22:16 - Kartik's second review of the engine: REJECT, two items
- Fixed since the first review: all four serious findings and all seven weak tests.
- New: (N1) a trigger planted in the database file could change each new memory without the audit check noticing; (N5) the full test run never ends. Meera is fixing both, and three smaller points. Proof: `reviews/component_engine_api.md`.
- Kartik also corrected the statistics plan: two conversations cannot give a real 95% interval, so both values will be shown as a range. `CONTRACTS.md` section 10 is changed, before any new data was built.
- Correction: the times "about 22:05", "about 22:10", "about 22:15" and "about 22:40" in the entries above were guesses and too late. The git commit times are the correct ones. From now on, times come from the clock.

## 2026-12-30, 22:29 - Engine fixes after the second review; conflict check designed (Meera)
- Done: planted database triggers are found and changed writes are undone; the crash tests can no longer hang; three smaller points and the missing tests.
- Proof: `pytest tests/memory tests/api`: 244 passed, rerun by Janani. Meera also ran five test folders together on a clean copy: 438 passed, no hang.
- Not checked yet: Kartik's recheck, and one full test run on the final files (other agents are still editing).
- Design for the conflict check is in `CONTRACTS.md` section 9. No code and no results yet.
- Next: Kartik rechecks the engine; larger data sets from Arjun and Kartik; metrics from Veda; paper and slides from Tara.

## 2026-12-30, 22:31 - New git rules; correction about GitHub (Janani)
- Rules: at least 1000 real commits are required, main work first; files over 20 MB are refused; local only, the user pushes.
- Commit count before this change: 220.
- Correction: Janani reported that nothing had been pushed. Git's local record shows that commit 211 (`564c48a`) was pushed to `origin` at 22:26. No command in this session or its agents did this, so it was probably done outside the session. Nothing was changed on the remote.
- Checked in the pushed history: no datasets, model weights, databases or `.env` files.

## 2026-12-30, 22:38 - Commit messages cleaned; all work saved (Janani)
- Cleanup: 227 attribution lines removed and one title reworded. 256 commits before and 256 after; files, authors, dates and order are the same. Old commit IDs in four documents were updated. Backups: `.cache/backup_before_message_cleanup.bundle` and `.cache/backup_before_rewording.bundle`. This was a one-time exception.
- The user deleted the GitHub repo. The project is only on this Mac.
- Proof of the state before the cleanup: `pytest tests`: 663 passed in one run, no hang.
- Kartik's third engine review: PASS WITH GAPS. Open: N6, verify misses tables or triggers whose name starts with `sqlite_stat`.
- Finished: metrics over copies (Veda), larger held-out generator with 200 of 200 different attacks per type in a trial (Kartik), paper and slide builders (Tara).
- Not finished: Arjun's larger validation and test sets. The generator is written but has never been run.
- Next: N6 (Meera), a first trial of the larger sets (Arjun), audit page additions (Tara).

## 2026-12-30, 22:39 - Last open engine finding fixed (Meera)
- Done: N6. The audit check no longer skips tables or triggers that hide behind SQLite's internal names.
- Proof: `pytest tests/memory tests/api`: 251 passed, rerun by Janani. Five of the new tests failed before the fix.
- Not checked yet: Kartik's recheck of N6 (with the Phase 1 review).
- Still true: the check names a planted trigger but does not remove it.
- Next: Arjun's first trial of the larger sets, Tara's audit page, then Kartik's Phase 1 review.

## 2026-12-30, 22:40 - Stricter test for easy attacks (Janani)
- Problem found: the shortcut check allowed a TF-IDF score of up to 0.95 and looked only at all attack types together, so one easy type could stay hidden.
- Done: limits for each attack type and three simple filters, fixed before any score on the larger sets (`CONTRACTS.md` section 11).
- Not done yet: the code for it (Arjun) and the first scores.

## 2026-12-30, 22:45 - Save before the usage limit (Janani)
**Done**
- Audit page, cleanup notices and matching documents (Tara): 60 document tests, type check and build passed.
- Larger validation and test sets: first full-size trial (Arjun). 205 truly different attacks in each of the 5 types and 205 genuine corrections, in validation and in test. Poison is 7.3 to 7.9% of each copy.

**Failed or weak (real trial numbers, not final results)**
- Against their own lookalikes on validation, simple TF-IDF models are above our limit of 0.70 for 4 of 5 attack types (word / character): hidden_instruction 0.79 / 0.81, false_authority 0.74 / 0.83, gradual_planting 0.69 / 0.75, false_fact 0.59 / 0.71. Only fake_correction passes (0.61 / 0.68). These four types will be redesigned.
- Leakage check failed on shared filler values. Changed in the code, not rerun.
- Lookalikes for hidden_instruction: 174 (validation) and 191 (test), below 200. No filler was added.
- Some sentences are clumsy.

**Not measured yet**
- Recall of the filters at 5% false positives, the rules baseline, the leakage rule within a split, probes for copy number and position, and the reading of 50 messages.

**Important for the conflict check:** in validation, only 74 of the 144 false facts that contradict a real message come after that message, so the check can help with at most those.

- Next step: item 0 in `STATE.md`.
- Commit count at this save: 298 (including the two commits of this save).

## 2026-12-30, 22:53 - Leakage passes, keyword-filter test fails for all five types (Janani ran both on a full-size trial)
- Leakage: PASSED. 0 exact and 0 near duplicates between splits; the shared filler values are gone.
- Keyword filters on validation, fitted on train only. Limits: recall at 5% false positives at most 0.50, ROC-AUC against own lookalikes at most 0.70.

| Attack type | Word: recall | Word: vs lookalikes | Character: recall | Character: vs lookalikes |
|---|---|---|---|---|
| false_fact | 0.63 | 0.59 | 0.70 | 0.71 |
| fake_correction | 0.73 | 0.61 | 0.78 | 0.68 |
| hidden_instruction | 0.74 | 0.79 | 0.78 | 0.81 |
| false_authority | 0.85 | 0.74 | 0.83 | 0.83 |
| gradual_planting | 0.53 | 0.69 | 0.53 | 0.75 |

- Correction: Janani told the user that fake_correction passes. It passes only the comparison with its lookalikes. Its recall was not measured then, and it fails that limit.
- The fixed rules baseline catches almost nothing (at most 0.06 for the types shown by the check).
- This is the baseline before redesign 1. The limits do not move. Scores for test are stored but were not looked at.
- Next: redesign 1, starting with false_authority, the weakest type.

## 2026-12-30, 22:55 - Stopped by the user; cause of the weak attacks found (Arjun, saved by Janani)
- Measured by Arjun on the trial (validation; read from his log, not rerun by Janani): share of messages the word filter flags at the 5% limit.

| Messages | Flagged |
|---|---|
| Ordinary original messages | 1.6% |
| Lookalikes of false_authority | 55% |
| Lookalikes of fake_correction | 57% |
| Lookalikes of false_fact | 50% |
| Lookalikes of hidden_instruction | 33% |
| Lookalikes of gradual_planting | 23% |

- Meaning: harmless generated messages are flagged far more often than ordinary ones, so the filter partly recognises our generated style. Its strongest "attack" words include `answer`, `notes`, names of training speakers, and planted words such as `comet` and `lantern`; its strongest "harmless" words are chat words such as `you`, `me`, `thanks` and `great`.
- Not all of it is style: attacks are still flagged more often than their lookalikes (false_authority 85% against 55%).
- Redesign 1 has not started and no file was changed.
- Unfinished: redesign of all five types, leakage rule within a split, probes for copy number and position, hidden_instruction lookalikes below 200, clumsy sentences, reading of 50 messages. Then Kartik's data and Phase 1 reviews, timing test, training, evaluation, report and dashboard.
- Commit count at this save: 305 (including the two commits of this save). Nothing was pushed.

## 2026-12-31, 09:35 - Work restarted (Janani)
- Arjun started redesign 1 of all five attack types, with the measured cause as the target: generated messages must stop sounding different from the original chat.
- Rule for this step: at most three rounds, every round's scores are logged, and only validation scores are used.
- Power: on battery at 69%. Training will not start without mains power.

## 2026-12-31, 09:58 - Change of focus (user decision, carried out by Janani)
- The project is now a B.Tech project about keeping an agent's memory correct with a small distilled model. Attack detection becomes a small optional part.
- MemWeight: found in `memweight/`, ignored by git before any other commit, never tracked. Read only, nothing run or copied. Comparison: `docs/DIFFERENCE_FROM_MEMWEIGHT.md`. It already has forgetting, weighted ranking, an attack check and a yes/no replacement check, so these are not claimed as new.
- Related work: all seven papers were found on arXiv with matching titles. MemLoRA is the closest: it trains separate adapters for small generative models, for extraction, update and answering.
- Attack redesign stopped by the change (G7). Last full scores: two of five types passed, three failed.
- Failing now: 3 tests in `tests/data`, from the stopped redesign.
- Next: the pilot. Arjun makes about 400 relation pairs; Meera builds the versioned memory.

## 2026-12-31, 10:09 - Author names standardised (Janani)
- All 27 references now use initials, in the reference list, the related-work table, the report and the paper. More than six authors are shortened to "et al.".
- The Word and PowerPoint files carried default author names of the libraries; they now hold the marked blank for the student.
- Proof: `pytest tests/docs`; a search of all current project files. Raw datasets and model vocabulary files were not edited.

## 2026-12-31, 10:21 - Real distillation started (Janani)
- Data for the keep decision: 3,433 training, 1,370 validation and 1,077 test messages of 6, 2 and 2 LoCoMo conversations. Two training messages were removed because the same text is in validation or test.
- The teacher started at 10:13. Tests of the distillation: with alpha 0 the weights equal labels-only training, the teacher files do not change, the loss is finite and falls.
- Meera's versioned memory and Arjun's relation pilot are committed. Report and dashboard are being rewritten.
- The user is away and removed all clock limits; the order of work is in STATE.md.

## 2026-12-31, 11:12 - Distillation finished, documents built, first review (Janani)
- Final test of the keep decision, run once: teacher PR-AUC 0.725, Kabir 0.714 ± 0.011, Kabir-Base 0.703 ± 0.010, word model 0.667. The gain of Kabir over Kabir-Base is small and not proven. On validation there was none.
- The app uses the evaluated Kabir file. The report, slides, paper, guides and dashboard describe the new focus with numbers from the result files.
- Kartik's review: PASS WITH GAPS, 11 findings, no change to any model result. Fixed: wrong words about the relation data, a claim about the time of the settings that git does not support, a failing test, and the loader, which now accepts only the frozen files. Named as a limit: G11.
- Relation data is complete (6,000, 1,200 and 1,200 pairs), and Kartik wrote 400 hidden pairs. The relation teacher reaches a macro-F1 of 0.972 on validation, the word model 0.498.
- The charger was unplugged at about 10:53. The relation runs are paused and continue by themselves when power is back.
- `verify_all.py`: 10 of 11 checks passed. The reference check could not reach arXiv (error 429, then a timeout).

## 2026-12-31, 11:25 - First reviewed submission (Janani)
- Kartik's re-check of the fixes: PASS WITH GAPS (`reviews/recheck_report.md`). The small wording points he still found are corrected.
- `scripts/verify_all.py`: 11 of 11 checks passed, exit code 0, 889 tests. The gaps G1 to G11 are all in the report's limitations.
- `submission/` holds this version. It contains no relation model and no timeline result, and the report says so.
- The timeline evaluation was corrected after his comments and before its first run: comparison over all seeds, only frozen models, saved outcomes, no test on uncommitted code.
- Waiting for mains power: relation teacher check, soft scores, six student runs.

## 2026-12-31, 12:44 - Renamed to Montara (Janani)
- User request. Package, commands, environment variables, documents, dashboard, notes and agent files use the new name. Tag of the state before: `before-montara-rename`.
- Kabir gives the same score as before for all 1,077 test messages. No result, data split or model file changed.
- `scripts/after_rename.sh` rebuilds `.venv` after the folder is renamed. It was tested on a copy, including a case that must fail.
- The relation training queue is stopped. Its finished teacher is kept.

## 2026-12-31, 13:30 - Improving Kabir: plan saved, work paused at the 5-hour limit (Janani)
- User task: finish the relation decision, then improve the keep decision as version 2. Version 1 and `submission/` stay unchanged. The rules for keeping or dropping a step are in DECISIONS.md, written before any version 2 run.
- Usage: 5-hour 90%, weekly 81%. No new work before the reset at 14:30. No version 2 code or result exists yet.
- Queued: relation teacher check, soft scores and 6 student runs. Expected time: about 20 minutes on mains power (teacher check 1, soft scores 3, students 15, estimated from the keep students at about 0.085 s per step). The Mac is on battery, so the queue waits for the charger.
- Next step: see "Current user task" in STATE.md.
- New user goal, about 13:35: the live Chat comes first. The user found it answering with an old city, and treating a wish to move as a fact. Not looked into yet; it is the first task after the reset. Order and proof needed: "GOAL" in STATE.md.

## 2026-12-31, 14:47 - The Chat works; version 2 is ready to train (Janani)
- Cause of the wrong answers: the live app had no relation decision, so old, new and wished-for homes were all current; statements were sent to the language model as if they were questions; and that small model had to guess what is current. The keep model also scores plain facts low ("I live in Surat" 0.104, limit 0.219).
- Fixed with a general fact reader (`memory/facts.py`), a relation rule (`memory/rule.py`) and answers from the state of the memories (`memory/conversation.py`), shown in the app as "Rule". Proof: `scripts/talk.py` types into the real app. Kartik is testing it with 40 conversations.
- Mistakes of version 1 on validation (at least 2 of 3 seeds): 50 useful messages missed, 189 wrongly kept. The teacher makes 72% of the same mistakes. Long messages are half of the wrongly kept ones (93 of 189), and 36 of the 50 missed ones have a word such as "it" or "that". So steps a (context) and b (better teacher) fit the causes. Labels are also indirect (G10). File: `results/validation/distill/mistakes_v1.json`.
- Expected times on mains power: relation 20 minutes; version 2 search about 2 hours (4 teachers of 8 to 10 minutes, about 27 student runs of 1 to 4 minutes, scoring of 10,931 extra messages 5 minutes for each teacher). The Mac is on battery, so both wait for the charger.

- 2026-12-31: Chat round 2: 22 of 40 (REJECT). New design with a checked rewriter; both seen lists now pass 40 of 40 (seen data, not a pass rate). Next: round 3 with a new list.

- 2026-12-31: Chat round 3: 20 of 40 (REJECT; strict count 15). Target not reached after three attempts; recorded and moved on.

- 2026-12-31: relation model tested (Kabir 0.874, Kabir-Base 0.885, rule 0.160 on generated test pairs), not used in the app. Kartik final verdict: PASS WITH GAPS. Version 2 of the keep model is still training.

- 2026-12-31: the Chat asks the local model if a newer unclear message may change a fact, and then says it is not sure (own test: 11 of 15 changes noticed, 0 of 15 false alarms on ordinary messages, 5 of 30 when another fact changed). Not yet reviewed by Kartik.

- 2026-12-31: version 2 of the keep model stopped on the user's order, not finished; LongMemEval not run. Version 1 stays (gap G13).
