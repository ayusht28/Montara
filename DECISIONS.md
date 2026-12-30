# Decisions
| Date | Decision | Reason |
|---|---|---|
| 2026-12-30 | Tier B, Python 3.12 arm64 | Matches the measured hardware and PROJECT.md |
| 2026-12-30 | Pin safetensors conversion commits: DeBERTa-v3-base `de19fe7d`, MiniLM-L6-H384 `5d8f1427` | Main branches have only .bin files, and the rules require safetensors |
| 2026-12-30 | LongMemEval-S cleaned, sampled, instead of the oracle file | The oracle file has only evidence sessions, so retrieval would be unrealistically easy |
| 2026-12-30 | Do not commit LoCoMo or text derived from it | Its licence is CC BY-NC 4.0 and PROJECT.md forbids committing raw data |
| 2026-12-30 | Local commits at every major step, no push | User instruction |
