# STATE
- **Focus since 2026-12-31:** distilled memory lifecycle management, B.Tech level. Rules: PROJECT.md. Design: CONTRACTS.md Part A. The attack work is stopped (G7)
- The user is away since about 10:15 on 2026-12-31. No questions, no clock limits; safest choice goes into DECISIONS.md
- Order: (a) complete report and working demo, (b) distillation of the keep decision (`models/distill.py`: teacher, soft, students, freeze, test), (c) real results in report, slides and dashboard, (d) Kartik's full check and fixes, (e) 3 seeds, (f) distilled relation decision, (g) more tests and polish
- Always keep a ready version in `submission/`, replaced only by a version that Kartik passed, and keep READ_ME_FIRST.md up to date
- Something that fails 3 times: simplest correct option, into GAPS.md, move on
- Done: a, b, c and e for the keep decision. Kartik's review and re-check: PASS WITH GAPS; `verify_all.py` passed 11 of 11; `submission/` holds this version
- Queue started 2026-12-31 about 13:30, waits for mains power: relation teacher check, soft scores, 6 students (`logs/long_jobs.log`, `logs/relation.log`). If it is gone, start again: `for s in teacher soft students; do .venv/bin/python scripts/run_long.py --name relation_$s -- .venv/bin/python -m montara.models.distill_relation $s || break; done`. Finished models are skipped
- **GOAL (user, 2026-12-31 about 13:35), comes before everything below. ORDER: 1 Chat, 2 relation model, 3 keep model version 2.**
  - Real failures the user saw: "shifted to California" but the app said Pune; "would LIKE to move to Washington DC" but the app said the user lives there
  - 1. Chat with a simple tested rule, labelled "rule": a new current fact closes the old one, a plan never replaces a fact, no duplicates, shared information gets a short confirmation, questions use current memories by default, "I don't know yet" when nothing matches. Reproduce the failures in the real app first and find the real cause
  - 2. The relation model replaces the rule only if it beats the rule on validation data and passes Kartik. 3. Then keep version 2 (task below)
  - Kartik writes 40 varied conversations (typos, plans, past facts, duplicates) and tries to break it. No patch for one sentence, no hard-coded answers, no training on test data. After 3 different real attempts: record honestly, move on
  - Done only when shown in the session: (1) real app: "I live in Surat", "I moved to Pune", "I would like to move to Washington DC", then where I live now, lived before, want to move; (2) Kartik's pass rate, at least 36 of 40, every failure listed; (3) final relation results against the rule, and which one the app uses; (4) version 1 against version 2 of keep, or why version 2 was not kept; (5) `verify_all.py` exit code 0 and Kartik PASS or PASS WITH GAPS
  - One agent, a local commit after every task, no push, `submission/` unchanged. 5-hour 90%: save, commit, `usage.py --wait` in the background. Stop at weekly 100% or after 100 turns and report what is left
- **Current user task (2026-12-31): improve Kabir, version 1 stays unchanged, `submission/` is not touched.** Rules are the last entries in DECISIONS.md. Steps: (1) finish the relation decision: add the switch so that the app waits for Kartik, `freeze`, commit, `evaluation.timelines tune`, commit, relation `test` once, `evaluation.timelines test` once; (2) causes of the keep mistakes, validation only; (3) a context, b 3 teachers, c extra unlabelled messages with an open licence, d grid for T and alpha; (4) Kabir-Base with the same context, data and steps; (5) final check once on LongMemEval, old test apart; (6) 3 seeds, quality, size, speed of version 1, version 2, teacher, Kabir-Base; (7) Kartik: leakage and recomputed results, then the app; (8) expected time before each run, one agent at a time
- After that: report, dashboard, G8, G9, full `verify_all.py`. A new `submission/` only if the user asks
- Nobody who writes training data may open `src/montara/heldout/`
- If the weekly limit reaches 100%: save, commit and stop (user rule)
- Usage: run `python scripts/usage.py` before each agent and after each task. At 90% of the 5-hour limit save, commit and wait
- Git: local commits only, by Janani; no push, no history rewriting, no attribution lines; `memweight/` is never committed
- After the user renames the folder: `bash scripts/after_rename.sh` once
- Resume: `cd Montara && . scripts/env.sh`, then continue with "Next"

## Hardware (tier B)
Apple M5 MacBook Air (Mac17,3), 10 cores (4+6), 16 GB RAM, integrated GPU via MPS (shared memory), 186 GB free, arm64 Python 3.12.14, torch 2.16.0 with MPS available.

## Now (2026-12-31, after Chat round 3)
- Chat: target of 36 of 40 NOT reached (22, 22, 20 on three unseen lists; strict count of the third: 15). Recorded as G12. The three-attempt rule applies: no more work on the score.
- `scripts/verify_all.py` exit 0 on commit 6b09be7. Its API check now asks the Chat a question, because a statement is stored and no longer searched for. Kartik must look at this change.
- Still open, waiting for mains power: relation training (20 minutes), version 2 search (2 hours), then freeze, the final tests, documents, Kartik's final verdict. The app uses the rule.

## User order (after Chat round 3)
When the relation training ends: 1. `distill_relation compare` (rule against Kabir on validation); 2. freeze, commit, final test once; 3. Kartik first checks the changed API check in verify_all.py (reject if easier), then gives his verdict; the app switches only if the model is better and he passes it; 4. limitations, results, documents, verify_all.py, commit; 5. version 2 only if limit is left. No new Chat patterns. When unsure, the Chat must say "I'm not sure, please confirm". Stop at 100% weekly.
- New user rule (2026-12-31): the weekly limit may be used up to 100%. Commit after every step. The app stays on the rule until Kartik passes the model. Documents get real numbers as soon as a result is final.
- EXACT NEXT STEP: everything except version 2 is done; Kartik: PASS WITH GAPS on 54d040a. Version 2: `distill_v2 search` waits for mains power (run_long.py restarts it by itself; restart by hand: `.venv/bin/python scripts/run_long.py --name distill_v2_search -- .venv/bin/python -m montara.models.distill_v2 search`). When it ends: commit, `distill_v2 freeze`, commit, `distill_v2 test` once, commit, Kartik, documents. Version 1 stays until then.
