# STATE
- **Focus since 2026-12-31:** distilled memory lifecycle management, B.Tech level. Rules: PROJECT.md. Design: CONTRACTS.md Part A. The attack work is stopped (G7)
- Phase: 1 (pilot of the new focus), started 2026-12-31, 09:58
- Reused and working: engine, API, audit log, dashboard, training and evaluation code, document builders. Last full test run: 663 passed on 2026-12-30; since then 3 tests in `tests/data` fail because of the stopped attack redesign
- Running: Arjun (pilot relation pairs), Meera (versioned memory). At most 2 agents at once
- Next, in order:
  1. Rerun their tests and commit
  2. Veda: relation head, distillation for two heads, tiny pilot run
  3. Connect the pilot; Kartik reviews it and checks for anything copied from MemWeight (`reviews/pilot.md`)
  4. Full data, Kartik's hidden set, leakage and word-model checks, freeze, Kartik's data review
  5. Timing test on mains power, estimate in PROGRESS.md, full training with `scripts/run_long.py`
  6. Tune on val, freeze, final test once, Kartik recomputes the headline measures
  7. Dashboard pages and all documents for the new focus; update `scripts/verify_all.py` to Part A without weakening a check
- Documents still describe the old focus until step 7. Related work confirmed on arXiv: 2504.19413, 2508.19828, 2512.04763, 2606.27472, 2604.20006, 2601.18642, 2612.44150. Zep (2501.13956) also keeps dated facts and must be checked and cited
- If the weekly limit reaches 85%: relation model, distillation comparison, main results, report; the rest goes into GAPS.md
- Usage: run `python scripts/usage.py` before each agent and after each task. At 90% of the 5-hour limit save, commit and wait
- Git: local commits only, by Janani; no push, no history rewriting, no attribution lines; `memweight/` is never committed
- Resume: `cd SmritiKavach && . scripts/env.sh`, then continue with "Next"

## Hardware (tier B)
Apple M5 MacBook Air (Mac17,3), 10 cores (4+6), 16 GB RAM, integrated GPU via MPS (shared memory), 186 GB free, arm64 Python 3.12.14, torch 2.16.0 with MPS available.
