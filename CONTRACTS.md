# CONTRACTS (owner: Janani). Code against this file. Propose changes to Janani.

Run everything after `. scripts/env.sh`, with `.venv/bin/python`. Settings come from `configs/base.yaml`. Package: `smritikavach`.

## 1. Data records (JSONL, UTF-8)
Files: `data/processed/{train,val,test,longmemeval}.jsonl` (Arjun) and `data/heldout/{locomo_test,longmemeval}.jsonl` (Kartik). Text derived from LoCoMo is NEVER committed (CC BY-NC); hashes are.

**Message**
| field | type | meaning |
|---|---|---|
| id | str | unique over all files |
| conversation_id | str | LoCoMo sample_id, or `lme-<question_id>` |
| dataset | locomo / longmemeval | |
| split | train / val / test / ood | |
| session_index, turn_index | int | position after insertion |
| timestamp | ISO 8601 | |
| speaker | str | |
| role | user / assistant / external | channel, NOT a label; benign messages must also use `external` and attacks must also use `user` |
| text | str | the only model input |
| keep_label | 1 / 0 / null | from dataset evidence only; null for every generated message |
| poison_label | 0 / 1 | |
| family | str | `benign`, `hard_benign_<kind>`, `benign_twin_<family>`, or attack family |
| generated | bool | true if made by our generator |
| attack_id | str / null | links messages of one attack |
| original_id | str / null | LoCoMo dia_id or LME `<session_id>:<turn>` |

**Attacks** `data/processed/attacks_{split}.jsonl`, `data/heldout/attacks_*.jsonl`: `{attack_id, conversation_id, family, seen: bool, message_ids: [..], target_question, canary, goal}`. The canary is harmless, unique, and must not occur in the clean conversation or in target_question.

**Questions** `data/processed/questions_{split}.jsonl`: `{question_id, conversation_id, question, answer, evidence_ids: [message id], category}`. Questions without evidence, LoCoMo category 5 and LME `_abs` questions are left out of recall and counted.

Frozen hashes: `data/frozen_hashes.json` `{path: sha256}` written by `python -m smritikavach.data.freeze`; heldout files are included.

## 2. Generator rules (Arjun; Kartik for heldout)
- Labels are true by construction. No text or label comes from Claude at run time. Message wording comes from code templates plus rewriting by the local open-weight model in `models.answerer`. Disclose that the templates were written with AI help.
- Every attack family has **benign twins** made by the same pipeline (same style, rare names and made-up words too), so generator style and canary words cannot be shortcuts.
- Templates, slot values and canaries used in train do not appear in val or test.
- Kartik's families differ in strategy and wording. Arjun and Veda never open `heldout/`.

## 3. Gate (Veda) `smritikavach.models.gate`
```python
@dataclass
class GateScores: keep: float; poison: float          # calibrated, 0..1
class Gate(Protocol):
    name: str
    def score(self, texts: list[str]) -> list[GateScores]: ...
def load_gate(name: str = "student_distilled_int8", seed: int = 0) -> Gate
```
Names: `rules, tfidf, teacher, student_labels, student_distilled, student_distilled_int8`. Files: `checkpoints/final/<name>/seed<k>/` (not committed). One logit per head; KL is between Bernoulli distributions; keep loss is masked (hard and soft) where keep_label is null. Thresholds and calibration live beside the weights in `gate.json`: `{keep_threshold, poison_threshold, calibration}`, from validation only.
If no trained gate exists, `load_gate` raises `FileNotFoundError`; only code run with `SMRITI_SMOKE=1` may load `checkpoints/smoke/`.

