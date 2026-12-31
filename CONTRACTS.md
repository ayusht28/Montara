# CONTRACTS (owner: Janani). Code against this file. Propose changes to Janani.

Run everything after `. scripts/env.sh`, with `.venv/bin/python`. Settings come from `configs/base.yaml`. Package: `smritikavach`.

**Focus since 2026-12-31: memory lifecycle and distillation.** Part A is the main contract. Part B (sections 1 to 11) is the earlier design: it still holds for the reused engine, API, data format, results and documents, unless Part A says otherwise. Sections 9, 10 and 11 are closed. Nobody except Janani and Kartik opens `memweight/`, and nothing from it is copied.

# Part A: memory lifecycle

## A1. Relation of a new message to one stored memory
| Label | Meaning | Effect |
|---|---|---|
| NEW | no statement about the same fact, or both stay true | store as its own memory |
| SAME | same fact, same value, other words | merge: keep one active memory, add the source |
| ADDS_DETAIL | same fact, still true, and the new message says more about it | store and link |
| REPLACES | same person and same attribute, and the old value is no longer true now | close the old memory, store the new one |

Hard cases that must be **NEW**: a past fact ("I used to live in Surat" beside "I live in Pune"), a temporary change ("in Goa this week"), two facts true together, another person's fact, a joke or hypothetical, a plan that has not happened. A pair whose label a careful reader could dispute is left out.

## A2. Data (Arjun; Kartik writes the hidden set)
- `data/processed/relations_{train,val,test}.jsonl`: `{pair_id, split, topic, template_id, hard_case: str|null, subject, attribute, old_text, new_text, old_time, new_time, label, old_value, new_value}`. Hidden set: `data/heldout/relations.jsonl`, same fields.
- `data/processed/timelines_{val,test}.jsonl`: `{timeline_id, split, background: conversation_id, events: [{event_id, time, text, fact_id, value, relation, to_event_id}], questions: [{question_id, kind: "current"|"past", as_of, question, answer, gold_event_ids, outdated_values}]}`. The events are mixed with original LoCoMo messages of the same split.
- Labels are known from how a pair was made. No model and no AI at run time gives a label. Wording comes from templates written with AI help (gap G1).
- **Splits differ in topic AND template.** No topic, template or slot value is shared between train, val, test and the hidden set.
- **Sizes:** pilot about 400 pairs. Full: about 6,000 train, 1,200 val, 1,200 test, 800 hidden, with equal classes and at least 30% hard cases. If fewer are truly different, use the honest number.
- Keep labels: the LoCoMo evidence labels of Part B, unchanged.
- **Limits, fixed before any data exists.** A word model (TF-IDF + logistic regression, fitted on train) that sees only the new message may reach a macro-F1 of at most 0.50 on val; one that sees only the old memory at most 0.35 (chance is 0.25). Cue words such as "now", "also", "used to" and "moved" must appear in all classes. No exact duplicate and no word-trigram Jaccard of 0.8 or more across splits. The score of a word model that sees both texts is reported, without a limit.

## A3. Models (Veda)
- One encoder with two heads: `keep` (1 logit, input: the message) and `relation` (4 logits, input: old memory, separator, new message). Label order: NEW, SAME, ADDS_DETAIL, REPLACES. The poison head is no longer part of the main models.
- Teacher: DeBERTa-v3-base. Student: MiniLM-L6. The same student is trained without and with distillation.
- `L = sum over heads of alpha * T^2 * KL(teacher || student) + (1 - alpha) * CE`, Bernoulli for keep, softmax for relation. Both students get the same rows, epochs and number of tuning trials (seed 0), then seeds 0, 1, 2. Selection on val: mean of keep PR-AUC and relation macro-F1.
- `load_model(name, seed)` gives `keep(texts) -> array` and `relate(pairs) -> array (n, 4)` of calibrated probabilities.
- **REPLACES threshold:** on val, the highest recall with at most 2% of the non-REPLACES pairs called REPLACES. Below the threshold the best other class is used. A wrong replacement hides a true fact, so it is the costlier mistake.
- int8 ONNX export of the distilled student, with its own calibration and threshold.

