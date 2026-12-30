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
