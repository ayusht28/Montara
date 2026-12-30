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