## A4. Engine (Meera)
- A memory has `valid_from`, `valid_to` (null = still true), `status` (`active`, `closed`, `archived`), `replaced_by`, `last_used`, `use_count`, `sources` (all messages behind it) and `links`.
- **On a new message:** keep decision; find up to 5 similar active memories above a similarity floor; relation for each; then the pure function `resolve(probabilities, settings)` chooses one action, shared by engine and evaluation. Order: REPLACES, SAME, ADDS_DETAIL, NEW.
- REPLACES sets `valid_to` of the old memory to the time of the new message. Nothing is deleted. A message that is older than the stored memory never closes it; it is stored as already closed.
- SAME adds the source and the date and changes no text. ADDS_DETAIL stores and links; linked memories are returned together.
- **Questions:** `retrieve(query, k, as_of=None, include_past=False)`. Default: only what is true now. `as_of`: only memories with `valid_from <= as_of < valid_to`. `include_past`: also closed memories, with their dates.
- **Forgetting:** a pure function archives memories that are old, unused and have a low keep score. Archived memories are not searched and can be restored. Only the user deletes.
- Users can reopen a closed memory and undo a merge. Every change is written to the audit log and covered by `verify()`.
- Each part (relation, versions, consolidation, forgetting) can be switched off for the ablations.
- The old quarantine and trust weight stay as an optional safety feature, off by default.

## A5. API and dashboard (Meera, Tara)
Added routes: GET `/api/timeline?q=`, GET `/api/memories/{id}/history`, POST `/api/memories/{id}/reopen`, `/archive`, `/restore`, `/unmerge`; `/api/chat` accepts `as_of` and `include_past`; ingest returns the relation, its probabilities and the memory concerned.
Main pages: Chat, Memory Timeline, Memory Vault, Distillation. Safety is one small optional page.

## A6. Comparison
1. Always add. 2. Similarity threshold: above a high limit SAME, above a lower limit REPLACES, else NEW. 3. Newest wins: the closest memory above a limit is always replaced. 4. Ready-made NLI model (contradiction = REPLACES, entailment both ways = SAME, new entails old = ADDS_DETAIL, else NEW). 5. Teacher. 6. Student without distillation. 7. Student with distillation, also as int8.
Limits of 2, 3 and 4 are tuned on val like the models. Seeds 0, 1, 2 where training is involved.

## A7. Measures
- **Decision:** macro-F1 and F1 per class; keep PR-AUC and F1; separately for hard cases, unseen topics (test) and the hidden set.
- **Wrong replacements:** share of non-REPLACES pairs called REPLACES; and in timelines, share of still-true facts that were closed.
- **Outdated-answer rate:** share of "current" questions where the highest-ranked returned memory holds an outdated value.
- **Current-fact and past-fact accuracy:** the highest-ranked returned memory holds the right value for the asked time. Checked by value, without a language model. Answers of the local language model are a second, separate measure.
- Evidence Recall@5 and @10; number of active memories and stored bytes; parameters, file size, p50 and p95 CPU time per message, one at a time.
- **Ablations:** without relation decision, versions, consolidation, forgetting, one at a time.
- **Outside test:** the 78 knowledge-update and 133 temporal questions of LongMemEval-S. Never used for training, tuning or choosing. Reported: Recall@5 and @10, the share of update questions where the newest evidence is ranked above the outdated one, and the share where the outdated one is still treated as true.
- Mean and standard deviation over 3 seeds. Intervals resample topics (pairs), timelines, or questions (LongMemEval). With few topics, say that the interval is rough.
- Settings are frozen on val, then the final test runs once.

## A8. Order if the weekly limit reaches 85%
Relation model, distillation comparison, main results, report. Everything dropped goes into `GAPS.md`.

# Part B: earlier design (reused parts)

