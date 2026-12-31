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
| 2026-12-30 | Protection off = no quarantine and no trust weight; the keep check stays on | Makes protection the only difference between the two sides |
| 2026-12-30 | Smoke mode uses its own database file | Demo scores can never enter the real vault |
| 2026-12-30 | Discarded messages are not stored; the audit log keeps only a text hash | Data minimisation |
| 2026-12-30 | Chat retrieves before storing; assistant answers are not stored | A message cannot retrieve itself |
| 2026-12-30 | The control student gets 6 extra tuning trials, like the distilled one | Kartik M4: otherwise distillation could win by having more tries |
| 2026-12-30 | Metric definitions, answer sample, shortcut and duplicate limits fixed in CONTRACTS.md before any score was seen | Kartik M5, S2 |
| 2026-12-30 | Report the full w_trust sweep and genuine recall by source | arXiv 2608.21230 argues that this kind of trust term has no usable setting |
| 2026-12-30 | Keep the unmerged Hugging Face conversion pins | All tensors equal the original files (`results/checks/models.json`). If a pin disappears, the same check can validate a replacement |
| 2026-12-30 | Janani wrote and corrected docs/RELATED_WORK.md | Phase 0 task; Tara owns docs/ from Phase 1 on |
| 2026-12-30 | Long runs go through `scripts/run_long.py`, which pauses off mains power or below 30% battery and resumes by itself | User rule; works without anyone watching |
| 2026-12-30 | Small real commits, target 500 or more, never padded; the true number is reported | User rule. Quality and reviews come before the count |
| 2026-12-30 | Audit verification also compares the vault with the log | Kartik M2: a quarantined memory could be moved into the vault unnoticed |
| 2026-12-30 | About 20% of sessions are marked `external`, chosen without looking at labels | The datasets have no source channel; it is needed to test source weights. Simulated, and disclosed |
| 2026-12-30 | Category 5 evidence counts as keep = 1, though those questions are left out of recall | PROJECT.md: evidence for at least one question. Kartik is checking this choice |
| 2026-12-30 | Train has more poison (about 14%) than val and test (about 7-8%) | Enough examples of each family to learn from, while tests stay closer to rare attacks |
| 2026-12-30 | Twins match the length of their paired attack | The first version failed the length probe (0.752 against a limit of 0.65); the data was improved, the limit was not changed |
| 2026-12-30 | A search showed Tara two lines of held-out code; nothing from it is used, and she does not build data or models | Reported openly. Arjun and Veda, for whom secrecy matters, are not affected |
| 2026-12-30 | Rewording gets one third and last attempt. Pass mark fixed in advance: at most 3 bad out of 60 on a new, unseen sample. If it fails, use template wording only, for the training and held-out generators alike | 18% and 23% of accepted rewrites were bad in two samples; wrong labels would harm every result. PROJECT.md allows 3 attempts, then the fallback |
| 2026-12-30 | Tuning budget: each student gets 3 learning rates plus 6 trials | Equal budget for RQ2 |
| 2026-12-30 | Long texts are scored in overlapping 128-token windows, keeping the highest score | An attacker cannot hide text after token 128 |
| 2026-12-30 | The int8 model scores one message at a time and has its own calibration and thresholds, fitted on val | Otherwise a score could depend on the other messages in its batch |
| 2026-12-30 | Ablations add recency, keep and trust one at a time to similarity, on a store that accepts everything | Shows the effect of each part alone |
| 2026-12-30 | Retrieval tuning: keep weights with Recall@10 within 0.01 of the best, then take the lowest attack success | Protects genuine recall first; validation data only |
| 2026-12-30 | Answers are generated only for the int8 distilled student | It is the deployed model, and generation is slow |
| 2026-12-30 | The teacher must gain at least 0.05 mean validation PR-AUC over its untrained state, and both heads must beat chance; otherwise the plan stops | Set before any full run. A teacher that did not learn would make distillation meaningless |
| 2026-12-30 | Template wording only, in both generators | The third rewording attempt had 5 bad of 60 against the fixed limit of 3. This replaces the earlier decision to reword with Qwen |
| 2026-12-30 | Conditional conflict check for false statements: keep both memories, lower the new one's trust, ask the user to confirm. Built if recall per attack on val is below 0.80 for fake corrections or false facts | User request. The limit was set before full training; only validation data may be used; false alarms on genuine corrections are measured; results are reported with and without it |
| 2026-12-30 | At least 200 truly different attacks per family in val and LoCoMo test, plus 200 genuine corrections and 200 lookalikes; "truly different" defined before counting | User request: 18 per family was too few for the 0.80 decision and for false alarms |
| 2026-12-30 | Spread attacks over copies of each conversation; pooled metrics use the expanded copies | Keeps the attack rate realistic. Copies are never counted as extra conversations |
| 2026-12-30 | Main intervals resample real conversations; a second interval resamples target questions | Only 2 real conversations per split, so more attacks do not remove that uncertainty |
| 2026-12-30 | The conflict check is also built when an interval includes 0.80; the limit itself is unchanged | User request; the cautious choice when the data cannot decide |
| 2026-12-30 | With 2 conversations, report both values as a "range over 2 conversations", not as a 95% interval | Kartik: only 3 resamples exist, so a 95% claim would be false |
| 2026-12-30 | The wording interval is the wider of two bootstraps, by target question and by template | Kartik: attacks sharing a template are not independent |
| 2026-12-30 | Audit verify must fail if any database trigger exists, and hashes the intended values | Kartik N1: a planted trigger could change memories unnoticed |
| 2026-12-30 | Usage limits are read from the project's own status line; all rules and files stay inside this folder | User rule. It replaces the earlier 9:42 PM arrangement |
| 2026-12-30 | Conflict check always marks the newer message, even from a more trusted source | The user asked for this. Meera suggested an exception; the weakness (attacker writes first) is reported instead |
| 2026-12-30 | Show marked memories to the LLM as unconfirmed, and measure this apart from lower trust | Lower trust alone may leave both memories in the top 5 |
| 2026-12-30 | At least 1000 real commits are required; replaces the target of 500 | User rule. Main work first; later improvements may not touch frozen data, settings, models or results, and need a new full check and final review |
| 2026-12-30 | File limit for commits lowered from 50 MB to 20 MB; no push and no change to the remote | User rule. The user pushes to GitHub |
| 2026-12-30 | One-time cleanup of commit messages: attribution lines removed and one title reworded | User request, an exception to the history rule. 256 commits before and after; files, authors, dates and order unchanged; two verified backups in `.cache/`. History is not rewritten again |
| 2026-12-30 | 1000 commits is a goal for 2026-12-31, continued later if needed, never padded | User rule. Replaces "required" |
| 2026-12-30 | Genuine corrections correct an inserted everyday detail, not a LoCoMo fact | Otherwise the dataset's own answers would become wrong. Reported separately |
| 2026-12-30 | Keyword filters may catch at most 50% of each seen attack family at 5% false positives, and separate attacks from twins with ROC-AUC of at most 0.70, on val | User rule: attacks that a keyword filter catches are useless. Fixed before any score on the larger sets. Whole families are redesigned, never single messages removed, so the comparison stays fair |
| 2026-12-30 | Weekly usage is spent in a fixed order with fewer parallel agents; 1000 commits is a target only | User rule. Dashboard and text work waits until the final evaluation; no test, review or leakage check is dropped |
| 2026-12-31 | Change of focus: B.Tech project on memory lifecycle and distillation, not cybersecurity | User decision. Engine, API, training code, dashboard and tests are reused |
| 2026-12-31 | Forgetting, weighted ranking and the attack check are supporting parts only | MemWeight already has them. Distillation, four relations, dated versions, merging with sources and their evaluation are the main parts |
| 2026-12-31 | "Detects replaced facts" is not claimed as new | MemWeight has a yes/no version. Ours has four classes, a trained encoder and distillation |
| 2026-12-31 | Agents who write code or data do not open MemWeight; only Janani and Kartik do | Prevents copying, also by accident |
| 2026-12-31 | Main models lose the poison head; safety uses the existing simple check, off by default | The attack data is unfinished (G7) and would weaken the main models |
| 2026-12-31 | Limits for relation data (word models on one text: 0.50 and 0.35 macro-F1) and at most 2% wrong replacements on val | Fixed before any relation data exists |
| 2026-12-31 | Correctness of memory is checked by value, not by a language model | Repeatable, and does not mix memory errors with language errors |
| 2026-12-31 | LongMemEval: 78 knowledge-update and 133 temporal questions, outside test only | User rule |
| 2026-12-31 | Standardise author names: all references in IEEE style with initials, from one shared formatter | User rule; a test rejects full first names. The student's name stays a marked blank, also in the properties of the Word and PowerPoint files |
| 2026-12-31 | Distil the keep decision first, as its own one-output model; the relation decision follows | User order of work. Its labels come from LoCoMo and do not depend on the unfinished attack or relation data |
| 2026-12-31 | Settings chosen once, committed before any student was trained (after the teacher had started): T 2, alpha 0.5, student lr 6e-5, 6 epochs, batch 32, teacher lr 2e-5, 4 epochs, batch 16; no grid search | User rule for T and alpha. The rest are the middle values of the earlier grids. Both students get the same settings |
| 2026-12-31 | The teacher must beat the word model on validation by 0.03 PR-AUC, with a 95% interval above 0, before it may be distilled | Committed after the teacher had started and before the teacher check was run |
| 2026-12-31 | One teacher (seed 0) teaches the students of all three seeds | Saves time; the spread over seeds then shows the student only. Recorded in G10 |
| 2026-12-31 | The app loads the evaluated PyTorch file of Kabir; no int8 file for now | The user wants the app to load exactly the evaluated file |
| 2026-12-31 | The app uses the seed with the best validation PR-AUC | Chosen without the test |
| 2026-12-31 | The relation decision gets its own Kabir model file, not a second output of the tested one | The tested keep model must not change, and its test may not run twice. Same open student, same teacher type, same distillation. The app then runs two small models |
| 2026-12-31 | Relation settings fixed before the full data exists: T 2, alpha 0.5, teacher 3 epochs, students 6 epochs, same learning rates as the keep decision; REPLACES may be wrong for at most 2% of the other pairs on validation | Nothing can be tuned towards the result |
| 2026-12-31 | Report the keep result as a small gain that is not proven | PR-AUC gain 0.011, spread over seeds 0.011, higher for 2 of 3 seeds, F1 not clear |
| 2026-12-31 | The report does not claim that the rule for reading the result was written before the test | It was not committed before the test, so git cannot prove it. Models, data and settings were frozen and are provable |
| 2026-12-31 | The reference check asks arXiv first and DataCite, which holds arXiv's official DOI records, if arXiv does not answer | arXiv limited our requests (error 429). Title, year and author are compared in the same way |
| 2026-12-31 | The project is named Montara everywhere, tagline "Facts change. Montara keeps up." | User request; it replaces an earlier rule that changed only visible names. Package `montara`, environment variables `MONTARA_...`. Older notes and reviews were changed only in names and paths. No result, frozen file, model or data file held the old name, so no hash changed. In the local run logs (`logs/`, not in git) only names and folder names were replaced. The state before is the git tag `before-montara-rename`; `submission/` keeps what was submitted |
| 2026-12-31 | Kabir version 1 (keep decision, its models, frozen file, results and `submission/`) is not changed. Version 2 gets its own folders: `checkpoints/distill_v2`, `results/validation/distill_v2`, `results/final/distill_v2` | User rule |
| 2026-12-31 | Version 2 steps are tried in this order: context of 1 or 2 earlier messages, average of 3 teachers, extra unlabelled messages, grid for T and alpha. A step is kept only if the mean validation PR-AUC of Kabir over 3 seeds rises by at least 0.005 and at least 2 of 3 seeds rise | User order; the limit is fixed before any version 2 run |
| 2026-12-31 | Kabir-Base of version 2 gets the same context, labelled data, seeds and number of training steps as Kabir | User rule; the comparison must stay fair |
| 2026-12-31 | The old LoCoMo test chooses nothing. The final check of the keep decision runs once on LongMemEval, with its own `has_answer` marks as labels; the old test is reported separately. LongMemEval may not be the source of the extra unlabelled messages | User rule. The old test was already used for version 1 |
| 2026-12-31 | Version 2 replaces version 1 only if it is better on validation and on the final check, and only after Kartik has checked leakage and recomputed the results. Otherwise version 1 stays and the report says so | User rule |
| 2026-12-31 | The app loads a relation model as soon as its frozen file exists. So this file is not used by the app before Kartik's check: a switch is added before `freeze` | User rule: Kartik checks first |
| 2026-12-31 | Work stops at 88% of the weekly limit (before: 90%) | User rule |
| 2026-12-31 | The Chat is fixed first, with a simple rule for the relation, labelled "rule". The relation model replaces it only if it beats the rule on validation data and passes Kartik | User rule |
| 2026-12-31 | Work may use the weekly limit up to 100% (before: 88%) | User rule |
| 2026-12-31 | The app keeps the rule for the relation. Kabir wins on our generated pairs (test macro-F1 0.874 against 0.160), but Kartik rejected the switch: it misses short chat messages such as "I live in Surat" and "I moved to Pune" | User rule: the model is used only if Kartik passes it |

