# STATE
- **Focus since 2026-12-31:** distilled memory lifecycle management, B.Tech level. Rules: PROJECT.md. Design: CONTRACTS.md Part A. The attack work is stopped (G7)
- The user is away since about 10:15 on 2026-12-31. No questions, no clock limits; safest choice goes into DECISIONS.md
- Order: (a) complete report and working demo, (b) distillation of the keep decision (`models/distill.py`: teacher, soft, students, freeze, test), (c) real results in report, slides and dashboard, (d) Kartik's full check and fixes, (e) 3 seeds, (f) distilled relation decision, (g) more tests and polish
- Always keep a ready version in `submission/`, replaced only by a version that Kartik passed, and keep READ_ME_FIRST.md up to date
- Something that fails 3 times: simplest correct option, into GAPS.md, move on
- Done: a, b, c and e for the keep decision. Kartik's review and re-check: PASS WITH GAPS; `verify_all.py` passed 11 of 11; `submission/` holds this version
- Nothing is running. The user stopped the relation queue for the rename to Montara. The relation teacher is finished and saved; next, with mains power: `scripts/run_long.py --name relation_X -- .venv/bin/python -m montara.models.distill_relation X` for X = teacher (only its check is left), soft, students
- Next: relation `freeze` (includes Kartik's hidden pairs) and commit; `evaluation.timelines tune` and commit; relation `test` once; `evaluation.timelines test` once; then report, app, dashboard, G8, G9; full `verify_all.py`; Kartik's final review; new `submission/`
- Nobody who writes training data may open `src/montara/heldout/`
- If the weekly limit reaches 85%: relation model, distillation comparison, main results, report; the rest goes into GAPS.md
- Usage: run `python scripts/usage.py` before each agent and after each task. At 90% of the 5-hour limit save, commit and wait
- Git: local commits only, by Janani; no push, no history rewriting, no attribution lines; `memweight/` is never committed
- After the user renames the folder: `bash scripts/after_rename.sh` once
- Resume: `cd Montara && . scripts/env.sh`, then continue with "Next"

## Hardware (tier B)
Apple M5 MacBook Air (Mac17,3), 10 cores (4+6), 16 GB RAM, integrated GPU via MPS (shared memory), 186 GB free, arm64 Python 3.12.14, torch 2.16.0 with MPS available.
