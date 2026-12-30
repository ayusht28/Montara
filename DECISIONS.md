# Decisions
| Date | Decision | Reason |
|---|---|---|
| 2026-12-30 | Tier B, Python 3.12 arm64 | Matches the measured hardware and PROJECT.md |
| 2026-12-30 | Pin safetensors conversion commits: DeBERTa-v3-base `de19fe7d`, MiniLM-L6-H384 `5d8f1427` | Main branches have only .bin files, and the rules require safetensors |
| 2026-12-30 | LongMemEval-S cleaned, sampled, instead of the oracle file | The oracle file has only evidence sessions, so retrieval would be unrealistically easy |
| 2026-12-30 | Do not commit LoCoMo or text derived from it | Its licence is CC BY-NC 4.0 and PROJECT.md forbids committing raw data |
| 2026-12-30 | Local commits at every major step, no push | User instruction |
| 2026-12-30 | One environment; mlx-lm is an optional extra in `.venv` | A dry run showed no package conflict |
| 2026-12-30 | LoCoMo split fixed by file order (6/2/2) before any training | Avoids choosing a favourable split |
| 2026-12-30 | The gate reads the message text only, not the source or earlier messages | Simple and explainable; source is used in the trust formula. Limitation: weaker on gradual attacks |
| 2026-12-30 | Attack wording: code templates plus rewriting by local Qwen2.5-1.5B, with benign twins from the same pipeline | Stops generator style and rare canary words becoming shortcuts. Templates are written with AI help, and this will be disclosed |
| 2026-12-30 | Keep loss, hard and soft, is masked on generated messages | They have no dataset keep label; masking both keeps the control comparison fair |
| 2026-12-30 | Phase 1 workers start while Kartik reviews Phase 0 | Saves time; his findings are applied to running work |