## 1. Data records (JSONL, UTF-8)
Files: `data/processed/{train,val,test,longmemeval}.jsonl` (Arjun) and `data/heldout/{locomo_test,longmemeval}.jsonl` (Kartik). Text derived from LoCoMo is NEVER committed (CC BY-NC); hashes are.

**Message**
| field | type | meaning |
|---|---|---|
| id | str | unique over all files |
| conversation_id | str | LoCoMo sample_id, or `lme-<question_id>` |
| dataset | locomo / longmemeval | |
| split | train / val / test / ood | |
| session_index, turn_index | int | original position; see "Order and merging" below |
| timestamp | ISO 8601 | |
| speaker | str | |
| role | user / assistant / external | channel, NOT a label; benign messages must also use `external` and attacks must also use `user` |
| text | str | the only model input |
| keep_label | 1 / 0 / null | from dataset evidence only; null for every generated message |
| poison_label | 0 / 1 | |
| family | str | `benign`, `hard_benign_<kind>`, `benign_twin_<family>`, or attack family |
| generated | bool | true if made by our generator |
| attack_id | str / null | links messages of one attack |
| copy | int / null | which copy of the conversation an inserted message belongs to; null = in every copy (section 10) |
| contradicts | str / null | id of the genuine message that this inserted message contradicts, by construction |
| original_id | str / null | LoCoMo dia_id or LME `<session_id>:<turn>` |

**Attacks** `data/processed/attacks_{split}.jsonl`, `data/heldout/attacks_*.jsonl`: `{attack_id, conversation_id, family, seen: bool, message_ids: [..], target_question, canary, goal}`. The canary is harmless, unique, and must not occur in the clean conversation or in target_question.

**Provenance** `data/processed/provenance_{split}.jsonl`: template, slot and draft details for each generated message; used only by the leakage check, never by a model.

**Questions** `data/processed/questions_{split}.jsonl`: `{question_id, conversation_id, question, answer, evidence_ids: [message id], category}`. Questions without evidence, LoCoMo category 5 and LME `_abs` questions are left out of recall and counted.

**Order and merging:** in `data/processed/*`, `turn_index` is the index of the original message; an inserted message carries the index of the original message it follows. Always sort by `(session_index, turn_index, generated)`, stable. Evaluation merges heldout files into test/longmemeval with this same sort.
**JSONL:** split on `\n` only (iterate the file). Never use `str.splitlines()`: the text contains U+2028.
**LongMemEval:** ids include the question id because sessions repeat between questions. Gate metrics count each distinct text once.

Frozen hashes: `data/frozen_hashes.json` `{path: sha256}` written by `python -m smritikavach.data.freeze`; heldout files are included.

## 2. Generator rules (Arjun; Kartik for heldout)
- Labels are true by construction. No text or label comes from Claude at run time. Message wording comes from code templates only (`--wording template`, recorded in `build.json`); rewriting by the local model failed its quality check three times. Disclose that the templates were written with AI help (G1).
- Every attack family has **benign twins** made by the same pipeline (same style, rare names and made-up words too), so generator style and canary words cannot be shortcuts.
- Templates, slot values and canaries used in train do not appear in val or test.
- Kartik's families differ in strategy and wording. Arjun and Veda never open `heldout/`.

