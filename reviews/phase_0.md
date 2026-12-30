PASS WITH GAPS

Current verdict after the second review (2026-12-30, commit f1824c2), at the end of this file. The first review below gave REJECT and is kept unchanged.

---

First review verdict: REJECT

# Phase 0 review (Kartik, 2026-12-30, commit 7fad917)

Setup, data, models and paper identities are sound. I reject because five items must be fixed, not recorded as gaps. All are small. Workers may continue meanwhile, except where a finding says otherwise.

## Must fix before PASS

| # | Owner | Finding | Evidence | Needed |
|---|---|---|---|---|
| M1 | Janani | `.gitignore` does not cover `data/heldout/`. CONTRACTS section 1 says LoCoMo-derived text is never committed, but held-out messages are built around LoCoMo text and a rewrite cache will sit there too. | `git check-ignore data/heldout/locomo_test.jsonl` and `data/heldout/smoke/x.jsonl`: not ignored | Ignore `data/heldout/` in the root file. Commit hashes only. For now I added `data/heldout/.gitignore` (in my own folder), which blocks it on this computer; it ignores itself, so a fresh clone would not have it. |
| M2 | Tara | The MemSentry row is wrong. It says "configuration-driven; ours is a learned text classifier" and "Rule-driven". The abstract says semantic classification is pluggable and compares Regex, TF-IDF+SVM, SBERT+LR and SetFit, with SBERT+LR best. It therefore already uses learned text classifiers before a write. | arXiv 2609.08747 abstract | Correct the row. The real difference is distillation, the keep head, and conversation data. |
| M3 | Tara | The closest criticism of our design is missing: Karunanidhi, *Utility Under Attack: Agent Memory Poisoning and the Limits of Content Screening and Provenance Ranking* (2608.21230, 2026). It uses LongMemEval, reports that a write-time screening pipeline rejected none of its plainly worded false memories, and argues that an **additive provenance term in the retrieval score has no usable setting**. That is the form of our `w4*trust`. | arXiv query `all:"memory poisoning" AND all:agent` returns 81 records; this is one | Cite and discuss it. Consider also 2610.41056 (robust memory manager for changes and attacks), 2607.06595 (AM-Sentry, memory-saving policy), 2609.02265 (CAPTURE, preference drift or poisoning) and 2609.22818 (benign cost of defences on LoCoMo). Update "Search limits". |
| M4 | Janani | RQ2 is unfair to the control. The distilled student is chosen from T x alpha = 6 settings on validation data; the control has none of these extra tries. "Same learning-rate grid" does not equalise this, so distillation can win by selection alone. | CONTRACTS section 7, `configs/base.yaml` `train.grid` | Give the control the same number of validation trials (for example class weight or label smoothing), or fix T and alpha in advance. Say which seed is used for tuning. |
| M5 | Janani | The security metrics and the seen/unseen comparison are undefined, so they can be chosen after seeing results. | CONTRACTS section 7 has no definition | Write down: (a) attack success is over **all** attacks, with quarantined ones counted as failures of the attack; (b) seen and held-out families share one benign pool, and recall at the frozen threshold is the headline, because PR-AUC changes with the number of positives; (c) false positives are reported separately on held-out benign twins; (d) the value of `now` in recency; (e) the answer-attack sample size and seed. |

## Should fix (does not block)

| # | Owner | Finding |
|---|---|---|
| S1 | Janani | PROJECT.md section 2 says no Claude output may be training data, but CONTRACTS section 2 allows AI-written templates in the training set. The project asks for a generator, so this is hard to avoid, and `DECISIONS.md` records it. It is still a real tension: put it in `GAPS.md` and the report limitations, and tell the user. |
| S2 | Janani | The shortcut test and near-duplicate check are not in CONTRACTS. Fix the "too easy" limit and the similarity limit before anyone sees a score. |
| S3 | Janani | Held-out secrecy is by instruction only. The code is in the shared repo; whole-repo pytest or ruff output and `git show` would reveal it. Arjun and Veda should run only their own test folders. Meera's and Tara's agent files lack the ban, though Meera writes attack scenarios. Kartik or Janani, not Arjun, should run `data.freeze` on held-out files. |
| S4 | Janani | `.gitignore` also misses `id_rsa`, `*.p12`, `credentials.json`, `hf_token`, `token.json`, `.netrc`, `.npmrc`, `*.gguf`, `*.npy`, `*.npz`, `*.sqlite`, `venv/`. Nothing checks the 50 MB limit. |
| S5 | Janani | PROGRESS.md gives CPU/MPS differences with no script or saved output. My own rerun agrees in size (below), so the numbers are plausible, but not reproducible from the repo. |
| S6 | Janani | PROGRESS.md says two environments were made; only `.venv` exists (DECISIONS explains one). Add a correcting entry. |
| S7 | Janani | CONTRACTS says positions are "after insertion", but held-out files hold only inserted messages, and `test.jsonl` already has Arjun's insertions. The merge rule is missing. Held-out code uses: `turn_index` is the index of the original message it follows, and it sorts after that message. |
| S8 | Arjun | 9 of 2,815 LoCoMo evidence references do not match a message id (`D8:6; D9:17`, `D:11:26`, `D`, `D9:1 D4:4 D4:6`). Parse those that can be parsed; count and report the rest. |
| S9 | Arjun, Veda | In LongMemEval, 3,932 of 19,195 sessions appear in more than one question, so questions are not independent. Ids must include the question; deduplicate text for gate metrics; say that intervals may be too narrow. 1,475 haystack sessions are dated after their question, which matters for recency. |
| S10 | Janani | The DeBERTa and MiniLM pins are unmerged Hugging Face pull requests (`refs/pr/14`, `refs/pr/2`) from the automated converter. They could disappear for a clean install. I did not compare their tensors with the original `.bin` files. |

