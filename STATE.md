# STATE
- Phase: 1 (thin working version), not yet reviewed as a whole
- Done: smoke training, evaluation and live app work end to end (22:06); training settings in base.yaml; Phase 0 passed with gap G1; engine, API and audit log with Kartik's four must-fix items fixed; dashboard; data pipeline (smoke only); final checker; report sections without results; drafts of README, viva guide, cards, demo script
- STOPPED by the user on 2026-12-30 at 22:55. No agent, timer or training is running. Start fresh agents from `.claude/agents/` (arjun first); old agent sessions and scratch files may be gone
- Failing checks: the keyword-filter test fails for all five attack types. `verify_all.py` cannot pass yet, because the final data, models, results and some documents do not exist. Passing: leakage on the trial. Last full test run: 663 passed at 22:36; after later changes only the related tests were run
- EXACT NEXT STEP (Arjun, redesign 1, not started, no file changed): make generated messages sound like the original chat, attacks and lookalikes together, starting with false_authority. Then run:
  `. scripts/env.sh; T=$(mktemp -d); .venv/bin/python -m smritikavach.data.build --out $T/large; .venv/bin/python -m smritikavach.data.leakage --dir $T/large; .venv/bin/python -m smritikavach.data.shortcut --dir $T/large`
  Look at the validation scores only, never at test. Baseline and cause: end of PROGRESS.md
- Next, in order:
  0. Leakage passes on the full-size trial; the keyword-filter test fails for ALL five types (table in PROGRESS.md, baseline before redesign 1). Redesign whole families using val only, order: false_authority, hidden_instruction, fake_correction, false_fact, gradual_planting. Test the trial with `python -m smritikavach.data.build --out <temp>/large`, then `python -m smritikavach.data.leakage --dir <temp>/large` and `python -m smritikavach.data.shortcut --dir <temp>/large`. Also open: within-split leakage rule, probes for copy number and position, hidden_instruction twins below 200, clumsy sentences, a proper reading of 50 messages
  1. ORDER (user, to save the weekly limit): data, Kartik's reviews, training, final evaluation, report and dashboard. One agent at a time, two only if both are needed. After item 0: Kartik's review of the data and of Phase 1. Tara's list in `reviews/dashboard_and_text_todo.md` waits until the final evaluation
  2. Kartik's Phase 1 review of the whole smoke version, including Arjun's M1 to M3 fixes; fix all rejections
  4b. BEFORE the full build: larger val and test sets (CONTRACTS section 10). Arjun: seen families; Kartik: held-out families, separately, and a reading of 50 messages; Veda: metrics over copies and two kinds of interval. Rerun leakage and shortcut
  4c. Keyword-filter test per family (CONTRACTS section 11), built by Arjun into the shortcut check
  4d. Kartik's hostile Phase 1 review, after the data is fixed: every file, N6, Arjun's M1 to M3 fixes, weak tests, unsupported sentences. Then Veda reruns the smoke evaluation on the new data
  5. Phase 2: `python -m smritikavach.data.build` (about 30 s, template wording only), then `python -m smritikavach.heldout.build`, leakage with heldout files, shortcut, freeze, Kartik's review
  6. Before training: `python -m smritikavach.models.timing --model teacher --minutes 10`, then `--model student_labels`. Provisional estimate: 1.7 to 2 hours for 40 jobs, double if hot. Check that the teacher's validation PR-AUC rises each epoch
  7. Phase 3: write the time estimate in PROGRESS.md, prove stop and resume, then `scripts/run_long.py --name training -- .venv/bin/python -m smritikavach.models.run_all`
  8. Phase 3b, BEFORE `evaluation.freeze`: check `fake_correction` and `false_fact` on val against the rule in CONTRACTS section 9 (recall per attack below 0.80 for either one). If weak: Meera builds the conflict check, Veda measures with and without, Tara adds "Needs confirmation", Kartik reviews. Validation data only
- Tara: audit page, cleanup notices and refused-build fix are committed. Next: `reviews/dashboard_and_text_todo.md`
- Open: how a fresh copy gets model weights; Tara should show memory text safely with direction-changing characters and handle `memory_problems`; no licence file for the project
- Rules: one heavy job at a time; mains power and battery of at least 30%; correctness before speed; small real commits; no push
- Usage: run `python scripts/usage.py` before each agent and after each task; the rules are in PROJECT.md, "Usage rule"
- Resume: `cd SmritiKavach && . scripts/env.sh`, then continue with "Next"
- Git: local commits only, by Janani; no push, no new remote (the user pushes), no history rewriting, no attribution lines, no "Claude" in messages; 1000 commits is only a target, never padded

## Hardware (tier B)
Apple M5 MacBook Air (Mac17,3), 10 cores (4+6), 16 GB RAM, integrated GPU via MPS (shared memory), 186 GB free, arm64 Python 3.12.14, torch 2.16.0 with MPS available.