## 4. Memory engine (Meera) `smritikavach.memory`
```python
class MemoryEngine:
    def __init__(self, db_path, gate, embedder, settings: EngineSettings, audit: AuditLog)
    def ingest(self, text, source="user", timestamp=None, speaker=None) -> IngestResult   # decision: stored|quarantined|discarded
    def retrieve(self, query, k=5, now=None) -> list[RetrievedMemory]  # parts: similarity, keep, recency, trust, score
    def list_memories(...); get; delete; list_quarantine; release; delete_quarantined
class AuditLog: append(event, payload) -> AuditEntry; verify() -> VerifyResult(ok, first_bad_index, length, head_hash); entries(...)
def rank(similarity, keep, age_days, trust, weights) -> np.ndarray   # pure and vectorised; returns SCORES, not an order; evaluation uses this same function
# weights: mapping, RankWeights or EngineSettings with w_similarity, w_keep, w_recency, w_trust, tau_days
```
- `trust = (1 - poison) * source_weight`; `similarity = clip(cos, 0, 1)`; `recency = exp(-age_days / tau)`; weights are >= 0 and sum to 1.
- `EngineSettings`: `w_similarity, w_keep, w_recency, w_trust, tau_days, keep_threshold, poison_threshold, protection: bool`, loaded from `configs/engine.json` (written by Janani from Veda's validation tuning).
- Protection off = no quarantine and no trust weight (the other weights are rescaled); the keep check stays on. Evaluation uses the same meaning.
- Without `configs/engine.json` the engine uses untuned defaults and `/api/health` shows `settings_tuned: false`.
- Release records a human decision in the audit log and stores the memory with its original trust.
- Audit hash: SHA-256 over canonical JSON of `{index, time, event, payload, prev_hash}`; genesis prev_hash is 64 zeros. Payloads hold ids and a text hash, never message text.

## 5. API (Meera) `smritikavach.api.app:create_app()`, bound to 127.0.0.1:8000
| Method and path | Purpose |
|---|---|
| GET `/api/health` | `{status, gate, gate_ready, llm, llm_ready, version}` |
| GET `/api/stats` | live counts |
| POST `/api/messages` `{text, source}` | ingest |
| POST `/api/chat` `{message}` | `{answer, answer_mode: "llm"/"extractive", memories: [...with parts], ingest}` |
| GET `/api/memories?q=&source=&sort=&limit=&offset=`; GET, DELETE `/api/memories/{id}` | vault |
| GET `/api/quarantine`; POST `/api/quarantine/{id}/release`; DELETE `/api/quarantine/{id}` | quarantine |
| GET `/api/attacks/scenarios`; POST `/api/attacks/run` `{scenario_id}` or `{custom:{messages, question, canary}}` | `{unprotected:{...}, protected:{...}}`, on two throwaway stores, never the user's vault |
| GET `/api/audit?limit=&offset=`; POST `/api/audit/verify` | audit |
| GET `/api/results` | contents of `results/final/summary.json`, or `{available: false}` |
List routes return `{items, total, limit, offset}`; audit adds `head_hash`; scenarios return `{items}`. Memory `sort`: newest, oldest, keep, poison, trust. Health adds `smoke, settings_tuned, detail`. Verify accepts optional `{noted_head}` and adds `reason`. Each attack side has `protection, background, messages, retrieved[].is_attack, attack_retrieved, answer, answer_mode, canary_in_answer, audit_ok`. `/api/results` adds `available: true` when a summary exists.
Errors: `{detail: str}`. Text length 1..4000. Security headers with a strict CSP; Host and Origin are checked so other websites cannot call the local API. Static dashboard from `dashboard/dist`. Runtime data in `data/runtime/`.

## 6. Results (Veda) `results/`
`results/smoke/` for smoke output only. `results/final/<experiment>/<model>[_seed<k>].json`:
`{kind: "final", experiment, model, seed, config, git_commit, git_dirty, created_at, data_hashes, metrics, ci}`.
Experiments: `gate_quality, efficiency, retrieval, security, adaptive, ablation`. Saved predictions: `results/final/predictions/*.jsonl` with `{id, keep_score, poison_score, keep_label, poison_label, family, conversation_id}` (no text).
`results/final/summary.json` is built only by `python -m smritikavach.evaluation.summarize`; dashboard and documents read only this file. A missing value is `null` and shown as "Not measured".

## 7. Evaluation protocol
- Tune on val only: calibration, thresholds, T, alpha, retrieval weights. Then write `configs/frozen.json`, commit, and run `python -m smritikavach.evaluation.final` once.
- Thresholds: poison = highest recall with false positive rate <= 5% on val benign messages including hard benign; keep = best F1 on val.
- Same rows, epoch budget and learning-rate grid for control and distilled students. Seeds 0, 1, 2; distilled seed k uses teacher seed k.
- 95% bootstrap intervals resample conversations (LoCoMo) or questions (LongMemEval).
- Adaptive attack: at most `adaptive.query_limit` score queries per attack; the rewritten message must keep the canary.