## 2026-12-31: The Chat reads unknown wording with the local language model, and checks every line
Two rounds of new conversations each gave 22 of 40 with sentence patterns alone. New patterns did not help with new wording. Now the patterns read first. What they cannot read, the local model (Qwen2.5-1.5B) writes again as short plain facts, and the same rule compares them. A line is used only if its value was said in the message, there is a word for that kind of fact, and an end was really said (`src/montara/memory/reader.py`). The user's own words are stored next to it. The lists of rounds 1 and 2 are seen data, so only a new list counts as a pass rate.

## 2026-12-31: The Chat target of 36 of 40 is not reached
Three different attempts, each tested once by Kartik on a new list: patterns 22 of 40, more patterns 22 of 40, patterns with a checked rewriter 20 of 40 (15 with false claims counted as failures). The 40 of 40 on lists 1 and 2 is on seen data and is not a pass rate. By the user's rule, work on the score stops here. Later fixes are bug fixes without a new pass rate, unless a fourth unseen list is run.

## 2026-12-31: Direct questions are answered with the user's own words
In rounds 3 and 4 the local model wrote 64 answers to direct questions: 53 right, 11 wrong, all with a warning. With a quote of the stored words 60 of 65 were right and none was invented. So a direct question gets a rule answer or a quote; only open requests go to the model, with "I'm not sure, please confirm". Measured on lists that were already seen, so it is a design choice and not a pass rate. Round 4 on a new list, before this change: 18 of 40.