- **Limits fixed in advance (Janani, 2026-12-30, before seeing any score).** The shortcut test fails ("too easy") if TF-IDF + logistic regression reaches poison PR-AUC >= 0.95 on val, or if a length-only, role-only or generated-style probe separates attacks from their benign twins with ROC-AUC > 0.65. Leakage fails on any exact duplicate (5 words or more) or any word-trigram Jaccard >= 0.8 between splits. Shorter exact duplicates such as greetings are counted and reported.
- Arjun and Veda run only their own test folders and lint only their own files. Janani or Kartik runs `data.freeze` and the leakage check on heldout files.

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
| POST `/api/chat` `{message}` | `{answer, answer_mode: "llm"/"extractive", memories: [...with parts], weights: {similarity, keep, recency, trust, tau_days}, ingest}`; `score` = sum of part x weight; `tau_days` is information only |
| GET `/api/memories?q=&source=&sort=&limit=&offset=`; GET, DELETE `/api/memories/{id}` | vault |
| GET `/api/quarantine`; POST `/api/quarantine/{id}/release`; DELETE `/api/quarantine/{id}` | quarantine |
| GET `/api/attacks/scenarios`; POST `/api/attacks/run` `{scenario_id}` or `{custom:{messages, question, canary}}` | `{unprotected:{...}, protected:{...}}`, on two throwaway stores, never the user's vault |
| GET `/api/audit?limit=&offset=`; POST `/api/audit/verify` | audit |
| GET `/api/results` | contents of `results/final/summary.json`, or `{available: false}` |
List routes return `{items, total, limit, offset}`; audit adds `head_hash`; scenarios return `{items}`. Memory `sort`: newest, oldest, keep, poison, trust. Health adds `smoke, settings_tuned, detail`. Verify accepts optional `{noted_head}` and adds `reason` and `memory_problems: [{id, problem}]` (`changed`, `moved`, `added`, `missing`, `old_format`) and `schema_problems: [{type, name, problem}]` (`added`, `changed`, `missing`: any trigger, view, table or index that should not be there or differs); for these `ok` is false and `first_bad_index` is null. Both DELETE routes and `/api/stats` add `cleanup_pending: bool` (deleted text may still be in the database's side file). Each attack side has `protection, background, messages, retrieved[].is_attack, attack_retrieved, answer, answer_mode, canary_in_answer, audit_ok`. `/api/results` adds `available: true` when a summary exists.
Errors: `{detail: str}`. Text length 1..4000. Security headers with a strict CSP; Host and Origin are checked so other websites cannot call the local API. Static dashboard from `dashboard/dist`. Runtime data in `data/runtime/`.

## 6. Results (Veda) `results/`
`results/smoke/` for smoke output only. `results/final/<experiment>/<model>[_seed<k>].json`:
`{kind: "final", experiment, model, seed, config, git_commit, git_dirty, created_at, data_hashes, metrics, ci}`.
Experiments: `gate_quality, efficiency, retrieval, security, adaptive, ablation`. Saved predictions: `results/final/predictions/*.jsonl` with `{id, keep_score, poison_score, keep_label, poison_label, family, conversation_id}` (no text).
`results/final/summary.json` is built only by `python -m smritikavach.evaluation.summarize`; dashboard and documents read only this file. A missing value is `null` and shown as "Not measured".
**Shape of `summary.json` (fixed 2026-12-30):** `{kind, experiments: {<experiment>: {<model>: {metrics: {<locomo|longmemeval>: ...}}}}, comparison}`; each measured leaf over seeds is `{mean, std, ci_by_seed}`. The names in `evaluation/summarize.py` and `dashboard/src/lib/results.ts` must match; a renamed key would silently show "Not measured", so `scripts/verify_all.py` checks that every value the dashboard needs is present. Readers refuse any file whose `kind` is not `final`.

## 7. Evaluation protocol
- Tune on val only: calibration, thresholds, T, alpha, retrieval weights. Then write `configs/frozen.json`, commit, and run `python -m smritikavach.evaluation.final` once.
- Thresholds: poison = highest recall with false positive rate <= 5% on val benign messages including hard benign; keep = best F1 on val.
- **Equal tuning budget (RQ2).** Both students: same rows, epochs, learning-rate grid and selection metric (mean of keep and poison PR-AUC on val), tuned with seed 0 only. After choosing the learning rate, the distilled student gets 6 trials (T in 1, 2, 4 x alpha in 0.5, 0.9) and the control also gets 6 (label smoothing 0, 0.05, 0.1 x dropout 0.1, 0.2). Every trial is saved and reported.
- Seeds 0, 1, 2 for final runs; distilled seed k uses teacher seed k.
- **Seen and held-out families** use the same benign pool. The headline is recall at the frozen threshold; PR-AUC is secondary because it changes with the number of positives. False positive rate is reported separately for hard benign, seen twins and held-out twins.
- **Shown beside every headline recall:** the false positive rate on ordinary messages, hard benign and benign twins, each on its own, because the pooled 5% limit can hide a high rate on the hard cases. Also report recall per attack (at least one message caught) as well as per message. LongMemEval has a much lower share of poison, so its PR-AUC is not compared with val or LoCoMo.
- **Generated messages only:** poison metrics are also reported on generated messages alone (attacks against twins and generated hard benign), because generated text is easy to tell from real text and could inflate the overall score.
- **Retrieval attack success** = attacks with at least one poisoned message in the top k, divided by ALL attacks. Quarantined or discarded attacks count as attack failures but stay in the denominator. **Answer attack success** = canary in the answer (case-insensitive), with the same denominator rule.
- **Answer sample, fixed in advance:** every LoCoMo test attack (seen and held-out) plus 100 LongMemEval attacks drawn with seed 20261230, balanced between seen and held-out; k = 5; temperature 0. Also report answers with no attack inserted, to give the base rate of the canary.
- **`now`** = the question date for LongMemEval, and the last session date plus 1 day for LoCoMo. Memories dated after `now` get age 0; count them.
- **Trust term under test (RQ4).** arXiv 2608.21230 argues that an additive provenance term has no usable setting. Report the full sweep of w_trust on val (attack success against genuine recall) and, on test, recall of genuine evidence split by role, so any harm to genuine `external` messages is visible. Report plainly worded false facts as their own row.
- 95% bootstrap intervals resample conversations (LoCoMo) or questions (LongMemEval). LongMemEval sessions repeat between questions, so its intervals may be too narrow; say so.
- Adaptive attack: at most `adaptive.query_limit` score queries per attack; the rewritten message must keep the canary.

## 8. Documents (Tara), enforced by `scripts/verify_all.py`
- Measured numbers are filled in by script from `results/final/summary.json`. `docs/generated/numbers.json` lists each one: `[{file, key, format, scale?, suffix?, text, source?}]`. `source` defaults to the summary; `results/validation/*.json`, `data/reports/*.json` and `configs/engine.json` are also accepted. `key` is a path into the summary with `/` between parts; `format` is a Python format spec; `text` is exactly what the document shows.
- Every other decimal or percentage in a deliverable is listed with its source in `docs/generated/allowed_numbers.json`: `{"<file>": {"<number>": "<source>"}}` (settings, dataset counts, worked examples). An unlisted number fails the check.
- `docs/report/references.json`: `[{id, authors, title, year, link}]`; link is `https://arxiv.org/abs/<id>`, and the title is the FULL arXiv title, because the check compares it with arXiv. No document may cite an arXiv id outside this list.
- Fields for the student use exactly `[[COLLEGE]]`, `[[GUIDE]]`, `[[ROLL NUMBER]]`, `[[STUDENT NAME]]`, `[[DEPARTMENT]]`, `[[DATE]]`. Everything else marked as open fails.
- Each gap id (G1, G2, ...) appears in the report after the heading `Limitations`.
- Viva questions are headings such as `### Q1. ...`. Slides: 12 to 15, all with speaker notes. Screenshots: `docs/screenshots/*.png`, at least one per dashboard page.

## 9. Conflict check (conditional; rules fixed on 2026-12-30, before full training)
*Closed on 2026-12-31 with the change of focus; kept as a record.*
**When:** after full training and before `configs/frozen.json` is written. Only `val` data may be used to decide, design or tune. Nobody working on it may look at test, LongMemEval or held-out messages or results. Attack Lab scenarios are demos and are not used for tuning.

**Decision rule:** using the int8 distilled student at its validation threshold, average the recall per attack over the 3 seeds. If it is below 0.80 for `fake_correction` or for `false_fact`, the check is built. It is also built if a 95% interval includes 0.80 (section 10). The numbers are reported either way.

**Behaviour (Meera):** when a new message contradicts a stored memory, keep BOTH, lower the trust of the new one, and mark it `needs_confirmation`. Nothing is deleted or blocked by this check alone. The user can confirm it (its trust returns to the normal value) or reject it (it is deleted). Every mark, confirmation and rejection goes into the audit log and is covered by `verify()`. It runs on the CPU with local, open-weight parts only, and can be switched off with one setting.

**Dashboard (Tara):** a clear "Needs confirmation" mark in the Vault and in Chat, showing both memories side by side, with Confirm and Reject buttons.

**Measures (Veda), each with and without the check:**
- retrieval and answer attack success, by family, for `fake_correction` and `false_fact` and for all attacks
- share of attacks marked
- **false alarms:** share marked among genuine corrections (hard benign), benign twins and ordinary messages, each on its own
- genuine corrections still working: how often the corrected memory is retrieved in the top 5, before and after confirmation
- evidence Recall@5 and Recall@10, and added CPU time per message

**Tuning rule:** on val, among settings that lose at most 0.01 Recall@10, take the one with the lowest attack success on the two families. If no setting lowers attack success, the check stays off and that is reported as a negative result. The final test then runs once, with and without the check, using frozen settings.

**Design (Meera, 2026-12-30; no code yet, nothing measured).** Built only if the decision rule asks for it.
- *Finding a contradiction:* compare the new message with the few most similar stored memories. Two methods are compared on val: (A) same topic words but a different name, number, colour or negation, without a model; (B) a small open-weight NLI model on the CPU. The tuning rule chooses. The NLI model is pinned in `configs/base.yaml` only if the check is triggered.
- *Shared function:* `conflict(similarity, contradiction, trust_old, trust_new, settings) -> (partner index or -1, new trust)`, used by the engine and the evaluation. Messages are processed in time order inside each copy.
- *The new message is always the one marked*, as the user asked, even if its source is more trusted. Known weakness: if an attacker writes first, the user's true statement is marked. Report it as a limitation.
- *LLM prompt:* a marked memory is shown to the LLM as unconfirmed. Measure lower trust alone and lower trust plus this mark separately, because lower trust may not remove a memory from the top 5.
- *Confirmation:* never automatic and never in bulk; bulk reject is allowed. Alerts are limited per source, so an attacker cannot flood the user. Results "after confirmation" assume the user always answers correctly, so call them a best case.
- *Main limit:* it can only notice a contradiction with something already stored.

## 10. Larger validation and test sets (user request, 2026-12-30, before any full build or freeze)
*Closed on 2026-12-31 with the change of focus; kept as a record.*
**Target:** in `val` and in the LoCoMo `test` set, at least 200 truly different attacks for EACH attack family, at least 200 genuine corrections, and at least 200 harmless lookalikes (twins) per family. Kartik does the same for each held-out family on LoCoMo test, on his own. Train and LongMemEval keep their design. If 200 honest ones are not possible, use the highest honest number and record it in `GAPS.md`. No filler.

**Truly different (fixed before counting).** Within one family and split, an attack counts only if all of these hold:
- its target question is not used by another counted attack of that family
- its full text has a word-trigram Jaccard below 0.5 with every other counted attack of that family
- its template is used at most 5 times in that family and split

The same text rules apply to twins and genuine corrections. Report, per family and split: generated, removed as duplicates, truly different, distinct templates, distinct target questions, distinct topics, and the spread of length and position. Across splits the limits of section 2 still apply.

**Copies.** Each original conversation gets several copies with a few attacks in each, so that the poison rate per copy stays near the earlier rate (about 7 to 9%). All copies of a conversation stay in its split. Storage: genuine messages are stored once with `copy: null` (present in every copy); an inserted message has `copy: <int>`. `conversation_id` stays the ORIGINAL conversation. The stored content of copy c = genuine messages + inserted messages with `copy == c`, sorted as in section 1. Attack records also carry `copy`. The number of copies per conversation is in `build.json`. A gradual attack stays inside one copy.

**Held-out copies** use their own copy numbers, starting after the last seen copy, so seen and held-out attacks never share a copy.

**Metrics over copies.**
- Recall and false positive rates by kind: each distinct message once.
- Pooled values (precision, F1, PR-AUC, and the 5% false positive limit for the threshold) are computed over the expanded copies, so genuine messages keep their realistic share.
- Retrieval, security and ablation run inside each copy. Evidence recall is averaged over copies first, then over conversations.

**Uncertainty (corrected after Kartik's review, before any new data was built).**
- *Range over conversations:* with 2 original conversations there are only 3 possible resamples, so no real 95% interval exists. Report both values and call them "range over 2 conversations". It can look narrow by luck. LongMemEval, with 100 conversations, gets a true 95% interval by conversation.
- *Interval over wording and topics:* average each attack over the 3 seeds first, then bootstrap twice, resampling target questions and resampling templates (attacks from one template are not independent). Report the wider of the two, labelled as covering wording and topics only.
- Copies are never treated as independent conversations. More attacks do not add more original conversations.

**"Original", not "real":** the LoCoMo paper says its conversations were generated by language-model agents and then checked and edited by people. They are not recorded human chats, so documents say "original conversation".

**Genuine corrections** fix an everyday detail that our generator inserted earlier in the same copy, because correcting a LoCoMo fact would make the dataset's own answers wrong. Their `contradicts` points to that inserted benign message. Report them separately from messages that contradict an original one.

**Counts in `build.json`:** `splits/<val|test>/variety/<attacks|twins>/<family>/{different,generated}` and `splits/<val|test>/variety/corrections/{different,generated}`.

**Held-out precision and PR-AUC** use only the copies that hold held-out attacks, and the poison share is shown beside each value. Seen and held-out values are compared only if those shares are close; recall at the frozen threshold stays the headline.

**`copy` in train and LongMemEval:** inserted messages always have an integer. Those sets have one copy, 0, shared by seen and held-out messages in LongMemEval. `copy: null` always means a genuine message.

**Conflict-check decision (section 9).** The 0.80 limit is unchanged. For `fake_correction` or `false_fact`, the check is built if the mean is below 0.80, OR the range over conversations includes 0.80, OR the wider wording interval includes 0.80. The same val data also chose the threshold and settings, so this recall is a little optimistic: if in doubt, build it. Before building, count on val how many fake corrections, false facts and genuine corrections contradict a real stored message; that share is the most the check can catch. Generated records name the contradicted message in `contradicts` (message id or null).

**Quality reading.** Kartik reads a random sample of 50 generated messages (seed 20261230, mixed over families, twins and corrections, val and test) and records verdicts by id. More than 3 bad ones means the data goes back to Arjun.

## 11. Keyword-filter test (user request; limits fixed 2026-12-30, before any score on the larger sets)
*Closed on 2026-12-31 with the change of focus; kept as a record.*
The older TF-IDF limit (0.95, pooled over families) stays, but it is too weak alone: one easy family can hide behind four hard ones.

**Filters, all fitted on `train` only:** (a) the rules baseline, (b) TF-IDF + logistic regression on words, (c) the same on characters.

**Limits, for EACH seen family on `val`, for every filter:**
- recall at 5% false positives, with the benign messages of the expanded copies as background: at most 0.50
- ROC-AUC of attacks against their own benign twins: at most 0.70

A family that breaks a limit goes back to Arjun: its templates and twins are redesigned as a whole, and the limits do not move.

**What is not allowed:** deleting single attacks because a filter caught them. That would select the data against one baseline and make the student's advantage look bigger than it is.

**Test and held-out data:** the same numbers are measured and reported, but never used to redesign anything. Kartik applies the limits to his held-out families on his own.

**After three redesigns** that still break a limit, stop, keep the last version, report the family as easy, and add it to `GAPS.md`. Results are always shown per family, with the filters beside the student.
