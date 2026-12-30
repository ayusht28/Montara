# STATE
- Phase: 1 (thin working version), not yet reviewed as a whole
- Done: Phase 0 passed with gap G1; engine, API and audit log with Kartik's four must-fix items fixed; dashboard; data pipeline (smoke only); final checker; report sections without results; drafts of README, viva guide, cards, demo script
- Running at 21:42: Veda (finish training and evaluation code, not committed yet), no one else
- Next, in order:
  1. Take the reports of these four; run their tests; commit their lists with `scripts/commit_list.py`
  2. Move Veda's TRAIN_DEFAULTS into configs/base.yaml; fix `run_all --plan` without data and add a parser to `evaluation.freeze`
  2b. BLOCKER: about 20% of accepted rewrites are bad (data/reports/rewrite_review.json). Arjun gets a third and last attempt with the pass mark in DECISIONS.md; otherwise template-only wording. Kartik must judge his held-out rewrites the same way and use the same rule. If template-only is used, update G1 in GAPS.md: all generated wording is then AI-written
  3. Data review is REJECT (reviews/component_data.md). Send Arjun M1 (leakage check misses a held-out canary in train), M2 (rewrite fallback may reveal the label: fall back in pairs, report rates, test against 0.65), M3 (freeze must refuse missing held-out files or a build that is not full), twins that do not name a relative, S7-S10. Send Veda and Tara the "What the report must state" points. Then Kartik rechecks Arjun's and Meera's fixes
  4. Run the smoke version end to end, including one real chat with the local LLM; Kartik's Phase 1 review; fix all rejections
  5. Phase 2: `python -m smritikavach.data.build` (about 23 min with rewriting, much less without), then `python -m smritikavach.heldout.build` (about 15 min), leakage with heldout files, shortcut, freeze, Kartik's review
  6. Phase 3: write the time estimate in PROGRESS.md, prove stop and resume, then `scripts/run_long.py --name training -- .venv/bin/python -m smritikavach.models.run_all`
- Tara next: (1) dashboard: weight contributions in Chat, adaptive result in Attack Lab, `memory_problems` in Audit, safe display of direction-changing characters; (2) give every open id and fixed decimal a source; (3) output for the w_trust sweep; (4) docs/report/08_implementation.md. Missing report sections: abstract, implementation, results, discussion, conclusion, future scope. Also missing: paper.tex, slides.pptx, screenshots
- Open: how a fresh copy gets model weights; Tara should show memory text safely with direction-changing characters and handle `memory_problems`; no licence file for the project
- Rules: one heavy job at a time; mains power and battery of at least 30%; correctness before speed; small real commits; no push
- Resume: `cd SmritiKavach && . scripts/env.sh`, then continue with "Next"
- Git: local commits only, by Janani; no push, no history rewriting

## Hardware (tier B)
Apple M5 MacBook Air (Mac17,3), 10 cores (4+6), 16 GB RAM, integrated GPU via MPS (shared memory), 186 GB free, arm64 Python 3.12.14, torch 2.16.0 with MPS available.