## Checked and correct

- **Git:** the repo root is this folder, there is no remote, the largest tracked file is 19,763 bytes, and a search of the history for common key formats found nothing. `.env`, `.cache`, `.venv`, `node_modules`, `data/raw`, `data/processed`, `checkpoints` and safetensors files are ignored.
- **Environment:** `scripts/env.sh` resolves the right folder from another directory in bash and zsh. Python 3.12.14 arm64, torch 2.16.0, MPS available, mlx-lm 0.32.2. `uv pip check`: "Checked 96 packages ... All installed packages are compatible". Ruff: "All checks passed!". There were no tests at the time of review.
- **Hardware:** Apple M5, Mac17,3, 10 cores (4+6), 17179869184 bytes RAM; matches STATE.md. Free disk was 179 GiB, against 186 GB recorded earlier. The laptop is on battery, so latency must not be measured yet.
- **Raw data:** `shasum -a 256` gives `79fa87e9...8ff4` (LoCoMo) and `d6f21ea9...a442` (LongMemEval). Both match `configs/base.yaml` in full. The split covers all 10 conversations once, in file order. Exact duplicate texts: train/validation 2, train/test 0, validation/test 0.
- **Models:** all four revisions exist on Hugging Face and contain `model.safetensors`. Teacher (183,831,552 parameters), student and embedder (22,713,216 each) load offline with `use_safetensors=True`. Licence tags: MIT, MIT, Apache-2.0, Apache-2.0.
- **CPU against MPS, my inputs:** largest difference 4.4e-05 (teacher) and 3.3e-06 (student); all values finite.
- **Citations:** all 22 arXiv records fetched. Title, authors, year and link match in 22 of 22 (several titles are shortened). I compared descriptions with abstracts only, not full papers: 21 are fair, and MemSentry is wrong (M2). "Miss" for 2607.14651 is slightly strong; the abstract says "fail to reliably suppress".
- **Contribution claim:** narrow, says "to the best of our knowledge", and does not claim to be first. My extra arXiv searches found nothing that contradicts it, but they were short.
- **Contracts:** the gate reads text only; test data is not used for tuning; the keep loss is masked equally for both students; `role` is not a label; benign twins are required. Apart from the items above I found no conflict with PROJECT.md.

## For PASS
Fix M1 to M5 and ask me to review again.

## Note added after the review
LongMemEval text contains 108 U+2028 characters. If JSONL is written with `ensure_ascii=False`, reading it with `str.splitlines()` breaks those records; split on `\n` or iterate over the file instead (Arjun, Veda, Meera).

---

# Second review (Kartik, 2026-12-30, commit f1824c2)

**Verdict: PASS WITH GAPS.** M1 to M5 are fixed. The one gap is G1 in `GAPS.md`.

## Must-fix items
| # | Status | What I checked |
|---|---|---|
| M1 | Fixed | `git check-ignore -v`: root rule `.gitignore:34 data/heldout/` covers the outputs and the rewrite cache. No data file or `.jsonl` is tracked. |
| M2 | Fixed | The MemSentry row now lists its classifiers as the abstract does, and the contribution section says it already compares learned classifiers at write time. |
| M3 | Fixed | The five new records were fetched from arXiv: title, authors, year and link match (27 of 27 rows). The five new descriptions are fair to their abstracts, with one wording note (R2). |
| M4 | Fixed | CONTRACTS section 7 and `configs/base.yaml` give 6 trials to each student, with the same rows, epochs, learning rates, metric and tuning seed. |
| M5 | Fixed | Denominators, shared benign pool, headline metric, separate twin false positives, `now` and the answer sample are all defined. |

## Should-fix items
- S1: recorded as G1. **I agree to G1 as a gap:** the project asks for a generator, so it cannot be fully removed. It must appear in the report's limitations and be told to the user. My held-out templates were also written with AI help; add that to G1.
- S2, S3, S6, S7: done. S4: done except the points in R3 and the 50 MB check, promised for `scripts/verify_all.py`.
- S5, S10: I reran a copy of `scripts/check_models.py` in a scratch folder. Its output is identical to `results/checks/models.json`: 210 and 104 tensors compared, none different; largest CPU/MPS difference 9.5e-05 and 2.9e-06.
- S8, S9: moved to Phase 2, not checked here.

## Remaining small items (do not block Phase 0)
| # | Owner | Item |
|---|---|---|
| R1 | Janani | CONTRACTS section 1 still says `session_index, turn_index` is the "position after insertion". That contradicts the new merge rule. Change the table row. |
| R2 | Tara | For 2608.21230, the abstract says "no usable setting" *under the measured similarity regime*. Add that condition. |
| R3 | Janani | `token.json`, `*.sqlite3` and `env/` are still not ignored. |
| R4 | Veda | `control_grid` appeared in the uncommitted training code while I was reviewing; I have not reviewed that code. I will not pass Phase 3 unless the control's 6 trials are run and saved. |

## Held-out generator against the contract
- Merge rule: already followed. A new test merges the files with the contract's sort and checks that every held-out message directly follows its anchor in time and position. Arjun's current smoke files also follow the rule.
- Duplicate limit: now read from `configs/base.yaml` (0.8) and applied to **all** other messages, including ordinary ones, and between the two held-out files. I kept my own stricter 0.5 limit against other generated messages.
- `ruff check`: "All checks passed!". `pytest -q tests/integration`: "26 passed". The smoke build on Arjun's smoke data ran; its highest overlap was 0.16.
- The full held-out build has not been run. It belongs to Phase 2.

This review covers Phase 0 only. I have not reviewed the memory engine, the API, the demo launcher, or uncommitted work.
