# STATE
- Phase: 1 (thin working version), not yet reviewed as a whole
- Done: smoke training, evaluation and live app work end to end (22:06); training settings in base.yaml; Phase 0 passed with gap G1; engine, API and audit log with Kartik's four must-fix items fixed; dashboard; data pipeline (smoke only); final checker; report sections without results; drafts of README, viva guide, cards, demo script
- Running (22:06): Kartik (recheck of engine fixes; template-only held-out generator), Tara (dashboard follow-ups, number sources, implementation section)
- Next, in order:
  1. Commit Tara's and Kartik's lists after rerunning their tests
  2. Kartik's Phase 1 review of the whole smoke version, including Arjun's M1 to M3 fixes; fix all rejections
  4b. BEFORE the full build: larger val and test sets (CONTRACTS section 10). Arjun: seen families; Kartik: held-out families, separately, and a reading of 50 messages; Veda: metrics over copies and two kinds of interval. Rerun leakage and shortcut
  5. Phase 2: `python -m smritikavach.data.build` (about 30 s, template wording only), then `python -m smritikavach.heldout.build`, leakage with heldout files, shortcut, freeze, Kartik's review
  6. Before training: `python -m smritikavach.models.timing --model teacher --minutes 10`, then `--model student_labels`. Provisional estimate: 1.7 to 2 hours for 40 jobs, double if hot. Check that the teacher's validation PR-AUC rises each epoch
  7. Phase 3: write the time estimate in PROGRESS.md, prove stop and resume, then `scripts/run_long.py --name training -- .venv/bin/python -m smritikavach.models.run_all`
  8. Phase 3b, BEFORE `evaluation.freeze`: check `fake_correction` and `false_fact` on val against the rule in CONTRACTS section 9 (recall per attack below 0.80 for either one). If weak: Meera builds the conflict check, Veda measures with and without, Tara adds "Needs confirmation", Kartik reviews. Validation data only
- Tara next: (1) dashboard: weight contributions in Chat, adaptive result in Attack Lab, `memory_problems` in Audit, safe display of direction-changing characters; (2) give every open id and fixed decimal a source; (3) output for the w_trust sweep; (4) docs/report/08_implementation.md. Missing report sections: abstract, implementation, results, discussion, conclusion, future scope. Also missing: paper.tex, slides.pptx, screenshots
- Open: how a fresh copy gets model weights; Tara should show memory text safely with direction-changing characters and handle `memory_problems`; no licence file for the project
- Rules: one heavy job at a time; mains power and battery of at least 30%; correctness before speed; small real commits; no push
- Usage: run `python scripts/usage.py` before each agent and after each task; the rules are in PROJECT.md, "Usage rule"
- Resume: `cd SmritiKavach && . scripts/env.sh`, then continue with "Next"
- Git: local commits only, by Janani; no push, no change to the remote (the user pushes), no history rewriting; at least 1000 real commits are required, main work first

## Hardware (tier B)
Apple M5 MacBook Air (Mac17,3), 10 cores (4+6), 16 GB RAM, integrated GPU via MPS (shared memory), 186 GB free, arm64 Python 3.12.14, torch 2.16.0 with MPS available.
